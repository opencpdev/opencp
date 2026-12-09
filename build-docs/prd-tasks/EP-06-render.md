# EP-06 — Render engine

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Build `task request:render`: the fixed six-step pipeline (read, resolve, expand, pick, fill, write) that turns one Request into final manifests under `<state-root>/rendered/<source>/<kind>/<name>.yaml` (PRD 8.3). The render is deterministic (same inputs, same bytes), never reads `inventory/` or runtime state, and takes the state root as a setting. M1 covers Capability kinds, the Block choice rule and `delete` mode; M2 adds Blueprint expansion, passthrough, and the `orphan` and `block` deletion modes.
**Lanes.** B   **Milestones.** M1, M2   **Task range.** TK-0601..TK-0699
**Exit criteria (M1).**
- Golden renders for the fixture `TeamSpace` and `ResourceGroup` Requests pass byte for byte, offline; rendering twice gives identical bytes.
- `--dry-run` prints and writes nothing; `--state-root` selects the output root; unchanged bytes are not rewritten.
- The Block choice rule passes the four cases (one, none, two with preference, two without) with clear gate results.
- A removed Request removes its manifest(s) in `delete` mode; a change set that deletes files of more than one Source is refused.
**Exit criteria (M2).**
- A `TeamEnvironment` Blueprint Request renders into two final manifests in `order`, with the same trace annotations.
- Raw manifests render only when the Source allows the kind; gates 3 and 5 still apply.
- `orphan` and `block` modes work; Policy can only make the mode stricter; `block` deletions need an approval found through `get-approvals`.

```
 Request file ──> 1 Read ──> 2 Resolve ──> 3 Expand ──> 4 Pick ──> 5 Fill ──> 6 Write
 (overlay repo)   find       Target,      Blueprint    one Block   defaults,  rendered/<source>/
                  Source     Actor refs   -> parts     per part    resolved   <kind>/<name>.yaml
                                          (M2)                                (secret scan, EP-07)
 Removed Request ──> deletion check (mode) ──> remove manifest(s) of ONE Source only
```

## FT-06-01 — Six steps

Delivers the render pipeline for Capability kinds: read, resolve, fill and write, with golden output, deterministic bytes, `--dry-run` and `--state-root`. Step 3 passes Capability kinds straight through in M1; step 4 is delivered by FT-06-02.

### ST-06-01-01 — Read, resolve, fill, write for Capability kinds; golden output; twice = same bytes; `--dry-run`; `--state-root`

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0601, TK-0602, TK-0603, TK-0604, TK-0605 |

**Story.** As a platform engineer, I want `task request:render` to turn a Capability Request into one final manifest with defaults, Target facts and the chosen Block filled in, so that Argo CD #2 has an exact, reviewable desired state in git.

**Acceptance criteria.**
- Given the fixture `TeamSpace` Request and the sample custom folder, when I run `task request:render`, then `<state-root>/rendered/<source>/teamspace/<name>.yaml` matches the golden file byte for byte.
- Given the same inputs, when I render twice, then both outputs are byte-identical and the second run writes nothing.
- Given `--dry-run`, when I render, then the manifest is printed to stdout and no file is created or changed.
- Given an unknown Target reference, when I render, then the exit code is `1` and the frozen gate result names the file and field.
- Given an `inventory/` folder in the state root, when I render, then it is never read.

#### TK-0601 — Render step 1: load the Request and find its Source

| Field | Value |
|---|---|
| Parent | ST-06-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | ST-00-02-02, ST-00-04-01, ST-00-04-02, ST-01-02-01, ST-04-01-01 |
| Refs | K-16, K-11, K-08, K-25, D-k, R4 |
| Files | `kernel/tools/request/render.py`, `kernel/tools/request/read.py`, `kernel/tools/tests/request/test_render_read.py`, `Taskfile.yml` |

**Goal.** `task request:render` starts, parses its arguments, loads one Request file and finds the one `Source` it belongs to (by repo + path).

**Context.** The render runs in the overlay repo's checkout on a runner. Inputs (frozen names in `docs/interfaces.md`, item 2): `CUSTOM` (custom folder), `STATE_ROOT` (state root), the Request path, the overlay repo URL, the Request commit and the openCP release. A Request's `kind` is a Capability or Blueprint kind (K-08). The Source is the one whose `spec.repo` equals the overlay repo URL and whose `spec.path` is a prefix of the Request path. Zero matching Sources is a user error (exit `1`, gate 3 result, rule `source-unknown`, same as EP-05 TK-0504); two matching Sources is a `ToolError` (exit `2`, a catalog error; report both Sources). Load catalog objects with the catalog loader from ST-04-01-01; do not write a second loader. Exit codes: `0` pass, `1` gate fail, `2` tool error (PRD 8.2).

**Steps.**
1. Read the frozen `request:render` arguments from `docs/interfaces.md`; map them to CLI flags `--custom`, `--state-root`, `--request`, `--request-repo`, `--request-commit`, `--release`, `--dry-run`, `--json`.
2. Implement `read.load_request(path)` (YAML, one document, envelope fields present) and `read.find_source(sources, repo_url, request_path)`.
3. Normalize repo URLs before comparing (trailing `/`, trailing `.git`, case of host).
4. Wire the Taskfile `request:render` stub to `python -m` the CLI (only if the ST-00-02-02 stub does not already do so).

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_render_read.py`. Cases: fixture Request + fixture Source → that Source; repo URL with `.git` suffix still matches; path outside every Source `path` → exit 1, rule `source-unknown`; two Sources matching → exit 2 (`ToolError`); malformed YAML → exit 1, gate 1, rule `yaml-invalid`; missing `--state-root` and no `bindings.yaml` state root → exit 2. Run: `pytest kernel/tools/tests/request/test_render_read.py -q` → must FAIL (module `read` does not exist).
- **GREEN** — Implement: `read.py` and the CLI entry in `render.py`. Run: `pytest kernel/tools/tests/request/test_render_read.py -q` → must PASS.
- **REFACTOR** — Share the gate result printer with EP-05 if it already exists (same frozen format); `task test` stays green.

**Done when.**
- [ ] `task request:render` with the fixture Request finds the fixture Source.
- [ ] No-match exits `1` with the frozen gate result; two-match exits `2`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Exact `request:render` argument names in `docs/interfaces.md`; the catalog loader module name from ST-04-01-01; the pytest test location chosen in ST-00-02-02 (this file assumes `kernel/tools/tests/`).

#### TK-0602 — Render step 2: resolve every reference

| Field | Value |
|---|---|
| Parent | ST-06-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0601 |
| Refs | K-04, K-15, K-16, R4 |
| Files | `kernel/tools/request/resolve.py`, `kernel/tools/tests/request/test_render_resolve.py` |

**Goal.** Every typed reference in the Request (`spec.target`, `spec.team`, any other `Kind/name` field) resolves to a loaded catalog object, or the render fails naming the file and field.

**Context.** References are typed strings `Kind/name` (K-04). `TeamSpace` has `spec.target` (`Target/<name>`) and `spec.team` (`Actor/<name>`, type `team`). The resolver walks the Request's `spec` and collects every value that matches `#Ref`. It looks only at catalog objects (repo + `CUSTOM`). It must never read `<state-root>/inventory/` or call a cluster (K-15). A failure is gate 4 (PRD 8.2), rule `ref-unknown`, exit `1`. This step's code is reused by gate 4 in ST-05-02-01.

