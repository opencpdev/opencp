# EP-04 — Catalog build

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Turn the hand-written Menu (CUE schemas and catalog YAML) into checked, generated, committed outputs. `task catalog:build` finds and validates every catalog object, fails on broken references, exports OpenAPI from `schema.cue` only, generates structural Crossplane XRDs, and writes the catalog index. `task catalog:check` and `task lint:layers` keep the generated files fresh and the layer rule true. In M2 the build also makes docs, agent tool specs, the merged customer catalog with tier rules, and checks provenance headers.
**Lanes.** B (all code), U (one server dry-run proof)   **Milestones.** M1, M2   **Task range.** TK-0401..TK-0499
**Exit criteria (M1).**
- `task catalog:build` validates every catalog YAML in the repo and in `CUSTOM`, and fails (exit 1) on a broken reference, naming file and field.
- `_generated/openapi/` and `_generated/xrd/` hold `TeamSpace` and `ResourceGroup` outputs that match golden files; building twice gives identical bytes.
- The private AKS control-plane cluster accepts both XRDs with `kubectl apply --dry-run=server`.
- `_generated/catalog-index.yaml` is written in the frozen format (`docs/interfaces.md` item 4).
- `task catalog:check` fails on stale generated files; `task lint:layers` fails on a forbidden import. Both green on `main`.
**Exit criteria (M2).**
- `_generated/docs/`, `_generated/docs/personas/` and `_generated/tool-specs/` generated and golden-tested.
- Merged catalog (core + `custom/` + `custom/vendor/`) written to `custom/_generated/`; weakening an `enforced` Policy fails and names it.
- `K8sCluster` and `Database` XRDs generated and golden-tested.
- Any generated file without a provenance header fails the build.

```
 repo roots + CUSTOM
        |
        v
 [1 discover] -> [2 validate per kind (cue vet)] -> [3 references Kind/name]
        |
        v
 per Capability: schema.cue --(cue def, OpenAPI)--> [4 structural transform] --> [5 XRD]
        |
        v
 [6 catalog index] -> write _generated/ (sorted keys, # GENERATED, unchanged bytes = no write)
        |
        +--> catalog:check  = build into temp dir + byte compare (+ provenance check, M2)
        +--> lint:layers    = import scan of kernel/, capabilities/, blueprints/, policies/
```

Code layout used by every task in this epic (lane B owns all of it):

```
kernel/tools/
├── catalog/            # python package: cli.py, discover.py, validate.py, refs.py, openapi.py,
│                       #   structural.py, xrd.py, index.py, writer.py, check.py, docs.py,
│                       #   toolspecs.py, merge.py, tiers.py, provenance.py
├── layers.py
└── tests/
    ├── catalog/        # pytest files
    ├── fixtures/catalog/   # lane B's own small fixture catalog, schema stub, bad cases
    ├── golden/         # openapi/, xrd/, catalog-index/, docs/, tool-specs/
    └── bats/           # bats tests for task targets
```

