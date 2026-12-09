# EP-14 — Imports join, lock checks, plugin packaging

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Join openCP with Chiru's imported CUE schemas, then make every external input locked and verified. In M1 Chiru's imports are vendored into `third_party/cue-imports/` with the source commit in `SOURCE.md` (PRD 7.2, Q-27), so demo Blocks can be type-checked in CI and on the runners. In M2 `lock:check` enforces the four lock checks and the two `requiresCue` checks (first on a dummy module, then on the real ones), `custom/cue-deps.yaml` lets customers add imports through an assembled workspace, and plugins ship as signed OCI packages that are vendored by bot PR.

**Lanes.** S (vendored copy and files), B (resolution in CI/runners, lock checks, workspace, OCI tooling)   **Milestones.** M1, M2   **Task range.** TK-1401..TK-1499

**Exit criteria (M1).**
- The vendored imports resolve in a fresh clone, in GitHub CI and on the self-hosted runners with no manual step.
- A fixture object for `azure.m.upbound.io` `ResourceGroup` and provider-kubernetes `Object` passes `cue vet` against the imports; a fixture with a wrong field fails.

**Exit criteria (M2).**
- `task lock:check` passes on a clean tree and fails on: changed digest, bad signature, unlocked module, unused lock entry, Block import missing from `requiresCue`, `requiresCue` module not pinned.
- The same checks pass on Chiru's real modules; the dummy module is out of the production path.
- `custom/cue-deps.yaml` workspace builds a custom Block that imports an extra module, and fails without the entry.
- `plugin:pack` / `plugin:vendor` round-trip a plugin through OCI with cosign and SBOM; wrong digest or unsigned fails; vendoring opens a bot PR.

```
 M1:  third_party/cue-imports/ (vendored, Q-27)   ──>  Block mapping.cue  cue vet
 M2:  cue.mod/module.cue + cue.lock.yaml ──> lock:check (4 lock + 2 requiresCue)
      custom/cue-deps.yaml + custom/cue.lock.yaml ──> temp workspace ──> custom/_generated/
      plugin folder ──pack (oras, cosign, syft)──> OCI ──vendor (verify)──> custom/vendor/ ──bot PR
```

## FT-14-01 — Join

Chiru's imports become resolvable everywhere openCP runs CUE.

### ST-14-01-01 — Chiru's imports vendored into `third_party/cue-imports/` (source commit in `SOURCE.md`, Q-27), resolvable by runners and CI

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | S, B |
| Tasks | TK-1401, TK-1402 |

**Story.** As a Block author, I want the tool CUE imports available at a fixed version, so that my Composition's resources are type-checked against real tool schemas.

**Acceptance criteria.**
- Given a fresh clone, when `cue vet` runs on the imports fixture, then the valid object passes and the invalid one fails, with no manual setup.
- Given GitHub CI and a self-hosted runner, when the same check runs, then it passes with the same result.
- Given Q-27, when 2026-12-09 arrives, then `third_party/cue-imports/` is vendored with its source commit in `SOURCE.md` and the decision is in `docs/decisions.md`.

#### TK-1401 — Vendor Chiru's imports into third_party/cue-imports/ (Q-27)

| Field | Value |
|---|---|
| Parent | ST-14-01-01 |
| Milestone | M1 |
| Lane | S |
| Estimate | 2.5h |
| Depends on | ST-00-01-02, ST-00-02-01, TK-0942 |
| Refs | K-12, K-13, BL-001, R15 |
| Files | `cue.mod/module.cue`, `third_party/cue-imports/`, `third_party/cue-imports/SOURCE.md`, `tests/fixtures/imports/valid/`, `tests/fixtures/imports/invalid/`, `tests/fixtures/imports/check.cue`, `tests/bats/imports.bats`, `docs/decisions.md` |

**Goal.** The imports needed by the demo Blocks (Crossplane, Kubernetes, provider-kubernetes `Object`, Azure family `ResourceGroup` from `azure.m.upbound.io`) resolve from the repo at a fixed git ref, from the vendored copy.