**Steps.**
1. Implement `resolve.collect_refs(spec)` returning `(field_path, "Kind", "name")` tuples in a stable order (sorted by field path).
2. Implement `resolve.resolve(request, catalog)` returning a dict of resolved objects keyed by field path, or a list of gate results.
3. Check type-specific rules that need the resolved object: `spec.team` must point at an Actor with `type: team` (rule `ref-wrong-type`).

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_render_resolve.py`. Cases: fixture TeamSpace resolves Target and Actor; `Target/does-not-exist` → exit 1, gate 4, rule `ref-unknown`, `field: spec.target`; `spec.team` pointing at a human Actor → rule `ref-wrong-type`; a state root whose `inventory/` is unreadable (`chmod 000`) still resolves (proves it is never read). Run: `pytest kernel/tools/tests/request/test_render_resolve.py -q` → must FAIL (no `resolve` module).
- **GREEN** — Implement: `resolve.py`. Run: `pytest kernel/tools/tests/request/test_render_resolve.py -q` → must PASS.
- **REFACTOR** — Keep the field-path format identical to gate 1–3 results (`spec.target`); tests stay green.

**Done when.**
- [ ] All references in the fixture Requests resolve.
- [ ] Unknown and wrong-type references give the frozen gate result with exit `1`.
- [ ] A test proves `inventory/` is not read.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The `#Ref` regex as merged in ST-01-01-01.

#### TK-0603 — Render step 5: fill defaults, Target facts and `spec.resolved`

| Field | Value |
|---|---|
| Parent | ST-06-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-0602, TK-0607, ST-00-03-01, ST-02-01-01, ST-02-02-01 |
| Refs | K-05, K-16, K-17, K-19, D-w, D-k, R4 |
| Files | `kernel/tools/request/fill.py`, `kernel/tools/tests/request/test_render_fill.py` |

**Goal.** Produce the final manifest body: the Request with CUE defaults applied, `metadata.namespace` set to the Source's control namespace, and `spec.resolved` filled from the Target and the chosen Block.

**Context.** Defaults come from the Capability's `schema.cue` (for example `TeamSpace` `quota.cpu: *"4"`), exported with `cue` as proven in spike ST-00-03-01. `spec.resolved` (`#Resolved`, PRD 6.5): `cloud` and `region` from the Target when present, `env` and `targetType` (= Target `spec.type`) from the Target, `block` = the Block name from step 4 (TK-0607), `deletion` = the Block's `deletion.default` (M1 has only `delete`; Policy tightening is TK-0615 in M2); `owner.actor` = `spec.team` when the contract has one (TeamSpace), else the Source's `spec.owner`, and `owner.group` = that Actor's `identity.group` (PRD 6.5). `metadata.namespace` is the Source's `spec.controlNamespace` (`src-<source>`, D-w); if the Request sets a different namespace, fail exit `1`, gate 4, rule `request-namespace`. Parts link by reference, never by value: do not copy Target or Actor objects into the manifest. In v1 the render stops at Request level (K-17).

**Steps.**
1. Call `cue export` unifying the Request with `#<Kind>` from its Capability package; read back YAML/JSON with defaults.
2. Build `resolved` from the Target and the Block; leave out keys whose source value is absent (for example a Target with no `cloud` field).
3. Set `metadata.namespace`; strip any `status` (a Request never carries one; gate 1 already rejects it).
4. Return a plain dict; do not serialize here (TK-0604 does it).

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_render_fill.py`. Cases: TeamSpace without `quota` gets `cpu: "4"`, `memory: 8Gi`, `pods: 20`, `access: edit`; ResourceGroup on the Azure fixture Target gets `resolved.cloud: azure`, `resolved.region` from the Target, `resolved.block: azure-resource-group`, `resolved.deletion: delete`; TeamSpace on `Target/aks-cp-dev` (cluster, `cloud: azure`) gets `resolved.cloud: azure`, `resolved.targetType: cluster`, `resolved.block: k8s-namespace`; a Request on a fixture Target with no `cloud` field has no `resolved.cloud` key; TeamSpace gets `resolved.owner: {actor: Actor/team-payments, group: <its identity.group>}`; ResourceGroup gets `resolved.owner.actor` = the Source `owner`; Request with `metadata.namespace: other` → exit 1, rule `request-namespace`; Request without namespace gets `src-<source>`. Run: `pytest kernel/tools/tests/request/test_render_fill.py -q` → must FAIL (no `fill` module).
- **GREEN** — Implement: `fill.py` with the `cue export` call wrapped so CUE errors exit `2`. Run: `pytest kernel/tools/tests/request/test_render_fill.py -q` → must PASS.
- **REFACTOR** — Move the `cue` subprocess wrapper to a shared helper if EP-04/EP-05 already have one; tests stay green.

**Done when.**
- [ ] Defaults, namespace and `spec.resolved` match the PRD 6.5 shape for both demo contracts.
- [ ] Namespace mismatch fails with exit `1`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The exact `cue export` flags to unify a YAML file with a definition and emit defaults (spike ST-00-03-01); whether `env` is required on every Target fixture.

#### TK-0604 — Render step 6: write final manifests deterministically

| Field | Value |
|---|---|
| Parent | ST-06-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0603 |
| Refs | K-14, K-16, K-03, D-k, R4 |
| Files | `kernel/tools/request/write.py`, `kernel/tools/tests/request/test_render_write.py` |

**Goal.** Write one final manifest per part to `<state-root>/rendered/<source>/<kind>/<name>.yaml`, with the frozen annotations and header, sorted keys, and no write when bytes are unchanged; `--dry-run` prints instead.

**Context.** Frozen format (PRD 8.3, `docs/interfaces.md` item 5). First line: `# GENERATED by task request:render. Do not edit.` Annotations under `metadata.annotations` (six): `opencp.dev/source`, `opencp.dev/owner` (the resolved owner Actor, read by the status writer), `opencp.dev/request-repo`, `opencp.dev/request-path`, `opencp.dev/request-commit`, `opencp.dev/release`. `<kind>` in the path is the lowercased kind (as in the Entity example `inventory/src-team-payments/teamspace/...`). Same inputs, same bytes: sorted keys, fixed indent, no timestamps, no random values, `\n` line endings, one trailing newline. `--state-root` comes from the CLI, else from `bindings.yaml` `state` (repo checkout path for `separate-repo`; `custom/state/` for `in-repo`, M2). `--dry-run` writes nothing and prints each manifest to stdout preceded by its target path.

