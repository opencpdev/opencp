# EP-18 — Dev workflow and docs tooling (hooks, checks, commands)

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Give you and every Claude session one reliable way to know what to build, what is done, and what is new, and make Claude unable to forget it. The PRD is read in full on every prompt and after every compaction, every turn is logged to `prompts.md`, and the docs stay consistent through a checker that runs in the Stop hook and in CI.
**Lanes.** S   **Milestones.** M0   **Task range.** TK-1801..TK-1899
**Exit criteria (M1).** n/a
**Exit criteria (M2).** n/a
**Exit criteria (M0).** `python3 .claude/tools/docs.py check` passes; the hooks block as designed in a live test; every slash command exists.

## FT-18-01 — Docs system

The folders, the three working documents and the archive.

### ST-18-01-01 — `build-docs/` with PRD, prd-tasks, tracker, backlogs; archive folder; Chiru reading guide moved

| Field | Value |
|---|---|
| Milestone | M0 |
| Lane | S |
| Tasks | TK-1801, TK-1802, TK-1803, TK-1811 |

**Story.** As the openCP lead, I want one folder of working docs and the old drafts parked in an archive, so that nobody builds from a stale document.

**Acceptance criteria.**
- Given the repo, when I list it, then `build-docs/` holds `PRD.md`, `prd-tasks/`, `tracker.md`, `backlogs.md`, `read-about-chirus-poc.md`, and `donotuse-fable-draft-docs/` holds the two old drafts.
- Given the PRD, when I read it, then I never need the archive to understand the design.

#### TK-1801 — Move the old drafts to the archive and create `build-docs/`

| Field | Value |
|---|---|
| Parent | ST-18-01-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 0.5h |
| Depends on | - |
| Refs | D-r |
| Files | `build-docs/`, `donotuse-fable-draft-docs/opencp-service-catalog-design-v5.md`, `donotuse-fable-draft-docs/opencp-full-scope-3-day-plan.md`, `build-docs/read-about-chirus-poc.md` |

**Goal.** The working docs and the archive live in separate, clearly named folders.

**Context.** The two drafts came from earlier chats and are superseded by the PRD. They are kept only for history. `git mv` keeps their history.

**Steps.**
1. `mkdir build-docs donotuse-fable-draft-docs`.
2. `git mv` both drafts into `donotuse-fable-draft-docs/`.
3. Move `read-about-chirus-poc.md` into `build-docs/`.

**TDD.**
- **RED** — Write: a shell check `test -f build-docs/read-about-chirus-poc.md && test -f donotuse-fable-draft-docs/opencp-service-catalog-design-v5.md && ! test -f opencp-service-catalog-design-v5.md`. Run it before the move → must FAIL (files still at the repo root).
- **GREEN** — Implement: the moves. Run the same check → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] Both drafts are under `donotuse-fable-draft-docs/` with history kept.
- [ ] `build-docs/read-about-chirus-poc.md` exists.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1802 — Write `PRD.md` and the per-epic task files

| Field | Value |
|---|---|
| Parent | ST-18-01-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 3h |
| Depends on | TK-1801 |
| Refs | D-p, D-q, D-r, R1, R15 |
| Files | `build-docs/PRD.md`, `build-docs/prd-tasks/EP-*.md` |

**Goal.** A self-contained design and requirements doc, plus every atomic task for M0, M1 and M2 with a TDD block.

**Context.** The PRD carries every decision from the brainstorm (D-a..D-r), the decisions made after the first draft (D-s..D-ak, all confirmed), the design rules kept from the draft (K-01..K-28), the R1–R15 map and the index of all epics, features and stories. Task blocks follow PRD §17 exactly so `docs.py check` can parse them.

**Steps.**
1. Write `PRD.md` (keep it under 1900 lines so one Read covers it).
2. Write one `prd-tasks/EP-NN-*.md` per epic in PRD §16.2.
3. Run `docs.py check` and fix every problem.

**TDD.**
- **RED** — Write: `.claude/tools/docs.py check` rules (TK-1804) before the epic files are complete. Run: `python3 .claude/tools/docs.py check` → must FAIL (missing task files, missing stories).
- **GREEN** — Implement: all epic files. Run: `python3 .claude/tools/docs.py check` → must PASS.
- **REFACTOR** — tighten wording; keep IDs stable.

**Done when.**
- [ ] Every story in PRD §16.3 exists in its epic file with at least one task.
- [ ] Every task has all fields and a RED/GREEN/REFACTOR block.
- [ ] `docs.py check` passes.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1803 — Write `tracker.md` (generated) and `backlogs.md` (structured)

