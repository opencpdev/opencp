# EP-11 — Inventory (status writer, git-files, Dolt)

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Record what exists. A small status writer watches XRs of openCP kinds, turns each into an Entity (PRD 10.1), and writes it through the `inventory-store` port only when something meaningful changed, grouping bursts into one commit. In M1 the `git-files` adapter writes Entity files under `inventory/` in the state repo with the `opencp-state-writer` App key from ESO. In M2 the `dolt` adapter adds one row per Entity with Dolt history, and both adapters can run at once. Inventory is never read to decide desired state (K-15).

**Lanes.** B (status writer code, adapters, image), U (deployment, live proof)   **Milestones.** M1, M2   **Task range.** TK-1101..TK-1199

**Exit criteria (M1).**
- Offline tests with recorded watch events prove: 10 identical events → 1 commit; a phase change → 1 more; delete removes the Entity; orphan marks it `orphaned`.
- The status writer runs in `opencp-system` with the state-writer key from ESO, and the live demo XRs produce Entity files in `opencp-state` `inventory/` in commits that touch only `inventory/`.

**Exit criteria (M2).**
- The `dolt` adapter passes its tests against a local Dolt.
- Live: both adapters on; the same Entity is in git and Dolt, and a Dolt history query shows `provisioning` → `ready`.

```
 XR events (watch, by API group)
        |
        v
  entity.py  XR -> Entity (pure)      -->  change filter + debounce (window, injected clock)
                                                   |
                                    one batch per window
                                                   v
                              inventory-store port: write(batch) / delete
                                 |                          |
                         git-files adapter              dolt adapter (M2)
                   inventory/<ns>/<kind>/<name>.yaml   table entities + DOLT_COMMIT
                   one commit, push via git-platform
```

## FT-11-01 — Status writer

The status writer core (mapping, change filter, debounce, delete/orphan, watch loop), the `git-files` adapter, its container image, and its live deployment.

### ST-11-01-01 — Status writer core + `git-files` adapter, tested offline with recorded events (debounce, phase change, delete)

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-1101, TK-1102, TK-1103, TK-1104, TK-1105, TK-1106, TK-1107 |

**Story.** As a platform engineer, I want a debounced writer that turns XR status into Entity files, so that inventory in git is accurate without a commit storm.

**Acceptance criteria.**
- Given a recorded stream of 10 identical XR events, when replayed, then exactly one inventory commit is made.
- Given a phase change in the stream, when replayed, then exactly one more commit is made.
- Given an XR deletion with mode `delete`, when replayed, then the Entity file is removed; with mode `orphan`, then the Entity stays with phase `orphaned`.
- Given any inventory commit, when inspected, then it touches only files under `inventory/`.

#### TK-1101 — Map an XR to an Entity and choose the controller style

| Field | Value |
|---|---|
| Parent | ST-11-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | ST-00-04-01, ST-00-04-02 |
| Refs | K-03, K-15, K-20, R9 |
| Files | `kernel/tools/inventory/__init__.py`, `kernel/tools/inventory/entity.py`, `kernel/tools/tests/test_inventory_entity.py`, `kernel/tools/tests/fixtures/inventory/xr/`, `kernel/tools/tests/fixtures/inventory/golden/` |

**Goal.** A pure function turns one XR object (as returned by the Kubernetes API) into an Entity dict in the frozen format (PRD 10.1, `docs/interfaces.md` item 7), and the kopf-vs-plain-watch choice is recorded.

**Context.** Field sources: `metadata.name`, `metadata.namespace` from the XR; `metadata.owner` = the final manifest's `opencp.dev/owner` annotation (PRD 8.3, 10.1); `spec.kind` = XR kind; `spec.target` = `spec.target`; `spec.request` from annotations `opencp.dev/source`, `opencp.dev/request-path`, `opencp.dev/request-commit` (PRD 8.3); `spec.deliveredBy` = `Block/` + `spec.resolved.block`; `status.outputs` from the XR status fields that mirror the Capability outputs (XRD status from outputs, ST-04-02-02); `status.lastChanged` = the `lastTransitionTime` of the Ready condition (not wall clock, so replays are deterministic). Phase: `deletionTimestamp` set → `deleting`; `Ready=True` → `ready`; `Synced=False` or `Ready=False` with a failure reason → `failed`; else `provisioning`. Controller choice: plain `kubernetes` client watch loop versus kopf; write the choice and the reason in `docs/decisions.md` (PRD 10.1 leaves it to this task). Proposed: plain watch loop (fewer moving parts, easy to replay recorded events).

