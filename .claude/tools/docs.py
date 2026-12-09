#!/usr/bin/env python3
"""openCP docs tooling: check, sync, card, show, set.

  docs.py check [--quiet]          validate PRD index, prd-tasks, tracker, backlogs (exit 1 on errors)
  docs.py sync                     (re)generate build-docs/tracker.md, keeping human-edited columns
  docs.py card [--lane A|B|U|S]    print the short context card (used by hooks and /status)
  docs.py show <ID>                print one task/story block from prd-tasks
  docs.py set <ID> [--status S] [--pr P] [--evidence E] [--note N]
                                   update one tracker row, then re-sync roll-ups

Only the standard library is used.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])
DOCS = ROOT / "build-docs"
PRD = DOCS / "PRD.md"
TASKS_DIR = DOCS / "prd-tasks"
TRACKER = DOCS / "tracker.md"
BACKLOG = DOCS / "backlogs.md"

PRD_MAX_LINES = 1900  # PRD must be readable in one Read call (the PRD gate needs a full read)
STATUSES = ["Backlog", "Ready", "In progress", "In review", "Blocked", "Done"]
BL_TYPES = {"idea", "bug", "tech-debt", "question", "risk"}
BL_STATUSES = {"New", "Triaged", "Answered", "Promoted", "Rejected"}  # Answered: a question settled with no new work
LANES = {"S", "A", "B", "U"}
MILESTONES = {"M0": "2026-12-07T23:59", "M1": "2026-12-11T09:00", "M2": "2026-12-21T23:59"}
EDITABLE = ["Status", "Started", "Done", "PR / commit", "Evidence (RED -> GREEN)", "Notes"]
COLUMNS = ["ID", "Type", "Title", "Parent", "MS", "Lane", "Est", "Depends on"] + EDITABLE
# Task IDs taken out of the plan. They count as used (no gap) and may never be used again.
RETIRED_IDS = {
    "TK-0824": "scheduled merge-side poller, retired by Q-32/Q-41 (BL-025)",
}
TASK_FIELDS = ["Parent", "Milestone", "Lane", "Estimate", "Depends on", "Refs", "Files"]
TASK_SECTIONS = ["**Goal.**", "**Context.**", "**Steps.**", "**TDD.**", "**RED**", "**GREEN**",
                 "**REFACTOR**", "**Done when.**", "**VERIFY.**"]

H_EPIC = re.compile(r"^# (EP-\d{2}) — (.+?)\s*$")
H_FEAT = re.compile(r"^## (FT-\d{2}-\d{2}) — (.+?)\s*$")
H_STORY = re.compile(r"^### (ST-\d{2}-\d{2}-\d{2}) — (.+?)\s*$")
H_TASK = re.compile(r"^#### (TK-\d{4}) — (.+?)\s*$")
ROW = re.compile(r"^\|\s*([^|]+?)\s*\|\s*(.*?)\s*\|\s*$")
ID_ANY = re.compile(r"\b(EP-\d{2}|FT-\d{2}-\d{2}|ST-\d{2}-\d{2}-\d{2}|TK-\d{4})\b")


def die(msg: str) -> None:
    print(msg, file=sys.stderr)
    sys.exit(2)


# ----------------------------------------------------------------------------- parsing

class Item:
    def __init__(self, id_: str, kind: str, title: str, file: str, line: int):
        self.id, self.kind, self.title, self.file, self.line = id_, kind, title, file, line
        self.fields: dict[str, str] = {}
        self.body: list[str] = []
        self.parent = ""
        self.children: list[str] = []

    @property
    def ms(self) -> str:
        return self.fields.get("Milestone", "")

    @property
    def lane(self) -> str:
        return self.fields.get("Lane", "")

    def deps(self) -> list[str]:
        return ID_ANY.findall(self.fields.get("Depends on", ""))


def parse_prd_index() -> dict:
    """Epics (16.2), stories (16.3), decisions D-*, rules K-*."""
    if not PRD.exists():
        die(f"missing {PRD}")
    text = PRD.read_text()
    lines = text.splitlines()
    epics, stories, features = {}, {}, {}
    cur_feat = ""
    for ln in lines:
        m = re.match(r"^\|\s*(EP-\d{2})\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*`?prd-tasks/([^`|]+?)`?\s*\|", ln)
        if m:
            epics[m[1]] = {"title": m[2], "lanes": m[3], "ms": m[4], "file": m[5]}
            continue
        m = re.match(r"^\|\s*(?:(FT-\d{2}-\d{2})\s+([^|]*?))?\s*\|\s*(ST-\d{2}-\d{2}-\d{2})\s*\|\s*(M\d)\s*\|\s*([^|]+?)\s*\|\s*(.+?)\s*\|\s*$", ln)
        if m:
            if m[1]:
                cur_feat = m[1]
                features[m[1]] = m[2].strip()
            lanes = {x.strip() for x in m[5].replace("you", "U").split(",")}
            stories[m[3]] = {"ms": m[4], "lanes": lanes & LANES or lanes, "text": m[6], "feature": cur_feat}
    decisions = set(re.findall(r"^\|\s*(D-[a-z]{1,2})\s*\|", text, re.M))
    rules = set(re.findall(r"^\|\s*(K-\d{2})\s*\|", text, re.M))
    return {"epics": epics, "features": features, "stories": stories, "decisions": decisions,
            "rules": rules, "lines": len(lines)}


def parse_tasks() -> tuple[dict[str, Item], list[str]]:
    items: dict[str, Item] = {}
    errors: list[str] = []
    if not TASKS_DIR.exists():
        return items, [f"missing folder {TASKS_DIR.relative_to(ROOT)}"]
    for path in sorted(TASKS_DIR.glob("EP-*.md")):
        rel = str(path.relative_to(ROOT))
        cur = {"EP": None, "FT": None, "ST": None, "TK": None}
        last: Item | None = None
        for n, ln in enumerate(path.read_text().splitlines(), 1):
            hit = None
            for kind, rx, parent_key in (("EP", H_EPIC, None), ("FT", H_FEAT, "EP"),
                                         ("ST", H_STORY, "FT"), ("TK", H_TASK, "ST")):
                m = rx.match(ln)
                if m:
                    hit = (kind, m, parent_key)
                    break
            if hit:
                kind, m, parent_key = hit
                it = Item(m[1], kind, m[2], rel, n)
                if it.id in items:
                    errors.append(f"{rel}:{n}: duplicate ID {it.id} (first at {items[it.id].file}:{items[it.id].line})")
                    continue
                if parent_key:
                    par = cur[parent_key]
                    if par is None:
                        errors.append(f"{rel}:{n}: {it.id} has no enclosing {parent_key}")
                    else:
                        it.parent = par.id
                        par.children.append(it.id)
                items[it.id] = it
                cur[kind] = it
                for k in ("FT", "ST", "TK")[("EP", "FT", "ST", "TK").index(kind):]:
                    if k != kind:
                        cur[k] = None
                last = it
                continue
            if last is None:
                continue
            last.body.append(ln)
            m = ROW.match(ln)
            if m and m[1] not in ("Field", "---") and not set(m[1]) <= set("-: "):
                last.fields.setdefault(m[1], m[2].strip())
    return items, errors


def parse_backlog() -> tuple[dict[str, dict], list[str]]:
    rows, errors = {}, []
    if not BACKLOG.exists():
        return rows, [f"missing {BACKLOG.relative_to(ROOT)}"]
    for n, ln in enumerate(BACKLOG.read_text().splitlines(), 1):
        m = re.match(r"^\|\s*(BL-\d{3})\s*\|(.*)\|\s*$", ln)
        if not m:
            continue
        cells = [c.strip() for c in m[2].split("|")]
        if len(cells) != 9:
            errors.append(f"backlogs.md:{n}: {m[1]} has {len(cells)+1} columns, expected 10")
            continue
        keys = ["Type", "Title", "Raised", "Parent", "MS", "Priority", "Status", "Promoted to", "Notes"]
        rows[m[1]] = dict(zip(keys, cells)) | {"line": n}
    return rows, errors


def parse_tracker() -> dict[str, dict]:
    rows = {}
    if not TRACKER.exists():
        return rows
    for ln in TRACKER.read_text().splitlines():
        m = re.match(r"^\|\s*((?:EP|FT|ST|TK)-[\d-]+)\s*\|(.*)\|\s*$", ln)
        if not m:
            continue
        cells = [c.strip() for c in m[2].split("|")]
        if len(cells) != len(COLUMNS) - 1:
            continue
        rows[m[1]] = dict(zip(COLUMNS[1:], cells))
    return rows


# ----------------------------------------------------------------------------- check

def check(quiet: bool = False) -> int:
    idx = parse_prd_index()
    items, errors = parse_tasks()
    backlog, bl_err = parse_backlog()
    errors += bl_err
    tracker = parse_tracker()

    if idx["lines"] > PRD_MAX_LINES:
        errors.append(f"PRD.md has {idx['lines']} lines; keep it <= {PRD_MAX_LINES} so one Read covers it")

    # epics: index vs files
    for eid, e in idx["epics"].items():
        f = TASKS_DIR / e["file"]
        if not f.exists():
            errors.append(f"{eid}: task file prd-tasks/{e['file']} missing")
        elif eid not in items:
            errors.append(f"{eid}: prd-tasks/{e['file']} has no '# {eid} — ' heading")
    for it in items.values():
        if it.kind == "EP" and it.id not in idx["epics"]:
            errors.append(f"{it.file}:{it.line}: {it.id} not in PRD §16.2")

    # stories: index vs files
    for sid, s in idx["stories"].items():
        it = items.get(sid)
        if it is None:
            errors.append(f"{sid}: in PRD §16.3 but missing from prd-tasks")
            continue
        if it.ms != s["ms"]:
            errors.append(f"{it.file}:{it.line}: {sid} milestone {it.ms!r} != PRD {s['ms']!r}")
        if it.parent != s["feature"]:
            errors.append(f"{it.file}:{it.line}: {sid} under {it.parent} but PRD feature is {s['feature']}")
        tasks = [c for c in it.children]
        if not tasks:
            errors.append(f"{it.file}:{it.line}: {sid} has no tasks")
        listed = ID_ANY.findall(it.fields.get("Tasks", ""))
        if listed != tasks:
            errors.append(f"{it.file}:{it.line}: {sid} 'Tasks' row {listed} != tasks under it {tasks}")
    for it in items.values():
        if it.kind == "ST" and it.id not in idx["stories"]:
            errors.append(f"{it.file}:{it.line}: {it.id} not in PRD §16.3 (new stories go through backlogs.md)")
        if it.kind == "FT" and it.id not in idx["features"]:
            errors.append(f"{it.file}:{it.line}: {it.id} not in PRD §16.3")

    # tasks
    refs_ok = idx["decisions"] | idx["rules"] | {f"R{i}" for i in range(1, 16)} | set(backlog)
    r_cover = defaultdict(set)
    by_epic = defaultdict(list)
    for it in items.values():
        if it.kind != "TK":
            continue
        epic = it.file.split("/")[-1][:5]
        by_epic[epic].append(it)
        n = int(it.id[3:])
        lo = 1 if epic == "EP-00" else int(epic[3:]) * 100 + 1
        if not lo <= n <= lo + 98:
            errors.append(f"{it.file}:{it.line}: {it.id} outside {epic} range TK-{lo:04d}..TK-{lo+98:04d}")
        for f in TASK_FIELDS:
            if not it.fields.get(f):
                errors.append(f"{it.file}:{it.line}: {it.id} missing field '{f}'")
        body = "\n".join(it.body)
        for sec in TASK_SECTIONS:
            if sec not in body:
                errors.append(f"{it.file}:{it.line}: {it.id} missing section {sec}")
        if it.fields.get("Parent") and it.fields["Parent"] != it.parent:
            errors.append(f"{it.file}:{it.line}: {it.id} Parent {it.fields['Parent']} != enclosing story {it.parent}")
        st = idx["stories"].get(it.parent)
        if st:
            if it.ms != st["ms"]:
                errors.append(f"{it.file}:{it.line}: {it.id} milestone {it.ms} != story {it.parent} {st['ms']}")
            if it.lane not in st["lanes"]:
                errors.append(f"{it.file}:{it.line}: {it.id} lane {it.lane!r} not in story lanes {sorted(st['lanes'])}")
        if it.lane not in LANES:
            errors.append(f"{it.file}:{it.line}: {it.id} lane {it.lane!r} not one of {sorted(LANES)}")
        for ref in re.findall(r"\b(D-[a-z]{1,2}|K-\d{2}|R\d{1,2}|BL-\d{3})\b", it.fields.get("Refs", "")):
            if ref not in refs_ok:
                errors.append(f"{it.file}:{it.line}: {it.id} Refs unknown ID {ref}")
            if re.fullmatch(r"R\d{1,2}", ref):
                r_cover[ref].add(it.ms)
        for d in it.deps():
            dep = items.get(d)
            if dep is None:
                errors.append(f"{it.file}:{it.line}: {it.id} depends on unknown {d}")
                continue
            if d.startswith(("EP-", "FT-")):
                errors.append(f"{it.file}:{it.line}: {it.id} depends on {d}; depend on a TK or ST")
            dep_ms = dep.ms or (items[dep.parent].ms if dep.parent in items else "")
            if it.ms in ("M0", "M1") and dep_ms == "M2":
                errors.append(f"{it.file}:{it.line}: {it.id} ({it.ms}) depends on M2 item {d}")
    for it in items.values():
        if it.id in RETIRED_IDS:
            errors.append(f"{it.file}:{it.line}: {it.id} is retired ({RETIRED_IDS[it.id]}); "
                          f"never reuse an ID, take the next free one")
    for epic, tks in by_epic.items():
        lo = 1 if epic == "EP-00" else int(epic[3:]) * 100 + 1
        nums = [int(t.id[3:]) for t in tks if t.id not in RETIRED_IDS]
        nums += [int(r[3:]) for r in RETIRED_IDS if lo <= int(r[3:]) <= lo + 98]
        if sorted(nums) != list(range(lo, lo + len(nums))):
            errors.append(f"{epic}: task IDs have gaps (must be TK-{lo:04d}..TK-{lo + len(nums) - 1:04d}, no gaps)")
    for i in range(1, 16):
        if f"R{i}" not in r_cover:
            errors.append(f"R{i}: no task cites it in Refs (PRD §15 says every result is delivered)")

    # dependency cycles (task graph, story deps expanded to their tasks)
    graph = {t.id: set() for t in items.values() if t.kind == "TK"}
    for t in items.values():
        if t.kind != "TK":
            continue
        for d in t.deps():
            if d in graph:
                graph[t.id].add(d)
            elif d in items and items[d].kind == "ST":
                graph[t.id].update(c for c in items[d].children if c != t.id)
    for scc in strongly_connected(graph):
        if len(scc) > 1 or (scc and scc[0] in graph.get(scc[0], ())):
            errors.append(f"dependency cycle among {len(scc)} tasks: {', '.join(sorted(scc))}")

    # backlog
    for bid, b in backlog.items():
        if b["Type"] not in BL_TYPES:
            errors.append(f"backlogs.md:{b['line']}: {bid} type {b['Type']!r} not in {sorted(BL_TYPES)}")
        if b["Status"] not in BL_STATUSES:
            errors.append(f"backlogs.md:{b['line']}: {bid} status {b['Status']!r} not in {sorted(BL_STATUSES)}")
        if b["Status"] == "Promoted" and not ID_ANY.search(b["Promoted to"]):
            errors.append(f"backlogs.md:{b['line']}: {bid} is Promoted but 'Promoted to' has no ID")

    # tracker
    if not TRACKER.exists():
        errors.append("tracker.md missing (run: python3 .claude/tools/docs.py sync)")
    else:
        for iid in items:
            if iid not in tracker:
                errors.append(f"tracker.md: no row for {iid} (run docs.py sync)")
        for iid, row in tracker.items():
            if iid not in items:
                errors.append(f"tracker.md: row {iid} has no definition in prd-tasks")
            if row["Status"] not in STATUSES:
                errors.append(f"tracker.md: {iid} status {row['Status']!r} not in {STATUSES}")
            if iid.startswith("TK-") and row["Status"] == "Done" and not row["Evidence (RED -> GREEN)"].strip("- "):
                errors.append(f"tracker.md: {iid} is Done without RED -> GREEN evidence")

    if errors:
        print(f"docs:check FAILED ({len(errors)} problems)")
        for e in errors:
            print(f"  - {e}")
        return 1
    if not quiet:
        n = defaultdict(int)
        for it in items.values():
            n[it.kind] += 1
        print(f"docs:check OK: {n['EP']} epics, {n['FT']} features, {n['ST']} stories, {n['TK']} tasks, "
              f"{len(backlog)} backlog items, PRD {idx['lines']} lines")
    return 0


def strongly_connected(graph: dict[str, set]) -> list[list[str]]:
    """Tarjan's algorithm, iterative. Returns every strongly connected component."""
    index, low, on, stack, out, counter = {}, {}, set(), [], [], [0]
    for root in graph:
        if root in index:
            continue
        work = [(root, iter(sorted(graph.get(root, ()))))]
        index[root] = low[root] = counter[0]; counter[0] += 1
        stack.append(root); on.add(root)
        while work:
            node, it = work[-1]
            nxt = next(it, None)
            if nxt is not None:
                if nxt not in graph:
                    continue
                if nxt not in index:
                    index[nxt] = low[nxt] = counter[0]; counter[0] += 1
                    stack.append(nxt); on.add(nxt)
                    work.append((nxt, iter(sorted(graph.get(nxt, ())))))
                elif nxt in on:
                    low[node] = min(low[node], index[nxt])
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[node])
            if low[node] == index[node]:
                comp = []
                while True:
                    w = stack.pop(); on.discard(w); comp.append(w)
                    if w == node:
                        break
                out.append(comp)
    return out