**Steps.**
1. Implement `write.path_for(state_root, source, kind, name)`.
2. Implement `write.serialize(manifest)` with sorted keys and the header line.
3. Implement `write.write(state_root, manifests, dry_run)`: compare bytes with any existing file; write only on difference; return the list of changed paths.
4. Hook steps 1–6 together in `render.py` (step 3 = identity for Capability kinds in M1).

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_render_write.py`. Cases: path is `rendered/team-payments/teamspace/team-payments-dev.yaml`; output starts with the header line; all six annotations present; keys sorted at every level; writing the same manifest twice leaves the file `mtime` unchanged and returns no changed paths; `--dry-run` creates no file in a temp state root and prints the path; a different `--state-root` writes under that root. Run: `pytest kernel/tools/tests/request/test_render_write.py -q` → must FAIL (no `write` module).
- **GREEN** — Implement: `write.py` and the pipeline in `render.py`. Run: `pytest kernel/tools/tests/request/test_render_write.py -q` → must PASS.
- **REFACTOR** — One serializer used by render and (later) rerender/drift; tests stay green.

**Done when.**
- [ ] Output path, header and annotations match `docs/interfaces.md` item 5.
- [ ] Unchanged bytes are not rewritten; `--dry-run` writes nothing.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether the frozen layout uses the lowercased kind in the path (PRD 9.1 says `<kind>`); (`request-commit` is the full 40-character SHA and the `<kind>` folder is lowercase, D-ac); the YAML library pinned in EP-00 and its sorted-key dump option.

#### TK-0605 — Golden renders for TeamSpace and ResourceGroup and the task-target test

| Field | Value |
|---|---|
| Parent | ST-06-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0604 |
| Refs | K-16, K-25, D-g, R4 |
| Files | `tests/golden/render/teamspace/`, `tests/golden/render/resourcegroup/`, `kernel/tools/tests/request/test_render_golden.py`, `kernel/tools/tests/bats/request-render.bats` |

**Goal.** Lock the render output with golden files for both demo contracts and prove the `task` target end to end, offline.

**Context.** Fixture Requests and the sample custom folder come from ST-00-04-02 (`tests/fixtures/requests/`, `tests/fixtures/custom/`). Golden files are compared byte for byte and change only on purpose (PRD 13.1). Fixed values for `--request-repo`, `--request-commit` and `--release` are passed by the test so the goldens are stable. The bats test calls `task request:render` with `CUSTOM` and `STATE_ROOT` and checks exit codes `0`, `1`, `2`.

**Steps.**
1. Render each fixture Request into a temp state root; review the output by hand against PRD 6.1, 6.2 and 8.3; commit it as golden.
2. Write the golden comparison test (render twice, compare both runs to golden).
3. Write the bats test for the task target: good Request → exit 0 and file exists; unknown Target fixture → exit 1; missing CUSTOM folder → exit 2.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_render_golden.py` and `kernel/tools/tests/bats/request-render.bats` with the golden paths referenced before the golden files exist. Cases: TeamSpace golden; ResourceGroup golden; second render identical; dry-run output equals golden content. Run: `pytest kernel/tools/tests/request/test_render_golden.py -q && bats kernel/tools/tests/bats/request-render.bats` → must FAIL (golden files missing).
- **GREEN** — Implement: generate, review and commit the golden files; fix any nondeterminism found. Run: `pytest kernel/tools/tests/request/test_render_golden.py -q && bats kernel/tools/tests/bats/request-render.bats` → must PASS.
- **REFACTOR** — Add a `--update-golden` helper flag only to the test (not the tool); goldens unchanged.

**Done when.**
- [ ] Both goldens pass byte for byte with no cluster and no network.
- [ ] Two renders in a row give identical bytes.
- [ ] `task request:render` exit codes are proven by bats.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Fixture file names in `tests/fixtures/requests/` from ST-00-04-02; where `task test` collects bats files (this task assumes it can include `kernel/tools/tests/bats/`).

## FT-06-02 — Block choice

Delivers render step 4: the rule-based choice of exactly one Block per part (PRD 4.5), with gate results that list the candidates and why each was removed.

### ST-06-02-01 — Six-line Block selection rule with the four cases (one, none, two+preference, two without)

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0606, TK-0607 |

**Story.** As a platform engineer, I want the render to pick exactly one Block by fixed rules, so that the same Request always gets the same implementation and ambiguity fails the PR instead of guessing.