**Steps.**
1. Write XR fixtures (TeamSpace ready, ResourceGroup provisioning, failed, deleting) and golden Entities first.
2. Implement `entity.py` (`to_entity(xr) -> dict`, `phase(xr) -> str`).
3. Record the controller choice in `docs/decisions.md`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_inventory_entity.py`. Cases: TeamSpace XR with `Ready=True` → Entity equals `golden/teamspace-ready.yaml` (the PRD 10.1 example); ResourceGroup without Ready → phase `provisioning`; `Synced=False` → `failed`; `deletionTimestamp` → `deleting`; missing `opencp.dev/source` annotation → `ValueError` naming the XR (hand-applied XR, never inventoried silently); output key order stable when dumped with sorted keys; `lastChanged` equals the Ready condition's `lastTransitionTime`. Run: `pytest -q kernel/tools/tests/test_inventory_entity.py` → must FAIL (`ModuleNotFoundError: inventory.entity`).
- **GREEN** — Implement: `entity.py`. Run: `pytest -q kernel/tools/tests/test_inventory_entity.py` → must PASS.
- **REFACTOR** — Table-driven phase rules; one constant list of annotation names shared with the render's frozen list.

**Done when.**
- [ ] Golden Entity equals the PRD 10.1 example for the TeamSpace fixture.
- [ ] Phase mapping covers the four cases; hand-applied XRs are rejected with a clear error.
- [ ] Controller choice recorded in `docs/decisions.md`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Crossplane XR condition types and failure reasons on the pinned version (`Ready`, `Synced`, reason `ReconcileError`) `# VERIFY`. Where XR outputs appear in XR status (field names from the generated XRD, ST-04-02-02) `# VERIFY`.

#### TK-1102 — Filter meaningful changes and debounce them

| Field | Value |
|---|---|
| Parent | ST-11-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-1101 |
| Refs | K-20, R9 |
| Files | `kernel/tools/inventory/debounce.py`, `kernel/tools/tests/test_inventory_debounce.py`, `kernel/tools/tests/fixtures/inventory/events/` |

**Goal.** A debouncer receives Entity updates keyed by `<namespace>/<kind>/<name>`, drops those where phase, outputs and owner did not change, and emits one batch per time window.

**Context.** "Meaningful change" (PRD 10.1, K-20): created, phase changed, outputs changed, owner changed, deleted. Changes only to `resourceVersion`, `managedFields` or `lastChanged` alone are not meaningful. The window length is a setting (default 10 s, record in `docs/decisions.md`). The clock is injected so tests are instant. Recorded events are JSON Lines files in `fixtures/inventory/events/` (`{"type": "MODIFIED", "object": {...}}`, the shape a Kubernetes watch returns). Start-up: the first full list after a restart must not cause a commit if the Entity files already match (the git-files adapter compares content, TK-1103; the debouncer starts with an empty cache).

**Steps.**
1. Write event fixtures `ten-identical.jsonl`, `phase-change.jsonl`, `outputs-change.jsonl`, `rv-only.jsonl`, `burst-two-objects.jsonl` and tests first.
2. Implement `debounce.py` (`Debouncer(window, clock)`, `.offer(entity)`, `.offer_delete(key, mode)`, `.flush_due() -> list[Batch]`).

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_inventory_debounce.py`. Cases: `ten-identical` replayed → 1 batch with 1 entity; `phase-change` (5 × provisioning then 5 × ready) → 2 batches; `outputs-change` → 2 batches; `rv-only` (only resourceVersion differs) → 1 batch; `burst-two-objects` inside one window → 1 batch with 2 entities; events across two windows → 2 batches; batch content sorted by key. Run: `pytest -q kernel/tools/tests/test_inventory_debounce.py` → must FAIL (`debounce` module missing).
- **GREEN** — Implement: `debounce.py`. Run: `pytest -q kernel/tools/tests/test_inventory_debounce.py` → must PASS.
- **REFACTOR** — A small `fingerprint(entity)` over phase, outputs, owner used for comparison.

**Done when.**
- [ ] 10 identical events → 1 batch; a phase change → 1 more.
- [ ] Non-meaningful changes are dropped; bursts are grouped.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1103 — Write Entity files and commit them with the `git-files` adapter

| Field | Value |
|---|---|
| Parent | ST-11-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-1102, ST-08-02-01 |
| Refs | K-14, K-15, K-20, K-21, D-l, R9 |
| Files | `plugins/git-files/plugin.yaml`, `plugins/git-files/adapters/inventory-store/git_files.py`, `plugins/git-files/adapters/inventory-store/tests/test_git_files.py`, `kernel/tools/inventory/store.py` |

**Goal.** The `inventory-store` port interface and its `git-files` adapter: one batch → Entity files under `<state root>/inventory/<namespace>/<kind>/<name>.yaml`, one commit touching only `inventory/`, pushed through the `git-platform` port with retry.

**Context.** Port interface in `kernel/tools/inventory/store.py`: `write(batch)` where a batch holds upserts and deletes. File content: the header `# GENERATED by the status writer. Do not edit.` then YAML with sorted keys (PRD 10.1). Path uses the lowercase kind (`teamspace`), matching the PRD example. No file change → no commit. Commit message per PRD 10.1: one Entity → `inventory: <namespace>/<Kind>/<name> <phase>` with trailers `Opencp-Entity: <namespace>/<Kind>/<name>` and `Opencp-Phase: <phase>`; a debounced batch → `inventory: <n> entities` with one trailer pair per Entity. Push: `git-platform push` with the state-writer App dir; on `push-rejected`: `git pull --rebase` (safe because only `inventory/` is touched and the render never touches it), retry up to 3 times, then exit 2. The adapter must refuse to stage any path outside `inventory/` (guard). Tests use a local bare repo and the adapter's `--remote-url file://` option.