# ----------------------------------------------------------------------------- sync

def rollup(child_statuses: list[str]) -> str:
    s = set(child_statuses)
    if not s:
        return "Backlog"
    if s == {"Done"}:
        return "Done"
    if s & {"In progress", "In review"} or ("Done" in s):
        return "In progress"
    if "Blocked" in s:
        return "Blocked"
    if "Ready" in s:
        return "Ready"
    return "Backlog"


def esc(v: str) -> str:
    return v.replace("|", "/").replace("\n", " ").strip()


def hours(est: str) -> float:
    m = re.match(r"\s*([\d.]+)\s*h", est or "")
    return float(m[1]) if m else 0.0


def compute(items: dict[str, Item], old: dict[str, dict]) -> dict[str, dict]:
    rows: dict[str, dict] = {}
    for it in items.values():
        o = old.get(it.id, {})
        default = "Ready" if it.ms in ("M0", "M1") else "Backlog"
        rows[it.id] = {
            "Type": {"EP": "Epic", "FT": "Feature", "ST": "Story", "TK": "Task"}[it.kind],
            "Title": it.title, "Parent": it.parent or "-",
            "MS": it.ms or "-", "Lane": it.lane or "-",
            "Est": it.fields.get("Estimate", "-") if it.kind == "TK" else "-",
            "Depends on": ", ".join(it.deps()) or "-",
            **{k: o.get(k, "") for k in EDITABLE},
        }
        if it.kind == "TK" and not rows[it.id]["Status"]:
            rows[it.id]["Status"] = default
    # roll-ups bottom-up: ST <- TK, FT <- ST, EP <- FT ; MS/Lane/Est summaries
    for kind in ("ST", "FT", "EP"):
        for it in items.values():
            if it.kind != kind:
                continue
            kids = [rows[c] for c in it.children if c in rows]
            rows[it.id]["Status"] = rollup([k["Status"] for k in kids])
            if kind != "ST":
                rows[it.id]["MS"] = ", ".join(sorted({m.strip() for k in kids for m in k["MS"].split(",") if m.strip() not in ("", "-")})) or "-"
                rows[it.id]["Lane"] = ", ".join(sorted({x.strip() for k in kids for x in k["Lane"].split(",") if x.strip() not in ("", "-")})) or "-"
            total = sum(hours(rows[c]["Est"]) for c in descendants(items, it.id) if items[c].kind == "TK")
            rows[it.id]["Est"] = f"{total:g}h" if total else "-"
    return rows