Python is run as `PYTHONPATH=kernel/tools python3 -m catalog <command>`. The pytest config from ST-00-02-02 sets `pythonpath = kernel/tools` (# VERIFY in that story's output).

## FT-04-01 — Validate

`catalog:build` finds every catalog object in the repo and in the custom folder, validates each one against its kernel kind, and fails on any reference that points to nothing.

### ST-04-01-01 — `catalog:build` finds every catalog YAML (repo + CUSTOM), validates each against its kind, and fails on broken references naming file and field

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0401, TK-0402, TK-0403, TK-0404 |

**Story.** As a platform engineer, I want every catalog file checked against its kind and every typed reference resolved, so that a broken Menu entry fails the PR instead of failing later in the render or the cluster.

**Acceptance criteria.**
- Given the repo and `CUSTOM=tests/fixtures/custom`, when I run `task catalog:build`, then every object with `apiVersion: catalog.opencp.dev/...` is listed as `Kind/name` and validated, and the task exits 0.
- Given a catalog object with an unknown field, when I run the build, then it exits 1 and prints the file and the field.
- Given a Block whose `spec.implements` is `Capability/does-not-exist`, when I run the build, then it exits 1 and prints the file and `spec.implements`.
- Given a reference pattern with `*` (for example `Target/*-prod-*`), when I run the build, then it is not treated as a broken reference.
- Given Sources `team` and `team-payments`, or a Source `kube`, when I run the build, then it exits 1 with rule `source-name-prefix-overlap` / `source-name-reserved` (PRD 6.1, Q-42).

#### TK-0401 — Discover catalog objects in the repo and the custom folder

| Field | Value |
|---|---|
| Parent | ST-04-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | ST-00-02-02, ST-00-04-02 |
| Refs | K-01, K-03, K-23, R3 |
| Files | `kernel/tools/catalog/__init__.py`, `kernel/tools/catalog/discover.py`, `kernel/tools/tests/catalog/test_discover.py`, `kernel/tools/tests/fixtures/catalog/discover/` |

**Goal.** A function `discover(repo_root, custom_dir)` returns every catalog object found, with its file, document index, `Kind/name`, and layer (`core` or `custom`).

**Context.** Catalog objects are YAML documents whose `apiVersion` starts with `catalog.opencp.dev/` (PRD 4.3). They live in the repo roots `capabilities/`, `plugins/` (only `plugin.yaml`, `blocks/*/block.yaml`, `policies/`), `policies/`, `defaults/`, `blueprints/`, `workflows/`, `agents/`, and in `CUSTOM` (`actors/`, `targets/`, `sources/`, `policies/`, `personas/`). `CUSTOM/bindings.yaml` is not a kind but is returned as a special item so TK-0402 can validate it against `#Bindings`. Files under `_generated/`, `state/`, `tests/`, `install/` and `composition/` are skipped: Helm and go-template files contain `{{` and are not valid YAML. Requests are not catalog objects; they live in overlay repos and are checked by EP-05.

**Steps.**
1. Walk the roots in sorted order; read `*.yaml` and `*.yml`; split multi-document files.
2. Keep documents with a `catalog.opencp.dev/` apiVersion; record `file` (repo-relative or `CUSTOM`-relative with a `custom:` prefix), `doc_index`, `kind`, `metadata.name`, `layer`.
3. A YAML parse error in a scanned file is a content error: collect it with the file name.
4. Two objects with the same `Kind/name` in one layer are a content error naming both files.
5. Return a sorted list (by `Kind/name`, then file) so output order never depends on the file system.

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_discover.py` with fixture tree `kernel/tools/tests/fixtures/catalog/discover/` (a mini repo and a mini custom folder). Cases: finds objects in every root; finds custom objects tagged `custom`; skips `_generated/`, `install/`, `composition/` (each holds a file with `{{` that would break YAML); splits a two-document file; ignores YAML whose apiVersion is not `catalog.opencp.dev/...`; reports a parse error with the file name; reports a duplicate `Kind/name` naming both files; order is stable across two runs. Run: `python3 -m pytest kernel/tools/tests/catalog/test_discover.py -q` → must FAIL (module `catalog.discover` does not exist).
- **GREEN** — Implement: `discover.py` as above, using `yaml.safe_load_all`. Run: `python3 -m pytest kernel/tools/tests/catalog/test_discover.py -q` → must PASS.
- **REFACTOR** — Keep the root list and skip list as module constants; tests stay green.

**Done when.**
- [ ] All discover cases pass offline.
- [ ] Output order is identical across two runs.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The exact list of custom sub-folders matches `docs/interfaces.md` item 1 and `tests/fixtures/custom/` (ST-00-04-02).

#### TK-0402 — Validate each catalog object against its kernel kind with `cue vet`

| Field | Value |
|---|---|
| Parent | ST-04-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | TK-0401, ST-00-03-01 |
| Refs | K-02, K-03, K-05, R3 |
| Files | `kernel/tools/catalog/validate.py`, `kernel/tools/catalog/cuerun.py`, `kernel/tools/tests/catalog/test_validate.py`, `kernel/tools/tests/fixtures/catalog/schema/`, `kernel/tools/tests/fixtures/catalog/validate/` |

**Goal.** Each discovered object is checked against `#<Kind>` in the kernel schema package; `bindings.yaml` against `#Bindings`. Every failure names file, field and the CUE reason.

**Context.** The kernel kinds are written by lane A (`kernel/schema/`). To avoid waiting for lane A, tests use a tiny stub schema package in `kernel/tools/tests/fixtures/catalog/schema/` (closed `#Actor`, `#Target`, `#Bindings`) and the tool takes `--schema-dir` (default `kernel/schema`). The vet command and flags come from spike ST-00-03-01 (archive spike A: `cue vet -c -d '#Thing' ./pkg/ file.yaml`). A small `cuerun.py` wraps every `cue` call: it runs the binary, captures stdout/stderr, and raises `ToolError` when the binary is missing or crashes, so callers can map that to exit code 2.

**Steps.**
1. `cuerun.py`: `run_cue(args, cwd) -> (rc, stdout, stderr)`; `ToolError` on missing binary, timeout, or a signal.
2. `validate.py`: for each object write the single document to a temp file and run `cue vet -c -d '#<Kind>' <schema-dir> <tmpfile>` (# VERIFY flags).
3. Parse CUE error lines into `(field, reason)`; the field is the dotted path at the start of the error line (for example `spec.type`).
4. Unknown `kind` (not one of the 11 kernel kinds) is a content error with rule `unknown-kind`.
5. Return a list of `CatalogError(rule, file, field, reason)`; rules: `schema-invalid`, `unknown-kind`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_validate.py`, fixtures `validate/actor-valid.yaml`, `validate/actor-unknown-field.yaml`, `validate/target-bad-type.yaml`, `validate/unknown-kind.yaml`, `validate/bindings-valid.yaml`, `validate/bindings-bad.yaml`. Cases: valid Actor passes; unknown field fails with `field` set to that field; bad enum fails with `field: spec.type`; unknown kind fails with rule `unknown-kind`; bindings validated against `#Bindings`; a missing `cue` binary (PATH emptied) raises `ToolError`. Run: `python3 -m pytest kernel/tools/tests/catalog/test_validate.py -q` → must FAIL (module `catalog.validate` does not exist).
- **GREEN** — Implement: `cuerun.py` and `validate.py`. Run: `python3 -m pytest kernel/tools/tests/catalog/test_validate.py -q` → must PASS.
- **REFACTOR** — Share the CUE error parser so EP-05 gates can reuse it; tests stay green.

**Done when.**
- [ ] Each fixture behaves as its file name says.
- [ ] `ToolError` is raised (not a content error) when `cue` is missing.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `cue vet` flags and the error line format on the pinned CUE version (ST-00-03-01); whether `cue vet` can read one document from stdin instead of a temp file; CUE exit codes for "validation failed" versus "tool failed".

#### TK-0403 — Check typed references and name the file and field

| Field | Value |
|---|---|
| Parent | ST-04-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0401 |
| Refs | K-04, K-11, D-w, R3 |
| Files | `kernel/tools/catalog/refs.py`, `kernel/tools/tests/catalog/test_refs.py`, `kernel/tools/tests/fixtures/catalog/refs/` |

**Goal.** Every typed reference (`Kind/name`) inside a catalog object points to an object that exists in the discovered set; a broken one fails with file and dotted field path.

**Context.** A reference is a string value that matches `#Ref` (PRD 4.2) and whose `Kind` part is one of the 11 kernel kinds. Only kernel kinds count, so plain strings like `TCP/IP` are never treated as references. Strings containing `*` are patterns (`#RefPattern`) and are skipped. `metadata.owner` is also a reference. Custom objects may reference core objects; core objects may not reference custom objects (the "one-way dependency" rule of archive v5 §13: `custom/` points to upstream, upstream never points back) — report that as rule `ref-core-to-custom`.

**Steps.**
1. Build the set of `Kind/name` from TK-0401's output.
2. Walk every object (dicts and lists) and collect `(path, value)` for reference-shaped strings; paths look like `spec.parts[1].capability`.
3. Report `ref-broken` when the target is missing, `ref-core-to-custom` when a core object points at a custom-only object.
4. Source-name checks across all Sources (PRD 6.1, Q-42): `source-name-prefix-overlap` when one Source name plus `-` is the start of another Source name (for example `team` and `team-payments`); `source-name-reserved` when `<source>-...` could form a reserved namespace (Source name `kube`, `opencp`, `src`, `arc`, `crossplane`, `external`, `cert`, or starting with `kube-`, `opencp-`, `src-`, `arc-` or `argocd`).
5. Sort errors by file, then field.

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_refs.py`, fixtures `refs/good/`, `refs/broken-implements/` (Block → `Capability/does-not-exist`), `refs/broken-owner/` (`metadata.owner: Actor/ghost`), `refs/pattern/` (Policy with `Target/*-prod-*`), `refs/not-a-kind/` (string `TCP/IP`), `refs/core-to-custom/`, `sources/prefix-overlap/` (Sources `team` and `team-payments`), `sources/reserved/` (Source `kube`), `sources/reserved-prefixed/` (Source `src-team`). Cases: good passes; broken implements fails with `field: spec.implements`; broken owner fails with `field: metadata.owner`; pattern skipped; non-kind string skipped; list path shown with index; core-to-custom fails; prefix-overlap fails with rule `source-name-prefix-overlap` on both Source files; reserved and reserved-prefixed each fail with rule `source-name-reserved`; Sources `team-payments` and `team-billing` pass. Run: `python3 -m pytest kernel/tools/tests/catalog/test_refs.py -q` → must FAIL (module `catalog.refs` does not exist).
- **GREEN** — Implement: `refs.py`. Run: `python3 -m pytest kernel/tools/tests/catalog/test_refs.py -q` → must PASS.
- **REFACTOR** — Read the kernel kind list from one constant shared with `validate.py`; tests stay green.

**Done when.**
- [ ] Each fixture behaves as named; errors name file and dotted field.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The `#Ref` regex in `kernel/schema/` (ST-01-01-01) matches the one used here; copy it, do not guess.

#### TK-0404 — Wire `task catalog:build` (validate stage) and run it on the real catalog

| Field | Value |
|---|---|
| Parent | ST-04-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 1.5h |
| Depends on | TK-0402, TK-0403, ST-01-02-01, ST-01-02-02, ST-01-02-03, ST-01-03-02 |
| Refs | K-05, K-25, R3 |
| Files | `kernel/tools/catalog/cli.py`, `kernel/tools/catalog/__main__.py`, `Taskfile.yml` (body of `catalog:build` only), `kernel/tools/tests/bats/catalog-build.bats` |

**Goal.** `task catalog:build CUSTOM=<dir>` runs discover, validate and references on the real repo, prints one line per error, and exits 0, 1 or 2.

**Context.** The target name is frozen (PRD 13.4); ST-00-02-02 left a stub that exits 2. Exit codes follow PRD 8.2: `0` clean, `1` content error (user's fault), `2` tool error (our fault). Error line: `catalog: <rule> <file> <field>: <reason>`; `--json` prints a JSON list of `{rule, file, field, reason}`. This stage only validates; generation is added by TK-0413.

**Steps.**
1. `cli.py build --repo-root . --custom <dir> [--schema-dir kernel/schema] [--json]`.
2. Run discover → validate → refs; collect errors; print sorted; exit 1 if any, 2 on `ToolError`.
3. Replace the stub body of `catalog:build` in `Taskfile.yml` with the call, passing `CUSTOM` (default `custom`).
4. Run on the real repo with `CUSTOM=tests/fixtures/custom`; fix nothing in other lanes' files — report problems to the owning lane.

**TDD.**
- **RED** — Write: `kernel/tools/tests/bats/catalog-build.bats`. Cases: `task catalog:build CUSTOM=tests/fixtures/custom` exits 0; with `CUSTOM=kernel/tools/tests/fixtures/catalog/refs/broken-implements` exits 1 and output contains `spec.implements`; with `PATH` lacking `cue` exits 2. Run: `bats kernel/tools/tests/bats/catalog-build.bats` → must FAIL (stub exits 2 for every case).
- **GREEN** — Implement: `cli.py`, `__main__.py`, Taskfile body. Run: `bats kernel/tools/tests/bats/catalog-build.bats` → must PASS.
- **REFACTOR** — Keep the CLI thin; logic stays in the modules; tests stay green.

**Done when.**
- [ ] The three bats cases pass.
- [ ] `task catalog:build CUSTOM=tests/fixtures/custom` exits 0 on `main` with lane A's kinds merged.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The exact `task` argument names (`CUSTOM`, others) frozen in `docs/interfaces.md` item 2; whether `task` passes the exit code of the inner command through unchanged.

## FT-04-02 — OpenAPI and XRD

For every Capability, OpenAPI is exported from `schema.cue` only, then turned into a structural Crossplane v2 XRD with `scope: Namespaced`.

### ST-04-02-01 — OpenAPI exported from `schema.cue` only, per Capability

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0405, TK-0406 |

**Story.** As a catalog builder, I want OpenAPI generated from each Capability's `schema.cue` alone, so that shape rules reach editors and the API server while cross-field rules in `rules.cue` stay out.

**Acceptance criteria.**
- Given a Capability folder with `schema.cue` and `rules.cue`, when the build exports OpenAPI, then only `schema.cue` constraints appear in `_generated/openapi/<capability>.yaml`.
- Given the `TeamSpace` and `ResourceGroup` contracts, when the build runs, then the OpenAPI files match the golden files byte for byte, and a second run changes nothing.

#### TK-0405 — Export OpenAPI per Capability from `schema.cue` only

| Field | Value |
|---|---|
| Parent | ST-04-02-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0401, TK-0402, ST-00-03-01 |
| Refs | K-05, K-06, R3 |
| Files | `kernel/tools/catalog/openapi.py`, `kernel/tools/tests/catalog/test_openapi.py`, `kernel/tools/tests/fixtures/catalog/capabilities/widget/`, `kernel/tools/tests/golden/openapi/widget.yaml` |

**Goal.** `export_openapi(capability)` returns a normalized OpenAPI document for the Capability's request definition, built from `schema.cue` only.

**Context.** The archive spike B command is `cue def <pkg>/schema.cue --out openapi+yaml` (# VERIFY). Passing only the file keeps `rules.cue` out (PRD 5, K-06). The Capability object (`capability.yaml`) tells which definition is the request (for example `#TeamSpace`); read the field name from the `Capability` kind (ST-01-02-02). The unit test uses a self-contained fixture Capability `widget` (no imports) with a default, an enum, an open struct `{...}`, a map `[string]: string`, a bounded int and a regex, plus a `rules.cue` constraint that must NOT appear in the output. Normalize: sort keys, drop CUE-specific info fields that change between runs, and prefix `# GENERATED`.

**Steps.**
1. Locate `schema.cue` next to `capability.yaml`; fail with rule `capability-no-schema` if missing.
2. Run the export via `cuerun.py`; parse YAML.
3. Pick the request definition's schema; keep `components.schemas` so TK-0408 can inline `$ref`.
4. Normalize (sorted keys, stable dump, `# GENERATED` header).

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_openapi.py` and golden `kernel/tools/tests/golden/openapi/widget.yaml` (hand-checked). Cases: output equals golden; the `rules.cue` constraint is absent; default, enum, bounds and pattern are present; two runs give identical bytes; missing `schema.cue` gives `capability-no-schema`. Run: `python3 -m pytest kernel/tools/tests/catalog/test_openapi.py -q` → must FAIL (module `catalog.openapi` does not exist).
- **GREEN** — Implement: `openapi.py`. Run: `python3 -m pytest kernel/tools/tests/catalog/test_openapi.py -q` → must PASS.
- **REFACTOR** — Move the stable YAML dumper into `writer.py` for all generators; golden unchanged.

**Done when.**
- [ ] Golden test passes; `rules.cue` content provably absent.
- [ ] Two runs identical.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The exact `cue def` OpenAPI flags; how the export names definitions (with or without `#`); how defaults, `{...}` and `[string]: string` appear; whether imported definitions are inlined or emitted as `$ref` (spike ST-00-03-01); the `Capability` field that names the request definition.

#### TK-0406 — Golden OpenAPI for the `TeamSpace` and `ResourceGroup` contracts

| Field | Value |
|---|---|
| Parent | ST-04-02-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 1.5h |
| Depends on | TK-0405, ST-02-01-01, ST-02-02-01 |
| Refs | D-s, K-05, R2, R3 |
| Files | `kernel/tools/tests/catalog/test_openapi_contracts.py`, `kernel/tools/tests/golden/openapi/teamspace.yaml`, `kernel/tools/tests/golden/openapi/resourcegroup.yaml` |

**Goal.** The real demo contracts export cleanly, including the kernel `#RequestSpec` they embed, and match reviewed golden files.

**Context.** The contracts live in `capabilities/tenancy/teamspace/` and `capabilities/cloud/resourcegroup/` (lane A). They import the kernel package, so this is the first real test of imports through `cue def`. Golden content must show `tenancy.opencp.dev/v1alpha1` and `cloud.opencp.dev/v1alpha1` (D-s), the `TeamSpace` defaults (`cpu "4"`, `memory "8Gi"`, `pods 20`, `access edit`) and the `ResourceGroup` tag fields and `lock` default `false` (PRD 6.1, 6.2).

**Steps.**
1. Run TK-0405's export on both contracts; review the output by hand against PRD 6.1/6.2.
2. Commit the reviewed output as golden files.
3. Add a test that `rules.cue` of each contract contributes nothing (compare export of `schema.cue` vs. a deliberately broken `rules.cue` copy in a temp dir — output must not change).

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_openapi_contracts.py` pointing at the two goldens (initially empty files). Cases: TeamSpace output equals golden; ResourceGroup output equals golden; breaking `rules.cue` in a temp copy does not change the output. Run: `python3 -m pytest kernel/tools/tests/catalog/test_openapi_contracts.py -q` → must FAIL (goldens empty).
- **GREEN** — Implement: fill the goldens from reviewed output; fix `openapi.py` if imports break it. Run: `python3 -m pytest kernel/tools/tests/catalog/test_openapi_contracts.py -q` → must PASS.
- **REFACTOR** — None beyond tidy; goldens change only on purpose.

**Done when.**
- [ ] Both goldens reviewed against PRD 6.1 and 6.2 and committed.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Capability folder names and `metadata.name` values (`teamspace`, `resourcegroup`) as written in ST-02-01-01 and ST-02-02-01; the output file name uses the Capability `metadata.name`.

### ST-04-02-02 — Structural XRDs generated (inline refs, merged allOf, defaults, status from outputs); server dry-run accepts them

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B, U |
| Tasks | TK-0407, TK-0408, TK-0409, TK-0410, TK-0411 |

**Story.** As a platform engineer, I want a Crossplane XRD generated from each Capability's OpenAPI, so that a rendered final manifest is a real, validated Kubernetes resource without anyone hand-writing an XRD.

**Acceptance criteria.**
- Given an OpenAPI schema with `$ref`, `allOf`, defaults and open objects, when the XRD is generated, then the schema has no `$ref`, no `allOf`, keeps every `default`, and marks open objects with `x-kubernetes-preserve-unknown-fields: true`.
- Given a Capability with `outputs`, when the XRD is generated, then `status` holds one property per output.
- Given `TeamSpace` and `ResourceGroup`, when the build runs twice, then `_generated/xrd/` matches the golden files and does not change.
- Given the private control-plane cluster with Crossplane installed, when lane U runs `kubectl apply --dry-run=server -f _generated/xrd/`, then both XRDs are accepted and a known-bad XRD is rejected.

#### TK-0407 — Write a structural-schema checker

| Field | Value |
|---|---|
| Parent | ST-04-02-02 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | ST-00-02-02 |
| Refs | K-05, R3 |
| Files | `kernel/tools/catalog/structural.py`, `kernel/tools/tests/catalog/test_structural.py` |

**Goal.** `check_structural(schema) -> list[str]` returns every place where a schema breaks the Kubernetes structural-schema rules, so the build can refuse a bad XRD offline before any cluster sees it.

**Context.** Kubernetes requires CRD (and so XRD) schemas to be structural. The rules this checker enforces (each needs `# VERIFY` against the Kubernetes CRD docs for the cluster's version): no `$ref`; every node has a non-empty `type` unless it sets `x-kubernetes-preserve-unknown-fields: true` or `x-kubernetes-int-or-string: true`; inside `allOf`, `anyOf`, `oneOf`, `not` there is no `type`, `default`, `additionalProperties`, `description`, `nullable` or `x-kubernetes-*`; `properties` and `additionalProperties` are not both set on one node; every `default` value matches its node's type. Paths in messages look like `spec.quota.pods`.

**Steps.**
1. Recursive walk carrying the dotted path.
2. One small function per rule; collect messages.
3. Return a sorted list; empty means structural.

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_structural.py`. Cases: a clean schema passes; `$ref` flagged; missing `type` flagged; missing `type` allowed with preserve-unknown; `type` inside `oneOf` flagged; `properties` + `additionalProperties` flagged; `default: "x"` on an `integer` node flagged; message carries the dotted path. Run: `python3 -m pytest kernel/tools/tests/catalog/test_structural.py -q` → must FAIL (module `catalog.structural` does not exist).
- **GREEN** — Implement: `structural.py`. Run: `python3 -m pytest kernel/tools/tests/catalog/test_structural.py -q` → must PASS.
- **REFACTOR** — Keep rule functions independent and named after the rule; tests stay green.

**Done when.**
- [ ] Every rule has a passing and a failing case.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The full structural-schema rule list for the Kubernetes version of the AKS cluster (ST-09-01-01); TK-0411's server dry-run is the final proof.

#### TK-0408 — Transform exported OpenAPI into a structural schema

| Field | Value |
|---|---|
| Parent | ST-04-02-02 |
| Milestone | M1 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-0405, TK-0407 |
| Refs | K-05, R3 |
| Files | `kernel/tools/catalog/xrd_schema.py`, `kernel/tools/tests/catalog/test_xrd_schema.py`, `kernel/tools/tests/fixtures/catalog/openapi-fragments/` |

**Goal.** `to_structural(openapi_doc, definition) -> schema` produces a schema that `check_structural` accepts, while keeping every constraint and default the CUE export expressed.

**Context.** Transform rules (from the archive B2 task, adapted): inline every `$ref` from `components.schemas` (fail with rule `xrd-ref-cycle` on a cycle); merge every `allOf` into one node (union of `properties`, union of `required`, intersect bounds; conflicting `type` → rule `xrd-allof-conflict`); collapse a `oneOf`/`anyOf` whose branches are only `enum` or same-`type` nodes into one node with a merged `enum` (for example `*"edit" | "view" | "admin"` → `enum` + `default`, and `*"4" | string` → `type: string`, `default: "4"`); keep `default`; drop a field that has a default from its parent's `required` list; mark open objects (`{...}`, or known properties plus `...` like `ResourceGroup.spec.tags`) with `x-kubernetes-preserve-unknown-fields: true`; map `[string]: string` to `additionalProperties: {type: string}`. Any other `oneOf`/`anyOf`/`not` that cannot be collapsed fails with rule `xrd-not-structural` naming the path — never silently dropped.

**Steps.**
1. `$ref` inliner with cycle detection.
2. `allOf` merger.
3. Disjunction collapser.
4. Default and `required` handling; open-object marking; map handling.
5. Run `check_structural` on the result; raise if not empty.

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_xrd_schema.py` with fragments in `openapi-fragments/` (`ref.yaml`, `ref-cycle.yaml`, `allof.yaml`, `allof-conflict.yaml`, `enum-default.yaml`, `string-default-disjunction.yaml`, `open-struct.yaml`, `open-with-known.yaml`, `string-map.yaml`, `uncollapsible-oneof.yaml`). Cases: each fragment gives the expected output dict, and every output passes `check_structural`; cycle, conflict and uncollapsible cases raise with the named rule and path; a defaulted field is removed from `required`. Run: `python3 -m pytest kernel/tools/tests/catalog/test_xrd_schema.py -q` → must FAIL (module `catalog.xrd_schema` does not exist).
- **GREEN** — Implement: `xrd_schema.py`. Run: `python3 -m pytest kernel/tools/tests/catalog/test_xrd_schema.py -q` → must PASS.
- **REFACTOR** — One function per transform step, applied in a fixed order; tests stay green.

**Done when.**
- [ ] Every fragment case passes; no output contains `$ref` or `allOf`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** How the pinned CUE version actually encodes disjunctions with defaults and closed/open structs in OpenAPI (spike ST-00-03-01); adjust fragments to real CUE output, not guesses. Whether `!=""` exports as `minLength: 1` or as `not: {enum: [""]}` and how to keep it structural.

#### TK-0409 — Assemble a Crossplane v2 XRD from a Capability

| Field | Value |
|---|---|
| Parent | ST-04-02-02 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | TK-0401, TK-0408, ST-00-03-02 |
| Refs | D-s, D-w, K-05, K-17, K-27, K-28, R3 |
| Files | `kernel/tools/catalog/xrd.py`, `kernel/tools/tests/catalog/test_xrd.py`, `kernel/tools/tests/golden/xrd/widget.yaml`, `kernel/tools/tests/fixtures/catalog/capabilities/widget/` |

**Goal.** `build_xrd(capability, blocks, openapi_doc) -> dict` returns one complete `CompositeResourceDefinition` for a Capability.

**Context.** Shape (archive v5 8.7, adapted): `apiVersion: apiextensions.crossplane.io/v2` (# VERIFY on the pinned Crossplane version, answered by spike ST-00-03-02); `kind: CompositeResourceDefinition`; `metadata.name: <plural>.<group>`; `spec.scope: Namespaced` (Requests live in `src-<source>`, D-w); `spec.group` and version from the Capability's request `apiVersion` (for example `tenancy.opencp.dev` / `v1alpha1`); `spec.names.kind` = request kind, `spec.names.plural` = lowercase kind + `s` (`teamspaces`, `resourcegroups`); one version with `served: true`, `referenceable: true`, `schema.openAPIV3Schema` = `type: object` with `properties.spec` (from TK-0408, including `spec.resolved`, which the render fills) and `properties.status`. `apiVersion`, `kind` and `metadata` are not in the schema; the API server owns them. `status` is built from the Capability's `outputs`: `status.outputs.<name>: {type: string}` unless the output declares a type. `spec.defaultCompositionRef.name` is set when exactly one Block `implements` the Capability (K-28); none → omitted; more than one → rule `xrd-default-ambiguous` naming the Blocks. No claim names (namespaced XRs in Crossplane v2 have no claims). The output starts with `# GENERATED`.

**Steps.**
1. Derive group, version, kind, plural; fail with `xrd-bad-apiversion` if the request apiVersion is not `<group>/<version>`.
2. Build `spec` schema via TK-0408 and `status` from `outputs`.
3. Find implementing Blocks from discovered objects; set `defaultCompositionRef`.
4. Dump with sorted keys through `writer.py`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_xrd.py` and golden `kernel/tools/tests/golden/xrd/widget.yaml`; add `outputs` and one fixture Block to the `widget` fixture. Cases: output equals golden; scope is `Namespaced`; no `apiVersion`/`kind`/`metadata` under `openAPIV3Schema.properties`; `status.outputs` lists every output; zero Blocks → no `defaultCompositionRef`; two Blocks → `xrd-default-ambiguous`; whole schema passes `check_structural`; two runs identical. Run: `python3 -m pytest kernel/tools/tests/catalog/test_xrd.py -q` → must FAIL (module `catalog.xrd` does not exist).
- **GREEN** — Implement: `xrd.py`. Run: `python3 -m pytest kernel/tools/tests/catalog/test_xrd.py -q` → must PASS.
- **REFACTOR** — Keep naming rules (plural, metadata.name) in small pure functions; golden unchanged.

**Done when.**
- [ ] Golden test passes; all listed cases pass offline.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `apiextensions.crossplane.io/v2` and its field names (`scope`, `defaultCompositionRef`) on the pinned Crossplane version; whether Crossplane v2 reserves `spec.crossplane` (our schema must not define it) and adds its own status fields; (the Composition name is `opencp-<block>`, D-ad, and the XRD's default Composition is its single Block's); the type of entries in the Capability `outputs` field (ST-01-02-02).

#### TK-0410 — Generate and golden-test the `TeamSpace` and `ResourceGroup` XRDs

| Field | Value |
|---|---|
| Parent | ST-04-02-02 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0406, TK-0409 |
| Refs | D-g, D-s, K-05, R2, R3 |
| Files | `kernel/tools/tests/catalog/test_xrd_contracts.py`, `kernel/tools/tests/golden/xrd/teamspace.yaml`, `kernel/tools/tests/golden/xrd/resourcegroup.yaml`, `_generated/xrd/teamspace.yaml`, `_generated/xrd/resourcegroup.yaml`, `_generated/openapi/teamspace.yaml`, `_generated/openapi/resourcegroup.yaml` |

**Goal.** The two demo XRDs exist in `_generated/xrd/`, match reviewed goldens, and are ready for lane U's dry-run and for EP-10's live Compositions.

**Context.** Expected names: `teamspaces.tenancy.opencp.dev` and `resourcegroups.cloud.opencp.dev`. `ResourceGroup.spec.tags` is an open object with three required string keys → known properties plus `x-kubernetes-preserve-unknown-fields: true`. `TeamSpace.spec.labels` → `additionalProperties: {type: string}`. `spec.extensions` → preserve-unknown. Status: `TeamSpace` outputs `namespace`, `quotaName`; `ResourceGroup` outputs `id`, `name`, `location` (PRD 6.1, 6.2). If the demo Blocks (ST-10-01-01, ST-10-02-01) are not merged yet, `defaultCompositionRef` is absent and appears in a later regenerate; `catalog:check` will flag that drift.

**Steps.**
1. Generate both XRDs with a temporary script call (`python3 -m catalog build` is wired in TK-0413).
2. Review by hand against PRD 6.1/6.2; commit as goldens and as `_generated/` copies.
3. Test: generated equals golden; structural; build twice identical.

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_xrd_contracts.py` with empty goldens. Cases: TeamSpace XRD equals golden; ResourceGroup XRD equals golden; both pass `check_structural`; second build identical; `metadata.name` values as above; `status.outputs` property names as above. Run: `python3 -m pytest kernel/tools/tests/catalog/test_xrd_contracts.py -q` → must FAIL (goldens empty).
- **GREEN** — Implement: fill goldens from reviewed output; fix transform bugs the real contracts expose (add a fragment test in TK-0408's file for each fix). Run: `python3 -m pytest kernel/tools/tests/catalog/test_xrd_contracts.py -q` → must PASS.
- **REFACTOR** — None beyond tidy; goldens change only on purpose.

**Done when.**
- [ ] Both XRDs committed in `_generated/xrd/` and as goldens.
- [ ] Lane U notified that TK-0411 can run.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Same as TK-0409; plus whether the API server accepts the `quota.cpu`/`quota.memory` defaults as plain strings (the quantity pattern is in `schema.cue`, so it is exported as an OpenAPI `pattern` and checked at gate 1).

#### TK-0411 — Prove the API server accepts the generated XRDs (server dry-run)

| Field | Value |
|---|---|
| Parent | ST-04-02-02 |
| Milestone | M1 |
| Lane | U |
| Estimate | 1.5h |
| Depends on | TK-0410, ST-09-01-02, ST-09-03-02 |
| Refs | K-05, K-27, R3 |
| Files | `tests/e2e/xrd-dry-run.bats`, `tests/e2e/fixtures/xrd-bad-ref.yaml` |

**Goal.** A check script shows that the private AKS control-plane cluster, with the pinned Crossplane, accepts both generated XRDs on server dry-run and rejects a non-structural one.

**Context.** The cluster is private; use the operator access path from ST-09-01-02 (`az aks command invoke` or the jump host). `--dry-run=server` runs admission and validation without storing anything. The negative case (`xrd-bad-ref.yaml`, an XRD whose schema contains a `$ref`) proves the dry-run really validates. Write the answers (accepted apiVersion, any server warnings) to `docs/decisions.md` (PRD 13.2).

**Steps.**
1. Write `tests/e2e/xrd-dry-run.bats`: for each file in `_generated/xrd/`, `kubectl apply --dry-run=server -f <file>` must succeed; `tests/e2e/fixtures/xrd-bad-ref.yaml` must fail.
2. Run it from the operator access path against the cluster.
3. Record the result and any warnings in `docs/decisions.md`; send any schema problem back to lane B as a bug in `build-docs/backlogs.md`.

**TDD.**
- **RED** — Write: `tests/e2e/xrd-dry-run.bats` with cases "teamspace XRD accepted", "resourcegroup XRD accepted", "bad-ref XRD rejected". Run before TK-0410 is merged to your checkout (or before Crossplane CRDs exist): `bats tests/e2e/xrd-dry-run.bats` → must FAIL (XRD files missing, or `CompositeResourceDefinition` kind unknown to the server).
- **GREEN** — Implement: nothing in code; pull `main` with TK-0410 merged and Crossplane wave 1 healthy. Run: `bats tests/e2e/xrd-dry-run.bats` → must PASS.
- **REFACTOR** — Make the script loop over every file in `_generated/xrd/` so M2 XRDs are covered without edits.

**Done when.**
- [ ] Both XRDs accepted on server dry-run; bad-ref XRD rejected.
- [ ] Answers written to `docs/decisions.md`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `kubectl apply --dry-run=server` behaviour through `az aks command invoke` (file upload with `--file`); the XRD apiVersion the pinned Crossplane serves.

## FT-04-03 — Index

The catalog index is the one file that people, agents, gates and Argo CD wiring read to find what can be ordered.

### ST-04-03-01 — `_generated/catalog-index.yaml` in the frozen format

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0412, TK-0413 |

**Story.** As a gate, render step or agent, I want one generated index of Capabilities, Blocks, Blueprints, Policies and ports, so that I can find a kind's package and its Blocks without walking the repo.

**Acceptance criteria.**
- Given the fixture catalog, when the index is generated, then it equals the golden index in the frozen format (`docs/interfaces.md` item 4).
- Given the real repo, when `task catalog:build` runs, then `_generated/catalog-index.yaml`, `_generated/openapi/` and `_generated/xrd/` are written with `# GENERATED` headers, and an unchanged build writes nothing.

#### TK-0412 — Generate the catalog index

| Field | Value |
|---|---|
| Parent | ST-04-03-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0401, ST-00-04-01 |
| Refs | K-01, K-07, K-09, K-22, R3 |
| Files | `kernel/tools/catalog/index.py`, `kernel/tools/tests/catalog/test_index.py`, `kernel/tools/tests/golden/catalog-index/fixture-catalog.yaml` |

**Goal.** `build_index(objects, ports) -> dict` produces the catalog index exactly in the frozen format.

**Context.** The format is frozen in `docs/interfaces.md` item 4 (ST-00-04-01). The archive sketch has: `capabilities.<name>: {kind, apiVersion, package, visibleTo, blocks: [{name, plugin, provisioner, supports, deletionDefault}]}`, `blueprints.<name>: {kind, apiVersion, package}`, `policies: [{name, tier, engine, kinds, targets}]`, `ports.<port>: {adapters: [...]}`. Follow `docs/interfaces.md`, not the sketch, where they differ. `package` is the repo-relative folder of the Capability. `ports` comes from `kernel/ports/` (ST-01-03-01) and each Plugin's `provides.adapters`. Lists are sorted by name; maps have sorted keys. EP-05 gates use `capabilities.*.kind` → `package` to find `schema.cue`.

**Steps.**
1. Group discovered objects by kind; join Blocks to Capabilities by `spec.implements`; find each Block's plugin by folder.
2. Read port names from `kernel/ports/` (test uses a fixture list).
3. Build the dict; dump via `writer.py`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_index.py` and golden `fixture-catalog.yaml`, using `tests/fixtures/` (ST-00-04-02) plus lane B fixtures. Cases: golden match with two Capabilities, two Blocks, the demo Policies and ports; a Block without a matching Capability is excluded and reported (TK-0403 already fails it); output identical on two runs. Run: `python3 -m pytest kernel/tools/tests/catalog/test_index.py -q` → must FAIL (module `catalog.index` does not exist).
- **GREEN** — Implement: `index.py`. Run: `python3 -m pytest kernel/tools/tests/catalog/test_index.py -q` → must PASS.
- **REFACTOR** — Keep field mapping in one table; golden unchanged.

**Done when.**
- [ ] Golden index matches `docs/interfaces.md` item 4 field for field.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Every field name in the frozen index format; how the Block `supports` field is spelled in the `Block` kind (ST-01-02-02).

#### TK-0413 — Write all generated outputs from `task catalog:build`

| Field | Value |
|---|---|
| Parent | ST-04-03-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0404, TK-0410, TK-0412 |
| Refs | K-05, K-14, K-25, R3 |
| Files | `kernel/tools/catalog/writer.py`, `kernel/tools/catalog/cli.py`, `kernel/tools/tests/catalog/test_writer.py`, `kernel/tools/tests/bats/catalog-build.bats`, `_generated/catalog-index.yaml`, `_generated/openapi/`, `_generated/xrd/` |

**Goal.** `task catalog:build` validates, then writes OpenAPI, XRDs and the index into an output folder (default `_generated/`), deterministically.

**Context.** Generated output rules (PRD 5, 13.2): every file starts with the PRD 5 provenance header (`# GENERATED by task catalog:build from <source>`; JSON `"$comment": "GENERATED by ..."`); sorted keys; no timestamps; unchanged bytes → file not rewritten; files for a Capability that no longer exists are removed from the output folder (only files the build owns, tracked by sub-folder). Generation runs only when validation is clean. `--out <dir>` lets `catalog:check` build into a temp folder (TK-0414).

**Steps.**
1. `writer.py`: `write_tree(files: dict[path, bytes], out_dir)` writes changed files, deletes stale owned files, returns the change list.
2. `cli.py build`: after validation, run OpenAPI → XRD → index for every Capability; call `write_tree`.
3. Run on the real repo; commit `_generated/`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_writer.py` (unchanged file keeps its mtime; changed file rewritten; stale owned file removed; foreign file in the folder left alone) and new cases in `catalog-build.bats` (`task catalog:build` creates `_generated/catalog-index.yaml` in a temp repo copy; every generated file starts with `# GENERATED`; a second run reports zero changes). Run: `python3 -m pytest kernel/tools/tests/catalog/test_writer.py -q && bats kernel/tools/tests/bats/catalog-build.bats` → must FAIL (no writer, build writes nothing).
- **GREEN** — Implement: `writer.py`, CLI wiring. Run: `python3 -m pytest kernel/tools/tests/catalog/test_writer.py -q && bats kernel/tools/tests/bats/catalog-build.bats` → must PASS.
- **REFACTOR** — Single place for the header text; tests stay green.

**Done when.**
- [ ] `_generated/` committed on `main` and reproducible with `task catalog:build`.
- [ ] Second run changes no file.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

## FT-04-04 — Checks

Two CI checks keep the build honest: generated files must be fresh, and the layer rule must hold.

### ST-04-04-01 — `catalog:check` drift check fails on stale generated files

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0414 |

**Story.** As a reviewer, I want CI to fail when someone changes a schema without regenerating, so that committed OpenAPI, XRDs and the index always match the CUE source.

**Acceptance criteria.**
- Given a clean repo, when `task catalog:check` runs, then it exits 0.
- Given a default changed in a `schema.cue` without rebuilding, when `task catalog:check` runs, then it exits 1 and lists the stale file.
- Given a hand-edited or extra file in `_generated/`, when the check runs, then it exits 1 naming it.

#### TK-0414 — Implement `task catalog:check` (rebuild into temp and compare)

| Field | Value |
|---|---|
| Parent | ST-04-04-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0413 |
| Refs | K-05, K-25, R3 |
| Files | `kernel/tools/catalog/check.py`, `kernel/tools/catalog/cli.py`, `Taskfile.yml` (body of `catalog:check` only), `kernel/tools/tests/catalog/test_check.py`, `kernel/tools/tests/bats/catalog-check.bats` |

**Goal.** `task catalog:check` builds into a temp folder and fails on any byte difference with the committed `_generated/` (and `CUSTOM/_generated/` once TK-0419 exists).

**Context.** PRD 5: "`task catalog:check` rebuilds into a temp folder and fails on any difference". Report three lists: changed, missing (should exist, not committed), extra (committed, should not exist). Exit 1 on any difference, 2 on tool error. It must never write into the repo. The bats test copies a mini repo into `$BATS_TEST_TMPDIR` so it can change a default safely.

**Steps.**
1. `check.py`: build with `--out <tmpdir>`; compare trees byte for byte; produce the three lists.
2. CLI `check` command; Taskfile body for `catalog:check` passing `CUSTOM`.
3. Print `stale: <path>` lines and a one-line fix hint `run: task catalog:build`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_check.py` (identical trees → no diff; changed, missing, extra each detected) and `kernel/tools/tests/bats/catalog-check.bats` (clean mini repo exits 0; change the `widget` default without rebuild → exits 1 and prints `_generated/xrd/widget.yaml`; add `_generated/xrd/extra.yaml` → exits 1; repo files unchanged after the check). Run: `python3 -m pytest kernel/tools/tests/catalog/test_check.py -q && bats kernel/tools/tests/bats/catalog-check.bats` → must FAIL (stub target exits 2).
- **GREEN** — Implement: `check.py`, CLI, Taskfile body. Run: `python3 -m pytest kernel/tools/tests/catalog/test_check.py -q && bats kernel/tools/tests/bats/catalog-check.bats` → must PASS.
- **REFACTOR** — Reuse `write_tree` logic for the comparison set; tests stay green.

**Done when.**
- [ ] All cases pass; `task catalog:check` green on `main` in CI (ST-00-02-03 job).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

### ST-04-04-02 — `lint:layers` fails when a contract/kernel/global policy imports a non-core module

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0415 |

**Story.** As the kernel owner, I want CI to reject tool imports in kernel, contracts, Blueprints and global Policies, so that the model stays tool-free and Blocks stay the only place that names a tool.

**Acceptance criteria.**
- Given `.cue` files under `kernel/`, `capabilities/`, `blueprints/`, `policies/` that import only CUE standard library packages or `opencp.dev/core/...`, when `task lint:layers` runs, then it exits 0.
- Given a fixture contract that imports `opencp.dev/imports/x`, when the lint runs, then it exits 1 naming file, line and import.
- Given `plugins/*/blocks/` importing a tool module, when the lint runs, then it is allowed.

#### TK-0415 — Implement `layers.py` and `task lint:layers`

| Field | Value |
|---|---|
| Parent | ST-04-04-02 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | ST-00-02-02 |
| Refs | K-02, K-12, K-25, R3 |
| Files | `kernel/tools/layers.py`, `Taskfile.yml` (body of `lint:layers` only), `kernel/tools/tests/test_layers.py`, `kernel/tools/tests/fixtures/layers/`, `kernel/tools/tests/bats/lint-layers.bats` |

**Goal.** A fast offline check that every `.cue` file in the protected folders imports only the CUE standard library or the core module.

**Context.** K-12 and PRD 13.2: no tool imports under `kernel/`, `capabilities/`, `blueprints/`, `policies/` (top-level global policies only; `plugins/*/policies/` are tool rules and allowed). Allowed import paths: standard library (first path element has no dot, for example `strings`, `list`, `encoding/yaml`) and anything starting with `opencp.dev/core` (module `opencp.dev/core@v0`, D-s). Imports are parsed from source: single `import "x"`, aliased `import y "x"`, and grouped `import ( ... )` blocks; comments ignored. Version suffixes like `@v0` are stripped before matching.

**Steps.**
1. Parse imports with a small tokenizer that skips `//` comments and string contents.
2. Walk the protected folders (and `--root` for tests); check each import.
3. Print `layers: <file>:<line> imports <path> (not allowed in <folder>)`; exit 1 on any violation.
4. Replace the stub body of `lint:layers` in `Taskfile.yml`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_layers.py` with fixtures `layers/ok/` (std lib + `opencp.dev/core/kernel/schema`), `layers/bad-single/`, `layers/bad-grouped/`, `layers/bad-aliased/` (each importing `opencp.dev/imports/x`), `layers/commented/` (a commented-out tool import), `layers/plugin-block-ok/`; and `kernel/tools/tests/bats/lint-layers.bats` (`task lint:layers` exits 0 on the repo; exits 1 with `--root kernel/tools/tests/fixtures/layers/bad-single`). Run: `python3 -m pytest kernel/tools/tests/test_layers.py -q && bats kernel/tools/tests/bats/lint-layers.bats` → must FAIL (module `layers` does not exist; stub exits 2).
- **GREEN** — Implement: `layers.py`, Taskfile body. Run: `python3 -m pytest kernel/tools/tests/test_layers.py -q && bats kernel/tools/tests/bats/lint-layers.bats` → must PASS.
- **REFACTOR** — Keep the protected-folder list and allow rules as constants; tests stay green.

**Done when.**
- [ ] All fixture cases behave; message names file, line and import.
- [ ] `task lint:layers` green on `main` in CI.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The import path form lane A uses for the kernel (for example `opencp.dev/core/kernel/schema` or `opencp.dev/core/kernel/schema@v0`), from `cue.mod/module.cue` (ST-00-02-01).

## FT-04-05 — Docs and tool specs

Human docs and agent tool specs are generated from the same CUE source, so they never drift from the schema.

### ST-04-05-01 — Capability docs and Persona pages generated

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B |
| Tasks | TK-0416, TK-0417 |

**Story.** As an app developer, I want a generated page per Capability and per Persona, so that I can see what I may order, its fields and defaults, and an example Request.

**Acceptance criteria.**
- Given a Capability, when the build runs, then `_generated/docs/<capability>.md` lists every field with type, default and description, and shows an example Request.
- Given Personas and `visibleTo` on Capabilities and Blueprints, when the build runs, then `_generated/docs/personas/<persona>.md` lists exactly what that Persona can order.

#### TK-0416 — Generate a doc page per Capability

| Field | Value |
|---|---|
| Parent | ST-04-05-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | TK-0413 |
| Refs | K-05, K-08, R3 |
| Files | `kernel/tools/catalog/docs.py`, `kernel/tools/tests/catalog/test_docs.py`, `kernel/tools/tests/golden/docs/teamspace.md`, `_generated/docs/` |

**Goal.** `_generated/docs/<capability>.md` per Capability: title, domain, lifecycle, apiVersion and kind, a field table (path, type, default, required, constraint), outputs, Blocks that deliver it, and one example Request.

**Context.** Fields come from the structural schema (TK-0408), not from parsing CUE text, so docs match the XRD. The example Request is the Capability's valid example file in its folder (path as set by EP-02, # VERIFY), copied verbatim. `spec.resolved` is shown as "filled by render — do not set". The file starts with a generated header (see TK-0422 for the final provenance form). Markdown output must be deterministic (sorted fields by path).

**Steps.**
1. Walk the schema to rows; render a fixed Markdown template (no template engine dependency needed).
2. Add Blocks from the index; add outputs; add the example.
3. Wire into `catalog:build`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_docs.py` and golden `golden/docs/teamspace.md`. Cases: TeamSpace page equals golden; every leaf field of the schema has a row; defaults shown; `resolved` row marked; second build identical. Run: `python3 -m pytest kernel/tools/tests/catalog/test_docs.py -q` → must FAIL (module `catalog.docs` does not exist).
- **GREEN** — Implement: `docs.py`, build wiring; regenerate `_generated/docs/`. Run: `python3 -m pytest kernel/tools/tests/catalog/test_docs.py -q` → must PASS.
- **REFACTOR** — Share the schema walker with TK-0418; golden unchanged.

**Done when.**
- [ ] Golden passes; `_generated/docs/` committed; `task catalog:check` green.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Location and name of each Capability's valid example Request (EP-02 layout).

#### TK-0417 — Generate a page per Persona

| Field | Value |
|---|---|
| Parent | ST-04-05-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0416, ST-01-02-04, ST-13-01-01 |
| Refs | K-01, R3 |
| Files | `kernel/tools/catalog/docs.py`, `kernel/tools/tests/catalog/test_persona_docs.py`, `kernel/tools/tests/golden/docs/personas/app-developer.md`, `_generated/docs/personas/` |

**Goal.** `_generated/docs/personas/<persona>.md` per Persona: title, description, and a list of the Capabilities and Blueprints whose `visibleTo` contains that Persona, each linking to its Capability page.

**Context.** Personas live in `defaults/personas/` and `custom/personas/` (PRD 4.3); six defaults come from ST-13-01-01. An item with no `visibleTo` is listed on no Persona page and reported once as a warning (not a failure). Sorted by kind then name.

**Steps.**
1. Invert `visibleTo` into Persona → items.
2. Render one page per Persona; wire into the build.

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_persona_docs.py` and golden `app-developer.md`. Cases: page equals golden; a Persona that sees nothing gets a page that says so; an item without `visibleTo` gives one warning; links point to existing docs pages. Run: `python3 -m pytest kernel/tools/tests/catalog/test_persona_docs.py -q` → must FAIL (no persona generator).
- **GREEN** — Implement: persona pages in `docs.py`. Run: `python3 -m pytest kernel/tools/tests/catalog/test_persona_docs.py -q` → must PASS.
- **REFACTOR** — None beyond tidy; golden unchanged.

**Done when.**
- [ ] Six Persona pages generated and committed; `task catalog:check` green.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Persona names in ST-13-01-01.

### ST-04-05-02 — Agent tool specs (JSON Schema per Capability) generated

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B |
| Tasks | TK-0418 |

**Story.** As an agent author, I want one tool definition per Capability with the Request's JSON Schema as input, so that an agent can write a valid Request without reading CUE.

**Acceptance criteria.**
- Given a Capability, when the build runs, then `_generated/tool-specs/<capability>.json` exists with a name, description and input JSON Schema, starting with `"$comment": "GENERATED"`.
- Given the valid and invalid example Requests of a Capability, when they are checked against the tool spec's input schema, then valid ones pass and shape-invalid ones fail.

#### TK-0418 — Generate agent tool specs per Capability

| Field | Value |
|---|---|
| Parent | ST-04-05-02 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | TK-0413 |
| Refs | K-05, K-26, R3, R13 |
| Files | `kernel/tools/catalog/toolspecs.py`, `kernel/tools/tests/catalog/test_toolspecs.py`, `kernel/tools/tests/golden/tool-specs/teamspace.json`, `_generated/tool-specs/` |

**Goal.** `_generated/tool-specs/<capability>.json`: `{"$comment": "GENERATED ...", "name": "request-<capability>", "description": <Capability title and description>, "inputSchema": <JSON Schema of the full Request>}`.

**Context.** The input schema is the Request envelope (`apiVersion` and `kind` as `const`, `metadata`, `spec`) built from the structural schema, with `spec.resolved` removed because a Request that sets it fails gate 1 (PRD 6.5). Cross-field rules (`rules.cue`) and Policies are not in the schema; the description says so and points to gate checks. The field name for the schema (`inputSchema`, as MCP tools use) must match what the agent and MCP server in EP-16 read (# VERIFY). JSON is dumped with sorted keys and a trailing newline.

**Steps.**
1. Build the envelope schema; drop `resolved`; set `const` for apiVersion and kind.
2. Write one JSON file per Capability; wire into the build.
3. Test with the Python `jsonschema` package against example Requests.

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_toolspecs.py` and golden `teamspace.json`. Cases: equals golden; schema is valid JSON Schema (meta-schema check); valid example Requests pass; unknown-field and wrong-enum Requests fail; a Request with `spec.resolved` fails; second build identical. Run: `python3 -m pytest kernel/tools/tests/catalog/test_toolspecs.py -q` → must FAIL (module `catalog.toolspecs` does not exist).
- **GREEN** — Implement: `toolspecs.py`, build wiring. Run: `python3 -m pytest kernel/tools/tests/catalog/test_toolspecs.py -q` → must PASS.
- **REFACTOR** — Reuse the schema walker from TK-0416; golden unchanged.

**Done when.**
- [ ] Tool spec per Capability committed; `task catalog:check` green.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Tool definition field names expected by the request-author agent and MCP server (ST-16-01-01, ST-16-02-01); JSON Schema draft to declare; that `jsonschema` is in the runner image (ST-08-03-01).

## FT-04-06 — Customer catalog

The build merges core, customer and vendored content into one customer catalog and enforces Policy tiers.

### ST-04-06-01 — Merged catalog (core + custom + vendor) into `custom/_generated/`; tiers enforced (no weakening `enforced`)

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B |
| Tasks | TK-0419, TK-0420, TK-0421 |

**Story.** As a customer platform team, I want my `custom/` and vendored plugins merged with the core catalog under clear tier rules, so that I can add and tune my Menu without being able to switch off enforced guardrails.

**Acceptance criteria.**
- Given core + `custom/` + `custom/vendor/`, when `task catalog:build CUSTOM=<dir>` runs, then the merged index, OpenAPI and XRDs are written to `<CUSTOM>/_generated/`.
- Given a custom folder that changes a `default`-tier value in `custom/overrides/`, when the build runs, then it passes.
- Given a custom folder that disables or weakens an `enforced` Policy, when the build runs, then it exits 1 naming the Policy.
- Given a custom folder that changes a fixed core value, when the build runs, then it fails with CUE's own conflict error.
- Given the `K8sCluster` and `Database` contracts, when the build runs, then their XRDs are generated and match goldens.

#### TK-0419 — Build the merged customer catalog into `CUSTOM/_generated/`

| Field | Value |
|---|---|
| Parent | ST-04-06-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-0413, TK-0414 |
| Refs | K-05, K-22, K-23, R3 |
| Files | `kernel/tools/catalog/merge.py`, `kernel/tools/catalog/cli.py`, `kernel/tools/tests/catalog/test_merge.py`, `kernel/tools/tests/fixtures/catalog/merge/` |

**Goal.** Discovery and generation run over three layers — core (repo), vendor (`CUSTOM/vendor/`, vendored plugins), custom (`CUSTOM/`) — and write the merged index, OpenAPI and XRDs to `CUSTOM/_generated/`. Core-only output in `_generated/` is unchanged.

**Context.** PRD 5: core output in `_generated/`, merged customer catalog in `custom/_generated/`. Layer rules: vendor and custom may add new objects; the same `Kind/name` in two layers is an error (rule `merge-duplicate`) except Policy overrides handled in TK-0420; references may point down (custom → vendor → core), never up (TK-0403 rule extended). A vendored plugin can add a Capability; its XRD goes only to `CUSTOM/_generated/xrd/`. `catalog:check` (TK-0414) must also compare `CUSTOM/_generated/` when `CUSTOM` is given.

**Steps.**
1. Extend `discover` with layer `vendor` for `CUSTOM/vendor/plugins/*` (# VERIFY path with EP-14 `plugin:vendor`).
2. `merge.py`: combine layers, detect duplicates, mark each object's layer.
3. Run generators on the merged set; write to `CUSTOM/_generated/`.
4. Extend `check.py` to compare both output folders.

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_merge.py` with fixture `merge/custom/` (one extra Actor, one extra Policy) and `merge/custom/vendor/plugins/demo-tool/` (one Capability + Block). Cases: merged index has core + custom + vendor items; vendor Capability XRD written to `CUSTOM/_generated/xrd/` only; `_generated/` unchanged; duplicate `Kind/name` across layers → `merge-duplicate`; core → custom reference fails; `catalog:check` sees a stale `CUSTOM/_generated/` file. Run: `python3 -m pytest kernel/tools/tests/catalog/test_merge.py -q` → must FAIL (module `catalog.merge` does not exist).
- **GREEN** — Implement: `merge.py`, discover/check extensions, CLI wiring. Run: `python3 -m pytest kernel/tools/tests/catalog/test_merge.py -q` → must PASS.
- **REFACTOR** — Layer order defined once; tests stay green.

**Done when.**
- [ ] All cases pass; `task catalog:check CUSTOM=tests/fixtures/custom` green.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Vendored plugin folder path under `custom/` (ST-14-04-01); whether `tests/fixtures/custom/` should carry a committed `_generated/` (decide with lane S, record in `docs/decisions.md`).

#### TK-0420 — Enforce Policy tiers in the merged catalog

| Field | Value |
|---|---|
| Parent | ST-04-06-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-0419, ST-01-02-02 |
| Refs | K-06, K-23, K-24, R3 |
| Files | `kernel/tools/catalog/tiers.py`, `kernel/tools/tests/catalog/test_tiers.py`, `kernel/tools/tests/fixtures/catalog/tiers/` |

**Goal.** The merged build applies `custom/overrides/` under tier rules: `enforced` cannot be switched off or weakened, `default` values can be changed, `optional` can be turned on or off; fixed core values conflict through CUE.

**Context.** Tier table (archive v5 13, K-24): `enforced` — customer may add stricter Policies (new objects) but any override that targets an enforced Policy fails with rule `tier-enforced-weakened`, naming the Policy; `default` — an override may change the overridable values; `optional` — an override may enable or disable it. An override of a core object's non-overridable field is unified with the core object in CUE (`cue vet` of core + override), so a changed fixed value fails with CUE's own conflict error (rule `override-conflict`, CUE message as reason). The override file shape (target ref, enable flag, values) must come from the `Policy` kind / `docs/interfaces.md`; do not invent fields.

**Steps.**
1. Read `CUSTOM/overrides/*.yaml`; resolve each override's target object.
2. Apply tier rules per target Policy tier.
3. For allowed overrides, unify with the core object through `cuerun.py`; map conflicts to `override-conflict`.
4. Feed the effective Policies into the merged index.

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_tiers.py` with fixtures `tiers/override-default-ok/`, `tiers/disable-optional-ok/`, `tiers/disable-enforced/`, `tiers/weaken-enforced-appliesto/`, `tiers/change-fixed-value/`, `tiers/add-stricter-policy-ok/`. Cases: the three `-ok` fixtures pass and the merged index shows the effective values; disabling or weakening an enforced Policy exits 1 with `tier-enforced-weakened` and the Policy name; changing a fixed value fails with `override-conflict` carrying CUE's conflict text. Run: `python3 -m pytest kernel/tools/tests/catalog/test_tiers.py -q` → must FAIL (module `catalog.tiers` does not exist).
- **GREEN** — Implement: `tiers.py`, wiring into `merge.py`. Run: `python3 -m pytest kernel/tools/tests/catalog/test_tiers.py -q` → must PASS.
- **REFACTOR** — Tier rules in one table keyed by tier; tests stay green.

**Done when.**
- [ ] All six fixtures behave as named.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The override file format and which Policy fields are overridable for `default` tier (`Policy` kind, ST-01-02-02, and `docs/interfaces.md`); the CUE conflict message text on the pinned version.

#### TK-0421 — Generate and golden-test the `K8sCluster` and `Database` XRDs

| Field | Value |
|---|---|
| Parent | ST-04-06-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0419, ST-02-03-02, ST-02-04-01 |
| Refs | D-s, K-05, K-28, R2, R3 |
| Files | `kernel/tools/tests/catalog/test_xrd_contracts.py`, `kernel/tools/tests/golden/openapi/k8scluster.yaml`, `kernel/tools/tests/golden/openapi/database.yaml`, `kernel/tools/tests/golden/xrd/k8scluster.yaml`, `kernel/tools/tests/golden/xrd/database.yaml`, `_generated/openapi/`, `_generated/xrd/` |

**Goal.** The two M2 contracts produce reviewed OpenAPI and XRDs in `_generated/` (core) and in the merged `CUSTOM/_generated/`, so EP-10's AKS and Postgres Blocks have their XRDs.

**Context.** Expected names: `k8sclusters.compute.opencp.dev`, `databases.data.opencp.dev`. `K8sCluster.spec.extensions` → preserve-unknown. `rules.cue` (`if ha { size: "medium" | "large" }`) must not appear (gate 2 only). Status outputs: `apiEndpoint`, `kubeconfigSecretRef` and `host`, `port`, `secretRef` (PRD 6.3, 6.4). `Database` proves the kernel needs no change: this task changes nothing under `kernel/` except tests. TK-0411's script covers the new XRDs on the next lane U run (it loops over `_generated/xrd/`).

**Steps.**
1. Run `task catalog:build`; review the four outputs by hand against PRD 6.3/6.4.
2. Commit as goldens; extend `test_xrd_contracts.py`.
3. Ask lane U to rerun `tests/e2e/xrd-dry-run.bats` (record result in the tracker row of ST-10-03-02 or ST-10-04-02).

**TDD.**
- **RED** — Write: new cases in `kernel/tools/tests/catalog/test_xrd_contracts.py` with empty goldens for both contracts. Cases: OpenAPI and XRD equal goldens; both structural; `ha`-rule absent; second build identical. Run: `python3 -m pytest kernel/tools/tests/catalog/test_xrd_contracts.py -q` → must FAIL (goldens empty).
- **GREEN** — Implement: reviewed goldens; transform fixes with a fragment test each. Run: `python3 -m pytest kernel/tools/tests/catalog/test_xrd_contracts.py -q` → must PASS.
- **REFACTOR** — None beyond tidy; goldens change only on purpose.

**Done when.**
- [ ] Four goldens committed; `_generated/` updated; `task catalog:check` green.
- [ ] No file under `kernel/` outside `kernel/tools/tests/` changed.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Capability `metadata.name` values for the M2 contracts (`k8scluster`, `database`) as written in EP-02.

## FT-04-07 — Provenance

Anything a script or agent generated carries a provenance header, and the build refuses generated files that do not.

### ST-04-07-01 — Generated files without a provenance header fail the build

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B |
| Tasks | TK-0422, TK-0423 |

**Story.** As an auditor, I want every generated file to say what made it and from which input, so that I can tell machine output from hand edits and trace it back.

**Acceptance criteria.**
- Given any file the build writes, when I open it, then it starts with a provenance header naming the generator and its input.
- Given a file in `_generated/` or `CUSTOM/_generated/` without the header, when `task catalog:build` or `task catalog:check` runs, then it exits 1 naming the file.

#### TK-0422 — Add the full provenance header to every generator

| Field | Value |
|---|---|
| Parent | ST-04-07-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 1.5h |
| Depends on | TK-0416, TK-0417, TK-0418, TK-0419 |
| Refs | K-05, K-26, R3, R13 |
| Files | `kernel/tools/catalog/provenance.py`, `kernel/tools/catalog/writer.py`, `kernel/tools/tests/catalog/test_provenance_header.py`, `kernel/tools/tests/golden/`, `_generated/` |

**Goal.** One function makes the header for every output type, and all generators use it.

**Context.** Header form (adapted from archive v5 15; no `at:` timestamp because PRD 13.2 forbids timestamps in generated files):
YAML — `# GENERATED by task catalog:build from <repo-relative input path>`;
JSON — `"$comment": "GENERATED by task catalog:build from <input>"` as the first key;
Markdown — `<!-- GENERATED by task catalog:build from <input> -->` as the first line.
Agent-made files use `by Actor/<agent>` (K-26). This changes every golden once, on purpose; review the diff.

**Steps.**
1. `provenance.py`: `header(kind, by, source) -> str|dict` and `parse_header(text) -> Header|None`.
2. Use it in `writer.py` for all outputs; regenerate goldens and `_generated/`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_provenance_header.py`. Cases: YAML, JSON and Markdown headers produced in the exact form; `parse_header` round-trips each; every file a fixture build writes parses with a header. Run: `python3 -m pytest kernel/tools/tests/catalog/test_provenance_header.py -q` → must FAIL (module `catalog.provenance` does not exist).
- **GREEN** — Implement: `provenance.py`, writer change, regenerate goldens. Run: `python3 -m pytest kernel/tools/tests/catalog/test_provenance_header.py -q && task test` → must PASS.
- **REFACTOR** — Remove the old single-line header code; golden diff reviewed and limited to header lines.

**Done when.**
- [ ] Every generated file carries the header; golden diff touches header lines only.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none (header forms fixed in PRD 5).

#### TK-0423 — Fail the build on generated files without a provenance header

| Field | Value |
|---|---|
| Parent | ST-04-07-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0422 |
| Refs | K-05, K-26, R3, R13 |
| Files | `kernel/tools/catalog/provenance.py`, `kernel/tools/catalog/cli.py`, `kernel/tools/tests/catalog/test_provenance_check.py`, `kernel/tools/tests/bats/catalog-provenance.bats`, `kernel/tools/tests/fixtures/catalog/provenance/` |

**Goal.** `catalog:build` and `catalog:check` scan `_generated/`, `CUSTOM/_generated/`, and any file elsewhere whose first line claims `GENERATED`, and fail on a missing or malformed provenance header.

**Context.** Archive A11: "`catalog:build` now checks the provenance header on any file that claims to be generated" and "a generated file with no provenance header fails the build". A file inside a generated folder is treated as claiming to be generated. A file elsewhere that starts with `# GENERATED` but lacks `by <generator>` or `from <input>` is malformed. Rule IDs: `provenance-missing`, `provenance-malformed`. Exit 1, file named.

**Steps.**
1. `check_provenance(roots) -> list[CatalogError]`.
2. Call it at the start of `build` (on existing files) and inside `check`.
3. Print errors in the normal catalog error line form.

**TDD.**
- **RED** — Write: `kernel/tools/tests/catalog/test_provenance_check.py` with fixtures `provenance/ok/`, `provenance/missing-in-generated/`, `provenance/malformed-elsewhere/`, `provenance/json-missing-comment/`; and `kernel/tools/tests/bats/catalog-provenance.bats` (`task catalog:check` on a temp repo copy with a header stripped from `_generated/xrd/teamspace.yaml` exits 1 naming it). Run: `python3 -m pytest kernel/tools/tests/catalog/test_provenance_check.py -q && bats kernel/tools/tests/bats/catalog-provenance.bats` → must FAIL (no check exists; build passes).
- **GREEN** — Implement: `check_provenance`, CLI wiring. Run: `python3 -m pytest kernel/tools/tests/catalog/test_provenance_check.py -q && bats kernel/tools/tests/bats/catalog-provenance.bats` → must PASS.
- **REFACTOR** — Share the scanner with `check.py`; tests stay green.

**Done when.**
- [ ] Each fixture behaves as named; `task catalog:check` green on `main`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none
