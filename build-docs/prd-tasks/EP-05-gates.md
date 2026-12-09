# EP-05 — Request validation and gates

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Check every Request PR with the five gates of PRD 8.2 before merge. `task request:validate` runs gate 1 (shape), gate 2 (CUE rules) and gate 3 (Source allow-list). `task request:render --dry-run` adds gate 4 (references and Block choice, using the EP-06 render engine) and gate 5 (Policies on the rendered result). Every failure prints the frozen gate result, a one-line human message, and exits 0, 1 or 2.
**Lanes.** B   **Milestones.** M1   **Task range.** TK-0501..TK-0599
**Exit criteria (M1).**
- Every row of the demo fixture table (TK-0512) stops at the expected gate with the expected rule, for both `TeamSpace` and `ResourceGroup` Requests.
- Valid `TeamSpace` and `ResourceGroup` Requests pass all five gates.
- `--json` prints the frozen gate result; exit codes are `0` pass, `1` gate fail, `2` tool error.
- The PR workflow (ST-08-04-01) can call `task request:validate` and `task request:render --dry-run` and use their output as-is.
**Exit criteria (M2).** n/a

```
 requests/<name>.yaml  (from an overlay repo checkout)
        |
        v
  task request:validate                        task request:render --dry-run
  +---------+   +---------+   +-----------+    +--------------------+   +-----------+
  | gate 1  |-->| gate 2  |-->| gate 3    |--->| gate 4             |-->| gate 5    |
  | shape   |   | rules   |   | Source    |    | render steps 1-5   |   | Policy    |
  | schema  |   | whole   |   | allow-    |    | (EP-06 engine):    |   | #Check on |
  | .cue    |   | package |   | list      |    | refs, Block choice |   | manifest  |
  +---------+   +---------+   +-----------+    +--------------------+   +-----------+
        |  first failing gate stops the run; all failures of that gate are reported
        v
  gate result (YAML, or JSON with --json) + one-line message + exit 0 / 1 / 2
```

Code layout used by every task in this epic (lane B owns all of it):

```
kernel/tools/request/
├── load.py          # read Request, find Capability via the catalog index
├── result.py        # GateResult, ToolError, printer, exit codes
├── gate_shape.py    # gate 1
├── gate_rules.py    # gate 2
├── source.py        # Source lookup + pattern matcher
├── gate_source.py   # gate 3
├── gate_render.py   # gate 4 (wraps the EP-06 render engine)
├── policy_match.py  # gate 5 matching
├── gate_policy.py   # gate 5 #Check runner
└── cli.py           # validate + the dry-run hook for render
kernel/tools/tests/request/           # pytest files
kernel/tools/tests/fixtures/gates/    # custom folder, Requests, fixture Policies
kernel/tools/tests/golden/gates/      # expected gate results per fixture
kernel/tools/tests/bats/request-*.bats
```

Gate fixtures use their own custom folder `kernel/tools/tests/fixtures/gates/custom/` (lane B owned), seeded from `tests/fixtures/custom/` (ST-00-04-02) and extended:

```
Targets   aks-cp-dev (cluster, env dev)        aks-cp-prod (cluster, env prod)
          azure-sandbox-dev (cloud-account, azure, allowed region)
          azure-sandbox-asia (cloud-account, azure, region NOT allowed)   onprem-dev (on-prem-site)
Actors    team-payments, team-web (type team)
Sources   team-payments: repo opencp-requests-demo, path requests/, controlNamespace src-team-payments,
            allow.kinds [TeamSpace, ResourceGroup],
            allow.targets [Target/aks-cp-*, Target/azure-sandbox-*, Target/onprem-*],
            allow.namespaces [src-team-payments]
          team-web: repo opencp-requests-web, path requests/, controlNamespace src-team-web,
            allow.kinds [TeamSpace], allow.targets [Target/aks-cp-dev], allow.namespaces [src-team-web]
```

## FT-05-01 — Gates 1–3

`task request:validate` checks shape, CUE rules and the Source allow-list, offline, in that order.

### ST-05-01-01 — Gate 1 (shape, `resolved` forbidden) and gate 2 (rules) with a fixture table

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0501, TK-0502, TK-0503 |

**Story.** As a developer opening a Request PR, I want shape and cross-field mistakes caught first with a clear field and reason, so that I can fix my YAML without reading CUE.

**Acceptance criteria.**
- Given a Request with an unknown field, a wrong enum value, a missing required field, or `spec.resolved` set, when `request:validate` runs, then it fails at gate 1 naming the field.
- Given a Request whose shape is fine but breaks a `rules.cue` constraint (for example `access: admin` without an `opencp.dev/admin-reason` label), when `request:validate` runs, then it fails at gate 2.
- Given the valid `TeamSpace` and `ResourceGroup` Requests, when gates 1 and 2 run, then both pass.

#### TK-0501 — Load a Request, find its Capability, and define the gate result model

| Field | Value |
|---|---|
| Parent | ST-05-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | ST-00-04-01, ST-04-03-01 |
| Refs | K-03, K-08, R4 |
| Files | `kernel/tools/request/__init__.py`, `kernel/tools/request/load.py`, `kernel/tools/request/result.py`, `kernel/tools/tests/request/test_load.py`, `kernel/tools/tests/request/test_result.py`, `kernel/tools/tests/fixtures/gates/` |

**Goal.** `load_request(path)` returns the parsed Request and its Capability entry from `_generated/catalog-index.yaml`; `GateResult` holds exactly the frozen fields.