def descendants(items, iid):
    out = []
    for c in items[iid].children:
        out.append(c)
        out += descendants(items, c)
    return out


def deps_done(it: Item, items, rows) -> bool:
    for d in it.deps():
        if d not in rows:
            return False
        if rows[d]["Status"] != "Done":
            return False
    return True


def sync() -> int:
    items, errors = parse_tasks()
    if errors:
        print("cannot sync, fix these first:")
        for e in errors:
            print("  -", e)
        return 1
    idx = parse_prd_index()
    old = parse_tracker()
    rows = compute(items, old)
    tks = [i for i in items.values() if i.kind == "TK"]
    out: list[str] = []
    w = out.append
    w("# openCP — Tracker")
    w("")
    w("> The **only** place status lives. Definitions live in `build-docs/PRD.md` (index §16) and "
      "`build-docs/prd-tasks/EP-*.md` (task blocks).")
    w("> **Edit only these columns:** Status, Started, Done, PR / commit, Evidence (RED -> GREEN), Notes. "
      "Prefer `python3 .claude/tools/docs.py set <ID> --status ...` (or `/start`, `/done`).")
    w("> Epic, Feature and Story statuses are **computed** from their tasks by `docs.py sync`; do not edit them.")
    w("> Never use the `|` character inside a cell. Dates: `YYYY-MM-DD HH:MM`.")
    w("")
    w("**Status values (kanban):** `Backlog` → `Ready` → `In progress` → `In review` → `Done`, plus `Blocked`. "
      "v1 items are never dropped. A task may be `Done` only with RED and GREEN evidence.")
    w("")
    w("**Columns:** ID · Type · Title · Parent (ID one level up) · MS (milestone) · Lane (S start, A model, "
      "B build+flow, U you/platform) · Est (estimate; summed for parents) · Depends on (TK in the same epic, "
      "or ST across epics) · Status · Started · Done · PR / commit · Evidence (RED -> GREEN: the failing "
      "and passing commands with one-line results) · Notes.")
    w("")
    w(f"_Generated by `docs.py sync` on {dt.datetime.now().strftime('%Y-%m-%d %H:%M')}. "
      "Re-run after any change to prd-tasks or statuses._")
    w("")
    # summary
    w("## 1. Summary")
    w("")
    w("| Milestone | Deadline | Tasks | " + " | ".join(STATUSES) + " | Est. hours | Done hours |")
    w("|---|---|---|" + "---|" * len(STATUSES) + "---|---|")
    for ms, dl in MILESTONES.items():
        mt = [t for t in tks if t.ms == ms]
        cnt = {s: sum(1 for t in mt if rows[t.id]["Status"] == s) for s in STATUSES}
        est = sum(hours(t.fields.get("Estimate", "")) for t in mt)
        done = sum(hours(t.fields.get("Estimate", "")) for t in mt if rows[t.id]["Status"] == "Done")
        w(f"| {ms} | {dl.replace('T', ' ')} | {len(mt)} | " + " | ".join(str(cnt[s]) for s in STATUSES)
          + f" | {est:g} | {done:g} |")
    w("")
    w("### Lane load (open tasks by milestone)")
    w("")
    w("| Lane | " + " | ".join(MILESTONES) + " |")
    w("|---|" + "---|" * len(MILESTONES))
    for lane in ("S", "A", "B", "U"):
        w(f"| {lane} | " + " | ".join(
            f"{sum(1 for t in tks if t.lane == lane and t.ms == ms and rows[t.id]['Status'] != 'Done')}"
            f" / {sum(hours(t.fields.get('Estimate','')) for t in tks if t.lane == lane and t.ms == ms and rows[t.id]['Status'] != 'Done'):g}h"
            for ms in MILESTONES) + " |")
    w("")
    # board
    w("## 2. Board (kanban, M0 + M1)")
    w("")
    for s in ["In progress", "In review", "Blocked", "Ready"]:
        sel = [t for t in tks if t.ms in ("M0", "M1") and rows[t.id]["Status"] == s]
        if s == "Ready":
            sel = [t for t in sel if deps_done(t, items, rows)]
            title = "Ready and startable now (all dependencies Done)"
        else:
            title = s
        w(f"**{title}** ({len(sel)})")
        w("")
        if sel:
            for t in sel[:40]:
                w(f"- `{t.id}` [{t.lane}] {esc(t.title)} — {t.parent}")
            if len(sel) > 40:
                w(f"- … and {len(sel) - 40} more")
        else:
            w("- none")
        w("")
    # R1-R15
    w("## 3. Earlier-plan results R1–R15 (nothing removed)")
    w("")
    w("Ticked automatically when every task citing that result in `Refs` for that milestone is Done.")
    w("")
    w("| Result | Demo part (M0/M1) | v1 part (M2) | Tasks citing it |")
    w("|---|---|---|---|")
    for i in range(1, 16):
        r = f"R{i}"
        cit = [t for t in tks if re.search(rf"\b{r}\b", t.fields.get("Refs", ""))]
        def box(sel):
            if not sel:
                return "n/a"
            return "[x]" if all(rows[t.id]["Status"] == "Done" for t in sel) else "[ ]"
        m1 = [t for t in cit if t.ms in ("M0", "M1")]
        m2 = [t for t in cit if t.ms == "M2"]
        w(f"| {r} | {box(m1)} ({len(m1)}) | {box(m2)} ({len(m2)}) | {len(cit)} |")
    w("")
    # per epic tables
    w("## 4. Items by epic")
    w("")
    for eid in sorted(i for i in items if i.startswith("EP-")):
        e = items[eid]
        fname = idx["epics"].get(eid, {}).get("file", "")
        w(f"### {eid} — {esc(e.title)}")
        w("")
        w(f"Task file: `build-docs/prd-tasks/{fname}`")
        w("")
        w("| " + " | ".join(COLUMNS) + " |")
        w("|" + "---|" * len(COLUMNS))
        for iid in [eid] + descendants(items, eid):
            r = rows[iid]
            w("| " + " | ".join([iid] + [esc(r[c]) or "" for c in COLUMNS[1:]]) + " |")
        w("")
    TRACKER.write_text("\n".join(out) + "\n")
    print(f"tracker.md synced: {len(rows)} rows ({len(tks)} tasks)")
    return 0


