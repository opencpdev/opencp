# EP-16 — Agents and MCP

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Show that an AI agent is just another Actor (K-26): it reads the generated catalog, writes a Request, and opens a normal pull request on GitHub that passes the same five gates as a person's, with no hand edits. Alongside it, a small MCP server in `interfaces/mcp/` lets any MCP client list the catalog, validate a Request and dry-run render it. The server only wraps existing `task` targets and adds no logic of its own.
**Lanes.** A   **Milestones.** M2   **Task range.** TK-1601..TK-1699
**Exit criteria (M1).** n/a
**Exit criteria (M2).**
- `Actor/request-author-agent` (type `agent`) validates, and the `request-author` skill exists in `agents/request-author/`.
- Asked for a TeamSpace for team payments on the dev Target, the agent opens a PR in `opencp-requests-demo` through the github `git-platform` adapter (`push` + `open-pr`), and every gate check on that PR passes with no human commit on the branch.
- The MCP server exposes exactly three tools (`list_catalog`, `validate`, `dry_run_render`); each returns the same result as the `task` target it wraps, and an MCP client over stdio can list the five Capabilities (`TeamSpace`, `ResourceGroup`, `K8sCluster`, `Database`, `ClusterAddons`) and get a dry-run render.

```
 person: "a TeamSpace for team payments on dev"
        |
        v
 request-author agent (any MCP client / Claude session, Actor/request-author-agent)
   reads  _generated/tool-specs/*.json   (ST-04-05-02)
          _generated/docs/personas/*.md  (ST-04-05-01)
   writes requests/team-payments-dev.yaml  (provenance header, K-26)
   checks task request:validate ; task request:render --dry-run   (CLI or MCP tools)
   opens  github adapter: push  ->  open-pr          (ST-08-02-01)
        |
        v
 opencp-requests-demo PR  ->  opencp-request-pr workflow  ->  gates 1-5 (same as a person)
```

## FT-16-01 — Agent

The `request-author` agent: an Actor of type `agent` plus a skill file and one helper script. It only writes a Request file and opens a PR; it never touches the cluster or the state target.

### ST-16-01-01 — `request-author` agent (Actor type agent + skill) opens a Request PR that passes all gates without hand edits

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | A |
| Tasks | TK-1601, TK-1602, TK-1603, TK-1604 |

**Story.** As an app developer, I want to ask an agent in plain words for infrastructure, so that I get a correct Request PR without learning the YAML.

**Acceptance criteria.**
- Given `agents/request-author/actor.yaml`, when `task catalog:build` runs on a custom folder that includes it, then it validates as `kind: Actor` with `type: agent`.
- Given the skill, when an agent follows it, then it only reads generated catalog files, writes `requests/<name>.yaml` with a provenance header, runs the gates locally, and opens a PR through the github adapter.
- Given a Request that fails a gate locally, when the helper script runs, then it stops with exit code 1 and opens no PR.
- Given a live prompt "a TeamSpace for team payments on the dev Target", when the agent runs, then the PR in `opencp-requests-demo` passes every gate check and has no human commit.

#### TK-1601 — Add `Actor/request-author-agent`

| Field | Value |
|---|---|
| Parent | ST-16-01-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 1h |
| Depends on | ST-01-02-01, ST-04-01-01, ST-00-04-02 |
| Refs | K-03, K-26, R13 |
| Files | `agents/request-author/actor.yaml`, `tests/bats/agent-request-author.bats` |

**Goal.** The agent exists as a catalog `Actor` with `type: agent`, ready to be copied into a customer's `custom/actors/`.

**Context.** Actors live in `custom/actors/` (PRD 4.3), and the openCP repo's own `custom/` ships empty (D-u). So the product ships the Actor as a template in `agents/request-author/actor.yaml`; the lead copies it into `bhhc-wc/opencp` `custom/actors/` for the live run (TK-1604). `spec.identity.group` names the GitHub identity the agent acts as; it is the identity of the `opencp-agent` App (D-ab, PRD 11.1).