**Steps.**
1. Write tests first (temp state repo clone + bare remote).
2. `store.py`: port interface and adapter loading by name from `bindings.yaml` `ports.inventory-store.default`.
3. `git_files.py`: write, delete, stage only `inventory/`, commit, push, retry.
4. `plugins/git-files/plugin.yaml`: `provides.adapters: [inventory-store]`.

**TDD.**
- **RED** — Write: `plugins/git-files/adapters/inventory-store/tests/test_git_files.py`. Cases: one-entity batch → file at `inventory/src-team-payments/teamspace/team-payments-dev.yaml` equal to the golden from TK-1101 plus header; one commit; `git show --name-only` lists only `inventory/` paths; same batch again → no new commit; batch with a delete → file removed in one commit; remote moved ahead (another commit in `rendered/`) → rebase and push succeed, both commits on remote; a crafted entity whose path would escape `inventory/` (`../rendered/x`) → `ValueError`, nothing committed; push failing 4 times → exit 2. Run: `pytest -q plugins/git-files/adapters/inventory-store/tests/test_git_files.py` → must FAIL (module missing).
- **GREEN** — Implement: `store.py`, `git_files.py`, `plugin.yaml`. Run: `pytest -q plugins/git-files/adapters/inventory-store/tests/ kernel/tools/tests/` → must PASS.
- **REFACTOR** — Separate "plan changes" (pure) from "apply to git" (side effects) for easier tests.

**Done when.**
- [ ] Entity files match the frozen format; commits touch only `inventory/`.
- [ ] No change → no commit; push conflicts are retried.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Plugin name `git-files` for the adapter (PRD 4.4 names the adapter, not the plugin folder); record in `docs/decisions.md`. The commit message format is frozen in PRD 10.1.

#### TK-1104 — Generate the inventory index files

| Field | Value |
|---|---|
| Parent | ST-11-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 1.5h |
| Depends on | TK-1103 |
| Refs | K-20, R9 |
| Files | `plugins/git-files/adapters/inventory-store/index.py`, `plugins/git-files/adapters/inventory-store/git_files.py`, `plugins/git-files/adapters/inventory-store/tests/test_index.py` |

**Goal.** In the same commit as Entity changes, the adapter regenerates `inventory/index/by-owner.yaml`, `by-kind.yaml` and `by-target.yaml` (PRD 9.1).

**Context.** Each index maps a key (owner, kind, target) to a sorted list of Entity paths. Rebuilt from all Entity files on disk after applying the batch (not incrementally), so it is always consistent. GENERATED header, sorted keys, no timestamps. An empty inventory gives empty maps.

**Steps.**
1. Write tests first.
2. Implement `index.py` and call it from `git_files.py` before staging.

**TDD.**
- **RED** — Write: `plugins/git-files/adapters/inventory-store/tests/test_index.py`. Cases: two Entities with different kinds and the same owner → `by-owner` has one key with two paths, `by-kind` has two keys; deleting an Entity removes it from all three; rebuild twice → identical bytes; index files are in the same commit as the Entity change. Run: `pytest -q plugins/git-files/adapters/inventory-store/tests/test_index.py` → must FAIL (`index` module missing).
- **GREEN** — Implement: `index.py`, hook in `git_files.py`. Run: `pytest -q plugins/git-files/adapters/inventory-store/tests/` → must PASS.
- **REFACTOR** — One generic `build_index(entities, key_fn)`.