**Acceptance criteria.**
- Given one Block that implements the Capability, supports the Target and has an enabled provisioner, when I render, then that Block is chosen.
- Given no such Block, when I render, then the exit code is `1` and the result says which condition removed each Block.
- Given two such Blocks and a `blockPreference`, when I render, then the preferred Block is chosen.
- Given two such Blocks and no preference, when I render, then the exit code is `1` and both candidates are listed.

#### TK-0606 — Filter Block candidates with a reason per removed Block

| Field | Value |
|---|---|
| Parent | ST-06-02-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | ST-01-02-02, ST-01-03-02, ST-04-01-01, ST-00-04-02 |
| Refs | K-07, K-09, K-10, K-28, R4 |
| Files | `kernel/tools/request/blocks.py`, `kernel/tools/tests/request/test_block_choice.py`, `kernel/tools/tests/fixtures/plugins/` |

**Goal.** Implement PRD 4.5 lines 1–3: keep Blocks that implement the Capability, support the Target, and use an enabled provisioner, recording why each other Block was dropped.

**Context.** A Block has `implements` (`Capability/<name>`), `supports` (for example `cloud: [azure]` or `targetType: [cluster]`) and `provisioner`. A `supports` key matches when the Target's matching field (`cloud`, or `targetType` = Target `spec.type`) is in the list; a Block with no `supports` key for a field does not filter on it. `bindings.yaml` `provisioners.enabled` lists allowed provisioners. No AI, no scoring (K-10). Test-only fake Blocks (two Blocks for the same Capability, one with a disabled provisioner, one for another cloud) live in `kernel/tools/tests/fixtures/plugins/` so tests do not wait for EP-10.

**Steps.**
1. Implement `blocks.candidates(capability, target, bindings, all_blocks)` returning `(kept, removed)` where `removed` is a list of `(block, reason)`; reasons: `does not implement Capability/<x>`, `supports.cloud [..] does not include <cloud>`, `supports.targetType [..] does not include <type>`, `provisioner <p> not enabled in bindings.yaml`.
2. Sort candidates by Block name for stable output.
3. Add the fake fixture Blocks.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_block_choice.py` (filter part). Cases: TeamSpace on a cluster Target keeps `k8s-namespace`; Azure-only Block removed for a cluster Target with the `supports.cloud` reason; Block with provisioner `capi-capz-aso` removed when only `crossplane` is enabled; Block for another Capability removed. Run: `pytest kernel/tools/tests/request/test_block_choice.py -q` → must FAIL (no `blocks` module).
- **GREEN** — Implement: `blocks.candidates`. Run: `pytest kernel/tools/tests/request/test_block_choice.py -q` → must PASS.
- **REFACTOR** — Keep reason strings in one table; tests stay green.

**Done when.**
- [ ] Each filter line has a passing test and a readable reason.
- [ ] Output order is stable.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The `supports` keys allowed by the Block schema (ST-01-02-02); whether test-only plugin fixtures may live under `kernel/tools/tests/fixtures/` or must go in `tests/fixtures/plugins/` (lane S seed).

#### TK-0607 — Apply preference, decide the four cases, wire step 4

| Field | Value |
|---|---|
| Parent | ST-06-02-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0606 |
| Refs | K-09, K-10, K-16, R4 |
| Files | `kernel/tools/request/blocks.py`, `kernel/tools/request/render.py`, `kernel/tools/tests/request/test_block_choice.py` |

**Goal.** Implement PRD 4.5 lines 4–6 and use the result as render step 4.

**Context.** Exactly one kept → use it. More than one → apply `bindings.yaml` `blockPreference` for this Capability; still more than one → fail, gate 4, rule `block-ambiguous`, reason lists the candidates. None kept → fail, gate 4, rule `block-none`, reason lists each Block and its removal reason. A preference that names a Block not among the candidates is ignored and mentioned in the reason. Exit `1` on both failures.

**Steps.**
1. Implement `blocks.choose(capability, target, bindings, all_blocks)` returning the Block or a gate result.
2. Call it from `render.py` between step 3 and step 5; pass the chosen Block to `fill`.
3. Make the reason text fit on one line for the PR comment (frozen one-line human message, ST-05-04-01).

**TDD.**
- **RED** — Write: extend `kernel/tools/tests/request/test_block_choice.py`. Cases: one match → chosen; none → exit 1, rule `block-none`, reason names every removed Block; two + preference → preferred chosen; two without → exit 1, rule `block-ambiguous`, both names in reason; preference naming a removed Block → still ambiguous. Run: `pytest kernel/tools/tests/request/test_block_choice.py -q` → must FAIL (no `choose`).
- **GREEN** — Implement: `blocks.choose` and the step 4 wiring. Run: `pytest kernel/tools/tests/request/test_block_choice.py -q` → must PASS.
- **REFACTOR** — Golden renders from TK-0605 stay unchanged; `task test` green.

**Done when.**
- [ ] The four cases behave as in PRD 4.5.
- [ ] Failure results use the frozen gate result format with gate `4`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The shape of `blockPreference` in `#Bindings` (ST-01-03-02): keyed by Capability name (for example `k8scluster: [azure-aks]`), PRD 4.3.

## FT-06-03 — Blueprint expansion

Delivers render step 3 for Blueprint kinds: run the Blueprint's `#Expand`, then send each part through steps 4 to 6 in `order`, all with the same trace.

### ST-06-03-01 — Blueprint Request → several final manifests in order, same trace

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B |
| Tasks | TK-0608, TK-0609, TK-0610 |

**Story.** As a team lead, I want to order a `TeamEnvironment` with one Request, so that I get a TeamSpace and a ResourceGroup that are rendered, traced and deleted together.

**Acceptance criteria.**
- Given a `TeamEnvironment` Request, when I render, then two final manifests (TeamSpace, ResourceGroup) are written in `order`, each with the same six annotations.
- Given the Blueprint Request is removed, when I render the deletion, then both manifests are removed in one commit.
- Given a Source that allows `TeamEnvironment`, when the Argo CD wiring is generated, then its AppProject allows the part kinds.

#### TK-0608 — Run `#Expand` and validate each part against its contract