**Steps.**
1. Write `tests/bats/agent-request-author.bats` first with one case: copy `tests/fixtures/custom/` to a temp dir, add `agents/request-author/actor.yaml` under `actors/`, run `task catalog:build CUSTOM=<tmp>`; it must pass, and `yq '.spec.type'` must be `agent`.
2. Write `agents/request-author/actor.yaml`: `metadata.name: request-author-agent`, `spec.type: agent`, `spec.identity.group` placeholder per VERIFY.

**TDD.**
- **RED** — Write: `tests/bats/agent-request-author.bats` (Actor case). Run: `bats tests/bats/agent-request-author.bats` → must FAIL (`agents/request-author/actor.yaml` does not exist).
- **GREEN** — Implement: `actor.yaml`. Run: `bats tests/bats/agent-request-author.bats` → must PASS.
- **REFACTOR** — none expected; tests stay green.

**Done when.**
- [ ] The Actor validates inside a custom folder and has `type: agent`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The `#Actor.spec.identity` fields (ST-01-02-01). The `task catalog:build CUSTOM=...` argument form (frozen in `docs/interfaces.md`).

#### TK-1602 — Write the `request-author` skill and its example Request

| Field | Value |
|---|---|
| Parent | ST-16-01-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2.5h |
| Depends on | TK-1601, ST-04-05-01, ST-04-05-02, ST-05-04-01, ST-06-01-01, ST-13-01-01 |
| Refs | K-05, K-08, K-26, R3, R13 |
| Files | `agents/request-author/SKILL.md`, `agents/request-author/examples/team-payments-dev-teamspace.yaml`, `tests/bats/agent-request-author.bats` |

**Goal.** A skill file tells any agent exactly how to turn a plain request into a gate-passing Request, and its worked example passes gates 1–5 offline.