**Done when.**
- [ ] Three index files are generated and committed with Entity changes.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none (index file names `by-owner.yaml`, `by-kind.yaml`, `by-target.yaml` are frozen in PRD 10.1).

#### TK-1105 — Handle delete and orphan, and implement `inventory:write`

| Field | Value |
|---|---|
| Parent | ST-11-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-1103 |
| Refs | K-19, K-20, R5, R9 |
| Files | `kernel/tools/inventory/handlers.py`, `kernel/tools/inventory.py`, `kernel/tools/tests/test_inventory_delete_orphan.py`, `kernel/tools/tests/fixtures/inventory/events/delete-mode.jsonl`, `kernel/tools/tests/fixtures/inventory/events/orphan-mode.jsonl` |

**Goal.** On an XR `DELETED` event the writer removes the Entity when `spec.resolved.deletion` is `delete` and writes phase `orphaned` when it is `orphan`; `task inventory:write` writes Entities from XR files for one-off use and tests.

**Context.** PRD 10.1: "On delete: `delete` removes the Entity, `orphan` marks it `orphaned`." The deletion mode is read from the XR's own `spec.resolved.deletion` (filled by the render, PRD 6.5). `block` mode never reaches a delete event without approval; treat it like `delete` for inventory. `task inventory:write -- --from <xr.yaml|dir> --state-root <dir>` runs mapping → one batch → adapter (no debounce), used by tests and for a manual backfill. `task inventory:write` calls `kernel/tools/inventory.py` (stub from ST-00-02-02).

**Steps.**
1. Write event fixtures and tests first.
2. `handlers.py`: `on_event(event) -> debouncer call`.
3. `inventory.py write` CLI with exit codes 0/1/2.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_inventory_delete_orphan.py`. Cases: `delete-mode.jsonl` (ADDED ready, then DELETED with deletion `delete`) → Entity file created then removed, 2 commits; `orphan-mode.jsonl` → file stays, phase `orphaned`, 2 commits; DELETED for an XR never seen and with no file → no commit; `task inventory:write -- --from fixtures/inventory/xr/teamspace-ready.yaml --state-root <tmp>` exits 0 and writes the golden; same command with a bad YAML file exits 1. Run: `pytest -q kernel/tools/tests/test_inventory_delete_orphan.py` → must FAIL (`handlers` missing; `inventory:write` exits 2 "not implemented").
- **GREEN** — Implement: `handlers.py`, `inventory.py`. Run: `pytest -q kernel/tools/tests/` → must PASS.
- **REFACTOR** — Event type dispatch as a small dict.

**Done when.**
- [ ] `delete` removes the Entity; `orphan` marks it `orphaned`.
- [ ] `task inventory:write` works on files and exits 0/1/2.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether a `DELETED` watch event still carries `spec.resolved.deletion` in the final object (it should carry the last state) `# VERIFY`.

#### TK-1106 — Wire the watch loop and replay recorded watch streams end to end

| Field | Value |
|---|---|
| Parent | ST-11-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-1104, TK-1105 |
| Refs | K-15, K-20, D-s, R9 |
| Files | `kernel/tools/inventory/status_writer.py`, `kernel/tools/inventory/watch.py`, `kernel/tools/tests/test_status_writer_replay.py`, `kernel/tools/tests/fixtures/inventory/events/demo-run.jsonl` |

**Goal.** `python3 -m inventory.status_writer` lists openCP CRDs by API group, watches their XRs in all namespaces, feeds events through mapping → debounce → adapter, and serves `/healthz`; an offline test replays a recorded stream through the whole chain.

**Context.** Watched groups come from a setting (default: `tenancy.opencp.dev`, `cloud.opencp.dev`, `compute.opencp.dev`, `data.opencp.dev`, `blueprints.opencp.dev`, D-s). Use the controller style chosen in TK-1101. The watch source is an interface so tests feed a `ReplaySource` reading JSON Lines; live uses the `kubernetes` Python client (`watch.Watch().stream` on the dynamic client) with resume by `resourceVersion` and re-list on `410 Gone`. A background timer calls `flush_due()`. Read-only RBAC is enough (get/list/watch); the writer never writes to the cluster. Settings via env: `STATE_REPO`, `STATE_ROOT` (clone dir), `OPENCP_GITHUB_APP_DIR`, `DEBOUNCE_SECONDS`, `INVENTORY_ADAPTERS`.

