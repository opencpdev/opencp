# EP-07 — State target and GitOps wiring

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Store the render's output safely in the state target and connect it to Argo CD #2. `task state:commit` makes one commit per trigger with trace lines and survives push races; a secret scan stops secret values from reaching git; and per-Source Argo CD objects (AppProject, `src-<source>` Namespace, one ApplicationSet) are generated from `Source` objects. In M2 the epic adds `state:rerender`, `state:drift` with a scheduled workflow, and the `custom/state/` in-repo mode with its guardrails.
**Lanes.** B, U   **Milestones.** M1, M2   **Task range.** TK-0701..TK-0799
**Exit criteria (M1).**
- `task state:commit` commits only `rendered/` changes, with the PRD 9.2 trace lines, makes no commit when nothing changed, and retries a rejected push; proven offline with a bare local remote.
- The render fails (exit `1`) when a final manifest holds a secret-looking value; references pass.
- `catalog:build` generates, per Source, an AppProject, the `src-<source>` Namespace, and one ApplicationSet into `custom/_generated/argocd/`; goldens pass; `kubectl apply --dry-run=server` accepts them on the control-plane cluster.
**Exit criteria (M2).**
- `state:rerender` prints the diff and with `--write` opens a PR; `state:drift` exits `1` on any difference; a scheduled workflow runs the drift check.
- `custom/state/` mode writes the same bytes as separate-repo mode; human commits under `custom/state/**` fail CI; Argo CD #1 exclusion is checked.

```
 merge workflow (EP-08, mints opencp-state-writer token)
   task request:render  ──>  <state-root>/rendered/<source>/<kind>/<name>.yaml   (secret scan, TK-0705)
   task state:commit    ──>  one commit, trace lines, push (retry on conflict)
                                     |
 state repo  rendered/<source>/  <───+          inventory/  <── status writer (EP-11)
        |
        v  ApplicationSet "opencp-rendered" (ns argocd-targets), git directory generator rendered/*
   Application rendered-<source>  ──project──>  AppProject source-<source>
        |                                         dest ns: src-<source>, kinds: allowed XR kinds
        v
   XRs in namespace src-<source>  (Namespace generated too, applied by Argo CD #1 wiring app)
```

## FT-07-01 — Commit

Delivers `task state:commit`: one commit per trigger with trace lines, no change means no commit, and a push-conflict retry, using a token passed in by the caller.

### ST-07-01-01 — `state:commit`: one commit per trigger with trace lines, no change → no commit, push-conflict retry

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0701, TK-0702, TK-0703 |

**Story.** As a platform owner, I want every render to land as exactly one traceable bot commit, so that the audit chain from Request commit to Argo CD sync is complete and races never lose a change.

**Acceptance criteria.**
- Given changed files under `rendered/`, when I run `task state:commit`, then exactly one commit is made with the subject and trace lines of PRD 9.2.
- Given no change under `rendered/`, when I run it, then no commit is made and the exit code is `0`.
- Given another writer pushed first (for example the status writer under `inventory/`), when the push is rejected, then the commit is re-applied on the new head and pushed again, and both changes are on the remote.
- Given a change set that deletes files of two Sources, when I run it, then nothing is committed.

#### TK-0701 — Commit `rendered/` changes once, with trace lines; no change → no commit

| Field | Value |
|---|---|
| Parent | ST-07-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | ST-00-02-02, ST-00-04-01 |
| Refs | K-14, K-16, K-21, D-k, R7 |
| Files | `kernel/tools/state/commit.py`, `kernel/tools/tests/state/test_state_commit.py`, `Taskfile.yml` |

**Goal.** `task state:commit` stages only paths under `<state-root>/rendered/`, and makes one commit whose message is the frozen subject plus trace lines, or no commit when nothing changed.

**Context.** Frozen format (PRD 9.2, `docs/interfaces.md` item 6):
```
render: team-payments/TeamSpace/team-payments-dev

Opencp-Source: team-payments
Opencp-Request-Repo: https://github.com/<org>/opencp-requests-demo
Opencp-Request-Commit: 4f2a9c1d3e5b7a90c1d2e3f4a5b6c7d8e9f0a1b2
Opencp-Release: v0.1.0
Opencp-Trigger: request-merged
```
Inputs: `STATE_ROOT` (a git checkout), source, request repo, request commit, release, trigger, and the subject items (`<source>/<Kind>/<name>` of each changed manifest). When several manifests change (Blueprint, M2), the subject lists the first and the body lists all. The commit never stages `inventory/` (status writer only). Committer identity is the `opencp-state-writer` bot (name/email passed in). No timestamps are added beyond git's own.

**Steps.**
1. Implement `commit.changed_paths(state_root)` from `git status --porcelain -- rendered/`.
2. Implement `commit.message(...)` producing the exact text above.
3. Implement `commit.commit(...)`: no changes → exit 0 "no change"; else `git add -- rendered/` and one `git commit`.
4. Wire the `state:commit` Taskfile stub to the CLI if needed.

**TDD.**
- **RED** — Write: `kernel/tools/tests/state/test_state_commit.py` using a temp `git init` repo. Cases: one new manifest → one commit, message equals the expected text exactly; a change under `inventory/` alone → no commit; no change → no commit, exit 0; two runs in a row → still one commit. Run: `pytest kernel/tools/tests/state/test_state_commit.py -q` → must FAIL (no `commit` module).
- **GREEN** — Implement: `commit.py`. Run: `pytest kernel/tools/tests/state/test_state_commit.py -q` → must PASS.
- **REFACTOR** — Run git with a fixed environment (`LC_ALL=C`, no user config) so tests are stable; tests stay green.

**Done when.**
- [ ] Commit message matches PRD 9.2 byte for byte.
- [ ] Only `rendered/` is staged; no change → no commit.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Frozen `state:commit` arguments and the multi-file subject rule in `docs/interfaces.md` item 6; the bot's git name/email for the `opencp-state-writer` App (`<app>[bot]` form).

#### TK-0702 — Push with the caller's token and retry on push conflict

| Field | Value |
|---|---|
| Parent | ST-07-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-0701 |
| Refs | K-16, K-21, D-l, D-aa, R7 |
| Files | `kernel/tools/state/commit.py`, `kernel/tools/state/push.py`, `kernel/tools/tests/state/test_state_push.py` |

**Goal.** Push the render commit using a token the caller provides, and when the remote has moved (rejected push), re-apply the same `rendered/` change on the new head and push again, up to a fixed number of tries.