**Context.** Archive plan A11, adapted: the agent reads `_generated/tool-specs/<capability>.json` (one tool definition per Capability with the Request's JSON Schema as input, ST-04-05-02) and the persona pages in `_generated/docs/personas/` (ST-04-05-01), picks one Capability, writes `requests/<name>.yaml`, runs `task request:validate` and `task request:render --dry-run`, fixes the file until both exit 0, then runs the helper from TK-1603. Rules it must follow: never set `spec.resolved` (gate 1 rejects it); only use Targets and kinds allowed by the Source; one Request per PR; never call `kubectl`, never write to the state repo (K-26). Every file it writes starts with a provenance header in the PRD §5 format (one line, no timestamp, K-26):

```yaml
# GENERATED by Actor/request-author-agent from _generated/tool-specs/teamspace.json
```

Instead of the `task` CLI, the agent may call the MCP tools from ST-16-02-01; the skill names both. The skill is plain Markdown with a short front-matter block (`name`, `description`).

**Steps.**
1. Add skill-contract cases to `tests/bats/agent-request-author.bats` first:
   - every repo path named in `SKILL.md` (lines matching `_generated/...`, `agents/...`) exists or is a documented glob;
   - every `task <name>` in `SKILL.md` is in the frozen target list;
   - every adapter command named is one of `comment-pr set-status open-pr get-approvals push pr-for-commit credential` (PRD 13.3);
   - `examples/team-payments-dev-teamspace.yaml` starts with the provenance header and passes `task request:validate` and `task request:render --dry-run` with `CUSTOM=tests/fixtures/custom` (exit 0).
2. Write `examples/team-payments-dev-teamspace.yaml` (TeamSpace for `Actor/team-payments` on the dev Target from the fixture custom folder).
3. Write `SKILL.md`: purpose; inputs to read; step list; the rules above; the provenance header; how to call the helper; what to report back (PR URL and gate results).

**TDD.**
- **RED** — Write: the skill-contract cases. Run: `bats tests/bats/agent-request-author.bats` → must FAIL (`SKILL.md` and the example do not exist).
- **GREEN** — Implement: the example Request and `SKILL.md`. Run: `bats tests/bats/agent-request-author.bats` → must PASS.
- **REFACTOR** — Shorten `SKILL.md` to the steps an agent needs; tests stay green.

**Done when.**
- [ ] `SKILL.md` names only paths, task targets and adapter commands that exist.
- [ ] The example Request passes gates 1–5 offline and carries the provenance header.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** File names under `_generated/tool-specs/` and `_generated/docs/personas/` as produced by ST-04-05-01/02. Whether the provenance check (ST-04-07-01) also applies to Request files in overlay repos, and whether gate 1 tolerates the header comment (YAML comments should be ignored). The argument names of `request:validate` / `request:render` (frozen in `docs/interfaces.md`).

#### TK-1603 — Write the helper that gates locally and opens the PR through the github adapter

| Field | Value |
|---|---|
| Parent | ST-16-01-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2.5h |
| Depends on | TK-1602, ST-08-02-01 |
| Refs | D-e, D-l, K-09, K-25, K-26, R13 |
| Files | `agents/request-author/bin/open-request-pr.sh`, `tests/bats/agent-request-author.bats`, `tests/fixtures/agents/request-author/` |

**Goal.** One script takes a Request file, refuses to continue if any local gate fails, and otherwise pushes a branch and opens a PR using only the github `git-platform` adapter commands.

**Context.** The adapter lives in `plugins/github/adapters/git-platform` (ST-08-02-01, lane B) with the frozen commands `comment-pr set-status open-pr get-approvals push pr-for-commit credential` (PRD 13.3). The script calls `push` (branch `agent/request-author/<request-name>` with the one file `requests/<name>.yaml`) and then `open-pr` (base `main`, title `request: <Kind>/<name>`, body with the local gate results and "opened by Actor/request-author-agent"). Exit codes follow PRD 8.2: `0` PR opened, `1` a local gate failed (no PR), `2` tool or adapter error. Credential: D-l allows only GitHub Apps. `opencp-gates` has `Contents: read`, so it cannot push a branch, and `opencp-state-writer` is limited to the state repo. The agent uses its own App, `opencp-agent` (D-ab): Contents write and Pull requests write on request repos only, and a human approves every PR. The script reads the token from an environment variable and never from a file in git. Tests use a stub adapter on `PATH` so they run offline.

**Steps.**
1. Write fixtures first: `tests/fixtures/agents/request-author/stub-adapter` (records its arguments to a file and exits 0) and two Requests: `good.yaml` (copy of the TK-1602 example) and `bad-sets-resolved.yaml`.
2. Add cases to `tests/bats/agent-request-author.bats`:
   - `bad-sets-resolved.yaml` → exit 1, gate 1 result printed, stub adapter never called;
   - `good.yaml` → exit 0, stub called with `push` then `open-pr`, in that order, with the expected branch, base and title;
   - stub adapter exits non-zero → script exits 2;
   - missing token variable → exit 2 with a clear message.
3. Write `bin/open-request-pr.sh` (`set -euo pipefail`, no `eval`, quoted arguments).

**TDD.**
- **RED** — Write: the stub, fixtures and four cases. Run: `bats tests/bats/agent-request-author.bats` → must FAIL (the script does not exist).
- **GREEN** — Implement: `open-request-pr.sh`. Run: `bats tests/bats/agent-request-author.bats` → must PASS.
- **REFACTOR** — Move the gate-run part into a function; tests stay green.

**Done when.**
- [ ] A failing Request never reaches the adapter.
- [ ] A passing Request calls `push` then `open-pr` with the expected arguments.
- [ ] Exit codes are 0/1/2 as specified.
- [ ] The agent's token comes from the `opencp-agent` App (D-ab, PRD 11.1: may only push branches and open PRs in request repos).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** How the github adapter is invoked and its argument names for `push` and `open-pr` (frozen in `docs/interfaces.md`, built in ST-08-02-01). The environment variable name the adapter expects for the `opencp-agent` token.

#### TK-1604 — Prove it live: the agent opens a gate-passing PR in `opencp-requests-demo`

| Field | Value |
|---|---|
| Parent | ST-16-01-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-1603, ST-08-04-01, ST-17-01-01, TK-0825 |
| Refs | K-11, K-26, D-e, D-f, R13 |
| Files | `agents/request-author/tests/live-check.sh` |

**Goal.** A real agent run, from a plain-language prompt, produces a PR in `opencp-requests-demo` whose gate checks all pass with no human edit.

**Context.** The PR workflow `opencp-request-pr` (ST-08-04-01) already runs gates 1–5 on every PR in `opencp-requests-demo` and posts a check run and comment (proven live in ST-17-01-01). Before the run, the lead must have: copied `Actor/request-author-agent` into `bhhc-wc/opencp` `custom/actors/`, and provided the agent token per TK-1603. Use a Request name not already used by the demo (for example `payments-agent-dev`) so it does not clash. After the check passes, close the PR without merging unless the lead asks to merge (merging would build a real TeamSpace through the normal flow, which is also fine).

**Steps.**
1. Write `agents/request-author/tests/live-check.sh <pr-number>` first: using `gh` (read-only), assert (a) the PR changes exactly one file `requests/<name>.yaml`; (b) every commit on the PR branch is authored by the agent's App bot identity (no human commit = no hand edit); (c) the openCP gate check run concluded `success`; (d) the PR comment contains the rendered manifest.
2. Run it against a PR number that does not exist yet → fails.
3. Start a Claude session with the skill loaded, prompt: "a TeamSpace for team payments on the dev Target". Let it run the helper.
4. Run `live-check.sh` on the new PR.

**TDD.**
- **RED** — Write: `live-check.sh`. Run: `bash agents/request-author/tests/live-check.sh 0` (or the next free PR number) → must FAIL (no such PR).
- **GREEN** — Implement: the live agent run (no code change expected; fix the skill or helper only through a new small PR if the run shows a gap). Run: `bash agents/request-author/tests/live-check.sh <new-pr>` → must PASS.
- **REFACTOR** — none; record the PR URL and check run URL as evidence.

**Done when.**
- [ ] A PR opened by the agent exists in `opencp-requests-demo`.
- [ ] All gate checks on it passed, and all its commits are by the agent identity.
- [ ] The PR is closed (or merged at the lead's request) and the outcome noted.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The `gh pr view --json` field names used for files, commit authors and checks on the installed `gh` version. The check run name set by ST-08-04-01.

## FT-16-02 — MCP

A small MCP server in `interfaces/mcp/` with three tools that wrap existing `task` targets: list the catalog, validate a Request, dry-run render a Request. No new logic, no writes.

### ST-16-02-01 — MCP server with list-catalog, validate, dry-run-render tools wrapping `task` targets

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | A |
| Tasks | TK-1605, TK-1606, TK-1607 |

**Story.** As an agent author, I want an MCP server that exposes the catalog and the gates, so that any MCP client can help a person write a correct Request.

**Acceptance criteria.**
- Given the server, when a client lists tools, then it sees exactly `list_catalog`, `validate`, `dry_run_render`, each with a JSON input schema.
- Given a fixture Request, when `validate` or `dry_run_render` is called, then the result (exit code, gate result, output) equals what the wrapped `task` target returns for the same input.
- Given the fixture catalog, when `list_catalog` is called, then it returns every Capability and Blueprint from `_generated/catalog-index.yaml` with its input schema from `_generated/tool-specs/`.
- Given any call, when it runs, then nothing is written outside a temp folder, and no task other than the three wrapped ones can be run.

#### TK-1605 — Build the MCP server skeleton and the `list_catalog` tool

| Field | Value |
|---|---|
| Parent | ST-16-02-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2.5h |
| Depends on | ST-04-03-01, ST-04-05-02, ST-00-02-02 |
| Refs | K-01, K-05, K-26, R3, R13 |
| Files | `interfaces/mcp/pyproject.toml`, `interfaces/mcp/opencp_mcp/__init__.py`, `interfaces/mcp/opencp_mcp/server.py`, `interfaces/mcp/opencp_mcp/catalog.py`, `interfaces/mcp/tests/test_list_catalog.py`, `interfaces/mcp/tests/fixtures/` |

**Goal.** A Python MCP server starts over stdio and its `list_catalog` tool returns the catalog index entries with each Capability's input schema.

**Context.** The catalog index is `_generated/catalog-index.yaml` in the frozen format (ST-04-03-01); tool specs are `_generated/tool-specs/<capability>.json` (ST-04-05-02). `list_catalog` reads those files only; it does not rebuild the catalog. Optional input `kind` filters to one kind (`Capability` or `Blueprint`). Paths come from settings (`OPENCP_REPO_ROOT`, default the repo root) so tests point at fixtures. Use the official MCP Python SDK; pin its version in `pyproject.toml`. Tool functions are plain Python functions registered on the server, so tests can call them directly.

**Steps.**
1. Copy a small catalog index and two tool specs into `interfaces/mcp/tests/fixtures/` (from `tests/golden/` outputs of ST-04-03-01 / ST-04-05-02, not hand-made).
2. Write `test_list_catalog.py` first: returns all entries from the fixture index; each Capability entry carries the JSON Schema from its tool spec; `kind` filter works; missing index → a clear tool error, not a crash; output order is stable (sorted by kind then name).
3. Write `catalog.py` (pure functions) and `server.py` (a `build_server()` function that registers `list_catalog`; the stdio entry point comes in TK-1607).

**TDD.**
- **RED** — Write: `interfaces/mcp/tests/test_list_catalog.py` and fixtures. Cases: all entries; schema attached; kind filter; missing index; stable order. Run: `pytest interfaces/mcp/tests/test_list_catalog.py -q` → must FAIL (`opencp_mcp` does not exist).
- **GREEN** — Implement: `catalog.py`, `server.py`, `pyproject.toml`. Run: `pytest interfaces/mcp/tests/test_list_catalog.py -q` → must PASS.
- **REFACTOR** — Keep file reading in `catalog.py` and MCP wiring in `server.py`; tests stay green.

**Done when.**
- [ ] `list_catalog` returns the fixture catalog with schemas, sorted, and handles a missing index.
- [ ] `pytest interfaces/mcp/tests -q` is part of `task test`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The MCP Python SDK package name, version and server API on the date of the task (for example `mcp` with a `FastMCP` class); record the pin in `docs/decisions.md`. Whether `task test` (ST-00-02-02) discovers tests under `interfaces/`; if not, raise it with lane S rather than editing the Taskfile. Field names of the frozen catalog index format.

#### TK-1606 — Add the `validate` and `dry_run_render` tools that wrap the `task` targets

| Field | Value |
|---|---|
| Parent | ST-16-02-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 3h |
| Depends on | TK-1605, ST-05-01-01, ST-05-01-02, ST-05-02-01, ST-05-03-01, ST-05-04-01, ST-06-01-01 |
| Refs | K-16, K-25, K-26, R4, R13 |
| Files | `interfaces/mcp/opencp_mcp/tasks.py`, `interfaces/mcp/opencp_mcp/server.py`, `interfaces/mcp/tests/test_task_tools.py` |

**Goal.** Two MCP tools run `task request:validate` and `task request:render --dry-run` on a Request and return exactly what the task returns.

**Context.** "No new logic" (archive A12): the tool writes the Request text to a temp folder laid out like an overlay repo (`requests/<file>`), runs the task with `subprocess.run` and an argument list (never a shell string), and returns `{exit_code, gate_result, stdout, stderr}`. `gate_result` is the frozen gate result from `--json` (ST-05-04-01) when present. Inputs: `request` (YAML text, max 64 KiB), `request_path` (path in the overlay repo, must match `^requests/[a-z0-9-]+\.ya?ml$`), `source` (Source name). `CUSTOM` comes from server settings (`OPENCP_CUSTOM`), never from the caller. `dry_run_render` always passes `--dry-run` and never a writable `STATE_ROOT` (it gets an empty temp folder), so the server cannot write state. The tool names map to a fixed allow-list of two task targets; no other target is reachable. Exit code `2` from the task is returned as a tool result, not raised.

**Steps.**
1. Write `test_task_tools.py` first. For each fixture Request from `tests/fixtures/requests/` (one passing, one failing gate 1, one failing gate 3, one failing gate 4): run the task directly with the same arguments, call the tool, and assert equal `exit_code` and `gate_result`, and equal `stdout` for the dry-run render. Also: oversize input rejected; bad `request_path` rejected; the temp state folder is still empty after `dry_run_render`; the temp folder is removed after each call.
2. Write `tasks.py` (temp layout, argument list, run, parse) and register the two tools in `server.py`.

**TDD.**
- **RED** — Write: `interfaces/mcp/tests/test_task_tools.py`. Cases as listed. Run: `pytest interfaces/mcp/tests/test_task_tools.py -q` → must FAIL (`opencp_mcp.tasks` does not exist).
- **GREEN** — Implement: `tasks.py` and the two tool registrations. Run: `pytest interfaces/mcp/tests -q` → must PASS.
- **REFACTOR** — Share one `run_task(target, args)` helper for both tools; tests stay green.

**Done when.**
- [ ] For every fixture, the tool result equals the direct task result.
- [ ] Input limits and path checks reject bad input.
- [ ] No file is written outside the per-call temp folder; the state folder stays empty.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The exact argument names `request:validate` and `request:render` take for the Request file, the Source / repo identity and `--json` (frozen in `docs/interfaces.md`); how gate 3 finds the Source (PRD 8.3 step 1: by repo + path) when called outside an overlay repo checkout.

#### TK-1607 — Test the server end to end over stdio with an MCP client

| Field | Value |
|---|---|
| Parent | ST-16-02-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-1606 |
| Refs | K-26, R13 |
| Files | `interfaces/mcp/opencp_mcp/server.py`, `interfaces/mcp/tests/test_stdio_e2e.py`, `interfaces/mcp/tests/fixtures/`, `interfaces/mcp/mcp-config.example.json` |

**Goal.** A real MCP client process talks to the server over stdio, sees the three tools, lists the Capabilities and gets a dry-run render.

**Context.** Archive A12 "done when": an MCP client can list the Capabilities and get a dry-run render. The test uses the SDK's client side to spawn `python -m opencp_mcp.server` with `OPENCP_REPO_ROOT` and `OPENCP_CUSTOM` pointing at fixtures, so it stays offline. `mcp-config.example.json` shows how to register the server in an MCP client (command, args, env); it holds no secrets.

**Steps.**
1. Write `test_stdio_e2e.py` first: start the server as a subprocess client session; `tools/list` returns exactly the three names; `list_catalog` returns every Capability in the fixture index (refresh the fixture from `_generated/catalog-index.yaml` so it holds `TeamSpace`, `ResourceGroup`, `K8sCluster`, `Database`, `ClusterAddons`, and `TeamEnvironment` once ST-13-02-01 is done); `dry_run_render` on the passing fixture returns exit code 0 and a manifest whose `kind` matches.
2. Write `mcp-config.example.json`.
3. Fix any wiring issue in `server.py` found by the test.

**TDD.**
- **RED** — Write: `interfaces/mcp/tests/test_stdio_e2e.py`. Run: `pytest interfaces/mcp/tests/test_stdio_e2e.py -q` before the `__main__` entry point exists → must FAIL (server process does not start or lists no tools).
- **GREEN** — Implement: the `python -m opencp_mcp.server` entry point and any wiring fix; `mcp-config.example.json`. Run: `pytest interfaces/mcp/tests -q` → must PASS.
- **REFACTOR** — Add a timeout to the client session so a hung server fails the test fast; tests stay green.

**Done when.**
- [ ] Over stdio, the client sees exactly three tools.
- [ ] `list_catalog` returns all five Capabilities (`TeamSpace`, `ResourceGroup`, `K8sCluster`, `Database`, `ClusterAddons`); `dry_run_render` returns a manifest.
- [ ] `mcp-config.example.json` exists and has no secret values.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The client API of the pinned MCP Python SDK for spawning a stdio server in a test.