**Steps.**
1. Record a realistic `demo-run.jsonl` (TeamSpace: ADDED provisioning, 6 MODIFIED same, MODIFIED ready, 3 MODIFIED same; ResourceGroup: ADDED, MODIFIED ready; TeamSpace DELETED with `delete`).
2. Write the replay test first.
3. Implement `watch.py` (live and replay sources) and `status_writer.py` (main loop, health endpoint, graceful stop flushes pending batch).

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_status_writer_replay.py`. Cases: replay `demo-run.jsonl` with a fake clock and a local bare state repo → exactly the expected commits (provisioning batch, ready batch, RG ready, delete), final tree has only the ResourceGroup Entity plus index files; all commits touch only `inventory/`; SIGTERM-equivalent stop flushes a pending batch; a `410 Gone` from the source triggers one re-list (fake source); `/healthz` returns 200 after start. Run: `pytest -q kernel/tools/tests/test_status_writer_replay.py` → must FAIL (`status_writer` missing).
- **GREEN** — Implement: `watch.py`, `status_writer.py`. Run: `pytest -q kernel/tools/tests/` → must PASS.
- **REFACTOR** — Keep the live client code in one small class so the rest stays pure and replay-tested.

**Done when.**
- [ ] Replay test proves the whole chain offline with the expected commit count.
- [ ] Live watch code handles resume and `410 Gone`; no write calls to the cluster.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `kubernetes` Python client dynamic watch API and `410` handling on the pinned client version `# VERIFY`.

#### TK-1107 — Build the status writer container image

| Field | Value |
|---|---|
| Parent | ST-11-01-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 1.5h |
| Depends on | TK-1106 |
| Refs | K-20, R9 |
| Files | `images/status-writer/Dockerfile`, `images/status-writer/requirements.txt`, `images/status-writer/tests/status-writer-image.bats` |

**Goal.** A small image runs the status writer as a non-root user with git, Python, the `kubernetes` client, the `git-platform` adapter and the `git-files` adapter inside.

**Context.** Build context is the repo root; copy `kernel/tools/inventory/`, `plugins/git-files/adapters/inventory-store/` and `plugins/github/adapters/git-platform/`. Entry point `python3 -m inventory.status_writer`. Pinned versions in `requirements.txt`. No secrets in the image; the App key is mounted at runtime (TK-1108).

**Steps.**
1. Write the bats test first.
2. Write Dockerfile and requirements.

**TDD.**
- **RED** — Write: `images/status-writer/tests/status-writer-image.bats`. Cases: image `opencp-status-writer:test` builds; `python3 -c 'import inventory.status_writer, kubernetes, yaml, jwt'` works in the container; `git --version` works; `git-platform --help` works; user is not root; running the image with `--help` prints usage and exits 0. Run: `docker build -f images/status-writer/Dockerfile -t opencp-status-writer:test . ; bats images/status-writer/tests/status-writer-image.bats` → must FAIL (no Dockerfile).
- **GREEN** — Implement: Dockerfile, requirements. Run: `docker build -f images/status-writer/Dockerfile -t opencp-status-writer:test . && bats images/status-writer/tests/status-writer-image.bats` → must PASS.
- **REFACTOR** — Multi-stage build to keep the image small.

**Done when.**
- [ ] Image builds and the container test passes.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Base image choice (python slim, pinned digest) recorded in `docs/decisions.md`.

### ST-11-01-02 — Deployed in `opencp-system` with the state-writer key; demo XRs produce Entity files

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | U |
| Tasks | TK-1108, TK-1109 |

**Story.** As the openCP lead, I want the status writer running in the cluster, so that the demo shows ordered things as Entity files.

**Acceptance criteria.**
- Given Argo CD #1 wave 2, when it syncs, then the status writer Deployment in `opencp-system` is healthy and reads the state-writer key from the ESO Secret.
- Given the demo TeamSpace (and ResourceGroup) XRs, when they become ready, then Entity files with phase `ready` appear in `opencp-state` `inventory/`, committed by `opencp-state-writer`.

#### TK-1108 — Deploy the status writer with Argo CD #1

| Field | Value |
|---|---|
| Parent | ST-11-01-02 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2.5h |
| Depends on | TK-1107, ST-08-01-01, ST-09-03-03 |
| Refs | D-b, D-m, D-l, K-20, K-21, R9 |
| Files | `plugins/status-writer/install/application.yaml`, `plugins/status-writer/install/deployment.yaml`, `plugins/status-writer/install/rbac.yaml`, `plugins/status-writer/install/externalsecret.yaml`, `tests/e2e/status-writer-deploy.sh` |

**Goal.** The status writer runs in `opencp-system` from the ACR image, with read-only RBAC on openCP API groups and the `opencp-state-writer` key mounted from the ESO Secret.