| Field | Value |
|---|---|
| Parent | ST-06-03-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-0605, ST-01-02-04, ST-13-02-01 |
| Refs | K-16, K-17, D-z, R5 |
| Files | `kernel/tools/request/expand.py`, `kernel/tools/tests/request/test_render_expand.py` |

**Goal.** For a Request whose kind is a Blueprint kind, evaluate the Blueprint's `#Expand` with the Request as `input`, and return the parts in `order`, each type-checked against its Capability.

**Context.** Frozen interface (PRD 13.3): `#Expand: {input: _, out: [ID=string]: _, order: [...string]}`. The Blueprint object (`spec.package`, `spec.parts`) points at the CUE package. `TeamEnvironment` = one `TeamSpace` + one `ResourceGroup` (D-z, ST-13-02-01). Each `out[id]` is a Capability Request; check it against that Capability's schema (gate 1 and 2 logic, reused). Every id in `order` must exist in `out` and vice versa; otherwise tool error (exit `2`, the Blueprint is broken, not the user).

**Steps.**
1. Detect Blueprint kinds from the catalog (Blueprint `spec.kind`).
2. Run `cue export` of the Blueprint package with the Request injected as `input`; read `out` and `order`.
3. Validate each part; return `[(id, part_request)]` in `order`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_render_expand.py`. Cases: the fixture `TeamEnvironment` Request gives parts `[teamspace, resourcegroup]` (or the ids defined by ST-13-02-01) in `order`; each part's kind is a Capability kind; a broken test Blueprint with an id in `order` missing from `out` → exit 2; a Capability Request passes step 3 unchanged as one part. Run: `pytest kernel/tools/tests/request/test_render_expand.py -q` → must FAIL (no `expand` module).
- **GREEN** — Implement: `expand.py`. Run: `pytest kernel/tools/tests/request/test_render_expand.py -q` → must PASS.
- **REFACTOR** — Reuse the CUE subprocess helper from TK-0603; tests stay green.

**Done when.**
- [ ] The fixture Blueprint expands to its parts in `order`.
- [ ] Capability Requests still pass straight through.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** How the `input` value is injected into `cue export` (`-l`/`--path` placement or a generated wrapper file); the part ids used by ST-13-02-01.

#### TK-0609 — Send parts through steps 4–6 with the same trace; golden two-manifest render

| Field | Value |
|---|---|
| Parent | ST-06-03-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0608, TK-0613 |
| Refs | K-16, K-04, R5 |
| Files | `kernel/tools/request/render.py`, `tests/golden/render/teamenvironment/`, `kernel/tools/tests/request/test_render_blueprint.py` |

**Goal.** One Blueprint Request in, several final manifests out, written in `order`, each with the same six annotations; removing the Request removes all of them.

**Context.** Each part gets its own Block (step 4) and `spec.resolved` (step 5). Parts link to each other by reference, never by value (PRD 8.3 step 5). All parts carry the same `opencp.dev/request-path` and `opencp.dev/request-commit`, which is how deletion (TK-0613) finds every part. Adding a part-id annotation would change frozen interface item 5; do not add one without a frozen-interface PR.

**Steps.**
1. Loop the parts from `expand` through `blocks.choose`, `fill`, and `write`, in `order`.
2. If any part fails steps 4–5, write nothing for any part (all or nothing).
3. Create the golden files for the fixture `TeamEnvironment` Request.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_render_blueprint.py`. Cases: golden two manifests byte for byte; both have identical annotation values; a part with no matching Block → exit 1 and no file written; removing the Blueprint Request removes both manifests (uses TK-0613). Run: `pytest kernel/tools/tests/request/test_render_blueprint.py -q` → must FAIL (render does not loop parts; golden missing).
- **GREEN** — Implement: the part loop and the golden files. Run: `pytest kernel/tools/tests/request/test_render_blueprint.py -q` → must PASS.
- **REFACTOR** — TeamSpace and ResourceGroup goldens from TK-0605 unchanged; `task test` green.

**Done when.**
- [ ] The `TeamEnvironment` golden passes byte for byte.
- [ ] All-or-nothing write is proven.
- [ ] Deleting the Request removes both manifests.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-0610 — Allow Blueprint part kinds in the generated AppProject

| Field | Value |
|---|---|
| Parent | ST-06-03-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 1h |
| Depends on | TK-0609, ST-07-03-01 |
| Refs | K-11, K-21, R5, R7 |
| Files | `kernel/tools/state/argocd.py`, `kernel/tools/tests/state/test_argocd_wiring.py`, `kernel/tools/tests/golden/argocd/` |

**Goal.** When a Source's `allow.kinds` includes a Blueprint kind, its generated AppProject also allows the Capability kinds of that Blueprint's parts, because those are what land in `rendered/`.

**Context.** The AppProject generator (ST-07-03-01) maps each allowed kind to `{group, kind}` in `namespaceResourceWhitelist`. A Blueprint kind is never applied to the cluster (K-17: render stops at Request level), so the AppProject needs the part kinds instead. Part kinds come from the Blueprint's `spec.parts[].capability`.

**Steps.**
1. In `argocd.py`, expand Blueprint kinds into their part Capability kinds; drop the Blueprint kind itself.
2. De-duplicate and sort the whitelist.
3. Add a fixture Source allowing `TeamEnvironment` and update its golden.

**TDD.**
- **RED** — Write: extend `kernel/tools/tests/state/test_argocd_wiring.py`. Cases: Source allowing `TeamEnvironment` → whitelist has `tenancy.opencp.dev/TeamSpace` and `cloud.opencp.dev/ResourceGroup`, not `TeamEnvironment`; Source allowing both `TeamSpace` and `TeamEnvironment` → no duplicates. Run: `pytest kernel/tools/tests/state/test_argocd_wiring.py -q` → must FAIL (Blueprint kind is copied as-is).
- **GREEN** — Implement: the expansion in `argocd.py`. Run: `pytest kernel/tools/tests/state/test_argocd_wiring.py -q` → must PASS.
- **REFACTOR** — Existing M1 goldens unchanged; `task catalog:check` green.

**Done when.**
- [ ] Blueprint kinds expand to part kinds in the AppProject.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

## FT-06-04 — Passthrough