**Context.** **Decided 2026-12-05 (Q-27): vendor a copy into `third_party/cue-imports/` for M1** (record the source commit of `bhhc-wc/plt-git-cue-imports` in `SOURCE.md`). Use the BL-001 answer from ST-00-01-02 for module paths and included kinds. OCI pinning in `cue.mod/module.cue` is not an M1 option; it comes in M2 with the lock checks (PRD 7.2, TK-1406). Copy the generated CUE packages at a known git ref into `third_party/cue-imports/<module-path>/`, with `SOURCE.md` naming the repo, ref and date, and make them importable (how depends on the CUE version: a local module with a `replace`-like mechanism, or the legacy `cue.mod/pkg/` path; see VERIFY). Check `ResourceGroup` (`azure.m.upbound.io`) and `Object` are included (BL-001 open fact). Layer rule (K-12): only Blocks and tool rules may import these; `lint:layers` must still pass. `third_party/cue-imports/` is in the PRD 12.2 layout.

**Steps.**
1. Write the fixtures and the bats test first.
2. Vendor the copy (Q-27); write the decision, module paths and source git ref in `docs/decisions.md`.
3. Make `tests/fixtures/imports/check.cue` import the two definitions and unify them with the fixture objects.

**TDD.**
- **RED** — Write: `tests/bats/imports.bats`, `tests/fixtures/imports/valid/resource-group.yaml` (a namespaced Upbound `ResourceGroup` with `spec.forProvider.location`), `valid/k8s-object.yaml` (a provider-kubernetes `Object` wrapping a Namespace), `invalid/resource-group-bad-field.yaml` (field `spec.forProvider.locaton`), `invalid/k8s-object-bad-type.yaml`. Cases: each valid file passes `cue vet` against its imported definition; each invalid file fails and the error names the bad field; `task lint:layers` still passes. Run: `bats tests/bats/imports.bats` → must FAIL (import paths do not resolve: `cannot find package`).
- **GREEN** — Implement: vendor (Q-27); wire `check.cue`. Run: `bats tests/bats/imports.bats` → must PASS.
- **REFACTOR** — One `cue vet` helper in the bats file; fixtures named for what they break.

**Done when.**
- [ ] Imports resolve from a fresh clone; valid fixtures pass, invalid fail naming the field.
- [ ] Decision (vendored, Q-27), module paths and git ref are in `docs/decisions.md`.
- [ ] `task lint:layers` still passes.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Chiru's module paths, source git ref and included kinds (BL-001) `# VERIFY`. How the pinned CUE version imports a vendored module from a local folder in modules mode `# VERIFY`. `cue vet` flags for checking YAML against one definition (spike ST-00-03-01).

#### TK-1402 — Make runners and CI resolve the imports

| Field | Value |
|---|---|
| Parent | ST-14-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-1401, ST-08-03-01, ST-00-02-03 |
| Refs | K-13, K-25, BL-001, R15 |
| Files | `images/runner/Dockerfile`, `images/runner/tests/runner-image.bats`, `.github/workflows/ci.yml`, `kernel/tools/tests/imports-ci.bats` |

**Goal.** GitHub-hosted CI and the self-hosted runner image resolve the vendored imports (`third_party/cue-imports/`, Q-27) exactly as a local clone does, with no registry access at all.

**Context.** M1 imports are vendored (Q-27), so nothing is fetched. Set `CUE_REGISTRY=none` (or an unreachable host, whichever the pinned CUE version accepts) as an `ENV` in the runner image and as job `env` in `.github/workflows/ci.yml`, so any accidental registry fetch fails loudly instead of silently reaching the network. OCI pinning and registry access come in M2 with the lock checks (PRD 7.2, TK-1406). The CI file is the one from ST-00-02-03; this task only adds env and keeps the "calls only `task`" rule.

**Steps.**
1. Write `kernel/tools/tests/imports-ci.bats` and extend `images/runner/tests/runner-image.bats` first.
2. Update the runner Dockerfile and CI workflow.

**TDD.**
- **RED** — Write: `kernel/tools/tests/imports-ci.bats`; extend `images/runner/tests/runner-image.bats`. Cases: `.github/workflows/ci.yml` and the runner image both set `CUE_REGISTRY` to the no-registry value recorded in `docs/decisions.md`; the imports test passes with that setting (proves no registry call); inside the runner container, `bats tests/bats/imports.bats` (repo mounted) passes; actionlint on `ci.yml` exits 0. Run: `bats kernel/tools/tests/imports-ci.bats && docker build -f images/runner/Dockerfile -t opencp-runner:test . && bats images/runner/tests/runner-image.bats` → must FAIL (registry env missing in the image, or the in-container imports check fails).
- **GREEN** — Implement: Dockerfile env and CI env. Run: same command → must PASS; a CI run on the PR is green.
- **REFACTOR** — Keep the `CUE_REGISTRY` value in one place (image `ENV` read from a build arg sourced from the `docs/decisions.md` value).