**Context.** Image pushed with `az acr build --registry <acr> --image opencp-status-writer:<git-sha> --file images/status-writer/Dockerfile .`. ServiceAccount `opencp-status-writer`; ClusterRole with `get, list, watch` on the five openCP API groups and on `apiextensions.k8s.io/customresourcedefinitions` (to discover kinds); nothing else. The Secret `github-app-state-writer` in `opencp-system` comes from ESO (TK-0802 in ST-08-01-01); mount it read-only at the path frozen in `docs/interfaces.md` item 9 and set `OPENCP_GITHUB_APP_DIR`. Argo CD #1 Application in sync wave 2 (PRD 3.4). One replica (single writer).

**Steps.**
1. Write `tests/e2e/status-writer-deploy.sh` first.
2. Push the image to ACR.
3. Write the install manifests; commit; let Argo CD #1 sync.

**TDD.**
- **RED** — Write: `tests/e2e/status-writer-deploy.sh`. Cases: Argo CD Application `status-writer` is `Synced` and `Healthy`; Deployment `opencp-status-writer` in `opencp-system` has 1 ready replica using `<acr>.azurecr.io/opencp-status-writer:$EXPECTED_TAG`; the Secret volume is `readOnly: true`; `kubectl auth can-i create teamspaces.tenancy.opencp.dev --as system:serviceaccount:opencp-system:opencp-status-writer -A` is `no`; `can-i watch` on the same is `yes`; pod `/healthz` returns 200 (via `kubectl exec` or port-forward); no restarts in the last 5 minutes. Run: `EXPECTED_TAG=<sha> bash tests/e2e/status-writer-deploy.sh` → must FAIL (no Application, no Deployment).
- **GREEN** — Implement: Steps 2 and 3. Run: `EXPECTED_TAG=<sha> bash tests/e2e/status-writer-deploy.sh` → must PASS.
- **REFACTOR** — Keep RBAC rules in one ClusterRole with a comment per group.

**Done when.**
- [ ] Status writer is healthy in `opencp-system` with read-only RBAC.
- [ ] State-writer key mounted read-only from the ESO Secret.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Plugin folder name `plugins/status-writer/` (PRD 3.4 says "status writer" without a folder name) — record in `docs/decisions.md`.

#### TK-1109 — Prove live Entity files for the demo XRs

| Field | Value |
|---|---|
| Parent | ST-11-01-02 |
| Milestone | M1 |
| Lane | U |
| Estimate | 1.5h |
| Depends on | TK-1108, ST-10-01-02 |
| Refs | K-15, K-20, K-21, R9 |
| Files | `tests/e2e/status-writer-entities.sh` |

**Goal.** A live TeamSpace XR (and a ResourceGroup XR when ST-10-02-02 is done) produces an Entity file with phase `ready` in `opencp-state`, committed by the state-writer App, touching only `inventory/`.

**Context.** Use the XRs from ST-10-01-02 (hand-applied rendered TeamSpace) or a full flow run if EP-17 is ready. The check reads `opencp-state` through `gh api` (contents and commits), so it needs no clone. Commit author must be the state-writer App's bot (`<app-slug>[bot]`; for the demo `opencp-state-writer-nonprod[bot]`, or the org-prefixed slug recorded by TK-0801, D-ag). Pass `CHECK_RG=1` to include the ResourceGroup.

**Steps.**
1. Write `tests/e2e/status-writer-entities.sh` first.
2. Make sure a demo TeamSpace XR exists and is ready; wait one debounce window.
3. Run the check; delete the XR; check the Entity disappears (`delete` mode).

**TDD.**
- **RED** — Write: `tests/e2e/status-writer-entities.sh`. Cases: file `inventory/<ns>/teamspace/<name>.yaml` exists on `bhhc-wc/opencp-state-${OPENCP_ENV}` `main`; it parses and has `status.phase: ready` and the GENERATED header; the last commit touching it is authored by the state-writer bot; that commit's file list is all under `inventory/`; with `CHECK_DELETE=1`, after deleting the XR the file is gone within 2 debounce windows; with `CHECK_RG=1`, the same for `resourcegroup`. Run: `bash tests/e2e/status-writer-entities.sh` → must FAIL (before the XR exists, or before TK-1108, no Entity file).
- **GREEN** — Implement: Steps 2 and 3. Run: `CHECK_DELETE=1 bash tests/e2e/status-writer-entities.sh` → must PASS.
- **REFACTOR** — Reuse helpers with `tests/e2e/` scripts from EP-17 if they exist; otherwise keep local functions.