| Field | Value |
|---|---|
| Parent | ST-18-01-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1h |
| Depends on | TK-1802, TK-1805 |
| Refs | D-r |
| Files | `build-docs/tracker.md`, `build-docs/backlogs.md` |

**Goal.** A tracker with one row per ID and computed roll-ups, and a backlog with a fixed structure and the known open items.

**Context.** `docs.py sync` generates the tracker and keeps the human-edited columns (Status, Started, Done, PR / commit, Evidence, Notes). The backlog is hand-written but checked (types, statuses, promotion links).

**Steps.**
1. Run `python3 .claude/tools/docs.py sync`.
2. Write `backlogs.md` with the how-to, the columns, and BL-001..BL-00N from PRD §19 and the brainstorm.

**TDD.**
- **RED** — Run: `python3 .claude/tools/docs.py check` before the files exist → must FAIL ("tracker.md missing", "missing backlogs.md").
- **GREEN** — Implement: sync + backlog. Run: `python3 .claude/tools/docs.py check` → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] Every EP/FT/ST/TK ID has exactly one tracker row.
- [ ] Every PRD §19 open item is a BL row.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1811 — Commit the planning files and push them to a working branch, by you (RT-06)

| Field | Value |
|---|---|
| Parent | ST-18-01-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 0.5h |
| Depends on | TK-1803 |
| Refs | D-r, D-u |
| Files | `prompts.md`, `build-docs/`, `CLAUDE.md`, `.claude/` |

**Goal.** The brainstorm results (PRD, task files, tracker, backlog, Q&A, Claude tooling, prompt log) are committed on branch `service-catalog` and pushed to a working branch of `opencpdev/opencp` (Q-30, Q-31).

**Context.** You do every git commit and push yourself (Turn 37); Claude never commits. Planning files may sit on public working branches; before anything merges to public `main` you delete or ignore them (Q-31), and a squash merge keeps them out of `main`'s history.

**Steps.**
1. RED check first.
2. You review the diff, commit and push.
3. Run GREEN.

**TDD.**
- **RED** — Run: `git status --porcelain -- prompts.md build-docs CLAUDE.md .claude` → must FAIL the check (output not empty: uncommitted planning files).
- **GREEN** — After your commit: the same command prints nothing, and `git log -1 --stat` shows the planning files → PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] The planning files are committed (by you) and pushed to a working branch.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none.

## FT-18-02 — Checks and card

The scripts that keep the docs consistent and produce the short status card.

### ST-18-02-01 — `docs:check` (IDs, parents, statuses, TDD blocks, R1–R15 coverage) and `docs:sync`/`docs:card` scripts

| Field | Value |
|---|---|
| Milestone | M0 |
| Lane | S |
| Tasks | TK-1804, TK-1805, TK-1806 |

**Story.** As the openCP lead, I want a checker and a status card, so that the docs never drift and every session starts from the real state.

**Acceptance criteria.**
- Given a story missing from its epic file, when `docs.py check` runs, then it fails and names the story.
- Given a task marked Done with no evidence, when `docs.py check` runs, then it fails.
- Given the tracker, when `docs.py card` runs, then it prints the time to the demo, progress, in-progress/blocked items and the next startable tasks for the lane.

#### TK-1804 — Write `docs.py check`

| Field | Value |
|---|---|
| Parent | ST-18-02-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 2h |
| Depends on | TK-1801 |
| Refs | D-r, D-q, R1 |
| Files | `.claude/tools/docs.py` |

**Goal.** One command that validates the PRD index, every epic file, the tracker and the backlog.

**Context.** Checks: PRD length (≤1900 lines); epics in PRD §16.2 have files; stories in PRD §16.3 match the epic files (milestone, feature); story "Tasks" rows match; task IDs unique, in range, sequential; all 7 task fields and the sections Goal/Context/Steps/TDD (RED, GREEN, REFACTOR)/Done when/VERIFY present; task milestone and lane agree with the story; Refs exist (D-*, K-*, R1–R15, BL-*); dependencies exist, cross-epic ones use story IDs or a single task ID when only that task is needed (PRD §16), M0/M1 never depend on M2, no cycles; every R1–R15 is cited; backlog types/statuses valid; tracker rows match IDs; Done needs evidence.

**Steps.**
1. Parse with regexes on the fixed heading patterns (PRD §17).
2. Print every problem with `file:line`; exit 1 on any problem, 0 when clean.