# ----------------------------------------------------------------------------- card / show / set

def lane_default() -> str:
    lane = os.environ.get("OPENCP_LANE", "").strip()
    f = ROOT / ".claude" / ".lane"
    if not lane and f.exists():
        lane = f.read_text().strip()
    return lane


def fmt_left(deadline: str, now: dt.datetime) -> str:
    d = dt.datetime.fromisoformat(deadline) - now
    if d.total_seconds() < 0:
        return "passed"
    return f"{d.days}d {d.seconds // 3600}h"


def card(lane: str | None) -> int:
    lane = (lane or lane_default()).upper()
    items, _ = parse_tasks()
    old = parse_tracker()
    rows = compute(items, old) if items else {}
    backlog, _ = parse_backlog()
    now = dt.datetime.now()
    tks = [i for i in items.values() if i.kind == "TK"]
    print("=== openCP context card (generated from build-docs/tracker.md + backlogs.md) ===")
    print(f"Now {now:%Y-%m-%d %H:%M} | Demo M1 in {fmt_left(MILESTONES['M1'], now)} (2026-12-11 09:00) | "
          f"v1 M2 in {fmt_left(MILESTONES['M2'], now)} (2026-12-21)")
    print(f"Lane: {lane or 'not set (all lanes shown; set with /lane A|B|U|S)'}")
    prog = []
    for ms in MILESTONES:
        mt = [t for t in tks if t.ms == ms]
        prog.append(f"{ms} {sum(1 for t in mt if rows[t.id]['Status'] == 'Done')}/{len(mt)} done")
    print("Progress: " + " | ".join(prog))
    mine = [t for t in tks if not lane or t.lane == lane]
    for s in ("In progress", "In review", "Blocked"):
        sel = [t for t in mine if rows[t.id]["Status"] == s]
        if sel:
            print(f"{s}: " + "; ".join(f"{t.id} {t.title[:60]}" for t in sel[:6]))
    nxt = [t for t in mine if rows[t.id]["Status"] in ("Ready", "Backlog") and deps_done(t, items, rows)]
    if any(rows[t.id]["Status"] != "Done" for t in tks if t.ms in ("M0", "M1")):
        nxt = [t for t in nxt if t.ms in ("M0", "M1")]  # no M2 suggestions while demo work is open
    nxt.sort(key=lambda t: (list(MILESTONES).index(t.ms) if t.ms in MILESTONES else 9, t.id))
    print("Next startable (deps Done):")
    for t in nxt[:5]:
        print(f"  {t.id} [{t.lane} {t.ms} {t.fields.get('Estimate','?')}] {t.title[:70]}  ({t.file})")
    if not nxt:
        print("  none")
    open_q = [(b, v) for b, v in backlog.items() if v["Type"] in ("question", "risk") and v["Status"] in ("New", "Triaged")]
    if open_q:
        print("Open questions/risks: " + "; ".join(f"{b} {v['Title'][:50]}" for b, v in open_q[:6]))
    print("Docs: build-docs/PRD.md (read in FULL before changing anything) | task blocks: build-docs/prd-tasks/ "
          "| status: build-docs/tracker.md | new items: build-docs/backlogs.md")
    print("Commands: /status /next /start TK-xxxx /done TK-xxxx /backlog \"text\" /promote BL-xxx /lane X")
    return 0