**Context.** A Request's `kind` is a Capability (or, in M2, Blueprint) kind (K-08). The index (ST-04-03-01) maps kind → `apiVersion` and `package`; gate 1 needs `<package>/schema.cue`. A failure item is frozen (PRD 8.2, `docs/interfaces.md` item 3): `gate` (1..5), `rule`, `file`, `field`, `reason`; the run result wraps them as top-level `result` (`pass`|`fail`), `failures` (list of items) and `reports` (list of `{rule, file, reason}`). `ToolError` is a separate exception for "our fault" (exit 2). A YAML parse error or a file with more than one document is a gate 1 failure with rule `yaml-invalid`; a kind not in the index is gate 1 rule `unknown-kind`. `file` is the path inside the overlay repo (for example `requests/team-payments-dev.yaml`), never the runner's absolute path.

**Steps.**
1. `result.py`: `GateResult` dataclass with `to_dict()` in frozen key order; `ToolError`.
2. `load.py`: read one YAML document; look up kind in the index; return `(request, capability_entry)` or a gate 1 `GateResult`.
3. Missing or unreadable index → `ToolError`.
4. Seed `kernel/tools/tests/fixtures/gates/custom/` (layout above) and `fixtures/gates/requests/ts-team-payments-dev.yaml`, `rg-team-payments-dev.yaml`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_load.py`, `kernel/tools/tests/request/test_result.py`. Cases: valid TeamSpace Request loads and finds `package` from a fixture index; unknown kind → gate 1 `unknown-kind`; broken YAML → gate 1 `yaml-invalid`; two documents → gate 1 `yaml-invalid`; missing index → `ToolError`; `GateResult.to_dict()` keys are exactly `gate, rule, file, field, reason` in that order; `file` is overlay-relative. Run: `python3 -m pytest kernel/tools/tests/request/test_load.py kernel/tools/tests/request/test_result.py -q` → must FAIL (package `request` does not exist).
- **GREEN** — Implement: `load.py`, `result.py`, fixtures. Run: `python3 -m pytest kernel/tools/tests/request/test_load.py kernel/tools/tests/request/test_result.py -q` → must PASS.
- **REFACTOR** — Keep frozen field names in one constant shared with the printer (TK-0511); tests stay green.

**Done when.**
- [ ] All cases pass offline.
- [ ] `GateResult` fields match `docs/interfaces.md` item 3 exactly.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Frozen gate result format in `docs/interfaces.md` item 3, (several failures are a list under `failures`, PRD 8.2); index field names (ST-04-03-01).

#### TK-0502 — Gate 1: shape check against `schema.cue` only, `resolved` forbidden

| Field | Value |
|---|---|
| Parent | ST-05-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-0501, ST-04-01-01, ST-00-03-01 |
| Refs | K-03, K-05, K-06, R4 |
| Files | `kernel/tools/request/gate_shape.py`, `kernel/tools/tests/request/test_gate_shape.py`, `kernel/tools/tests/fixtures/gates/capabilities/widget/`, `kernel/tools/tests/fixtures/gates/requests/` |

**Goal.** `gate_shape(request, capability) -> list[GateResult]` fails when the Request does not match the Capability's `schema.cue`, or sets `spec.resolved`.

**Context.** Gate 1 uses only `schema.cue` so that `rules.cue` constraints are reported as gate 2, not gate 1 (PRD 8.2, archive C2). Command (archive spike A, # VERIFY): `cue vet -c -d '#<Kind>' <package>/schema.cue <request-file>`. Contract definitions are closed, so unknown fields fail. `spec.resolved` is checked in Python before CUE (rule `resolved-forbidden`, field `spec.resolved`), because the schema allows it for render output (PRD 6.5). CUE errors are parsed with the shared parser from TK-0402 (`catalog/cuerun.py`) into field + reason. Rule IDs by CUE message (# VERIFY message text): "field not allowed" → `shape-unknown-field`; incomplete or missing value → `shape-missing-field`; anything else → `shape-invalid-value`. Unit tests use a self-contained fixture Capability `widget` so this task does not wait for lane A; TK-0503 runs the real contracts.

**Steps.**
1. Check `spec.resolved`; return at once if set.
2. Write the Request to a temp file if needed; run `cue vet` via `cuerun.py`.
3. Map each CUE error line to a `GateResult(gate=1, ...)`; sort by field.
4. CUE missing or crashing → `ToolError`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_gate_shape.py` with widget Requests `widget-valid.yaml`, `widget-unknown-field.yaml`, `widget-bad-enum.yaml`, `widget-missing-target.yaml`, `widget-sets-resolved.yaml`, `widget-out-of-range.yaml`, plus `widget-breaks-rule.yaml` (breaks only `rules.cue`). Cases: valid passes; each bad one fails at gate 1 with the expected rule and field; `widget-breaks-rule` PASSES gate 1 (proves `rules.cue` is not loaded); no `cue` on PATH → `ToolError`. Run: `python3 -m pytest kernel/tools/tests/request/test_gate_shape.py -q` → must FAIL (module `request.gate_shape` does not exist).
- **GREEN** — Implement: `gate_shape.py`. Run: `python3 -m pytest kernel/tools/tests/request/test_gate_shape.py -q` → must PASS.
- **REFACTOR** — Keep the CUE-message → rule table in one place; tests stay green.

**Done when.**
- [ ] Every widget fixture behaves as its name says.
- [ ] `rules.cue` provably not used by gate 1.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `cue vet` with a single `.cue` file of a package that imports the kernel (does it resolve imports?); CUE error message texts used for rule mapping on the pinned version; CUE exit code for validation failure versus tool failure.

#### TK-0503 — Gate 2: CUE rules, and the gate 1–2 fixture table on the demo contracts

| Field | Value |
|---|---|
| Parent | ST-05-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0502, ST-02-01-01, ST-02-02-01 |
| Refs | K-06, R2, R4 |
| Files | `kernel/tools/request/gate_rules.py`, `kernel/tools/tests/request/test_gate_rules.py`, `kernel/tools/tests/request/test_gates_12_table.py`, `kernel/tools/tests/fixtures/gates/requests/` |