**TDD.**
- **RED** — Write: run `docs.py check` against the repo while epic files are missing. Cases: missing epic file, missing story, missing tracker. Run: `python3 .claude/tools/docs.py check` → must FAIL listing those problems.
- **GREEN** — Implement: the checks above. Run on the finished docs → must PASS.
- **REFACTOR** — keep messages short and actionable.

**Done when.**
- [ ] Each listed check reports a clear `file:line` problem when broken.
- [ ] The finished docs pass.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1805 — Write `docs.py sync` and `docs.py set`

| Field | Value |
|---|---|
| Parent | ST-18-02-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1.5h |
| Depends on | TK-1804 |
| Refs | D-r |
| Files | `.claude/tools/docs.py`, `build-docs/tracker.md` |

**Goal.** Generate the tracker from the task files without losing human edits, and update one row safely.

**Context.** `sync` rebuilds every table, keeps the editable columns by ID, computes Epic/Feature/Story statuses from their tasks, and writes the summary, lane load, kanban board and R1–R15 table. `set` changes Status/PR/Evidence/Notes of one task, stamps Started/Done, refuses Done without evidence, then re-syncs.

**Steps.**
1. Implement `sync` (ordering: epic → feature → story → task, file order).
2. Implement `set` with the rules above.

**TDD.**
- **RED** — Run: `python3 .claude/tools/docs.py set TK-1801 --status Done` before evidence exists → must FAIL ("Done needs RED -> GREEN evidence").
- **GREEN** — Run: `python3 .claude/tools/docs.py set TK-1801 --status Done --evidence "RED: check failed (files at root) -> GREEN: check passed"` → must PASS, and ST-18-01-01 rolls up.
- **REFACTOR** — none.

**Done when.**
- [ ] Re-running `sync` keeps every edited column unchanged.
- [ ] Parent statuses follow their tasks.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1806 — Write `docs.py card` and `docs.py show`

| Field | Value |
|---|---|
| Parent | ST-18-02-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1h |
| Depends on | TK-1805 |
| Refs | D-r |
| Files | `.claude/tools/docs.py` |

**Goal.** A context card of about 15 lines for the prompt hook, and a way to print one task block.

**Context.** The lane comes from `OPENCP_LANE` or `.claude/.lane` (one per worktree). "Next startable" = Ready/Backlog tasks whose dependencies are all Done, M0 first, then M1, then M2.

**Steps.**
1. Implement `card` and `show`.

**TDD.**
- **RED** — Run: `python3 .claude/tools/docs.py card --lane A` before the subcommand exists → must FAIL (invalid choice).
- **GREEN** — Implement; run the same command → must PASS and print the deadlines, progress and next tasks.
- **REFACTOR** — keep the card under 20 lines.

**Done when.**
- [ ] `card` output is under 20 lines and lane-aware.
- [ ] `show TK-1801` prints the block and its tracker row.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

## FT-18-03 — Hooks and commands

The Claude Code settings that enforce the rules.

### ST-18-03-01 — Hooks: prompt log Stop gate, PRD read gate, context card, docs check; slash commands `/status /next /start /done /backlog /promote /lane`

| Field | Value |
|---|---|
| Milestone | M0 |
| Lane | S |
| Tasks | TK-1807, TK-1808, TK-1809, TK-1810 |

**Story.** As the openCP lead, I want Claude forced to read the PRD, log every turn and keep the docs valid, so that it does not forget or drift after many turns.

**Acceptance criteria.**
- Given a new prompt, when Claude tries to edit a file or run a shell command before reading `build-docs/PRD.md` in full, then the tool call is denied with a reason.
- Given a turn, when Claude tries to stop without a new `## Turn N` in `prompts.md`, then the stop is blocked once.
- Given changed docs that fail `docs.py check`, when Claude tries to stop, then the stop is blocked once with the problems.

#### TK-1807 — Stop hook: block a turn that did not update `prompts.md`

| Field | Value |
|---|---|
| Parent | ST-18-03-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1h |
| Depends on | - |
| Refs | D-r |
| Files | `.claude/hooks/check-prompts-log.sh`, `.claude/settings.json`, `.gitignore` |

**Goal.** Claude cannot end a turn until the turn is logged.

**Context.** On each prompt the hook saves the count of `## Turn N` headings. On Stop it blocks (once, loop-guarded by `stop_hook_active`) if the count did not grow.

**Steps.**
1. Write the script with `mark` and `check` modes.
2. Wire `mark` into UserPromptSubmit and `check` into Stop.

**TDD.**
- **RED** — Write: scratch-folder tests T1–T5 (mark, not logged → block, loop guard, logged → allow, no baseline → allow). Run against a stub script → must FAIL.
- **GREEN** — Implement; run T1–T5 → must PASS; live test: end a turn without logging → blocked.
- **REFACTOR** — none.