**Done when.**
- [ ] CI and the runner image resolve the imports; imports test green in both.
- [ ] No credential for a registry is in git or GitHub secrets.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The `CUE_REGISTRY` value that disables registry access on the pinned CUE version (`none` or an unreachable host) `# VERIFY`. That the vendored imports resolve inside the runner container with the repo mounted read-only `# VERIFY`.

## FT-14-02 — Lock checks

`task lock:check` proves every CUE module is locked, matches its digest, is signed and used, and that plugin `requiresCue` lists agree with Block imports and the pins.

### ST-14-02-01 — `lock:check`: 4 lock checks + 2 `requiresCue` checks against a dummy module, then the real modules

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B |
| Tasks | TK-1403, TK-1404, TK-1405, TK-1406 |

**Story.** As a platform owner, I want every imported CUE module locked by digest and signature, so that renders are repeatable and nothing unverified enters the build.

**Acceptance criteria.**
- Given a dummy module in a local OCI registry and a matching `cue.lock.yaml`, when `task lock:check` runs, then it passes.
- Given a changed digest, a bad signature, an unlocked module or an unused entry, when it runs, then it exits 1 naming the module and the check.
- Given a Block importing a module not in its plugin's `requiresCue`, or a `requiresCue` module not pinned in `cue.mod/module.cue`, when it runs, then it exits 1.
- Given Chiru's real modules, when the dummy is removed, then all checks pass on the real ones.

#### TK-1403 — Set up a local registry harness with a signed dummy module

| Field | Value |
|---|---|
| Parent | ST-14-02-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | ST-00-03-01 |
| Refs | K-13, R14 |
| Files | `kernel/tools/tests/conftest_registry.py`, `kernel/tools/tests/fixtures/lock/dummy-module/cue.mod/module.cue`, `kernel/tools/tests/fixtures/lock/dummy-module/dummy.cue`, `kernel/tools/tests/fixtures/lock/consumer/`, `kernel/tools/tests/test_registry_harness.py` |

**Goal.** A pytest fixture starts a local OCI registry, publishes a tiny dummy CUE module, signs its digest with a throwaway cosign key, and gives tests the registry address, digest and public key.

**Context.** Use the commands spike ST-00-03-01 proved (local registry + `cue mod publish` + reading the digest). Registry: a local `registry:2` container on `localhost:<free port>` or CUE's built-in registry if the spike found one; record which. Signing: `cosign generate-key-pair` (with `COSIGN_PASSWORD` set) in a temp dir, `cosign sign --key ... --tlog-upload=false <ref@digest>` so no network or transparency log is used. Fixture `consumer/` is a module that imports the dummy module and a fixture plugin whose Block imports it. Tests that need Docker skip with a clear reason if Docker is missing; CI must have it.

**Steps.**
1. Write `test_registry_harness.py` first.
2. Implement the fixture: start registry, publish dummy `v0.0.1`, read digest, sign, yield; stop on teardown.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_registry_harness.py`. Cases: fixture yields `registry`, `module_path`, `version`, `digest`, `pubkey`; `cue` in `consumer/` with `CUE_REGISTRY` pointed at the local registry evaluates successfully; `cosign verify --key pubkey --insecure-ignore-tlog <ref@digest>` succeeds; teardown leaves no running container. Run: `pytest -q kernel/tools/tests/test_registry_harness.py` → must FAIL (fixture `local_registry` not found).
- **GREEN** — Implement: `conftest_registry.py` and fixture files. Run: `pytest -q kernel/tools/tests/test_registry_harness.py` → must PASS.
- **REFACTOR** — Session-scoped fixture so later tests share one registry.

**Done when.**
- [ ] Local registry, published dummy module, digest and signature available to tests, with no external network.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `cosign sign` / `verify` flags to skip the transparency log on the pinned cosign version (`--tlog-upload=false`, `--insecure-ignore-tlog`) `# VERIFY`. Whether `cue mod publish` works against a plain `registry:2` with `CUE_REGISTRY=localhost:<port>+insecure` `# VERIFY`.

#### TK-1404 — Implement the four lock checks