**Context.** The merge workflow (ST-08-05-01) mints the `opencp-state-writer` installation token and passes it in (environment variable; frozen name in `docs/interfaces.md`). `state:commit` never mints tokens and never prints them. In M1 the push is a git push over HTTPS with the token (D-aa); M2 Verified commits through the GitHub API are ST-08-07-01. Race sources: the status writer commits `inventory/` at any time; renders from different overlay repos race too, because the concurrency group `opencp-state` serializes only within one repo (PRD 8.3); the retry below is what keeps writes safe. Re-apply: keep the rendered bytes and deletions in memory, reset to the fetched remote head, write them again, recommit with the same message, push. Max 3 tries, then exit `2`. Offline tests use two clones of a local bare repo (`git init --bare`) and a `file://` remote, where no token is needed.

**Steps.**
1. Implement `push.push(repo, branch, token)`: adds the token only through a one-shot git config (never written to `.git/config`, never logged).
2. Implement the retry loop in `commit.py` (fetch, reset, re-write, recommit, push).
3. Mask the token in any error output.

**TDD.**
- **RED** — Write: `kernel/tools/tests/state/test_state_push.py` with a bare remote and two clones A and B. Cases: A pushes a render commit → remote has it; B commits `inventory/x.yaml` and pushes first, then A's render push is rejected and retried → remote has both commits, A's message unchanged; B pushes a render commit for another Source first, then A's render push is retried → both Sources' files land; the remote always rejects → exit 2 after 3 tries; the token string never appears in captured stdout/stderr or `.git/config`. Run: `pytest kernel/tools/tests/state/test_state_push.py -q` → must FAIL (no push or retry).
- **GREEN** — Implement: `push.py` and the retry loop. Run: `pytest kernel/tools/tests/state/test_state_push.py -q` → must PASS.
- **REFACTOR** — Keep the git runner shared with TK-0701; tests stay green.

**Done when.**
- [ ] Racing commits both land on the remote.
- [ ] Retry stops after 3 tries with exit `2`.
- [ ] The token is never written to disk or logs.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** How GitHub accepts an installation token for git over HTTPS (for example user `x-access-token` with the token as password, or an `http.extraHeader`); the frozen token environment variable name.

#### TK-0703 — Call the single-Source deletion guard and prove render → commit end to end

| Field | Value |
|---|---|
| Parent | ST-07-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0702, ST-06-01-01, ST-06-05-01 |
| Refs | K-16, K-19, K-25, R7, R5 |
| Files | `kernel/tools/state/commit.py`, `kernel/tools/tests/state/test_state_commit.py`, `kernel/tools/tests/bats/state-commit.bats` |

**Goal.** `state:commit` refuses a change set whose deletions span two Sources (guard from ST-06-05-01), and a bats test proves `task request:render` followed by `task state:commit` lands one commit on a local bare remote.

**Context.** The guard `guards.check_single_source_deletes` is in `kernel/tools/state/guards.py` (ST-06-05-01). Feed it the porcelain status of `rendered/`. On refusal: exit `2`, nothing staged or committed. The bats test uses the fixture TeamSpace Request, `CUSTOM=tests/fixtures/custom` and a temp clone of a bare repo as `STATE_ROOT`.

**Steps.**
1. Call the guard in `commit.commit` before `git add`.
2. Write the bats test: render, commit, check the remote log has one commit with trace lines; run again, check no new commit.
3. Delete the Request, render, commit: check the file is gone on the remote.

**TDD.**
- **RED** — Write: extend `kernel/tools/tests/state/test_state_commit.py` (deletes under `rendered/a/` and `rendered/b/` → exit 2, no commit) and `kernel/tools/tests/bats/state-commit.bats` (render+commit, re-run no-op, delete flow). Run: `pytest kernel/tools/tests/state/test_state_commit.py -q && bats kernel/tools/tests/bats/state-commit.bats` → must FAIL (guard not called; flow not wired).
- **GREEN** — Implement: the guard call and any Taskfile argument passing. Run: same command → must PASS.
- **REFACTOR** — Share bats setup (bare remote creation) in a helper file; tests stay green.

**Done when.**
- [ ] Multi-Source deletions are never committed.
- [ ] Render → commit → re-run → delete works offline through `task`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

## FT-07-02 — Secret scan

Delivers a secret scan inside the render: final manifests carry secret references only, and anything that looks like a secret value fails the render.

### ST-07-02-01 — Render fails on secret-looking values in final manifests

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0704, TK-0705 |

**Story.** As a security owner, I want the render to refuse secret values, so that no credential is ever stored in the state repo, which is a production key.

**Acceptance criteria.**
- Given a Request whose rendered manifest contains a fake GitHub token, a private key block or a `password:` literal, when I render (with or without `--dry-run`), then the exit code is `1` and nothing is written.
- Given a manifest with only references (`credentialsRef`, `secretRef`, `Kind/name` values), when I render, then the scan passes.

#### TK-0704 — Secret scan module with detectors and a reference allow-list

| Field | Value |
|---|---|
| Parent | ST-07-02-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | ST-00-04-01 |
| Refs | K-21, D-m, R7 |
| Files | `kernel/tools/state/secretscan.py`, `kernel/tools/tests/state/test_secretscan.py`, `kernel/tools/tests/fixtures/secretscan/` |

**Goal.** A pure function `scan(manifest) -> [findings]` that flags secret-looking values with the field path, and passes references.

**Context.** PRD 11.2: final manifests carry secret references only. Detectors (start set): GitHub token prefixes (`ghp_`, `gho_`, `ghs_`, `ghu_`, `github_pat_`); PEM private key headers (`-----BEGIN ... PRIVATE KEY-----`); JWT-like values (three base64url parts starting `eyJ`); Azure storage connection strings (`AccountKey=`); keys named `password`, `secret`, `token`, `clientSecret`, `apiKey` (case-insensitive) holding a non-empty literal. Allowed: keys ending `Ref` or `SecretRef`, values matching `#Ref` (`Kind/name`), and empty values. Findings never include the full value (show the first 4 characters and the length). Fixture values must be obviously fake.