**Done when.**
- [ ] A live demo XR produced an Entity file with phase `ready`, by the bot, touching only `inventory/`.
- [ ] Deleting the XR removed the Entity.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The bot author login format for App commits (`<app-slug>[bot]`) `# VERIFY`.

## FT-11-02 — Dolt

A second `inventory-store` adapter that keeps one row per Entity in Dolt with a Dolt commit per write, and the live setup with both adapters on.

### ST-11-02-01 — `dolt` adapter (one row per Entity, one Dolt commit per write), tested against a local Dolt

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B |
| Tasks | TK-1110, TK-1111 |

**Story.** As an operator, I want Entities in a versioned SQL table, so that I can query the fleet and see how an Entity's phase changed over time.

**Acceptance criteria.**
- Given a local Dolt server, when a batch is written, then each Entity is one row in table `entities` and the batch is one Dolt commit.
- Given both adapters configured, when a batch is written, then git and Dolt both get it, and a failure in one does not drop the batch for the other.
- Given two writes of one Entity, when I query Dolt history, then both phases appear in order.

#### TK-1110 — Implement the `dolt` adapter

| Field | Value |
|---|---|
| Parent | ST-11-02-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 3h |
| Depends on | ST-11-01-01 |
| Refs | K-20, R9 |
| Files | `plugins/dolt/plugin.yaml`, `plugins/dolt/adapters/inventory-store/dolt_store.py`, `plugins/dolt/adapters/inventory-store/schema.sql`, `plugins/dolt/adapters/inventory-store/tests/test_dolt_store.py`, `plugins/dolt/adapters/inventory-store/tests/conftest.py` |

**Goal.** `dolt_store.py` implements the `inventory-store` port: upsert or delete one row per Entity in table `entities` and make one Dolt commit per batch.

**Context.** Table `entities`: primary key (`namespace`, `kind`, `name`), columns `owner`, `target`, `source`, `request_path`, `request_commit`, `delivered_by`, `phase`, `outputs` (JSON), `last_changed`, `entity` (JSON, full document). Connect over the MySQL protocol (`pymysql`) to `dolt sql-server`. After the batch: `CALL DOLT_COMMIT('-Am', '<message>')` with the same message style as git-files. No change → no Dolt commit. The test fixture starts a local `dolt sql-server` in a temp dir on a free port (skip with a clear reason if `dolt` is not installed; CI and the runner image must have it). `plugins/dolt/install/` is lane U (ST-09-05-01); this task adds only `plugin.yaml` and `adapters/`.

**Steps.**
1. Write `conftest.py` (temp Dolt repo, `dolt init`, start server, apply `schema.sql`) and tests first.
2. Implement `dolt_store.py` and `schema.sql`.
3. `plugin.yaml`: `provides.adapters: [inventory-store]`, `install: true`.

**TDD.**
- **RED** — Write: `plugins/dolt/adapters/inventory-store/tests/test_dolt_store.py`. Cases: one-entity batch → one row with the right columns and one new Dolt commit (`SELECT COUNT(*) FROM dolt_log` grows by 1); same batch again → no new commit; phase change → row updated, one more commit; delete → row gone, one commit; `orphaned` phase stored; a batch of two Entities → one commit; the `entity` JSON column equals the git-files Entity (same dict). Run: `pytest -q plugins/dolt/adapters/inventory-store/tests/` → must FAIL (`dolt_store` missing).
- **GREEN** — Implement: `dolt_store.py`, `schema.sql`, `plugin.yaml`. Run: `pytest -q plugins/dolt/adapters/inventory-store/tests/` → must PASS.
- **REFACTOR** — Use one transaction per batch; parameterized SQL only.

**Done when.**
- [ ] One row per Entity, one Dolt commit per batch, no commit when nothing changed.
- [ ] Tests run against a local Dolt with no network.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `dolt sql-server` start flags, `DOLT_COMMIT` procedure syntax and whether `-A` stages new tables on the pinned Dolt version `# VERIFY`. Dolt in `.tool-versions` and the runner image (ST-00-02-01, ST-08-03-01).

#### TK-1111 — Run both adapters at once and add a history query

| Field | Value |
|---|---|
| Parent | ST-11-02-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-1110 |
| Refs | K-20, R9 |
| Files | `kernel/tools/inventory/store.py`, `kernel/tools/inventory/status_writer.py`, `plugins/dolt/adapters/inventory-store/history.py`, `kernel/tools/tests/test_inventory_fanout.py`, `plugins/dolt/adapters/inventory-store/tests/test_history.py`, `images/status-writer/requirements.txt` |