| Field | Value |
|---|---|
| Parent | ST-14-02-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-1403 |
| Refs | K-13, R14 |
| Files | `kernel/tools/lock.py`, `kernel/tools/tests/test_lock_checks.py`, `kernel/tools/tests/fixtures/lock/locks/` |

**Goal.** `task lock:check` reads `cue.mod/module.cue` and `cue.lock.yaml` and runs: (1) every module CUE resolves is in the lock; (2) the registry digest for that version equals the lock; (3) the cosign signature on that digest is valid; (4) no lock entry is unused.

**Context.** Lock format (archive v5 6.9): `modules: [{path, version, digest}]`. Resolved modules: from `cue mod` output on the pinned CUE version (list deps and versions; spike answer), not by parsing imports by hand. Digest: OCI manifest digest from the registry (`oras manifest fetch --descriptor` or a registry HTTP HEAD; choose one and record). Signature: `cosign verify --key <pubkey from settings>`; the public key path is a setting (`--cosign-key`, default from `docs/decisions.md`). Output: gate-style lines `rule: lock-<n>`, module, reason; exit 0/1/2 (1 = check failed, 2 = registry unreachable or tool error). `task lock:check` calls `kernel/tools/lock.py` (stub from ST-00-02-02).

**Steps.**
1. Write lock fixtures (`clean.yaml`, `wrong-digest.yaml`, `missing-entry.yaml`, `unused-entry.yaml`) and tests first.
2. Implement the four checks with injected registry and cosign callers (real ones used in tests via TK-1403 fixture).

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_lock_checks.py`. Cases: clean lock → exit 0; one changed digest → exit 1, `rule: lock-digest`, names the module; module missing from lock → exit 1 `lock-missing`; extra unused entry → exit 1 `lock-unused`; dummy module re-signed with a different key → exit 1 `lock-signature`; registry stopped → exit 2. Run: `pytest -q kernel/tools/tests/test_lock_checks.py` → must FAIL (stub exits 2 "not implemented").
- **GREEN** — Implement: `lock.py` four checks. Run: `pytest -q kernel/tools/tests/test_lock_checks.py` → must PASS.
- **REFACTOR** — Each check a small function returning violations; one printer.

**Done when.**
- [ ] Four checks pass the clean case and fail each broken case with the right rule name.
- [ ] Exit codes follow 0/1/2.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** How to list resolved modules and their versions from the pinned CUE CLI (archive v5 6.9 VERIFY) `# VERIFY`. `oras manifest fetch --descriptor` output shape `# VERIFY`.

#### TK-1405 — Implement the two `requiresCue` checks

| Field | Value |
|---|---|
| Parent | ST-14-02-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-1404 |
| Refs | K-12, K-13, K-22, R14 |
| Files | `kernel/tools/lock.py`, `kernel/tools/tests/test_requires_cue.py`, `kernel/tools/tests/fixtures/lock/plugins/` |

**Goal.** `lock:check` also checks that (5) every module imported by a Block's CUE files is listed in its plugin's `spec.requiresCue`, and (6) every `requiresCue` module is pinned in `cue.mod/module.cue` at a version ≥ its `minVersion`.

**Context.** PRD 7.3 plugin `requiresCue: [{module, minVersion}]`. Imports of a Block: parse `import` clauses in `plugins/<p>/blocks/**/*.cue` (strip the package path after the module root `@vN`), or use CUE's own listing if the spike found one. Version compare: semver with `v` prefix. Fixture plugins: `ok/`, `missing-requires/` (imports dummy module, empty `requiresCue`), `not-pinned/` (lists a module absent from `module.cue`), `too-low/` (pin below `minVersion`).