**Done when.**
- [ ] T1–T5 pass, and the live block was observed (Turn 21, 2026-11-28).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1808 — PRD read gate (every prompt and after every compaction)

| Field | Value |
|---|---|
| Parent | ST-18-03-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1.5h |
| Depends on | TK-1807 |
| Refs | D-r |
| Files | `.claude/hooks/prd-gate.sh`, `.claude/hooks/on-prompt.sh`, `.claude/hooks/on-session-start.sh`, `.claude/settings.json` |

**Goal.** Claude must Read `build-docs/PRD.md` in full after every prompt and every compaction before it may change anything.

**Context.** UserPromptSubmit and SessionStart clear a per-session flag. A PostToolUse hook on Read records each line range read; the flag is set by a Read with `allow_large: true` and no limit, or by chunks of at most 700 lines (offset/limit) that together cover every line (CLAUDE.md Rule 4). A PreToolUse hook on Edit, Write, MultiEdit, NotebookEdit and Bash denies the call while the flag is missing. If `PRD.md` does not exist, the gate allows everything.

**Steps.**
1. Write `prd-gate.sh` with `reset`, `mark-read`, `check`.
2. Write `on-prompt.sh` and `on-session-start.sh` (read stdin once; mark the prompt log; reset the gate; print CLAUDE.md, the card and the PRD instruction).
3. Wire them in `.claude/settings.json`.

**TDD.**
- **RED** — Write: scratch tests G1–G5 (no flag → deny; partial or plain read → still deny; `allow_large` read, or chunks of at most 700 lines covering every line → allow; reset → deny again; PRD missing → allow). Run before the script exists → must FAIL.
- **GREEN** — Implement; run G1–G5 → must PASS.
- **REFACTOR** — one place for the session-id parsing.

**Done when.**
- [ ] G1–G5 pass.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Hook JSON field names (`session_id`, `tool_input.file_path`, `offset`, `limit`) and the PreToolUse deny output on the installed Claude Code version.

#### TK-1809 — Stop hook runs `docs.py check` when docs changed

| Field | Value |
|---|---|
| Parent | ST-18-03-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 0.5h |
| Depends on | TK-1804, TK-1807 |
| Refs | D-r |
| Files | `.claude/hooks/check-prompts-log.sh` |

**Goal.** Broken docs cannot be left behind at the end of a turn.

**Context.** Only when `git status --porcelain build-docs` shows changes, run `docs.py check --quiet`; on failure block once with the first problems.

**Steps.**
1. Extend `check` mode after the prompt-log check.

**TDD.**
- **RED** — Write: scratch test D1 (changed docs with a missing story → expect block). Run before the change → must FAIL (no block).
- **GREEN** — Implement; D1 blocks, D2 (clean docs) allows → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] D1 and D2 pass.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1810 — Slash commands, permissions and CLAUDE.md Rules 4–5

| Field | Value |
|---|---|
| Parent | ST-18-03-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1h |
| Depends on | TK-1806, TK-1808 |
| Refs | D-r, D-q |
| Files | `.claude/commands/status.md`, `.claude/commands/next.md`, `.claude/commands/start.md`, `.claude/commands/done.md`, `.claude/commands/backlog.md`, `.claude/commands/promote.md`, `.claude/commands/lane.md`, `.claude/settings.json`, `CLAUDE.md` |

**Goal.** Short commands for the daily loop, archive and POC protected from edits, and the docs/TDD rules in CLAUDE.md.

**Context.** Commands call `docs.py`. Permissions deny Edit/Write in `donotuse-fable-draft-docs/` and in the Chiru POC folder. CLAUDE.md gains Rule 4 (docs) and Rule 5 (TDD), and states that ASCII diagrams are preferred.

**Steps.**
1. Write the seven command files.
2. Add `permissions.deny` entries.
3. Add Rules 4 and 5 to CLAUDE.md.

**TDD.**
- **RED** — Write: a check `for c in status next start done backlog promote lane; do test -f .claude/commands/$c.md; done && grep -q '^## Rule 4' CLAUDE.md && grep -q '^## Rule 5' CLAUDE.md`. Run → must FAIL.
- **GREEN** — Implement; run the same check → must PASS; `jq . .claude/settings.json` valid.
- **REFACTOR** — none.

**Done when.**
- [ ] All seven commands exist and work.
- [ ] Archive and POC edits are denied.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Permission rule path syntax for project-relative and absolute paths.