Delivers passthrough of raw manifests (PRD 8.5): off by default, allowed per Source and kind, skips steps 3 to 5, still passes gates 3 and 5.

### ST-06-04-01 — Raw manifests allowed per Source/kind; gates 3 and 5 still apply

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B |
| Tasks | TK-0611, TK-0612 |

**Story.** As a platform engineer, I want a Source to deliver specific raw Kubernetes kinds without a Capability, so that teams are not blocked while a proper Capability is built, and every such use is reported.

**Acceptance criteria.**
- Given a raw `Deployment` in a Source whose `allow.rawManifests` includes it, when I render, then it is written to `rendered/` unchanged except for the annotations and header.
- Given the same file in a Source with empty `rawManifests`, when I validate, then gate 3 fails.
- Given a passthrough manifest, when gate 5 runs, then `report-passthrough` reports it and enforced Policies still apply.

#### TK-0611 — Classify raw manifests and copy them with annotations

| Field | Value |
|---|---|
| Parent | ST-06-04-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0605 |
| Refs | K-18, K-16, R5 |
| Files | `kernel/tools/request/passthrough.py`, `kernel/tools/request/render.py`, `tests/golden/render/passthrough/`, `kernel/tools/tests/request/test_render_passthrough.py` |

**Goal.** In step 1, a file whose kind is neither a Capability nor a Blueprint kind, and is listed in the Source's `allow.rawManifests`, skips steps 3–5 and is written with the frozen annotations and header.