**Steps.**
1. Write fixture plugins and tests first.
2. Add checks 5 and 6 to `lock.py`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_requires_cue.py`. Cases: `ok` → exit 0; `missing-requires` → exit 1 `requires-cue-missing`, names plugin, Block file and module; `not-pinned` → exit 1 `requires-cue-not-pinned`; `too-low` → exit 1 naming both versions; a Block that imports only `opencp.dev/core` modules needs no `requiresCue` entry. Run: `pytest -q kernel/tools/tests/test_requires_cue.py` → must FAIL (checks 5 and 6 not implemented; `ok` and broken cases give the same result).
- **GREEN** — Implement: checks 5 and 6. Run: `pytest -q kernel/tools/tests/test_lock_checks.py kernel/tools/tests/test_requires_cue.py` → must PASS.
- **REFACTOR** — Share module-path parsing with the layer check (ST-04-04-02) if it already has one.

**Done when.**
- [ ] Both `requiresCue` checks pass `ok` and fail each broken fixture with a clear message.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1406 — Switch lock checks to the real modules and run them in CI

| Field | Value |
|---|---|
| Parent | ST-14-02-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-1405, ST-14-01-01, ST-10-06-01 |
| Refs | K-13, K-25, BL-001, R14, R15 |
| Files | `cue.mod/module.cue`, `cue.lock.yaml`, `.github/workflows/ci.yml`, `kernel/tools/tests/lock-real.bats` |

**Goal.** `cue.lock.yaml` locks Chiru's real modules (moving from the M1 vendored copy to OCI deps), `task lock:check` passes on the repo, and CI runs it on every PR.

**Context.** PRD 7.2: vendored in M1 (Q-27); in M2 the imports are public under `opencpdev`, released as OCI artifacts. Replace the `third_party/cue-imports/` copy that TK-1401 vendored with OCI deps in `cue.mod/module.cue` and delete the vendored copy in the same PR (Block tests from ST-10-06-01 must stay green). Write each module's digest into `cue.lock.yaml`. The cosign public key for Chiru's modules comes from BL-001 (if his modules are not signed, record it and run check 3 in "warn" mode only, with a backlog item). The dummy module stays only under `kernel/tools/tests/fixtures/`. `requiresCue` in demo plugins' `plugin.yaml` is filled by lane A (ST-10-06-01); if missing, check 5 reports it, and you raise a backlog item rather than editing lane A files. `cue.mod/module.cue` and `cue.lock.yaml` are owned by lane B after M0 (PRD 12.3).

**Steps.**
1. Write `kernel/tools/tests/lock-real.bats` first.
2. Update `module.cue`, write `cue.lock.yaml`, remove the vendored copy.
3. Add `task lock:check` to `.github/workflows/ci.yml`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/lock-real.bats`. Cases: `task lock:check` exits 0 on the repo; `cue.lock.yaml` has one entry per module in `module.cue` deps; `third_party/cue-imports/` does not exist; `ci.yml` contains a step `task lock:check`; Block tests (`task test`) still pass; changing one digest in a temp copy makes `task lock:check` exit 1. Run: `bats kernel/tools/tests/lock-real.bats` → must FAIL (no `cue.lock.yaml`; CI has no lock step).
- **GREEN** — Implement: Steps 2 and 3. Run: `bats kernel/tools/tests/lock-real.bats && task test` → must PASS.
- **REFACTOR** — Document in `cue.lock.yaml` header how it is regenerated (a comment line).

**Done when.**
- [ ] Real modules locked; `task lock:check` green on the repo and in CI.
- [ ] Vendored copy `third_party/cue-imports/` removed; Block tests green.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether Chiru signs his modules with cosign and which public key to trust (BL-001) `# VERIFY`.

## FT-14-03 — Custom imports

Customers add their own CUE imports without editing upstream files.

### ST-14-03-01 — `custom/cue-deps.yaml` assembled workspace

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B |
| Tasks | TK-1407, TK-1408 |

**Story.** As a customer platform engineer, I want to add a CUE module for my own Block in `custom/`, so that I can type-check it without touching upstream `cue.mod/`.

**Acceptance criteria.**
- Given `custom/cue-deps.yaml` and `custom/cue.lock.yaml` listing an extra module, when `catalog:build` runs, then a custom Block importing it builds, and the merged `module.cue` is written under `custom/_generated/`.
- Given the same Block without the `cue-deps.yaml` entry, when `catalog:build` runs, then it fails naming the missing module.
- Given the merged workspace, when `lock:check` runs, then customer modules are lock-checked too.

#### TK-1407 — Assemble a temp workspace from upstream and `custom/`

| Field | Value |
|---|---|
| Parent | ST-14-03-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-1404 |
| Refs | K-13, K-23, R14 |
| Files | `kernel/tools/workspace.py`, `kernel/tools/tests/test_workspace.py`, `kernel/tools/tests/fixtures/workspace/` |

**Goal.** `workspace.py assemble --custom <dir>` copies upstream and `custom/` into a temp folder, writes a merged `cue.mod/module.cue` (upstream deps plus `custom/cue-deps.yaml` deps), and returns the path; the merged file is also written to `custom/_generated/cue.mod/module.cue`.