**Goal.** With `inventory-store: {default: [git-files, dolt]}` the writer sends each batch to both adapters, retries a failing one without losing the batch, and `history.py` prints an Entity's phase history from Dolt.

**Context.** Fan-out: each adapter has its own pending queue; if Dolt is down, git still gets the batch and Dolt retries with backoff (bounded queue, alert-worthy log line). History: `SELECT commit_hash, committer, commit_date, phase FROM dolt_history_entities WHERE namespace=? AND kind=? AND name=? ORDER BY commit_date` — prints rows with phase changes only. Add `pymysql` to the status writer image.

**Steps.**
1. Write tests first.
2. Fan-out in `store.py`; config read in `status_writer.py`.
3. `history.py` CLI.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_inventory_fanout.py`, `plugins/dolt/adapters/inventory-store/tests/test_history.py`. Cases: both adapters configured → a batch reaches both (fakes); Dolt fake raising twice then succeeding → git written once, Dolt written once after retries, order kept; queue full → error logged, oldest batch kept (no silent drop); `history.py` after writes provisioning → ready prints two rows in order (real local Dolt). Run: `pytest -q kernel/tools/tests/test_inventory_fanout.py plugins/dolt/adapters/inventory-store/tests/test_history.py` → must FAIL (single adapter only; `history` missing).
- **GREEN** — Implement: fan-out, history, requirements. Run: `pytest -q kernel/tools/tests/ plugins/dolt/adapters/inventory-store/tests/` → must PASS.
- **REFACTOR** — Adapter registry by name in one place.

**Done when.**
- [ ] Both adapters receive every batch; a Dolt outage does not lose batches.
- [ ] History query shows phase changes in order.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `dolt_history_<table>` system table name and columns on the pinned Dolt version `# VERIFY`.

### ST-11-02-02 — Both adapters on live; Dolt history shows phase changes

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | U |
| Tasks | TK-1112 |

**Story.** As the openCP lead, I want git and Dolt inventory running together live, so that the v1 demo can answer "how did this change over time" with SQL.

**Acceptance criteria.**
- Given the live status writer with both adapters, when an XR goes from `provisioning` to `ready`, then the Entity is in git and in Dolt, and the Dolt history query shows both phases.

#### TK-1112 — Turn on the Dolt adapter live and prove history

| Field | Value |
|---|---|
| Parent | ST-11-02-02 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1111, ST-11-01-02, ST-09-05-01 |
| Refs | K-20, D-m, R9 |
| Files | `plugins/status-writer/install/deployment.yaml`, `plugins/status-writer/install/externalsecret.yaml`, `tests/e2e/inventory-dolt.sh` |

**Goal.** The live status writer runs both adapters against the Dolt instance installed in ST-09-05-01, and a fresh XR shows `provisioning` → `ready` in Dolt history.

**Context.** Dolt runs in the cluster from `plugins/dolt/install/` (ST-09-05-01). Its connection string and password come from Key Vault through ESO (add a key to the status writer `ExternalSecret`). Set `INVENTORY_ADAPTERS=git-files,dolt` and the DSN env on the Deployment. Rebuild and push the status writer image with `pymysql` (TK-1111). Create the `entities` table once with `schema.sql` (from the adapter) via `kubectl exec ... dolt sql`.

**Steps.**
1. Write `tests/e2e/inventory-dolt.sh` first.
2. Add the Dolt secret to Key Vault and the `ExternalSecret`; update the Deployment env and image tag.
3. Create the table; apply a fresh demo XR (TeamSpace is quick); wait for ready.

**TDD.**
- **RED** — Write: `tests/e2e/inventory-dolt.sh`. Cases: status writer pod env has `INVENTORY_ADAPTERS=git-files,dolt`; `kubectl exec` into Dolt: `SELECT phase FROM entities WHERE name='<xr>'` returns `ready`; the history query (the adapter's `history.py`, or the same SQL) returns at least `provisioning` then `ready` in order; the git Entity file for the same XR exists with phase `ready`. Run: `bash tests/e2e/inventory-dolt.sh` → must FAIL (adapter not configured; no rows).
- **GREEN** — Implement: Steps 2 and 3. Run: `bash tests/e2e/inventory-dolt.sh` → must PASS.
- **REFACTOR** — Parameterize the XR name so `task e2e:full` (ST-17-04-01) can reuse the script.

**Done when.**
- [ ] Both adapters on live; same Entity in git and Dolt.
- [ ] Dolt history shows `provisioning` → `ready`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Dolt in-cluster service name, port and auth set by ST-09-05-01 `# VERIFY`.