**Steps.**
1. Implement detectors as a small table (name, test function).
2. Walk the manifest dict with field paths in sorted order.
3. Return findings `(field, detector, masked_value)`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/state/test_secretscan.py` with fixtures in `kernel/tools/tests/fixtures/secretscan/`. Cases: fake `ghs_` token in a tag → finding with `field: spec.tags.x`; PEM header in a label → finding; `spec.password: hunter2` → finding; `credentialsRef: azure-dev-identity` → no finding; `spec.target: Target/aks-cp-dev` → no finding; finding output never contains the full value. Run: `pytest kernel/tools/tests/state/test_secretscan.py -q` → must FAIL (no `secretscan` module).
- **GREEN** — Implement: `secretscan.py`. Run: `pytest kernel/tools/tests/state/test_secretscan.py -q` → must PASS.
- **REFACTOR** — Keep detectors data-driven so new ones are one line; tests stay green.

**Done when.**
- [ ] Every detector has a positive and a negative test.
- [ ] References pass; values are masked in findings.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-0705 — Run the secret scan in render step 6 and fail with a gate result

| Field | Value |
|---|---|
| Parent | ST-07-02-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0704, ST-06-01-01 |
| Refs | K-16, K-21, R7, R4 |
| Files | `kernel/tools/request/write.py`, `kernel/tools/tests/state/test_render_secretscan.py` |

**Goal.** Before any file is written (and in `--dry-run`), the render scans every final manifest; any finding → exit `1`, frozen gate result with rule `secret-scan`, nothing written.

**Context.** The scan runs in step 6 so it covers Capability, Blueprint (M2) and passthrough (M2) output alike. Because `--dry-run` is gate 4 on the PR, the user sees the failure before merge; the merge render repeats it as a backstop. The gate result reports gate `4` and the first finding's field; the human line lists the count.

**Steps.**
1. Call `secretscan.scan` for each manifest in `write.write` before writing or printing.
2. Convert findings to the frozen gate result; exit `1`.
3. Add a fixture Request with a fake token in a free-form field (for example a `TeamSpace` label or `ResourceGroup` tag).

**TDD.**
- **RED** — Write: `kernel/tools/tests/state/test_render_secretscan.py`. Cases: fixture ResourceGroup with a fake `ghp_` tag value → exit 1, rule `secret-scan`, `field: spec.tags.<key>`, no file in the state root; same with `--dry-run` → exit 1, nothing printed as a manifest; clean fixture → golden unchanged. Run: `pytest kernel/tools/tests/state/test_render_secretscan.py -q` → must FAIL (render writes the manifest).
- **GREEN** — Implement: the call in `write.py`. Run: `pytest kernel/tools/tests/state/test_render_secretscan.py -q` → must PASS.
- **REFACTOR** — Render goldens from ST-06-01-01 unchanged; `task test` green.

**Done when.**
- [ ] Secret values fail the render in both modes; nothing is written.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none (the secret scan reports as gate 4, D-ac).

## FT-07-03 — Argo CD #2 wiring

Delivers the generated Argo CD objects for Argo CD #2: per Source an AppProject and the `src-<source>` Namespace, plus one ApplicationSet over `rendered/*`, written into `custom/_generated/argocd/` and accepted by the cluster's server dry-run.

### ST-07-03-01 — AppProject per Source + ApplicationSet + `src-<source>` Namespace generated from Sources; server dry-run accepts them

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B, U |
| Tasks | TK-0706, TK-0707, TK-0708 |

**Story.** As a platform owner, I want Argo CD #2's projects and applications generated from the registered Sources, so that each overlay repo can only reach its own namespace and allowed kinds at runtime (the runtime half of gate 3).

**Acceptance criteria.**
- Given the fixture Source `team-payments` allowing `TeamSpace` and `ResourceGroup`, when `catalog:build` runs, then `custom/_generated/argocd/` holds an AppProject `source-team-payments` limited to namespace `src-team-payments` and those two kinds, a Namespace `src-team-payments`, and the ApplicationSet `opencp-rendered` in `argocd-targets`.
- Given a stale generated file, when `catalog:check` runs, then it fails.
- Given the generated files, when lane U runs `kubectl apply --dry-run=server` on the control-plane cluster, then every object is accepted.

#### TK-0706 — Generate the AppProject and the `src-<source>` Namespace per Source

| Field | Value |
|---|---|
| Parent | ST-07-03-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | ST-01-02-01, ST-01-03-02, ST-04-01-01, ST-04-03-01, ST-00-03-02 |
| Refs | K-11, K-21, D-c, D-i, D-w, D-y, BL-003, R7 |
| Files | `kernel/tools/state/argocd.py`, `kernel/tools/tests/state/test_argocd_wiring.py`, `kernel/tools/tests/golden/argocd/` |

**Goal.** For each `Source`, generate an AppProject `source-<source>` in namespace `argocd-targets` and a Namespace `src-<source>`, both deterministic.

**Context.** AppProject (fields from spike ST-00-03-02): `sourceRepos` = the state repo URL from `bindings.yaml` `state.repo`; `destinations` = one entry, server `https://kubernetes.default.svc`, namespace = the Source's `spec.controlNamespace`; `clusterResourceWhitelist` empty (Argo CD #2 creates no cluster-scoped objects; the Namespace is applied by Argo CD #1's wiring app, ST-09-03-03); `namespaceResourceWhitelist` = one `{group, kind}` per kind in `allow.kinds`, with the group taken from the Capability's `apiVersion` (catalog index, ST-04-03-01). `allow.kinds` patterns are expanded against catalog kinds. The Source's `controlNamespace` must be `src-<metadata.name>` (D-w), because the ApplicationSet template derives it from the folder name; a mismatch fails the build (exit `1`, rule `source-control-namespace`). Namespace gets label `opencp.dev/source: <source>`. Every file starts with `# GENERATED` (PRD 5). Argo CD #2 runs in `argocd-targets` with its own instance label (D-y).

**Steps.**
1. Implement `argocd.appproject(source, catalog, bindings)` and `argocd.namespace(source)`.
2. Serialize with sorted keys and the `# GENERATED` header; one file per object, file names `appproject-<source>.yaml` and `namespace-src-<source>.yaml`.
3. Create goldens for the fixture Source.

**TDD.**
- **RED** — Write: `kernel/tools/tests/state/test_argocd_wiring.py`. Cases: fixture Source → AppProject golden (destination namespace `src-team-payments`, whitelist `cloud.opencp.dev/ResourceGroup` and `tenancy.opencp.dev/TeamSpace`, empty cluster whitelist, state repo in `sourceRepos`); Namespace golden; `allow.kinds` with an unknown kind → exit 1 naming the kind; `controlNamespace: other` → exit 1, rule `source-control-namespace`; generate twice → same bytes. Run: `pytest kernel/tools/tests/state/test_argocd_wiring.py -q` → must FAIL (no `argocd` module).
- **GREEN** — Implement: `argocd.py` (AppProject and Namespace) and goldens. Run: `pytest kernel/tools/tests/state/test_argocd_wiring.py -q` → must PASS.
- **REFACTOR** — Reuse the catalog serializer from EP-04; tests stay green.

**Done when.**
- [ ] AppProject and Namespace goldens pass for the fixture Source.
- [ ] Bad Sources fail with clear results.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** AppProject field names and `argoproj.io/v1alpha1` on the pinned Argo CD version (spike ST-00-03-02); whether Argo CD #2 needs `sourceNamespaces` or any instance-label setting on AppProjects (BL-003).

#### TK-0707 — Generate the ApplicationSet and write wiring into `custom/_generated/argocd/`

| Field | Value |
|---|---|
| Parent | ST-07-03-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0706, ST-04-04-01 |
| Refs | K-05, K-11, K-14, D-c, D-k, D-y, R7 |
| Files | `kernel/tools/state/argocd.py`, `kernel/tools/catalog/build.py`, `kernel/tools/tests/state/test_argocd_wiring.py`, `kernel/tools/tests/golden/argocd/` |

**Goal.** Generate one ApplicationSet `opencp-rendered` in `argocd-targets` with a git directory generator over `rendered/*`, and make `catalog:build` write all wiring files into `<CUSTOM>/_generated/argocd/`, covered by the `catalog:check` drift check.

**Context.** Shape (archive v5 10.1, adapted): `spec.goTemplate: true`; generator `git` with `repoURL` = `bindings.yaml` `state.repo`, `revision` = `state.branch`, `directories: [{path: rendered/*}]`; template name `rendered-{{.path.basename}}`, `project: source-{{.path.basename}}`, source path `{{.path.path}}`, destination server `https://kubernetes.default.svc`, namespace `src-{{.path.basename}}`; `syncPolicy.automated` with `prune: true` (needed for `delete` mode) and `selfHeal: true`; and on the ApplicationSet itself `spec.syncPolicy.preserveResourcesOnDeletion: true`, so deleting or renaming the ApplicationSet never cascade-deletes every team's resources (PRD 8.6). Add a golden assertion for it. A `rendered/<x>/` folder with no matching Source has no AppProject, so its Application cannot sync (safe default). Argo CD #2 watches only `rendered/` (K-14). The output folder is the CUSTOM folder's `_generated/argocd/` (PRD 5); in the openCP repo tests run with `CUSTOM=tests/fixtures/custom` into a temp copy.

**Steps.**
1. Implement `argocd.applicationset(bindings)`.
2. Implement `argocd.generate(custom, catalog, bindings, out_dir)` writing every wiring file, and removing stale wiring files of deleted Sources.
3. Call it from `catalog:build` (EP-04 build module); make sure `catalog:check` compares this folder too.

**TDD.**
- **RED** — Write: extend `kernel/tools/tests/state/test_argocd_wiring.py`. Cases: ApplicationSet golden (namespace `argocd-targets`, generator path `rendered/*`, repo and branch from fixture bindings, project template `source-{{.path.basename}}`); `catalog:build` with the fixture CUSTOM writes three files under `_generated/argocd/`; removing the Source from a temp CUSTOM removes its two files; hand-editing a generated file → `catalog:check` exits 1. Run: `pytest kernel/tools/tests/state/test_argocd_wiring.py -q` → must FAIL (no ApplicationSet, not wired into build).
- **GREEN** — Implement: `applicationset`, `generate`, and the build call. Run: `pytest kernel/tools/tests/state/test_argocd_wiring.py -q` → must PASS.
- **REFACTOR** — Keep Argo CD field names in one place; `task catalog:check` green.

**Done when.**
- [ ] `catalog:build` writes AppProject, Namespace and ApplicationSet files into `<CUSTOM>/_generated/argocd/`.
- [ ] `catalog:check` catches stale wiring.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** ApplicationSet git directory generator fields and go-template variables (`.path.basename`, `.path.path`) on the pinned Argo CD version (spike ST-00-03-02); whether the `argocd.argoproj.io/manifest-generate-paths` annotation is wanted; the EP-04 build module name.

#### TK-0708 — Server dry-run check for the generated wiring (lane U)

| Field | Value |
|---|---|
| Parent | ST-07-03-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0707, ST-09-01-02, ST-09-02-01 |
| Refs | D-c, D-y, K-11, BL-003, R7 |
| Files | `tests/e2e/argocd-wiring-dryrun.sh` |

**Goal.** Prove that the control-plane cluster's API server accepts every generated Argo CD #2 wiring object with `kubectl apply --dry-run=server`.

**Context.** Argo CD #1 owns the Argo CD CRDs (D-y), installed by the seed (ST-09-02-01). The AppProject and ApplicationSet live in namespace `argocd-targets`, created when Argo CD #2 is installed (EP-09 wave 2). Operator access to the private cluster is from ST-09-01-02 (`az aks command invoke` or jump host). Input: the files generated by `task catalog:build CUSTOM=<bhhc-wc/opencp checkout>` (or the fixture CUSTOM when `bhhc-wc/opencp` is not ready). This task proves acceptance only; applying them is the opencp wiring app in ST-09-03-03.

**Steps.**
1. Write `tests/e2e/argocd-wiring-dryrun.sh`: precondition checks (CRDs `appprojects.argoproj.io` and `applicationsets.argoproj.io` exist, namespace `argocd-targets` exists, with a clear message if not), then `kubectl apply --dry-run=server -f <dir>` and a non-zero exit on any rejection.
2. Run it before the generated files exist (or against an empty dir) to record RED.
3. Generate the wiring, run again, record GREEN.

**TDD.**
- **RED** — Write: `tests/e2e/argocd-wiring-dryrun.sh`. Cases: generated folder missing or empty → fail; any object rejected by the server → fail. Run: `bash tests/e2e/argocd-wiring-dryrun.sh <CUSTOM>/_generated/argocd` before generation → must FAIL (no files).
- **GREEN** — Implement: run `task catalog:build CUSTOM=<custom>` to generate the wiring. Run: `bash tests/e2e/argocd-wiring-dryrun.sh <CUSTOM>/_generated/argocd` → must PASS (all objects accepted).
- **REFACTOR** — Make the script take the kube context and folder as arguments so EP-17 can reuse it.

**Done when.**
- [ ] Server dry-run accepts every generated AppProject, Namespace and the ApplicationSet.
- [ ] Any field the server rejects is fed back to TK-0706/TK-0707 and the answer recorded in `docs/decisions.md`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether `kubectl apply --dry-run=server` works through `az aks command invoke` with a local folder (files may need to be attached with its file option); that `argocd-targets` exists before ST-09-03-03 completes (if not, run this check right after Argo CD #2 is installed).

## FT-07-04 — Rerender and drift

Delivers `state:rerender` (render everything into a temp folder, show the diff, optionally open a PR), `state:drift` (exit `1` on any difference), and a scheduled drift workflow.

### ST-07-04-01 — `state:rerender` (diff, `--write` opens a PR) and `state:drift` (exit 1 on difference); scheduled drift workflow

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B |
| Tasks | TK-0709, TK-0710, TK-0711, TK-0712, TK-0717 |

**Story.** As a platform owner, I want to re-render all Requests and compare them with the state target, so that releases and `custom/` changes show their effect before merge and hand edits to the state target are found and undone.

**Acceptance criteria.**
- Given checkouts of every Source, when I run `task state:rerender`, then the diff between fresh renders and `rendered/` is printed and nothing is changed.
- Given `--write`, when there is a difference, then a branch with one commit per Source is pushed and a PR is opened through the `git-platform` port.
- Given a hand-edited file in `rendered/`, when I run `task state:drift`, then the exit code is `1` and the file is named.
- Given the scheduled workflow, when drift is found, then the run fails and a restoring PR is opened.

#### TK-0709 — `state:rerender`: render every Source into a temp root and print the diff

| Field | Value |
|---|---|
| Parent | ST-07-04-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-0703, ST-06-01-01 |
| Refs | K-15, K-16, D-k, R7 |
| Files | `kernel/tools/state/rerender.py`, `kernel/tools/tests/state/test_state_rerender.py`, `Taskfile.yml` |

**Goal.** Render every Request of every Source into a temporary state root and compare it with `<state-root>/rendered/`: added, changed and removed files, as a unified diff, exit `0`.

**Context.** Input: `CUSTOM`, `STATE_ROOT`, and a folder of Source checkouts (one subfolder per Source name; the workflow clones them; frozen argument in `docs/interfaces.md`). The release and commit annotations must reflect each Source checkout's HEAD commit and the current release, so a release change shows up as an annotation diff. Uses the render pipeline from ST-06-01-01 as a library, not by shelling out per file. Reads only `rendered/` from the state root, never `inventory/` (K-15). A Source with no checkout is a tool error (exit `2`).

**Steps.**
1. Implement `rerender.render_all(custom, sources_dir, tmp_root)`.
2. Implement `rerender.diff(state_root, tmp_root)` returning sorted `(op, path)` and a unified diff text.
3. Wire the `state:rerender` Taskfile stub.

**TDD.**
- **RED** — Write: `kernel/tools/tests/state/test_state_rerender.py` with two local Source repos. Cases: state matches fresh renders → empty diff, exit 0; a fixture default changed in CUSTOM → diff shows the changed field; a Request deleted in its Source repo → diff shows a removal; a Source missing from the sources folder → exit 2; the state root is unchanged after the run. Run: `pytest kernel/tools/tests/state/test_state_rerender.py -q` → must FAIL (no `rerender` module).
- **GREEN** — Implement: `rerender.py`. Run: `pytest kernel/tools/tests/state/test_state_rerender.py -q` → must PASS.
- **REFACTOR** — Share the file comparison with drift (TK-0711); tests stay green.

**Done when.**
- [ ] Rerender prints an accurate, stable diff and changes nothing.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Frozen `state:rerender` arguments (how Source checkouts are passed).

#### TK-0710 — `state:rerender --write`: push one commit per Source and open a PR

| Field | Value |
|---|---|
| Parent | ST-07-04-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0709, ST-08-02-01 |
| Refs | K-16, K-21, K-09, D-l, R7 |
| Files | `kernel/tools/state/rerender.py`, `kernel/tools/tests/state/test_state_rerender_write.py`, `kernel/tools/tests/fixtures/git-platform/` |

**Goal.** With `--write`, apply the diff on a new branch of the state repo as one commit per Source (trace lines with `Opencp-Trigger: rerender` by default, or the trigger the caller passes: `release`, `custom-changed`, `drift-restore`, D-ac), push it with the caller's token, and open a PR with the `git-platform` port command `open-pr`.

**Context.** One commit per Source keeps the single-Source deletion guard (ST-06-05-01) true for every commit. The branch name is derived from a hash of the diff (no clocks), for example `opencp/rerender-<sha8>`; if that branch already exists remotely, do nothing (exit 0). Push reuses `push.py` from TK-0702. `open-pr` comes from ST-08-02-01; offline tests use a fake adapter script with recorded output. The state repo's branch protection blocks pushes to `main` only, so the App can push a branch.

**Steps.**
1. Group the diff by Source; for each, write files, run the guard, commit with trace lines.
2. Push the branch; call `open-pr` with title `opencp: rerender (<n> Sources)` and the diff summary as body.
3. Skip everything when the diff is empty.

**TDD.**
- **RED** — Write: `kernel/tools/tests/state/test_state_rerender_write.py` with a bare remote and a fake adapter. Cases: diff in two Sources → branch with two commits, each touching one Source; fake adapter receives `open-pr` with the branch name; empty diff → no branch, no adapter call; same diff twice → second run exits 0 without a new PR. Run: `pytest kernel/tools/tests/state/test_state_rerender_write.py -q` → must FAIL (`--write` not implemented).
- **GREEN** — Implement: the `--write` path. Run: `pytest kernel/tools/tests/state/test_state_rerender_write.py -q` → must PASS.
- **REFACTOR** — Reuse `commit.message` for the trace lines; tests stay green.

**Done when.**
- [ ] `--write` opens one PR with one commit per Source.
- [ ] No PR when nothing differs or the same PR already exists.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `open-pr` arguments and output from ST-08-02-01; (`rerender` is an allowed `Opencp-Trigger` value, D-ac).

#### TK-0711 — `state:drift`: exit 1 on any difference

| Field | Value |
|---|---|
| Parent | ST-07-04-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0709 |
| Refs | K-15, K-16, R7 |
| Files | `kernel/tools/state/drift.py`, `kernel/tools/tests/state/test_state_drift.py`, `kernel/tools/tests/bats/state-drift.bats`, `Taskfile.yml` |

**Goal.** `task state:drift` runs the same comparison as rerender and exits `1` when any file differs (listing them), `0` when none does.

**Context.** Exit `1` here means "the state target does not match what the render would produce" (a hand edit, a missed render, or an unrendered release). `--json` prints the list of `(op, path)`. Never changes anything.

**Steps.**
1. Implement `drift.check(...)` on top of `rerender.diff`.
2. Wire the `state:drift` Taskfile stub.
3. Write the bats test for exit codes.

**TDD.**
- **RED** — Write: `kernel/tools/tests/state/test_state_drift.py` and `kernel/tools/tests/bats/state-drift.bats`. Cases: clean state → exit 0; hand-edited `rendered/` file → exit 1, path listed; extra unknown file in `rendered/<source>/` → exit 1; change only under `inventory/` → exit 0. Run: `pytest kernel/tools/tests/state/test_state_drift.py -q && bats kernel/tools/tests/bats/state-drift.bats` → must FAIL (no `drift` module).
- **GREEN** — Implement: `drift.py` and the Taskfile wiring. Run: same command → must PASS.
- **REFACTOR** — None beyond sharing the diff helper; tests stay green.

**Done when.**
- [ ] Drift exits `1` on every kind of difference under `rendered/` and ignores `inventory/`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-0712 — Scheduled drift workflow

| Field | Value |
|---|---|
| Parent | ST-07-04-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0710, TK-0711, ST-08-05-01, TK-0940 |
| Refs | D-f, D-l, D-x, K-25, R7 |
| Files | `.github/workflows/opencp-state-drift.yml`, `plugins/github/templates/opencp-state-drift-caller.yml`, `kernel/tools/tests/bats/workflow-state-drift.bats` |

**Goal.** A scheduled GitHub Actions workflow on the self-hosted runners runs `task state:drift`; on exit `1` it runs `task state:rerender --write` to open a restoring PR and the run is marked failed (the alert).

**Context.** Runs on the `opencp-ops-<env>` runner label (D-x, Q-39: the scheduled-jobs runner group, which mounts the state-writer key and allows this workflow; TK-0940) inside the control-plane cluster (D-f). Tokens: mint an `opencp-state-writer` installation token from the ESO-mounted key the same way the merge workflow does (ST-08-05-01), and use that same `opencp-state-writer` token for `open-pr` (Pull requests: write in M2 for drift-restore PRs, PRD 11.1); clone `bhhc-wc/opencp` and the Source repos with an `opencp-reader` token; ops runners hold no `opencp-gates` key (D-x); never use GitHub secrets for keys (D-x). Uses the concurrency group `opencp-state`, which serializes only within `bhhc-wc/opencp` (PRD 8.3); a merge render in an overlay repo can still run at the same time, so a drift found mid-render is fixed by the restoring PR. Logic stays in `task` targets (K-25); the YAML only calls `task`. Also allows `workflow_dispatch` for manual runs.

**Steps.**
1. Write the reusable workflow (`on: workflow_call`, input `env`, D-ag; a `schedule` run has no inputs, so the schedule lives in a caller template `plugins/github/templates/opencp-state-drift-caller.yml` with `schedule` (cron) + `workflow_dispatch` that calls it with `uses: <org>/opencp/.github/workflows/opencp-state-drift.yml@main`, the same pattern as TK-1508): `concurrency: opencp-state`, `runs-on: opencp-ops-${{ inputs.env }}`, checkout openCP, the state repo and every Source, then `task state:drift`, then on failure `task state:rerender --write` with trigger `drift-restore` (trace line `Opencp-Trigger: drift-restore`, D-ac) and `exit 1`.
2. Write a bats test that runs `actionlint` and checks the file only calls `task` for logic.

**TDD.**
- **RED** — Write: `kernel/tools/tests/bats/workflow-state-drift.bats`. Cases: both files exist; `actionlint` passes on both (template after placeholder fill); the reusable `on` keys equal `[workflow_call]`, `runs-on` equals `opencp-ops-${{ inputs.env }}` and `concurrency` group is `opencp-state`; the template has `schedule` and `workflow_dispatch`; every `run:` step that does work starts with `task `. Run: `bats kernel/tools/tests/bats/workflow-state-drift.bats` → must FAIL (files missing).
- **GREEN** — Implement: `.github/workflows/opencp-state-drift.yml` and the caller template. Run: `bats kernel/tools/tests/bats/workflow-state-drift.bats` → must PASS.
- **REFACTOR** — Reuse the token-minting step or composite action from ST-08-05-01; live proof: one `workflow_dispatch` run with a hand-edited state file opens a PR (record the run URL in `tracker.md`).

**Done when.**
- [ ] `actionlint` clean; the workflow only calls `task` for logic.
- [ ] A dispatched run on a drifted state repo fails and opens a restoring PR.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** How the Source list for checkout is produced in the workflow (from `custom/sources/` in `bhhc-wc/opencp`); the cron schedule to use; (settled: `open-pr` on the state repo uses `opencp-state-writer`, PRD 11.1); who merges the restoring PR, given that only the App may push to `main` (BL-030).

#### TK-0717 — Re-render workflow for release and `custom/` changes in `bhhc-wc/opencp`

| Field | Value |
|---|---|
| Parent | ST-07-04-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0710, TK-0940 |
| Refs | D-ak, D-ac, D-x, K-16, R7, BL-029 |
| Files | `.github/workflows/opencp-rerender.yml`, `plugins/github/templates/opencp-rerender-caller.yml`, `kernel/tools/tests/bats/workflow-rerender.bats` |

**Goal.** When a release PR or a `custom/` change is opened in `bhhc-wc/opencp`, the PR shows how the rendered orders would change; after it merges, a state-repo PR with the new rendered files is opened (TK-0710) (PRD 8.4, D-ak, Q-44).

**Context.** `opencp-rerender.yml` is a reusable workflow (`on: workflow_call`, inputs `env` (D-ag) and `mode` = `diff` | `apply`). A caller template `plugins/github/templates/opencp-rerender-caller.yml`, placed in `.github/workflows/` of the customer copy (ours: `bhhc-wc/opencp`), triggers it on `pull_request` and on `push` to `main` (paths `custom/**`, `releases/**`) with `uses: <org>/opencp/.github/workflows/opencp-rerender.yml@main` (an absolute ref, never `./`), so the runner-group pin on `main` matches even for a PR run (same pattern as TK-1508; `# VERIFY` the `job_workflow_ref` GitHub reports for a same-repo PR). `${{ inputs.* }}` exists only under `workflow_call`, which is one more reason the jobs live in the reusable file. Job `diff` (mode `diff`): renders the affected Requests twice (base branch and PR head), runs `task state:rerender` in diff-only mode and posts the difference as a PR comment through `git:comment-pr`. It must read the private request repos, so it runs on `opencp-pr-${{ inputs.env }}` with the gates key (Contents read on overlay repos, PR comments), never next to a write key. It skips PRs opened by `opencp-bot`: on release-fetch PRs the render diff comment comes from TK-1507, so it is not posted twice. Job `apply` (mode `apply`): runs `task state:rerender --write` with trigger `release` (when `releases/**` changed) or `custom-changed` (D-ac) on `opencp-ops-${{ inputs.env }}` (state-writer key, TK-0940); `concurrency: opencp-state`; `--write` opens a PR on the state repo (TK-0710). Extend TK-0915's allowed-workflow list (PR group) and TK-0940's (ops group) with this workflow file on `main`. Logic stays in `task` targets (K-25).

**Steps.**
1. Write the bats test first.
2. Write the reusable `opencp-rerender.yml` with the two jobs, and the caller template.
3. Add the workflow ref to both runner groups' allowed lists (one line each in the scripts of TK-0915 and TK-0940).

**TDD.**
- **RED** — Write: `kernel/tools/tests/bats/workflow-rerender.bats`. Cases: both files exist; `actionlint` clean on the reusable file and on the template after placeholder fill; reusable `on` keys equal `[workflow_call]` with inputs `env` and `mode`; job `diff` runs only when `mode == diff`, has `runs-on` equal to `opencp-pr-${{ inputs.env }}` and skips PRs authored by `opencp-bot`; job `apply` runs only when `mode == apply`, has `runs-on` equal to `opencp-ops-${{ inputs.env }}` and uses `concurrency: opencp-state`; the trigger value is `release` when `releases/**` changed, else `custom-changed`; the template triggers on `pull_request` and on `push` to `main` with paths `custom/**`, `releases/**` and calls the reusable workflow by an absolute `@main` ref; no `secrets.` reference; every `run:` starts with `task `. Run: `bats kernel/tools/tests/bats/workflow-rerender.bats` → must FAIL (files missing).
- **GREEN** — Implement: steps 2 and 3. Run: `bats kernel/tools/tests/bats/workflow-rerender.bats` → must PASS.
- **REFACTOR** — Share the env input name with the request workflows.

**Done when.**
- [ ] The workflow passes the bats test and `actionlint`.
- [ ] Both runner groups list it.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** How the `diff` job selects the affected Requests (all Sources, or only those whose Targets/Policies changed) without reading `inventory/` (K-15) `# VERIFY`. Who merges the state-repo PR that `--write` opens, given that only the App may push to `main` (BL-030) `# VERIFY`.

## FT-07-05 — In-repo mode

Delivers the `custom/state/` state target mode in `bhhc-wc/opencp`: the same render bytes as separate-repo mode, Argo CD #2 wiring that points at it, and both guardrails (Argo CD #1 exclusion and a CI check against human commits).

### ST-07-05-01 — `custom/state/` mode with both guardrails; same bytes as separate-repo mode

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B, U |
| Tasks | TK-0713, TK-0714, TK-0715, TK-0716 |

**Story.** As a customer who wants fewer repos, I want the state target to live under `custom/state/` in my live repo, so that I can run openCP without a separate state repo while keeping bot-only writes.

**Acceptance criteria.**
- Given `bindings.yaml` `state.mode: in-repo` and `path: custom/state/`, when I render and commit, then files land under `custom/state/rendered/` with the same bytes as separate-repo mode.
- Given in-repo mode, when `catalog:build` runs, then the ApplicationSet points at the live repo and `custom/state/rendered/*`.
- Given a human commit touching `custom/state/**`, when CI runs, then the check fails.
- Given the Argo CD #1 Application for the live repo, when the guard check runs, then it fails unless `custom/state/**` is excluded.

#### TK-0713 — Render and commit into `custom/state/` from `bindings.yaml`; same bytes test

| Field | Value |
|---|---|
| Parent | ST-07-05-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0703, ST-06-01-01, ST-01-03-02 |
| Refs | D-k, D-u, K-14, K-21, R7 |
| Files | `kernel/tools/state/stateroot.py`, `kernel/tools/state/commit.py`, `kernel/tools/tests/state/test_inrepo_mode.py` |

**Goal.** Resolve the state root from `bindings.yaml` for both modes, so render and `state:commit` work under `custom/state/` in `bhhc-wc/opencp`, and prove both modes produce identical file bytes.

**Context.** `bindings.yaml` `state`: `mode: separate-repo | in-repo`; in-repo uses `path: custom/state/` inside the live repo (D-k, D-u). `--state-root` on the CLI still wins. In in-repo mode `state:commit` stages only `custom/state/rendered/`, and the commit goes to the live repo's `main` with the `opencp-state-writer` App (installed on `bhhc-wc/opencp` in M2, PRD 11.1). The render never starts from a push that only touches `custom/state/**` (enforced in TK-0715's workflow guidance).

**Steps.**
1. Implement `stateroot.resolve(bindings, custom, cli_state_root)` returning `(repo_root, rendered_prefix)`.
2. Use it in render (TK-0604 code) and `commit.py` (stage path depends on mode).
3. Write the parity test.

**TDD.**
- **RED** — Write: `kernel/tools/tests/state/test_inrepo_mode.py`. Cases: in-repo bindings → render writes `custom/state/rendered/team-payments/teamspace/team-payments-dev.yaml`; its bytes equal the separate-repo golden from TK-0605; `state:commit` in in-repo mode stages nothing outside `custom/state/rendered/`; a change elsewhere in the live repo is not committed; CLI `--state-root` overrides bindings. Run: `pytest kernel/tools/tests/state/test_inrepo_mode.py -q` → must FAIL (no `stateroot` module).
- **GREEN** — Implement: `stateroot.py` and the commit change. Run: `pytest kernel/tools/tests/state/test_inrepo_mode.py -q` → must PASS.
- **REFACTOR** — Remove any duplicate state-root logic from render and commit; all goldens unchanged.

**Done when.**
- [ ] Both modes write byte-identical manifests.
- [ ] In-repo commits touch only `custom/state/rendered/`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The `state` block field names in `#Bindings` (ST-01-03-02).

#### TK-0714 — Wiring for in-repo mode and the Argo CD #1 exclusion check

| Field | Value |
|---|---|
| Parent | ST-07-05-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0707, TK-0713 |
| Refs | D-b, D-c, D-y, K-14, R7 |
| Files | `kernel/tools/state/argocd.py`, `kernel/tools/state/guardrails.py`, `kernel/tools/tests/state/test_argocd_wiring.py`, `kernel/tools/tests/state/test_guardrails.py`, `kernel/tools/tests/golden/argocd/` |

**Goal.** In in-repo mode the generated ApplicationSet and AppProjects point at the live repo and `custom/state/rendered/*`; and a check command fails when a given Argo CD #1 Application that reads the live repo does not exclude `custom/state/**` (guardrail 1, PRD 9.3).

**Context.** Guardrail 1: Argo CD #1 must never sync `custom/state/**`. The Application itself is lane U's file (under `runtime/` or `plugins/*/install/`); this task delivers the check tool `guardrails.py argocd-exclude <application.yaml>` and its tests, and CI runs it on the openCP repo's Argo CD #1 Applications. The ApplicationSet path changes to `custom/state/rendered/*`, so `.path.basename` is still the Source name.

**Steps.**
1. In `argocd.py`, pick `repoURL` and the directory path from the resolved state root.
2. Implement `guardrails.check_argocd_exclude(app)`: passes when the Application's source does not read `custom/state/` (path elsewhere) or its directory exclude covers `custom/state/**`.
3. Add the in-repo goldens.

**TDD.**
- **RED** — Write: extend `kernel/tools/tests/state/test_argocd_wiring.py` (in-repo ApplicationSet golden: live repo URL, path `custom/state/rendered/*`) and write `kernel/tools/tests/state/test_guardrails.py` (Application with exclude → pass; without exclude reading the repo root → exit 1; Application pointing at `plugins/` only → pass). Run: `pytest kernel/tools/tests/state/test_argocd_wiring.py kernel/tools/tests/state/test_guardrails.py -q` → must FAIL (in-repo not handled; no `guardrails` module).
- **GREEN** — Implement: the generator branch and `guardrails.py`. Run: same command → must PASS.
- **REFACTOR** — Separate-repo goldens unchanged; `task catalog:check` green.

**Done when.**
- [ ] In-repo wiring goldens pass.
- [ ] The exclusion check fails on an Application that would sync `custom/state/**`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The Argo CD Application field for excluding paths (`spec.source.directory.exclude` glob syntax) on the pinned Argo CD version.

#### TK-0715 — CI guard: human commits under `custom/state/**` fail

| Field | Value |
|---|---|
| Parent | ST-07-05-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0713, ST-08-05-01 |
| Refs | K-21, K-23, K-25, D-l, D-aj, R7 |
| Files | `kernel/tools/state/guardrails.py`, `kernel/tools/tests/state/test_guardrails.py`, `.github/workflows/opencp-state-guard.yml`, `kernel/tools/tests/bats/workflow-state-guard.bats` |

**Goal.** A reusable workflow, called from `bhhc-wc/opencp`, fails any PR or push whose commits touch `custom/state/**` unless every such commit is authored by the `opencp-state-writer` bot (guardrail 2, PRD 9.3).

**Context.** The check runs `guardrails.py human-commits --base <sha> --head <sha>`: for each commit in the range that touches `custom/state/**`, the author must be the bot identity. Logic lives in Python behind a `task` call (K-25); the workflow YAML only calls it. The live repo's render (merge) workflow must also ignore pushes that only touch `custom/state/**`, so a render never starts from a push to the state target (PRD 8.4).

**Steps.**
1. Implement `guardrails.check_human_commits(repo, base, head, bot_identity)`.
2. Write `.github/workflows/opencp-state-guard.yml` (`on: workflow_call`), running on GitHub-hosted runners (`runs-on: ubuntu-latest`) with `permissions: contents: read` and only the built-in `GITHUB_TOKEN`; no App key, no self-hosted runner (D-aj, Q-43).
3. Document in the workflow's header how `bhhc-wc/opencp` calls it, and that the merge caller workflow needs `paths-ignore: custom/state/**`.

**TDD.**
- **RED** — Write: extend `kernel/tools/tests/state/test_guardrails.py` with a temp git repo (human commit touching `custom/state/rendered/x.yaml` → exit 1 naming the commit; bot commit there → exit 0; human commit elsewhere → exit 0) and `kernel/tools/tests/bats/workflow-state-guard.bats` (file exists, `actionlint` clean, `workflow_call` trigger, `runs-on: ubuntu-latest`, `permissions` exactly `contents: read`, no `secrets.` reference). Run: `pytest kernel/tools/tests/state/test_guardrails.py -q && bats kernel/tools/tests/bats/workflow-state-guard.bats` → must FAIL (no check, no workflow).
- **GREEN** — Implement: the check and the workflow. Run: same command → must PASS.
- **REFACTOR** — Share git helpers with `commit.py`; live proof in `bhhc-wc/opencp` with one human test PR (record the failed check URL in `tracker.md`).

**Done when.**
- [ ] Human commits under `custom/state/**` fail the check; bot commits pass.
- [ ] The reusable workflow is `actionlint` clean.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The bot author identity GitHub records for commits pushed with the App token (and for API-made Verified commits from ST-08-07-01); how the check is made required in `bhhc-wc/opencp` (repo settings are lane U); that the org allows GitHub-hosted runners for private repos (D-aj) `# VERIFY`.

#### TK-0716 — Exclude `custom/state/` from Argo CD #1 and point Argo CD #2 at it (lane U)

| Field | Value |
|---|---|
| Parent | ST-07-05-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 1.5h |
| Depends on | TK-0714, ST-09-03-03 |
| Refs | D-k, K-14, K-21, R7 |
| Files | `runtime/apps/33-opencp-wiring.yaml`, `tests/e2e/platform/in-repo-guardrails.bats` |

**Goal.** Guardrail 1 of in-repo mode is live: the Argo CD #1 Application that syncs `bhhc-wc/opencp` never applies anything under `custom/state/`, and Argo CD #2's ApplicationSet reads `custom/state/rendered/*` when `bindings.yaml` says `state.mode: in-repo`.

**Context.** PRD 9.3. Two Applications must never apply the same resources. Argo CD #1 syncs `custom/_generated/argocd/` from `bhhc-wc/opencp`; with in-repo mode the state lives in the same repo under `custom/state/`. The ApplicationSet itself is generated by lane B (ST-07-03-01); this task changes only lane U's Application definition and proves both guardrails on the live cluster. Guardrail 2 (CI rejects human commits under `custom/state/**`) is TK-0715's check, wired as a required status check on `bhhc-wc/opencp`.

**Steps.**
1. Write `tests/e2e/platform/in-repo-guardrails.bats` first.
2. In `runtime/apps/33-opencp-wiring.yaml`, limit the source to `custom/_generated/argocd/` and add an explicit exclude for `custom/state/**` (`# VERIFY` the Argo CD directory include/exclude fields).
3. Switch a test `bhhc-wc/opencp` branch to `state.mode: in-repo`, run `task catalog:build`, merge, and let Argo CD #2 pick up the regenerated ApplicationSet.
4. Make TK-0715's check a required status check on `bhhc-wc/opencp` `main`.

**TDD.**
- **RED** — Write: `tests/e2e/platform/in-repo-guardrails.bats`. Cases: the Argo CD #1 wiring Application's managed resources contain nothing whose source path starts with `custom/state/`; the Argo CD #2 ApplicationSet generator path is `custom/state/rendered/*` in in-repo mode; a human commit touching `custom/state/` on a PR to `bhhc-wc/opencp` gets a failing required check. Run: `bats tests/e2e/platform/in-repo-guardrails.bats` → must FAIL (no exclude, generator still on the state repo, check not required).
- **GREEN** — Implement: steps 2 to 4. Run: `bats tests/e2e/platform/in-repo-guardrails.bats` → must PASS.
- **REFACTOR** — Switch the test branch back to `separate-repo`; both modes keep passing their own bats file.

**Done when.**
- [ ] Argo CD #1 never applies files from `custom/state/`.
- [ ] Argo CD #2 syncs `custom/state/rendered/*` in in-repo mode.
- [ ] A human commit under `custom/state/` is blocked by a required check.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Argo CD Application `directory.include`/`directory.exclude` fields on the pinned version; required status check name of TK-0715's workflow.