**Goal.** `gate_rules(request, capability) -> list[GateResult]` vets the Request against the whole Capability package (so `rules.cue` applies), and a table test proves gates 1 and 2 on real `TeamSpace` and `ResourceGroup` Requests.

**Context.** Gate 2 runs only after gate 1 passed. Command (# VERIFY): `cue vet -c -d '#<Kind>' ./<package>/ <request-file>`. Rule ID: `cue-rule` (CUE errors carry no rule name), with `field` from the CUE error path and `reason` the CUE message in plain words. For `TeamSpace`, PRD 6.1's `rules.cue` check is: `access: admin` needs a non-empty `opencp.dev/admin-reason` label (the quota quantity patterns are in `schema.cue`, so they fail at gate 1). For `ResourceGroup`, PRD 6.2's check is: `lock: true` with a `purpose` starting `tmp-` fails.

Fixture table (Requests in `kernel/tools/tests/fixtures/gates/requests/`):

| Fixture | Kind | Expected | Rule | Field |
|---|---|---|---|---|
| `ts-team-payments-dev` | TeamSpace | pass gates 1–2 | - | - |
| `rg-team-payments-dev` | ResourceGroup | pass gates 1–2 | - | - |
| `ts-unknown-field` | TeamSpace | gate 1 | `shape-unknown-field` | `spec.colour` |
| `ts-sets-resolved` | TeamSpace | gate 1 | `resolved-forbidden` | `spec.resolved` |
| `ts-bad-access` (`access: owner`) | TeamSpace | gate 1 | `shape-invalid-value` | `spec.access` |
| `ts-pods-out-of-range` (`pods: 600`) | TeamSpace | gate 1 | `shape-invalid-value` | `spec.quota.pods` |
| `ts-missing-target` | TeamSpace | gate 1 | `shape-missing-field` | `spec.target` |
| `rg-bad-purpose` (`Purpose_X`) | ResourceGroup | gate 1 | `shape-invalid-value` | `spec.purpose` |
| `rg-missing-tag` (no `businessowner`) | ResourceGroup | gate 1 | `shape-missing-field` | `spec.tags.businessowner` |
| `ts-bad-quota` (`cpu: "four"`) | TeamSpace | gate 1 | `shape-invalid-value` | `spec.quota.cpu` |
| `ts-bad-memory` (`memory: "8 gigs"`) | TeamSpace | gate 1 | `shape-invalid-value` | `spec.quota.memory` |
| `ts-admin-no-reason` (`access: admin`, no label) | TeamSpace | gate 2 | `cue-rule` | `spec.labels` |
| `rg-tmp-locked` (`purpose: tmp-x`, `lock: true`) | ResourceGroup | gate 2 | `cue-rule` | `spec.purpose` |

**Steps.**
1. `gate_rules.py` reusing TK-0502's CUE runner and parser with the package folder.
2. A function `run_gates_12(path)` that stops after gate 1 if it failed.
3. Write the thirteen Request fixtures; one parametrized table test.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_gate_rules.py` (widget `widget-breaks-rule` fails gate 2 with `cue-rule`; `widget-valid` passes) and `kernel/tools/tests/request/test_gates_12_table.py` (the table above, parametrized). Run: `python3 -m pytest kernel/tools/tests/request/test_gate_rules.py kernel/tools/tests/request/test_gates_12_table.py -q` → must FAIL (module `request.gate_rules` does not exist).
- **GREEN** — Implement: `gate_rules.py`, `run_gates_12`, fixtures. Run: `python3 -m pytest kernel/tools/tests/request/test_gate_rules.py kernel/tools/tests/request/test_gates_12_table.py -q` → must PASS.
- **REFACTOR** — Shared helper for "vet a Request against a path"; tests stay green.

**Done when.**
- [ ] Every table row stops at the expected gate with the expected rule and field.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The field path CUE reports for the admin-reason rule (`spec.labels` or `spec.labels."opencp.dev/admin-reason"`); the `ResourceGroup` field path CUE reports for a missing tag.

### ST-05-01-02 — Gate 3 Source allow-list (kinds, targets, namespaces, patterns)

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0504, TK-0505 |

**Story.** As a platform owner, I want each overlay repo limited to the kinds, Targets and namespaces its Source allows, so that one team cannot order into another team's space or onto a Target it was not given.

**Acceptance criteria.**
- Given a Request from a repo and path that no Source covers, when gate 3 runs, then it fails with `source-unknown`.
- Given a Request whose kind, `spec.target` or `metadata.namespace` is outside the Source's `allow`, when gate 3 runs, then it fails with `source-allow-kinds`, `source-allow-targets` or `source-allow-namespaces` and a reason listing the allowed values.
- Given `allow` patterns with `*`, when a value matches the pattern, then gate 3 passes.

#### TK-0504 — Find the Source for a Request and match `*` patterns

| Field | Value |
|---|---|
| Parent | ST-05-01-02 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0501, ST-01-02-01 |
| Refs | K-04, K-11, R4 |
| Files | `kernel/tools/request/source.py`, `kernel/tools/tests/request/test_source.py` |

**Goal.** `find_source(custom_dir, repo, file)` returns the one Source whose `spec.repo` equals the overlay repo and whose `spec.path` contains the Request file; `matches(pattern, value)` implements `*` patterns.

**Context.** Render step 1 finds the Source "by repo + path" (PRD 8.3); gate 3 uses the same rule so gates and render agree. Repo comparison normalizes `https://github.com/<org>/<repo>`, a trailing `.git` and case of the host. Branch is not checked at PR time. Zero matches → gate 3 `source-unknown`; two matches → `ToolError` (a catalog error the catalog build should have caught; report both Sources). Pattern rule: only `*` is special and matches any run of characters including none; the whole value must match; `?` and `[` are literal (so do not use `fnmatch` as-is).

**Steps.**
1. Load Sources from `CUSTOM/sources/` (reuse `catalog.discover`).
2. Normalize repo URLs; match path prefix on whole path segments (`requests/` matches `requests/a.yaml`, not `requests-old/a.yaml`).
3. `matches()` via an escaped regex where `*` → `.*`, anchored.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_source.py`. Cases: payments repo + `requests/ts.yaml` → `team-payments`; `.git` suffix and host case ignored; path outside `requests/` → none; `requests-old/` not matched by `requests/`; unknown repo → none; two matching Sources → `ToolError`; `matches("Target/aks-cp-*", "Target/aks-cp-dev")` true; `matches("Target/*-prod-*", "Target/aks-cp-prod")` false (no trailing dash) and `matches("Target/*-prod-*", "Target/aks-prod-1")` true; `?` and `[` literal; `*` alone matches anything. Run: `python3 -m pytest kernel/tools/tests/request/test_source.py -q` → must FAIL (module `request.source` does not exist).
- **GREEN** — Implement: `source.py`. Run: `python3 -m pytest kernel/tools/tests/request/test_source.py -q` → must PASS.
- **REFACTOR** — Export `matches()` for gate 5 and EP-06 reuse; tests stay green.

**Done when.**
- [ ] All cases pass offline.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Exact `Source` field names (`repo`, `branch`, `path`, `controlNamespace`, `allow.*`) in ST-01-02-01; whether `spec.repo` is stored as a full URL or `org/repo`.

#### TK-0505 — Gate 3 checks and `task request:validate` (gates 1–3)

| Field | Value |
|---|---|
| Parent | ST-05-01-02 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | TK-0503, TK-0504, ST-00-02-02 |
| Refs | D-w, K-11, K-25, R4 |
| Files | `kernel/tools/request/gate_source.py`, `kernel/tools/request/cli.py`, `kernel/tools/request/__main__.py`, `Taskfile.yml` (body of `request:validate` only), `kernel/tools/tests/request/test_gate_source.py`, `kernel/tools/tests/bats/request-validate.bats`, `kernel/tools/tests/fixtures/gates/requests/` |

**Goal.** Gate 3 checks kind, Target and namespace against the Source's `allow`, and `task request:validate` runs gates 1 → 2 → 3, stopping at the first failing gate.

**Context.** Checks, each producing its own rule (PRD 8.2 example uses `source-allow-targets`): `kind` against `allow.kinds` → `source-allow-kinds` (field `kind`); `spec.target` against `allow.targets` → `source-allow-targets` (field `spec.target`); `metadata.namespace` against `allow.namespaces` → `source-allow-namespaces` (field `metadata.namespace`). D-w says Requests live in the Source's control namespace `src-<source>`, so the fixture Sources allow exactly their `controlNamespace`. Reason text names the value, the Source and the allow list, like PRD 8.2: `"Target/aks-cp-prod is not in Source/team-payments allow.targets [Target/aks-cp-dev]"`. The CLI takes the overlay repo URL and the Request path; the output printer is minimal here (YAML of the results) and finished in TK-0511.

Gate 3 fixtures:

| Fixture | From repo | Expected | Rule |
|---|---|---|---|
| `ts-target-not-allowed` (`Target/other-cluster`) | opencp-requests-demo | gate 3 | `source-allow-targets` |
| `ts-namespace-not-allowed` (`namespace: src-team-web`) | opencp-requests-demo | gate 3 | `source-allow-namespaces` |
| `rg-kind-not-allowed` (valid ResourceGroup) | opencp-requests-web | gate 3 | `source-allow-kinds` |
| `ts-unknown-source` | opencp-requests-unknown | gate 3 | `source-unknown` |
| `ts-team-payments-dev`, `rg-team-payments-dev` | opencp-requests-demo | pass | - |

**Steps.**
1. `gate_source.py` using TK-0504.
2. `cli.py validate --custom <dir> --index <path> --repo <url> --root <overlay checkout> <file>...`; run gates 1–3 per file.
3. Replace the stub body of `request:validate` in `Taskfile.yml`, passing `CUSTOM` and the frozen arguments.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_gate_source.py` (the gate 3 table) and `kernel/tools/tests/bats/request-validate.bats` (`task request:validate` on `ts-team-payments-dev` exits 0; on `ts-sets-resolved` exits 1 with `gate: 1`; on `ts-admin-no-reason` exits 1 with `gate: 2`; on `ts-target-not-allowed` exits 1 with `gate: 3`). Run: `python3 -m pytest kernel/tools/tests/request/test_gate_source.py -q && bats kernel/tools/tests/bats/request-validate.bats` → must FAIL (module missing; stub target exits 2).
- **GREEN** — Implement: `gate_source.py`, `cli.py`, `__main__.py`, Taskfile body. Run: `python3 -m pytest kernel/tools/tests/request/test_gate_source.py -q && bats kernel/tools/tests/bats/request-validate.bats` → must PASS.
- **REFACTOR** — Gate order defined as one list of gate functions; tests stay green.

**Done when.**
- [ ] Gate 3 table and bats cases pass.
- [ ] `task request:validate` stops at the first failing gate.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Meaning of `allow.namespaces` versus `controlNamespace` (D-w; `allow.namespaces` limits the Request's own `metadata.namespace`; default `[controlNamespace]` (PRD 4.3)); frozen `task request:validate` argument names in `docs/interfaces.md` item 2.

## FT-05-02 — Gate 4

Gate 4 is the render engine's dry run: references must resolve and exactly one Block must match.

### ST-05-02-01 — `request:render --dry-run` as gate 4: unknown refs and Block-choice failures reported

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0506, TK-0507 |

**Story.** As a developer, I want the PR to tell me when my Target or team does not exist, or when no single Block can deliver my order, so that I find out before merge and not in the cluster.

**Acceptance criteria.**
- Given a Request whose `spec.target` or `spec.team` names an object that does not exist, when `request:render --dry-run` runs, then it fails at gate 4 with rule `ref-unknown` and the field.
- Given a Request no Block can deliver, when the dry run runs, then it fails with `block-none` and says which condition removed each Block.
- Given two matching Blocks and no `blockPreference`, when the dry run runs, then it fails with `block-ambiguous` and lists the candidates.
- Given a valid Request, when the dry run runs, then it prints the final manifest, writes nothing, and passes gate 4.

#### TK-0506 — Map render engine errors to gate 4 results

| Field | Value |
|---|---|
| Parent | ST-05-02-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | TK-0501, ST-06-01-01, ST-06-02-01 |
| Refs | K-04, K-10, K-16, R4 |
| Files | `kernel/tools/request/gate_render.py`, `kernel/tools/tests/request/test_gate_render.py`, `kernel/tools/tests/fixtures/gates/custom-two-blocks/`, `kernel/tools/tests/fixtures/gates/requests/` |

**Goal.** `gate_render(request, ctx) -> (manifest | None, list[GateResult])` calls the EP-06 render engine in dry-run mode (steps 1–5, no write) and turns its typed errors into gate 4 results.

**Context.** The render engine and Block choice are built in EP-06 (ST-06-01-01, ST-06-02-01); this task does not reimplement them. It relies on the engine raising typed errors (names agreed with EP-06, # VERIFY): unresolved reference (kind, name, field) → `ref-unknown`; no Block left (with the condition that removed each Block: `supports`, provisioner not enabled) → `block-none`; more than one Block and no `blockPreference` (with candidate names) → `block-ambiguous`. Any other exception from the engine → `ToolError`. Reason text lists Blocks and why, per PRD 4.5 steps 5–6. Gate 4 runs only after gates 1–3 passed.

Gate 4 fixtures:

| Fixture | Custom folder | Expected | Rule | Field |
|---|---|---|---|---|
| `ts-unknown-target` (`Target/aks-cp-nope`, allowed by `Target/aks-cp-*`) | `gates/custom` | gate 4 | `ref-unknown` | `spec.target` |
| `ts-unknown-team` (`spec.team: Actor/nobody`) | `gates/custom` | gate 4 | `ref-unknown` | `spec.team` |
| `rg-no-block` (`Target/onprem-dev`, no cloud) | `gates/custom` | gate 4 | `block-none` | `kind` |
| `ts-team-payments-dev` | `gates/custom-two-blocks` (two TeamSpace Blocks, no preference) | gate 4 | `block-ambiguous` | `kind` |
| `ts-team-payments-dev`, `rg-team-payments-dev` | `gates/custom` | pass, manifest returned | - | - |

**Steps.**
1. Build the render context (custom folder, index, Source from TK-0504) the way the EP-06 API expects.
2. Call the engine's dry-run entry point; catch its typed errors; map to `GateResult(gate=4, ...)`.
3. Create `custom-two-blocks/` (copy of `gates/custom` plus a fixture plugin with a second TeamSpace Block).

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_gate_render.py` (the table above; also "engine raises an unexpected exception → `ToolError`"; "dry run writes no file" by checking an empty temp state root). Run: `python3 -m pytest kernel/tools/tests/request/test_gate_render.py -q` → must FAIL (module `request.gate_render` does not exist).
- **GREEN** — Implement: `gate_render.py`, fixtures. Run: `python3 -m pytest kernel/tools/tests/request/test_gate_render.py -q` → must PASS.
- **REFACTOR** — Keep the error → rule map as one table; tests stay green.

**Done when.**
- [ ] Every table row behaves; no file written in dry-run.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Render engine module path, dry-run entry point and error class names from ST-06-01-01 and ST-06-02-01; what `field` the engine reports for Block-choice errors (assumed `kind`).

#### TK-0507 — Run gate 4 from `task request:render --dry-run`

| Field | Value |
|---|---|
| Parent | ST-05-02-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 1.5h |
| Depends on | TK-0505, TK-0506 |
| Refs | K-16, K-25, R4 |
| Files | `kernel/tools/request/cli.py`, `kernel/tools/tests/bats/request-render-dry-run.bats` |

**Goal.** `task request:render --dry-run` (EP-06's target) reports gate 4 failures as gate results with exit 1, and on success prints the final manifest and exits 0 without writing.

**Context.** EP-06 owns the `request:render` target and its `--dry-run` and `--state-root` options (ST-06-01-01). This task hooks gate 4 into the dry-run path of the shared `cli.py`, so the PR workflow (ST-08-04-01) gets gate results from both tasks in one format. Gate 5 is added to the same path in TK-0509.

**Steps.**
1. In the dry-run path, call `gate_render`; on failure print results and exit 1; on success print the manifest.
2. Bats cases run the real `task` target against the gate fixtures.

**TDD.**
- **RED** — Write: `kernel/tools/tests/bats/request-render-dry-run.bats`. Cases: `ts-team-payments-dev` exits 0 and prints `kind: TeamSpace` with `spec.resolved`; `ts-unknown-target` exits 1 with `gate: 4` and `rule: ref-unknown`; `rg-no-block` exits 1 with `block-none`; the temp state root is still empty afterwards. Run: `bats kernel/tools/tests/bats/request-render-dry-run.bats` → must FAIL (dry run does not yet emit gate 4 results).
- **GREEN** — Implement: the hook in `cli.py`. Run: `bats kernel/tools/tests/bats/request-render-dry-run.bats` → must PASS.
- **REFACTOR** — None beyond tidy; tests stay green.

**Done when.**
- [ ] All bats cases pass offline.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** How `--dry-run` is passed through `task` (for example `task request:render -- --dry-run` or a `DRY_RUN=true` variable), as frozen in `docs/interfaces.md` item 2.

## FT-05-03 — Gate 5

Gate 5 runs the matching Policies' `#Check` on the rendered result: `enforced` and `default` violations fail, `optional` ones are reported (PRD 8.2).

### ST-05-03-01 — Policy gate: matching Policies run `#Check`; enforced fails, optional reports

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0508, TK-0509, TK-0510 |

**Story.** As a security owner, I want org rules checked on the rendered manifest before merge, so that a Request that breaks an enforced rule never reaches the state repo.

**Acceptance criteria.**
- Given a TeamSpace with `access: admin` on a prod Target, when the dry run runs, then gate 5 fails with rule `teamspace-no-admin-on-prod`; the same Request on a dev Target passes.
- Given a ResourceGroup on a Target whose region is not allowed, when the dry run runs, then gate 5 fails with `rg-location-allowed`.
- Given a Request that uses `spec.extensions`, when the dry run runs, then it passes and the output carries a report line from `report-extensions`.
- Given a Policy whose `appliesTo` does not match the kind or Target, when the dry run runs, then that Policy is not run.

#### TK-0508 — Select Policies by `appliesTo` kinds and Targets

| Field | Value |
|---|---|
| Parent | ST-05-03-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0504, ST-01-02-02 |
| Refs | K-06, K-24, R4 |
| Files | `kernel/tools/request/policy_match.py`, `kernel/tools/tests/request/test_policy_match.py`, `kernel/tools/tests/fixtures/gates/policies/` |

**Goal.** `match_policies(policies, kind, target_ref) -> list[Policy]` returns the Policies that apply, sorted by name.

**Context.** A Policy has `tier`, `appliesTo.{kinds,targets}`, `rule.{engine,ref}`, `effect?` (PRD 4.3). It applies when `kind` is in `appliesTo.kinds` (or a `*` pattern matches) and the resolved Target ref matches one of `appliesTo.targets` (patterns via `matches()` from TK-0504). An empty or missing list means "all" (# VERIFY with the `Policy` kind). Only `engine: cue` Policies run at gate 5; other engines (for example `kyverno`, runtime admission, EP-03 M2) are skipped and listed as skipped. Policies are collected from `policies/`, `plugins/*/policies/` and `CUSTOM/policies/`. `effect` (deletion mode changes) is not handled at gate 5 in M1 (ST-06-05-02 in M2).

**Steps.**
1. Load Policies (reuse `catalog.discover`).
2. Filter by kind, Target and engine.
3. Return matched and skipped lists.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_policy_match.py` with fixture Policies in `fixtures/gates/policies/` (one per case). Cases: kind match + target pattern match → selected; kind mismatch → not selected; target pattern mismatch → not selected; `kinds: ["*"]` → selected for any kind; `engine: kyverno` → skipped; result sorted by name. Run: `python3 -m pytest kernel/tools/tests/request/test_policy_match.py -q` → must FAIL (module `request.policy_match` does not exist).
- **GREEN** — Implement: `policy_match.py`. Run: `python3 -m pytest kernel/tools/tests/request/test_policy_match.py -q` → must PASS.
- **REFACTOR** — None beyond tidy; tests stay green.

**Done when.**
- [ ] All cases pass offline.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `Policy` field names and "empty list means all" semantics in ST-01-02-02.

#### TK-0509 — Run `#Check` with CUE and apply tiers

| Field | Value |
|---|---|
| Parent | ST-05-03-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-0507, TK-0508, ST-00-03-01 |
| Refs | K-06, K-24, R4 |
| Files | `kernel/tools/request/gate_policy.py`, `kernel/tools/request/cli.py`, `kernel/tools/tests/request/test_gate_policy.py`, `kernel/tools/tests/fixtures/gates/policies/` |

**Goal.** `gate_policy(manifest, target, source, policies) -> (list[GateResult], reports)` runs each matched Policy's `#Check` and fails gate 5 on any `enforced` or `default` violation; it runs in the `request:render --dry-run` path after gate 4.

**Context.** The frozen interface (PRD 13.3): `#Check: { input: {manifest: _, target: _, source: _}, violations: [...string] }`; the gate fails if `violations` is non-empty. Run CUE with the three inputs as JSON and read `violations` (# VERIFY exact command, for example `cue export <rule.ref package> <in.json> -e violations --out json`, from spike ST-00-03-01). `target` and `source` are the full Target and Source objects; `manifest` is the gate 4 output. Tier handling per PRD 8.2: `enforced` → one `GateResult(gate=5, rule=<policy name>, field="spec", reason=<violation>)` per violation; `default` → fails like `enforced`; `optional` → one `reports` item `{rule: <policy>, file: <request file>, reason: <violation>}`, never a failure (PRD 8.2). A CUE error inside a Policy file (not a violation) is a `ToolError` (exit 2) naming the Policy. Unit tests use fixture Policies only, so they do not wait for lane A.

**Steps.**
1. Build `input` JSON; write to a temp file; run CUE via `cuerun.py`; parse the list.
2. Apply tiers; collect results and reports.
3. Hook into `cli.py` dry-run path: gate 5 runs only when gate 4 passed; reports are printed with the result.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_gate_policy.py` with fixture Policies `enforced-always-fails`, `enforced-never-fails`, `optional-reports`, `default-fails`, `broken-cue`. Cases: enforced with violations → gate 5 fail, rule = Policy name, one result per violation; enforced without violations → pass; optional → pass with one report; default with violations → gate 5 fail; broken Policy → `ToolError` naming it; inputs reach CUE (a fixture Policy that echoes `input.target.metadata.name` into its violation). Run: `python3 -m pytest kernel/tools/tests/request/test_gate_policy.py -q` → must FAIL (module `request.gate_policy` does not exist).
- **GREEN** — Implement: `gate_policy.py`, CLI hook. Run: `python3 -m pytest kernel/tools/tests/request/test_gate_policy.py -q` → must PASS.
- **REFACTOR** — Tier → action as one table; tests stay green.

**Done when.**
- [ ] All cases pass offline.
- [ ] Gate 5 runs only after gate 4 passes.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The CUE command to inject `input` and export `violations`; how `rule.ref` points to the rule file or package (ST-03-01-01); (decided in PRD 8.2: `enforced` and `default` violations fail, `optional` ones go to `reports`).

#### TK-0510 — Gate 5 on the demo Policies with a fixture table

| Field | Value |
|---|---|
| Parent | ST-05-03-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0509, ST-03-01-01 |
| Refs | K-06, K-24, R4 |
| Files | `kernel/tools/tests/request/test_gate_policy_demo.py`, `kernel/tools/tests/fixtures/gates/requests/` |

**Goal.** The six demo Policies from ST-03-01-01 behave correctly at gate 5 on `TeamSpace` and `ResourceGroup` Requests.

**Context.** Demo Policies (PRD 16.3, ST-03-01-01): `rg-location-allowed`, `rg-mandatory-tags`, `teamspace-quota-ceiling`, `teamspace-no-admin-on-prod`, `teamspace-namespace-allowed` (enforced), `report-extensions` (optional). The test points gate 5 at the real `policies/` folder and the gate fixture custom folder.

| Fixture | Target | Expected | Rule |
|---|---|---|---|
| `ts-admin-on-prod` (`access: admin` + `opencp.dev/admin-reason` label) | `Target/aks-cp-prod` | gate 5 | `teamspace-no-admin-on-prod` |
| `ts-admin-on-dev` (`access: admin` + `opencp.dev/admin-reason` label) | `Target/aks-cp-dev` | pass | - |
| `ts-quota-over-ceiling` (`cpu: "64"`) | `Target/aks-cp-dev` | gate 5 | `teamspace-quota-ceiling` |
| `rg-location-not-allowed` | `Target/azure-sandbox-asia` | gate 5 | `rg-location-allowed` |
| `rg-missing-mandatory-tag` (lacks a Policy-required tag) | `Target/azure-sandbox-dev` | gate 5 | `rg-mandatory-tags` |
| `ts-namespace-reserved` (`metadata.name: kube-system`) | `Target/aks-cp-dev` | gate 5 | `teamspace-namespace-allowed` |
| `ts-with-extensions` | `Target/aks-cp-dev` | pass + report | `report-extensions` |
| `ts-team-payments-dev`, `rg-team-payments-dev` | dev Targets | pass, no report | - |

**Steps.**
1. Write the Request fixtures; set ceiling and region values from lane A's Policy files, not guesses.
2. Parametrized test running gate 4 then gate 5 per row.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_gate_policy_demo.py` with the table above. Run: `python3 -m pytest kernel/tools/tests/request/test_gate_policy_demo.py -q` → must FAIL (fixture Requests not yet written; the test errors on missing files — then, once added, any mismatch with lane A's Policies shows as a failing row).
- **GREEN** — Implement: the fixtures; fix `gate_policy.py` only if a row reveals a bug (add a unit case in TK-0509's test first). Run: `python3 -m pytest kernel/tools/tests/request/test_gate_policy_demo.py -q` → must PASS.
- **REFACTOR** — None beyond tidy; tests stay green.

**Done when.**
- [ ] Every row behaves as the table says.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The allowed region list, the quota ceiling values and the extra mandatory tag(s) as written in ST-03-01-01's Policy files; the region values of the fixture Targets must match them.

## FT-05-04 — Results

One frozen result format, one human line, three exit codes, for every gate.

### ST-05-04-01 — Frozen gate result (`--json`) + one-line human message + exit codes 0/1/2

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0511, TK-0512 |

**Story.** As the PR workflow and as a developer, I want every gate to print the same machine format and a one-line reason, with fixed exit codes, so that check runs, PR comments and people all read the same answer.

**Acceptance criteria.**
- Given any gate failure, when the task runs with `--json`, then stdout is the frozen result (`result`, `failures[{gate, rule, file, field, reason}]`, `reports[{rule, file, reason}]`) as JSON, and the exit code is 1.
- Given any gate failure without `--json`, when the task runs, then it prints the result as YAML and one line `GATE <n> FAIL <rule> <file> <field>: <reason>`.
- Given a pass, then the result has `result: pass` and exit code 0.
- Given a tool error (missing `cue`, missing index, broken Policy file), then the task exits 2 with a one-line `TOOL ERROR:` message on stderr and no gate result.
- Given the demo fixture table, when the bats suite runs both tasks, then every row gives the expected gate, rule and exit code.

#### TK-0511 — Print the frozen result, the human line and exit codes 0/1/2

| Field | Value |
|---|---|
| Parent | ST-05-04-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0505, TK-0509 |
| Refs | K-25, R4 |
| Files | `kernel/tools/request/result.py`, `kernel/tools/request/cli.py`, `kernel/tools/tests/request/test_output.py` |

**Goal.** One printer and one exit-code rule used by `request:validate` and `request:render --dry-run`.

**Context.** Frozen format (PRD 8.2, `docs/interfaces.md` item 3): top-level `result`, then `failures` (a list; each item has `gate`, `rule`, `file`, `field`, `reason`, in that order) and `reports` (a list; each item has `rule`, `file`, `reason`). Exit codes (PRD 8.2): `0` pass, `1` gate fail (user's fault), `2` tool error (our fault). Several failures, or several files in one call, all go into `failures`; the exit code is the worst one (2 > 1 > 0). A pass prints `result: pass` with empty `failures`. Optional-tier Policy findings go into `reports`. Output must be byte-stable (no timestamps, sorted where order is free) so goldens work.

**Steps.**
1. `print_results(results, reports, json_mode)` in `result.py`.
2. `exit_code(results, tool_error)`.
3. Top-level `try/except ToolError` in `cli.py` → stderr `TOOL ERROR: <message>`, exit 2; any other unexpected exception also exit 2.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_output.py`. Cases: JSON mode prints `result`, `failures` (items with the five keys in order) and `reports`; YAML mode prints the block plus the `GATE 3 FAIL source-allow-targets requests/x.yaml spec.target: ...` line; pass prints `result: pass`; two files (one pass, one fail) → exit 1; tool error → exit 2, stderr line, nothing on stdout; unexpected exception → exit 2; reports printed after a pass; output identical across two runs. Run: `python3 -m pytest kernel/tools/tests/request/test_output.py -q` → must FAIL (printer and exit-code functions not implemented).
- **GREEN** — Implement: printer, exit-code rule, CLI wrapper. Run: `python3 -m pytest kernel/tools/tests/request/test_output.py -q` → must PASS.
- **REFACTOR** — Remove the temporary printer from TK-0505; tests stay green.

**Done when.**
- [ ] All cases pass; JSON output parses and matches the frozen shape (PRD 8.2).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The exact human one-line format, if `docs/interfaces.md` fixes one.

#### TK-0512 — Demo fixture table end to end across all five gates

| Field | Value |
|---|---|
| Parent | ST-05-04-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0503, TK-0505, TK-0507, TK-0510, TK-0511 |
| Refs | D-g, K-25, R2, R4 |
| Files | `kernel/tools/tests/request/test_demo_table.py`, `kernel/tools/tests/bats/request-gates.bats`, `kernel/tools/tests/golden/gates/` |

**Goal.** One table, run through the real `task` targets, proves every gate on `TeamSpace` and `ResourceGroup` Requests, with golden JSON results.

**Context.** This is the table the demo failure drill (ST-17-03-01) and the PR workflow (ST-08-04-01) rely on. For each row the suite runs `task request:validate` and, if that passes, `task request:render --dry-run`, both with `--json`, and compares stdout to `kernel/tools/tests/golden/gates/<fixture>.json` and the exit code to the table. All Requests live in `kernel/tools/tests/fixtures/gates/requests/`; repo is `opencp-requests-demo` unless noted.

| Fixture | Kind | Gate | Rule | Exit |
|---|---|---|---|---|
| `ts-team-payments-dev` | TeamSpace | pass | - | 0 |
| `rg-team-payments-dev` | ResourceGroup | pass | - | 0 |
| `ts-unknown-field` | TeamSpace | 1 | `shape-unknown-field` | 1 |
| `ts-sets-resolved` | TeamSpace | 1 | `resolved-forbidden` | 1 |
| `ts-bad-access` | TeamSpace | 1 | `shape-invalid-value` | 1 |
| `rg-bad-purpose` | ResourceGroup | 1 | `shape-invalid-value` | 1 |
| `rg-missing-tag` | ResourceGroup | 1 | `shape-missing-field` | 1 |
| `ts-bad-quota` | TeamSpace | 1 | `shape-invalid-value` | 1 |
| `ts-admin-no-reason` | TeamSpace | 2 | `cue-rule` | 1 |
| `rg-tmp-locked` | ResourceGroup | 2 | `cue-rule` | 1 |
| `ts-target-not-allowed` | TeamSpace | 3 | `source-allow-targets` | 1 |
| `ts-namespace-not-allowed` | TeamSpace | 3 | `source-allow-namespaces` | 1 |
| `rg-kind-not-allowed` (repo `opencp-requests-web`) | ResourceGroup | 3 | `source-allow-kinds` | 1 |
| `ts-unknown-target` | TeamSpace | 4 | `ref-unknown` | 1 |
| `rg-no-block` | ResourceGroup | 4 | `block-none` | 1 |
| `ts-admin-on-prod` | TeamSpace | 5 | `teamspace-no-admin-on-prod` | 1 |
| `ts-quota-over-ceiling` | TeamSpace | 5 | `teamspace-quota-ceiling` | 1 |
| `rg-location-not-allowed` | ResourceGroup | 5 | `rg-location-allowed` | 1 |
| `ts-namespace-reserved` | TeamSpace | 5 | `teamspace-namespace-allowed` | 1 |
| `ts-with-extensions` | TeamSpace | pass + report `report-extensions` | - | 0 |
| (any row, `cue` removed from PATH) | - | tool error | - | 2 |

**Steps.**
1. Parametrized pytest that calls the CLI in-process (fast) and compares to goldens.
2. Bats suite that calls the real `task` targets for every row (slow, proves the Taskfile wiring).
3. Generate goldens once, review each by hand against the table, commit.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_demo_table.py` and `kernel/tools/tests/bats/request-gates.bats` from the table, with no goldens yet. Run: `python3 -m pytest kernel/tools/tests/request/test_demo_table.py -q && bats kernel/tools/tests/bats/request-gates.bats` → must FAIL (golden files missing).
- **GREEN** — Implement: write and review the goldens; fix any gate bug a row exposes (unit test first in that gate's test file). Run: `python3 -m pytest kernel/tools/tests/request/test_demo_table.py -q && bats kernel/tools/tests/bats/request-gates.bats && task test` → must PASS.
- **REFACTOR** — Share the table between pytest and bats (one YAML file read by both); goldens unchanged.

**Done when.**
- [ ] Every row gives the expected gate, rule and exit code via the real `task` targets.
- [ ] Goldens reviewed and committed.
- [ ] `task test` green.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none beyond the items already listed in TK-0503, TK-0505, TK-0506, TK-0509 and TK-0511.