def show(iid: str) -> int:
    items, _ = parse_tasks()
    it = items.get(iid)
    if not it:
        die(f"unknown ID {iid}")
    head = {"EP": "#", "FT": "##", "ST": "###", "TK": "####"}[it.kind]
    print(f"{it.file}:{it.line}")
    print(f"{head} {it.id} — {it.title}")
    print("\n".join(it.body).rstrip())
    row = parse_tracker().get(iid)
    if row:
        print("\n--- tracker row ---")
        for k, v in row.items():
            print(f"{k}: {v}")
    return 0


def set_row(iid: str, status, pr, evidence, note) -> int:
    rows = parse_tracker()
    if iid not in rows:
        die(f"{iid} has no tracker row (run docs.py sync)")
    if not iid.startswith("TK-") and status:
        die("only task statuses are set by hand; parents are computed")
    if status and status not in STATUSES:
        die(f"status must be one of {STATUSES}")
    r = rows[iid]
    stamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    if status:
        if status == "Done" and not (evidence or r["Evidence (RED -> GREEN)"].strip("- ")):
            die("Done needs RED -> GREEN evidence (--evidence)")
        if status == "In progress" and not r["Started"]:
            r["Started"] = stamp
        if status == "Done":
            r["Done"] = stamp
        r["Status"] = status
    if pr:
        r["PR / commit"] = pr
    if evidence:
        r["Evidence (RED -> GREEN)"] = evidence
    if note:
        r["Notes"] = (r["Notes"] + " · " if r["Notes"] else "") + note
    # write back into the existing file, then re-sync roll-ups
    lines = TRACKER.read_text().splitlines()
    for i, ln in enumerate(lines):
        if re.match(rf"^\|\s*{re.escape(iid)}\s*\|", ln):
            lines[i] = "| " + " | ".join([iid] + [esc(r[c]) for c in COLUMNS[1:]]) + " |"
    TRACKER.write_text("\n".join(lines) + "\n")
    return sync()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check"); c.add_argument("--quiet", action="store_true")
    sub.add_parser("sync")
    c = sub.add_parser("card"); c.add_argument("--lane")
    c = sub.add_parser("show"); c.add_argument("id")
    c = sub.add_parser("set"); c.add_argument("id"); c.add_argument("--status"); c.add_argument("--pr")
    c.add_argument("--evidence"); c.add_argument("--note")
    a = ap.parse_args()
    if a.cmd == "check":
        return check(a.quiet)
    if a.cmd == "sync":
        return sync()
    if a.cmd == "card":
        return card(a.lane)
    if a.cmd == "show":
        return show(a.id)
    return set_row(a.id, a.status, a.pr, a.evidence, a.note)


if __name__ == "__main__":
    sys.exit(main())