**Context.** Archive v5 6.11 option B. `custom/cue-deps.yaml`: `deps: [{module, version}]`; `custom/cue.lock.yaml`: same format as `cue.lock.yaml`. Merge rules: union of deps; if both name the same module, take the higher version (CUE's minimal version selection) and report it; a customer may not change the upstream module name or `language.version`. Output is deterministic (sorted deps, GENERATED header comment). No `cue-deps.yaml` → no workspace, and the caller uses the repo directly. Fixture: a custom Block under `fixtures/workspace/custom/plugins/my-block/` importing the dummy module from TK-1403.

**Steps.**
1. Write fixtures and tests first.
2. Implement `workspace.py` (copy with ignore rules, merge, write generated file).

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_workspace.py`. Cases: with `cue-deps.yaml` listing the dummy module → merged `module.cue` has upstream deps plus the dummy, sorted, and `cue vet` of the custom Block inside the workspace passes (local registry); without the entry → `cue` error naming the module, `workspace.py` exits 1 naming it; same module in both with different versions → higher wins and a note is printed; customer trying to set `language.version` → exit 1; assemble twice → identical generated file. Run: `pytest -q kernel/tools/tests/test_workspace.py` → must FAIL (`workspace` module missing).
- **GREEN** — Implement: `workspace.py`. Run: `pytest -q kernel/tools/tests/test_workspace.py` → must PASS.
- **REFACTOR** — Keep merge logic pure (dicts in, dict out), file I/O at the edge.

**Done when.**
- [ ] Merged `module.cue` is correct and deterministic; custom Block builds with the entry and fails without it.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** That option B works end to end on the pinned CUE version (archive v5 6.11 VERIFY) `# VERIFY`.

#### TK-1408 — Use the workspace in `catalog:build` and `lock:check`

| Field | Value |
|---|---|
| Parent | ST-14-03-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-1407, TK-1406, ST-04-06-01 |
| Refs | K-13, K-23, R3, R14 |
| Files | `kernel/tools/catalog.py`, `kernel/tools/lock.py`, `kernel/tools/tests/test_workspace_integration.py` |

**Goal.** When `custom/cue-deps.yaml` exists, `task catalog:build` and `task lock:check` run inside the assembled workspace, and `lock:check` also checks `custom/cue.lock.yaml` with the same six checks.

**Context.** `catalog:build` (ST-04-01-01, merged catalog ST-04-06-01) currently runs CUE in the repo. Add a step: if `CUSTOM/cue-deps.yaml` exists, call `workspace.assemble` and run CUE there. `lock:check` merges both lock files (an entry for a module in both must agree on digest). `catalog:check` drift includes `custom/_generated/cue.mod/module.cue`.

**Steps.**
1. Write the integration tests first.
2. Hook the workspace into `catalog.py` and `lock.py`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_workspace_integration.py`. Cases: `task catalog:build CUSTOM=<fixture with cue-deps>` exits 0 and writes `custom/_generated/cue.mod/module.cue`; same fixture without the `cue-deps.yaml` entry exits 1 naming the module; `task lock:check CUSTOM=<fixture>` with a wrong digest in `custom/cue.lock.yaml` exits 1 `lock-digest`; module in both locks with different digests exits 1; no `cue-deps.yaml` → behaviour unchanged (existing catalog tests green). Run: `pytest -q kernel/tools/tests/test_workspace_integration.py` → must FAIL (catalog build ignores `cue-deps.yaml`).
- **GREEN** — Implement: hooks. Run: `pytest -q kernel/tools/tests/ && task catalog:check` → must PASS.
- **REFACTOR** — One `cue_runner(cwd)` helper used by catalog and lock tools.

**Done when.**
- [ ] `catalog:build` and `lock:check` use the workspace when `cue-deps.yaml` exists; unchanged otherwise.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

## FT-14-04 — OCI plugins

Plugins ship as signed OCI packages with an SBOM, and are vendored into `custom/vendor/` only by a verified bot PR.

### ST-14-04-01 — `plugin:pack` (OCI, cosign, SBOM) and `plugin:vendor` (verify, vendor, bot PR)

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B |
| Tasks | TK-1409, TK-1410, TK-1411 |

**Story.** As a plugin author, I want to ship a plugin as a signed OCI package, and as a customer I want it vendored by a verified PR, so that git stays the source of truth and the registry is only transport.

**Acceptance criteria.**
- Given a plugin folder, when `plugin:pack` runs, then an OCI artifact is pushed, signed with cosign, and has an SBOM attached; packing twice gives the same digest.
- Given `custom/plugins.lock.yaml`, when `plugin:vendor` runs, then the signature and digest are verified and the files land in `custom/vendor/<plugin>/`, identical to the source.
- Given a wrong digest or an unsigned artifact, when `plugin:vendor` runs, then it exits 1 and vendors nothing.
- Given a successful vendor, when run with `--open-pr`, then a PR is opened through the `git-platform` adapter and the plugin shows up in the catalog index.

#### TK-1409 — Implement `plugin:pack`

| Field | Value |
|---|---|
| Parent | ST-14-04-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-1403 |
| Refs | K-22, R12 |
| Files | `kernel/tools/plugin.py`, `kernel/tools/plugin_oci.py`, `kernel/tools/tests/test_plugin_pack.py`, `kernel/tools/tests/fixtures/plugins/sample-plugin/` |

**Goal.** `task plugin:pack -- --plugin <dir> --ref <registry/repo:version>` packs the folder as a deterministic tarball, pushes it with `oras`, signs the digest with `cosign`, and attaches an SBOM made by `syft`.

**Context.** Deterministic tar: sorted entries, fixed mtime (0), uid/gid 0, no extended attributes, gzip with no timestamp, so the same folder gives the same digest. Media types: artifact type and layer media type as decided in `docs/decisions.md` (proposed `application/vnd.opencp.plugin.v1+tar+gzip`). Push with `oras push`; read the manifest digest from the output. Sign keyless (`cosign sign --yes`, GitHub OIDC) when run by the release pipeline in `opencpdev/opencp`, which pushes to `ghcr.io/opencpdev` (D-ah); `cosign sign --key` mode only for offline tests and customer-signed plugins. SBOM with `syft <dir> -o spdx-json` then `cosign attest --type spdxjson` (or `oras attach`; pick one, record it). `plugin.yaml` must validate (kind Plugin) before packing; `version` in `plugin.yaml` must equal the ref tag. Uses the local registry from TK-1403. `task plugin:pack` calls `kernel/tools/plugin.py` (stub from ST-00-02-02).

**Steps.**
1. Write tests first with the sample plugin fixture.
2. `plugin_oci.py`: deterministic tar, oras push, cosign sign, SBOM attach (all subprocess calls in one place).
3. `plugin.py pack` CLI with exit codes.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_plugin_pack.py`. Cases: pack sample plugin → exit 0, prints digest; pack again → same digest; touch a file mtime only → same digest; change file content → different digest; `cosign verify --key pub` on the digest passes; an SBOM attestation/attachment exists for the digest; `plugin.yaml` version mismatch with tag → exit 1; invalid `plugin.yaml` → exit 1. Run: `pytest -q kernel/tools/tests/test_plugin_pack.py` → must FAIL (stub exits 2 "not implemented").
- **GREEN** — Implement: `plugin_oci.py`, `plugin.py pack`. Run: `pytest -q kernel/tools/tests/test_plugin_pack.py` → must PASS.
- **REFACTOR** — One `run_tool(args)` wrapper mapping tool failures to exit 2.

**Done when.**
- [ ] Pack is deterministic, signed and has an SBOM, against the local registry.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `oras push` flags for artifact type and layer media type on the pinned oras version `# VERIFY`. `syft` output format flag and `cosign attest --type spdxjson` on pinned versions `# VERIFY`. Whether ghcr.io accepts the custom artifact type (D-ah) `# VERIFY`. `cosign sign` keyless flags on the pinned cosign version `# VERIFY`. oras, cosign, syft in `.tool-versions` (ST-00-02-01).

#### TK-1410 — Implement `plugin:vendor` with signature and digest checks

| Field | Value |
|---|---|
| Parent | ST-14-04-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-1409, TK-0825 |
| Refs | K-22, K-23, R12 |
| Files | `kernel/tools/plugin.py`, `kernel/tools/plugin_oci.py`, `kernel/tools/tests/test_plugin_vendor.py`, `kernel/tools/tests/fixtures/plugins/locks/` |

**Goal.** `task plugin:vendor CUSTOM=<dir>` reads `custom/plugins.lock.yaml`, verifies each entry's signature and digest, pulls it, and writes the files into `custom/vendor/<plugin>/`.

**Context.** Lock format (archive v5 14.3): `plugins: [{name, source: oci://..., version, digest}]`. Always pull by digest, never by tag alone; check the resolved tag digest equals the lock digest. Verify signature first, then pull to a temp dir, untar with path traversal protection (reject absolute paths and `..`), then replace `custom/vendor/<name>/` atomically. Trust is a setting: keyless identity (`--certificate-identity` of the `opencpdev/opencp` release workflow + `--certificate-oidc-issuer https://token.actions.githubusercontent.com`) for product plugins (D-ah), or a public-key path for customer plugins; tests use the throwaway key from TK-1403. Vendored files are left for `catalog:build` (ST-04-06-01 reads `custom/vendor/`).

**Steps.**
1. Write lock fixtures (`ok.yaml`, `wrong-digest.yaml`, `unsigned.yaml`) and tests first.
2. Implement `plugin.py vendor`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_plugin_vendor.py`. Cases: pack then vendor round-trip → files in `custom/vendor/sample-plugin/` identical to the source folder (byte compare, same file list); `wrong-digest` → exit 1 naming the plugin, nothing written; `unsigned` (pushed without signing) → exit 1 `signature`, nothing written; tarball with a `../evil` entry → exit 1; re-vendor same lock → no file changes. Run: `pytest -q kernel/tools/tests/test_plugin_vendor.py` → must FAIL (`vendor` exits 2 "not implemented").
- **GREEN** — Implement: vendor. Run: `pytest -q kernel/tools/tests/test_plugin_pack.py kernel/tools/tests/test_plugin_vendor.py` → must PASS.
- **REFACTOR** — Share digest and signature helpers with `lock.py` (TK-1404) where possible.

**Done when.**
- [ ] Round-trip identical; wrong digest, unsigned and traversal cases fail with nothing written.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `oras pull` by digest into a chosen directory on the pinned version `# VERIFY`.

#### TK-1411 — Open the vendor bot PR and show the plugin in the catalog

| Field | Value |
|---|---|
| Parent | ST-14-04-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-1410, ST-08-02-01, ST-04-06-01 |
| Refs | K-22, K-23, K-26, R12 |
| Files | `kernel/tools/plugin.py`, `kernel/tools/tests/test_plugin_vendor_pr.py`, `kernel/tools/tests/fixtures/plugins/http/` |

**Goal.** `task plugin:vendor -- --open-pr` commits the vendored files on a branch `opencp/vendor-<plugin>-<version>`, pushes it and opens a PR through the `git-platform` adapter; the vendored plugin appears in the catalog index.

**Context.** Uses the adapter's `push` and `open-pr` commands (ST-08-02-01) through the port, never GitHub directly. PR body: plugin, version, digest, signature verified by key `<id>`, SBOM reference, file count. The commit touches only `custom/vendor/<plugin>/` and `custom/plugins.lock.yaml`. Tests fake the adapter (or use its replay transport) and a local bare repo; then run `task catalog:build CUSTOM=<tmp>` and check `custom/_generated/catalog-index.yaml` lists the plugin's Block.

**Steps.**
1. Write tests first.
2. Add `--open-pr` to `plugin.py vendor`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_plugin_vendor_pr.py`. Cases: `--open-pr` creates branch `opencp/vendor-sample-plugin-0.1.0`, one commit touching only allowed paths, calls adapter `push` then `open-pr` with the expected title and a body containing the digest; running again with no change opens nothing and exits 0; after vendoring, `catalog:build` index lists the sample plugin's Block. Run: `pytest -q kernel/tools/tests/test_plugin_vendor_pr.py` → must FAIL (`--open-pr` unknown).
- **GREEN** — Implement: `--open-pr`. Run: `pytest -q kernel/tools/tests/` → must PASS.
- **REFACTOR** — Reuse the branch-and-PR helper later needed by `release:fetch` (EP-15) by placing it in one module.

**Done when.**
- [ ] Vendor opens a PR through the adapter; only vendor paths and the lock change.
- [ ] The vendored plugin shows in the catalog index.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The `opencp-bot` App (D-ab, PRD 11.1) pushes the vendor branch and opens the PR in the customer repo; tests use a fake.