**Context.** Passthrough is off by default (K-18). The content is copied unchanged; it is re-serialized with sorted keys so the bytes are deterministic, and only `metadata.annotations` gains the six frozen `opencp.dev/*` annotations (owner = the Source's `owner`) plus `opencp.dev/passthrough: "true"` (PRD 8.3). No `spec.resolved` is added. The output path follows the same rule `rendered/<source>/<kind>/<name>.yaml`. A raw kind not in `rawManifests` is a gate 3 failure (TK-0612); render itself exits `1` with rule `raw-not-allowed` as a backstop.

**Steps.**
1. Add `passthrough.is_raw(manifest, catalog)` and `passthrough.allowed(manifest, source)`.
2. Branch in `render.py`: raw → annotate → write.
3. Create the golden for a raw `Deployment` fixture in a test Source that allows it.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_render_passthrough.py`. Cases: allowed raw `Deployment` → golden matches, six annotations plus `opencp.dev/passthrough: "true"`, no `resolved` key; Source with `rawManifests: []` → exit 1, rule `raw-not-allowed`; a Capability kind is never treated as raw. Run: `pytest kernel/tools/tests/request/test_render_passthrough.py -q` → must FAIL (no `passthrough` module).
- **GREEN** — Implement: `passthrough.py` and the branch. Run: `pytest kernel/tools/tests/request/test_render_passthrough.py -q` → must PASS.
- **REFACTOR** — Other goldens unchanged; `task test` green.

**Done when.**
- [ ] Allowed raw manifests render with only annotations added.
- [ ] Disallowed raw manifests fail.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The item format of `allow.rawManifests` in the Source schema (ST-01-02-01): fixed as `<group>/<version>/<Kind>`, core = `v1/<Kind>` (PRD 4.3).

#### TK-0612 — Gate 3 and gate 5 for raw manifests, AppProject allows raw kinds

| Field | Value |
|---|---|
| Parent | ST-06-04-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0611, ST-05-01-02, ST-05-03-01, ST-03-01-02, ST-07-03-01 |
| Refs | K-18, K-11, K-24, R5, R7 |
| Files | `kernel/tools/request/gate_source.py`, `kernel/tools/request/gate_policy.py`, `kernel/tools/state/argocd.py`, `kernel/tools/tests/request/test_passthrough_gates.py`, `kernel/tools/tests/golden/argocd/` |

**Goal.** Raw manifests go through gate 3 (kind in `rawManifests`, namespace in `allow.namespaces`) and gate 5 (matching Policies, including `report-passthrough`), and the Source's AppProject allows its raw kinds.

**Context.** Gate 3 code is from ST-05-01-02, gate 5 from ST-05-03-01 (modules `gate_source.py` and `gate_policy.py`; extend them). The `report-passthrough` Policy (optional tier) comes from ST-03-01-02 and only reports. An enforced Policy that matches the raw kind can still fail. The AppProject whitelist (ST-07-03-01) must include each `rawManifests` kind with its API group, or Argo CD #2 refuses to sync it.

**Steps.**
1. Gate 3: for non-catalog kinds, check `allow.rawManifests`; rule `source-allow-raw`.
2. Gate 5: run Policies on raw manifests the same way as on rendered ones; `report-passthrough` reports a line.
3. `argocd.py`: add raw kinds to `namespaceResourceWhitelist`; update goldens.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_passthrough_gates.py` and extend `test_argocd_wiring.py`. Cases: raw `Deployment` in a Source with empty `rawManifests` → gate 3 fail, rule `source-allow-raw`; allowed raw `Deployment` → gate 5 passes with a `report-passthrough` report line; raw manifest in a namespace not allowed → gate 3 fail; AppProject golden includes `apps/Deployment` for the passthrough Source. Run: `pytest kernel/tools/tests/request/test_passthrough_gates.py kernel/tools/tests/state/test_argocd_wiring.py -q` → must FAIL (gates do not know raw manifests).
- **GREEN** — Implement: the gate and generator changes. Run: same command → must PASS.
- **REFACTOR** — Gate fixture table from EP-05 still green; `task test` and `task catalog:check` green.

**Done when.**
- [ ] Gates 3 and 5 apply to raw manifests.
- [ ] `report-passthrough` reports every passthrough manifest.
- [ ] AppProject allows the raw kinds of that Source only.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none (gate modules are `gate_source.py` and `gate_policy.py` from EP-05; the API group is the first part of each `rawManifests` item, PRD 4.3).

## FT-06-05 — Deletion

Delivers what happens when a Request file is removed: `delete` mode in M1, `orphan` and `block` in M2, and the rule that one commit never deletes files of more than one Source.

### ST-06-05-01 — Removed Request → manifest removed (`delete`); never more than one Source per commit

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0613, TK-0614 |

**Story.** As a team member, I want deleting my Request file to remove the thing I ordered, so that cleanup is also a reviewed PR; and as a platform owner I want a hard limit on how much one commit can delete.

**Acceptance criteria.**
- Given a merged deletion of `requests/team-payments-dev.yaml`, when the render runs, then every manifest whose `opencp.dev/request-path` is that path (in that Source) is removed.
- Given `--dry-run`, when the deletion is checked, then the files that would be removed are printed and nothing is removed.
- Given a change set that would delete files under two Sources, when the render or the commit runs, then it fails and nothing is removed or committed.

#### TK-0613 — Remove manifests of a removed Request in `delete` mode

| Field | Value |
|---|---|
| Parent | ST-06-05-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0604 |
| Refs | K-19, K-16, K-15, R5 |
| Files | `kernel/tools/request/deletion.py`, `kernel/tools/request/render.py`, `kernel/tools/tests/request/test_render_delete.py` |

**Goal.** When the caller says a Request path was deleted, find its manifests under `rendered/<source>/` by annotation and remove them if their mode is `delete`.

**Context.** The merge workflow (ST-08-05-01) passes deleted Request paths (for example a `--deleted <path>` flag; frozen name in `docs/interfaces.md`). The render reads only `rendered/<source>/` (desired state), never `inventory/` (K-15). Each manifest records its mode in `spec.resolved.deletion`. In M1 every Block default is `delete`; a manifest with `orphan` or `block` in M1 is a tool error (exit `2`, "mode not supported until M2") so nothing is removed by accident. Argo CD #2 then prunes the XR (automated prune) and Crossplane deletes the real thing.

**Steps.**
1. Implement `deletion.find_manifests(state_root, source, request_path)` by reading annotations of files under `rendered/<source>/`.
2. Implement `deletion.plan(manifests)` returning the files to remove, or a result for unsupported modes.
3. Apply the plan (or print it with `--dry-run`); no files found → exit 0 with a "nothing to delete" message.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_render_delete.py`. Cases: rendered TeamSpace, then delete its Request path → file removed; `--dry-run` prints the path and keeps the file; unknown path → exit 0, nothing removed; manifest with `deletion: orphan` in M1 → exit 2, file kept; files of another Request in the same Source untouched. Run: `pytest kernel/tools/tests/request/test_render_delete.py -q` → must FAIL (no `deletion` module).
- **GREEN** — Implement: `deletion.py` and the `--deleted` path in `render.py`. Run: `pytest kernel/tools/tests/request/test_render_delete.py -q` → must PASS.
- **REFACTOR** — Reuse the annotation reader for rerender (EP-07); tests stay green.

**Done when.**
- [ ] A removed Request's manifests are removed in `delete` mode.
- [ ] `--dry-run` removes nothing.
- [ ] Unsupported modes in M1 remove nothing and exit `2`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Frozen argument name for deleted Request paths in `docs/interfaces.md`.

#### TK-0614 — Guard: never delete files of more than one Source in one change set

| Field | Value |
|---|---|
| Parent | ST-06-05-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0613 |
| Refs | K-16, K-19, K-21, R5 |
| Files | `kernel/tools/state/guards.py`, `kernel/tools/request/deletion.py`, `kernel/tools/tests/state/test_guards.py` |

**Goal.** A shared guard function refuses any planned change set whose deletions touch `rendered/<a>/` and `rendered/<b>/` for two different Sources; the render calls it before removing files, and `state:commit` calls it before committing (ST-07-01-01).

**Context.** PRD 8.6: "The render never deletes files of more than one Source in one commit." One render invocation already serves one Source, so the guard protects against bugs and against a hand-crafted state root. The guard takes a list of `(op, path)` pairs relative to the state root and returns ok or a gate result (exit `2`, rule `multi-source-delete`: this is our fault, not the user's). Writes across Sources are not restricted by this guard.

**Steps.**
1. Implement `guards.check_single_source_deletes(changes)`; parse the Source name from `rendered/<source>/...`.
2. Call it in `deletion.py` before any file is removed.
3. Expose it for `state:commit` (git porcelain status → `(op, path)` list helper).

**TDD.**
- **RED** — Write: `kernel/tools/tests/state/test_guards.py`. Cases: deletes in one Source → ok; deletes in two Sources → exit 2, rule `multi-source-delete`, both Source names in reason; one delete + writes in another Source → ok; paths outside `rendered/` ignored; parsing a `git status --porcelain` sample with a rename → correct ops. Run: `pytest kernel/tools/tests/state/test_guards.py -q` → must FAIL (no `guards` module).
- **GREEN** — Implement: `guards.py` and the call in `deletion.py`. Run: `pytest kernel/tools/tests/state/test_guards.py -q` → must PASS.
- **REFACTOR** — Keep the porcelain parser small and tested; `task test` green.

**Done when.**
- [ ] The guard refuses multi-Source deletions and removes nothing.
- [ ] The helper is importable by `state:commit`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

### ST-06-05-02 — `orphan` and `block` modes, Policy makes stricter, approvals via `get-approvals`

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B |
| Tasks | TK-0615, TK-0616, TK-0617 |

**Story.** As a platform owner, I want stateful and production things to be kept or protected when their Request is deleted, so that a single merged PR cannot destroy production data without the right approval.

**Acceptance criteria.**
- Given a Block default `delete` and a matching Policy with effect `orphan`, when I render, then `spec.resolved.deletion` is `orphan`; a Policy can never make it weaker.
- Given an `orphan` manifest whose Request is removed, when the render runs, then the manifest is removed (Crossplane keeps the real thing).
- Given a `block` manifest whose Request is removed and no approval from the named Actor group, when the dry-run render runs on the PR, then it fails; with that approval, it passes.

#### TK-0615 — Resolve the deletion mode: Block default, made stricter by Policy

| Field | Value |
|---|---|
| Parent | ST-06-05-02 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0603, ST-03-01-02 |
| Refs | K-19, K-24, K-06, R5 |
| Files | `kernel/tools/request/fill.py`, `kernel/tools/request/deletion.py`, `kernel/tools/tests/request/test_deletion_mode.py` |

**Goal.** `spec.resolved.deletion` = the strictest of the Block's `deletion.default` and the `effect` of every matching Policy, with strictness `delete` < `orphan` < `block`.

**Context.** v1 Policies from ST-03-01-02: `deletion-protection-prod` (effect `block`) and `stateful-prod-orphans` (effect `orphan`). A Policy matches by `appliesTo.kinds` and `appliesTo.targets` (patterns allowed). Policies only tighten; a Policy effect weaker than the Block default is ignored.

**Steps.**
1. Implement `deletion.strictest(modes)`.
2. In `fill.py`, collect matching Policies' deletion effects and set `resolved.deletion`.
3. Add fixture Policies and a prod Target fixture for the tests.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_deletion_mode.py`. Cases: no Policy → Block default; `orphan` Policy on prod → `orphan`; `block` and `orphan` Policies both match → `block`; Block default `block` + `delete` Policy → stays `block`; Policy for another kind → ignored. Run: `pytest kernel/tools/tests/request/test_deletion_mode.py -q` → must FAIL (mode always equals Block default).
- **GREEN** — Implement: `strictest` and the Policy lookup. Run: `pytest kernel/tools/tests/request/test_deletion_mode.py -q` → must PASS.
- **REFACTOR** — Reuse the Policy matcher from gate 5; M1 goldens unchanged.

**Done when.**
- [ ] Mode resolution follows strictest-wins and never weakens.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The exact shape of the Policy `effect` field in the Policy schema (ST-01-02-02), for example `effect: {deletion: block, approvers: Actor/<group>}`.

#### TK-0616 — `orphan` mode on removal

| Field | Value |
|---|---|
| Parent | ST-06-05-02 |
| Milestone | M2 |
| Lane | B |
| Estimate | 1h |
| Depends on | TK-0615, TK-0614 |
| Refs | K-19, K-20, R5 |
| Files | `kernel/tools/request/deletion.py`, `kernel/tools/tests/request/test_render_delete.py`, `tests/golden/render/deletion/` |

**Goal.** Removing a Request whose manifest is `orphan` removes the manifest and reports "orphaned" in the gate output; it no longer exits `2` as in M1.

**Context.** `orphan` keeps the real thing: the Composition uses `managementPolicies` without `Delete` (ST-10-05-01), so when Argo CD #2 prunes the XR the managed resources stay. The status writer marks the Entity `orphaned` (EP-11). The render's job is only to remove the manifest and say so clearly. Three goldens (one per mode) live in `tests/golden/render/deletion/`.

**Steps.**
1. Allow `orphan` in `deletion.plan`; add a report line `orphaned: <kind>/<name>`.
2. Add goldens for the before/after state root for `delete` and `orphan`.

**TDD.**
- **RED** — Write: extend `kernel/tools/tests/request/test_render_delete.py`. Cases: `orphan` manifest removed, exit 0, report line present; golden after-state for `delete` and `orphan`. Run: `pytest kernel/tools/tests/request/test_render_delete.py -q` → must FAIL (M1 code exits 2 for `orphan`).
- **GREEN** — Implement: the `orphan` branch. Run: `pytest kernel/tools/tests/request/test_render_delete.py -q` → must PASS.
- **REFACTOR** — Remove the M1 "not supported" branch for `orphan`; tests stay green.

**Done when.**
- [ ] `orphan` removal works and is reported.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-0617 — `block` mode: require approval through `get-approvals`

| Field | Value |
|---|---|
| Parent | ST-06-05-02 |
| Milestone | M2 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-0616, ST-08-02-01 |
| Refs | K-19, K-09, D-e, D-l, R5 |
| Files | `kernel/tools/request/deletion.py`, `kernel/tools/request/approvals.py`, `kernel/tools/tests/request/test_deletion_block.py`, `kernel/tools/tests/fixtures/git-platform/` |

**Goal.** A deletion of a `block` manifest fails (gate 5, exit `1`) unless the PR has an approval from a member of the Actor group named by the Policy; the check runs in the PR dry-run render and again in the merge render.

**Context.** The merged PR of a deletion is found with `git-platform pr-for-commit` on the merge commit, then approvals come from the `git-platform` port command `get-approvals` (PRD 13.3), adapter `github` from ST-08-02-01, called through `bindings.yaml` `ports.git-platform`. The named group is an Actor (`type: team`) whose `identity.group` is the GitHub team. The caller passes the PR number (`--pr`); the merge workflow passes the PR that produced the merge commit. Offline tests use a fake adapter script returning recorded output from `kernel/tools/tests/fixtures/git-platform/`. Without `--pr` a `block` deletion always fails (rule `deletion-blocked`).

**Steps.**
1. Implement `approvals.approved_by_group(pr, group)` calling the adapter through the port (subprocess, JSON output).
2. In `deletion.plan`, for `block`: approved → remove; else → gate result gate 5, rule `deletion-blocked`, reason names the Actor group.
3. Add the third golden (`block`, approved) to `tests/golden/render/deletion/`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/request/test_deletion_block.py` with a fake adapter. Cases: `block` delete, no approvals → exit 1, rule `deletion-blocked`, file kept; approval by a user not in the group → exit 1; approval by a group member → file removed, exit 0; adapter error → exit 2; no `--pr` → exit 1. Run: `pytest kernel/tools/tests/request/test_deletion_block.py -q` → must FAIL (no `approvals` module).
- **GREEN** — Implement: `approvals.py` and the `block` branch. Run: `pytest kernel/tools/tests/request/test_deletion_block.py -q` → must PASS.
- **REFACTOR** — Remove the M1 "not supported" branch for `block`; all three deletion goldens pass.

**Done when.**
- [ ] `block` deletions need an approval from the named group.
- [ ] Three deletion goldens (one per mode) pass.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The JSON output of `get-approvals` from ST-08-02-01 (does it include team membership, or must the render resolve it); (a refused `block` deletion reports as gate 5, D-ac). On merge runners the `opencp-reader` App needs Pull requests: read and org Members: read to read reviews and team membership (PRD 11.1 is updated for this) `# VERIFY`.
