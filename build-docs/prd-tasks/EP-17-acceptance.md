# EP-17 — Acceptance: live runs, demo, v1 end-to-end

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Prove openCP works for real, by script, on the private AKS control-plane cluster and GitHub. For M1, two scripted live runs (`task e2e:teamspace`, `task e2e:resourcegroup`) take a Request PR through all five gates, merge, the state commit, Argo CD #2, Crossplane and the Entity file, then delete it again; plus a rehearsed demo with a deliberate gate failure, a recorded fallback and a go/no-go check on 2026-12-10 evening. For M2, `task e2e:full` proves every Capability, the Blueprint, every deletion mode, both inventory stores, dashboards and cleanup, and the close-out answers every `# VERIFY` and tags v1.
**Lanes.** U (M1, M2 live runs), A and B (M2 close-out)   **Milestones.** M1, M2   **Task range.** TK-1701..TK-1799
**Exit criteria (M1).**
- `task e2e:teamspace` and `task e2e:resourcegroup` pass twice in a row against the live platform with no manual cluster step.
- Demo runbook, reset script, gate-failure drill and recorded fallback exist; a timed full rehearsal is done.
- `tests/e2e/go-no-go.sh` prints `GO` on 2026-12-10 evening (or the cut-line decision of PRD 14.1 is recorded).
**Exit criteria (M2).**
- `task e2e:full` passes from an empty sandbox subscription and ends with `task e2e:cleanup` finding nothing.
- Every `# VERIFY` is answered in `docs/decisions.md` or listed in `docs/open-verify.md`; every top-level folder has a README; tag `v1.0.0` (or the scheme fixed by ST-15-01-01) is pushed.

```
 e2e script stages (M1, one Request)
 [0 preflight] -> [1 open PR] -> [2 check run + comment] -> [3 merge] -> [4 state commit + trace lines]
      -> [5 Argo CD #2 Synced/Healthy] -> [6 XR Ready] -> [7 real objects: kubectl / az] -> [8 Entity in inventory/]
      -> [9 delete PR -> merge -> manifest removed -> pruned -> real thing gone -> Entity gone]
```

## FT-17-01 — Live TeamSpace

A scripted live run of a TeamSpace Request from PR to Entity and back to nothing.

### ST-17-01-01 — A TeamSpace PR goes PR → gates → merge → state → Argo CD #2 → namespace → Entity, with no manual cluster step; `task e2e:teamspace`

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | U |
| Tasks | TK-1701, TK-1702, TK-1703, TK-1704 |

**Story.** As the openCP lead, I want one command that proves a TeamSpace Request travels the whole path and back, so that I know the demo works before I show it.

**Acceptance criteria.**
- Given the live platform, when `task e2e:teamspace` runs, then it opens a Request PR in `opencp-requests-demo`, sees the gates pass with a check run and comment, merges, finds the render commit with trace lines in `opencp-state`, sees Argo CD #2 synced, the XR Ready, the four real objects, and the Entity file, and exits 0.
- Given the same run, when it reaches the delete stage, then the manifest, the XR, the namespace and the Entity are all removed.
- Given any stage fails, when the script stops, then it prints the stage number and the reason and exits non-zero.
- Given the script, when it runs, then it never writes to the cluster (read-only `kubectl`).

#### TK-1701 — Write the e2e helper library and the live preflight check

| Field | Value |
|---|---|
| Parent | ST-17-01-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | ST-09-01-02, ST-08-01-01, ST-00-04-01 |
| Refs | D-e, D-f, D-l, D-t, D-u, D-w, K-11, K-21, R8 |
| Files | `tests/e2e/lib.sh`, `tests/e2e/preflight.sh`, `tests/e2e/lib.bats` |

**Goal.** A shared helper library for all e2e scripts and a preflight script that checks every live precondition before a run.

**Context.** `lib.sh` gives: `stage <n> <title>` (prints and records the current stage), `fail <reason>` (prints `FAIL stage <n>: <reason>`, exits 1), `poll <timeout> <cmd>` (retry until success or timeout), `kc` (read-only `kubectl` wrapper using the private-cluster access path from ST-09-01-02; it refuses `apply`, `create`, `delete`, `patch`, `edit`, `replace`, `scale`, `label`, `annotate` so the "no manual cluster step" rule is enforced), `gh_json` (wrapper over `gh api`), and config from env vars with defaults: `OPENCP_ORG`, `REQUESTS_REPO=opencp-requests-demo`, `STATE_REPO=bhhc-wc/opencp-state-dev`, `LIVE_REPO=bhhc-wc/opencp`, `SOURCE` (the demo Source name), `TS_TARGET`, `RG_TARGET`. The preflight checks: repos exist; `opencp-gates` installed on `bhhc-wc/opencp` and `opencp-requests-demo`; `opencp-reader` on `bhhc-wc/opencp`, `opencp-requests-demo` and the state repo; `opencp-state-writer` on the state repo only; `opencp-runners` on the org (D-ab, PRD 11.1); the caller workflow file exists in `opencp-requests-demo` (D-t); `bhhc-wc/opencp` has the Source, Targets and Actor the Requests use; each of the two runner scale sets has at least one online runner, with labels `opencp-pr-<env>` and `opencp-merge-<env>` (env var `OPENCP_ENV`, default `dev`; D-ag, PRD 13.3); Argo CD #1 and #2 Applications for the platform are Healthy; the TeamSpace and ResourceGroup XRDs and default Compositions exist on the cluster and are managed by GitOps (not hand-applied leftovers from EP-10); `src-<source>` exists; no leftover `e2e-*` Requests. If the `bhhc-wc/opencp` content or the demo repo does not exist yet and no other story owns it, create it here by PR in those repos.

**Steps.**
1. Write `lib.bats` (unit tests for `lib.sh` that need no network) and `preflight.sh` (RED).
2. Write `lib.sh`.
3. Run `preflight.sh` against the platform; fix or file each failing precondition (owner epic named in `tracker.md`).

**TDD.**
- **RED** — Write: `tests/e2e/lib.bats` and `tests/e2e/preflight.sh`. Cases in `lib.bats`: (1) `kc apply -f x` exits non-zero with "read-only"; (2) `kc get ns` is passed through (stub `kubectl` on `PATH`); (3) `poll 2 false` fails after the timeout; (4) `fail` prints the current stage. Cases in `preflight.sh`: each precondition listed in Context is one check. Run: `bats tests/e2e/lib.bats` → must FAIL (no `lib.sh`); `bash tests/e2e/preflight.sh` → must FAIL (platform not ready, first missing precondition named).
- **GREEN** — Implement: `lib.sh`; bring the preconditions up (through their owning stories). Run: `bats tests/e2e/lib.bats` and `bash tests/e2e/preflight.sh` → must PASS.
- **REFACTOR** — Keep every external call inside a helper so later scripts stay short.

**Done when.**
- [ ] `bats tests/e2e/lib.bats` passes offline.
- [ ] `bash tests/e2e/preflight.sh` passes against the live platform.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** How the private cluster is reached from the operator machine (ST-09-01-02 answer) # VERIFY. `gh api` endpoints for App installations on a repo and for runner status in a runner group # VERIFY. The repos are created by ST-08-01-01 (a dependency of this task); confirm which task fills the Source, Targets and Actor in `bhhc-wc/opencp` `custom/`.

#### TK-1702 — Write `tests/e2e/teamspace.sh` create path (RED first)

| Field | Value |
|---|---|
| Parent | ST-17-01-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2.5h |
| Depends on | TK-1701, ST-00-02-02 |
| Refs | D-c, D-f, D-g, D-l, K-14, K-16, K-20, R4, R6, R7, R8, R9 |
| Files | `tests/e2e/teamspace.sh`, `tests/e2e/requests/teamspace.yaml.tmpl` |

**Goal.** The create half of the TeamSpace live run, written before the platform works, so it fails first and shows exactly which stage is missing.

**Context.** The frozen target `e2e:teamspace` (PRD 13.4) runs this script; the Taskfile body is from ST-00-02-02 (Taskfile is lane S's file; if the stub does not call `tests/e2e/teamspace.sh`, ask lane S). Each run uses a unique name `<source>-e2e-<6 hex>` (demo: `team-payments-e2e-<6 hex>`; PRD 6.1 prefix rule) so runs never collide and pass gate 5. Stages:
1. Render the template with the name, `TS_TARGET` and the team Actor; push branch `e2e/<name>` to `opencp-requests-demo` with `requests/<name>.yaml`; open a PR with `gh pr create`.
2. Poll the PR head commit's check runs until the `opencp-gates` check run (name from ST-08-04-01) completes with conclusion `success`; check the PR has a comment from the `opencp-gates` App containing the final manifest (`kind: TeamSpace` and `spec.resolved`).
3. Merge with `gh pr merge` (merge method and approval rule as set in the demo repo's branch protection); record the merge commit SHA.
4. Poll `opencp-state` commits touching `rendered/<source>/<kind>/<name>.yaml` (path per `docs/interfaces.md`); the commit title is `render: <source>/TeamSpace/<name>` and the body has `Opencp-Source: <source>`, `Opencp-Request-Repo:`, `Opencp-Request-Commit:` matching the merge SHA, `Opencp-Release:`, `Opencp-Trigger: request-merged` (PRD 9.2); author is the `opencp-state-writer` App.
5. `kc` shows the Argo CD #2 Application for the Source (namespace `argocd-targets`) `Synced` and `Healthy` at a revision that includes that commit.
6. `kc wait` the XR `teamspace.tenancy.opencp.dev/<name>` in `src-<source>` for `Ready`.
7. `kc` finds Namespace `<name>`, ResourceQuota `<name>-quota`, LimitRange `<name>-limits`, RoleBinding `<name>-team`.
8. `gh api` reads `inventory/src-<source>/teamspace/<name>.yaml` from `opencp-state`; `status.phase` is `ready`, `spec.request.commit` matches, `status.outputs.namespace` is `<name>` (PRD 10.1).

**Steps.**
1. Write the template and the script, stage by stage, using `lib.sh`.
2. Run it against the platform as it is (RED); record the stage it fails at.

**TDD.**
- **RED** — Write: `tests/e2e/teamspace.sh`. Cases: stages 1–8 above, each a check with its own failure reason; plus a shellcheck pass. Run: `shellcheck tests/e2e/teamspace.sh && task e2e:teamspace` → must FAIL (before the platform is complete it stops at the first missing stage, typically stage 2 "no check run" or stage 4 "no render commit"; record which).
- **GREEN** — Implement: nothing in this task beyond the script; GREEN for the live run is TK-1704. Here GREEN = `shellcheck tests/e2e/teamspace.sh` passes and `bash tests/e2e/teamspace.sh --dry-run` (prints the stages and the commands it would run, touches nothing) → must PASS.
- **REFACTOR** — Move stage code shared with ResourceGroup (stages 1–5, 8) into `lib.sh` functions taking the kind as an argument.

**Done when.**
- [ ] The script has stages 1–8 and a `--dry-run` mode.
- [ ] A real run fails at a named stage with a clear reason (RED evidence).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Check run name and App bot login used by the PR workflow (ST-08-04-01) # VERIFY. Argo CD #2 Application name pattern generated by the ApplicationSet (ST-07-03-01) # VERIFY. Kind folder is the lowercase kind (`teamspace`, D-ac). Whether the demo repo requires a review before merge, and if so which second identity approves in the script # VERIFY.

#### TK-1703 — Add the delete path to `tests/e2e/teamspace.sh`

| Field | Value |
|---|---|
| Parent | ST-17-01-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 1.5h |
| Depends on | TK-1702 |
| Refs | K-19, K-14, K-20, R5, R7, R9 |
| Files | `tests/e2e/teamspace.sh` |

**Goal.** Stage 9 of the TeamSpace run: removing the Request removes everything it made.

**Context.** M1 deletion mode is `delete` (PRD 8.6). Stage 9 opens a PR that deletes `requests/<name>.yaml`, checks the gates pass, merges, then checks: a state commit removes `rendered/<source>/<kind>/<name>.yaml` with trace lines and `Opencp-Trigger: request-deleted` (D-ac); that commit touches only one Source (PRD 8.6 rule); Argo CD #2 prunes; the XR is gone; Namespace `<name>` is gone; the Entity file is gone. Argo CD #2 must prune for this to pass (ApplicationSet sync policy, ST-07-03-01). Add a `trap` so a failed run still tries to remove its Request (leaves the platform clean for the next run).

**Steps.**
1. Add stage 9 and the cleanup trap.
2. Run against the platform (RED: fails at stage 9 or earlier).

**TDD.**
- **RED** — Write: stage 9 checks in `tests/e2e/teamspace.sh` (delete PR checks pass; render commit removes the file; commit touches one Source; Application Synced; XR absent; Namespace absent within 5 minutes; Entity file absent). Run: `task e2e:teamspace` → must FAIL (stage 9 not reachable or failing until delete flow and pruning work).
- **GREEN** — Implement: script only; live GREEN is TK-1704. Run: `shellcheck tests/e2e/teamspace.sh && bash tests/e2e/teamspace.sh --dry-run` → must PASS.
- **REFACTOR** — Share the delete stage with ResourceGroup through `lib.sh`.

**Done when.**
- [ ] Stage 9 exists, with the one-Source check and the cleanup trap.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none (trigger is `request-deleted`, D-ac).

#### TK-1704 — Run `task e2e:teamspace` green on the live platform

| Field | Value |
|---|---|
| Parent | ST-17-01-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1703, ST-08-04-01, ST-08-05-01, ST-07-01-01, ST-07-03-01, ST-10-01-02, ST-11-01-02, ST-09-03-03, ST-09-03-04, ST-05-04-01, ST-06-05-01, ST-03-01-01 |
| Refs | D-g, D-o, K-14, K-15, K-16, R4, R6, R7, R8, R9 |
| Files | `tests/e2e/teamspace.sh` |

**Goal.** `task e2e:teamspace` passes end to end twice in a row with no manual cluster step.

**Context.** This is the M1 proof of D-g (TeamSpace first). Fix only the script here; platform or code faults go back to the owning story and lane (record the backlog or tracker link). Time each stage; the timings feed the demo runbook (TK-1709).

**Steps.**
1. Run `bash tests/e2e/preflight.sh`, then `task e2e:teamspace`.
2. For each failure: script fault → fix here; product fault → hand off and wait.
3. When green, run it a second time back to back.
4. Record per-stage durations in `tracker.md`.

**TDD.**
- **RED** — Write: nothing new; the failing run from TK-1703 is the RED. Run: `task e2e:teamspace` → must FAIL until the platform stories are done (record the stage).
- **GREEN** — Implement: script fixes only. Run: `task e2e:teamspace` (twice) → must PASS both times, exit 0.
- **REFACTOR** — Tune poll timeouts to about 2x the observed stage times.

**Done when.**
- [ ] Two consecutive green runs, exit 0, logged.
- [ ] Per-stage timings recorded.
- [ ] No `team-payments-e2e-*` Request, manifest, XR, namespace or Entity left after the runs.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

## FT-17-02 — Live ResourceGroup

The same live run for a ResourceGroup Request, ending in a real Azure resource group.

### ST-17-02-01 — Same for ResourceGroup → Azure RG; `task e2e:resourcegroup`

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | U |
| Tasks | TK-1705, TK-1706, TK-1707 |

**Story.** As the openCP lead, I want one command that proves a ResourceGroup Request creates and deletes a real Azure resource group through git, so that the demo's cloud half is proven.

**Acceptance criteria.**
- Given the live platform, when `task e2e:resourcegroup` runs, then every stage of the TeamSpace run passes for a ResourceGroup, `az group show` finds `rg-<name>-<env>` in the Target region with the requested tags, and the Entity has the `id` output.
- Given the delete stage, when it runs, then `az group exists` is `false` and the Entity is gone.

#### TK-1705 — Write `tests/e2e/resourcegroup.sh` create path (RED first)

| Field | Value |
|---|---|
| Parent | ST-17-02-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1702 |
| Refs | D-g, K-14, K-20, R4, R6, R7, R8, R9 |
| Files | `tests/e2e/resourcegroup.sh`, `tests/e2e/requests/resourcegroup.yaml.tmpl` |

**Goal.** The create half of the ResourceGroup live run, written before it can pass.

**Context.** Reuse the `lib.sh` stage functions from TK-1702. Name `e2e-rg-<6 hex>`. The Request has `purpose`, the three mandatory tags plus `opencp-e2e: "true"` (PRD 13.2), `lock: false`, and `RG_TARGET` with a region that `rg-location-allowed` accepts. Stage 7 uses `az group show -n rg-<name>-<env>` (env from the Target): checks `location` and tags. Stage 8 checks the Entity `status.outputs.id` equals the Azure id.

**Steps.**
1. Write the template and script.
2. Run it (RED); record the failing stage.

**TDD.**
- **RED** — Write: `tests/e2e/resourcegroup.sh` with stages 1–8 (kind ResourceGroup; stage 6 waits for `resourcegroup.cloud.opencp.dev/<name>` Ready, timeout 15 minutes; stage 7 `az` checks; stage 8 Entity `id`). Run: `shellcheck tests/e2e/resourcegroup.sh && task e2e:resourcegroup` → must FAIL (first missing stage named).
- **GREEN** — Implement: script only. Run: `bash tests/e2e/resourcegroup.sh --dry-run` → must PASS.
- **REFACTOR** — Keep kind-specific code to stages 6–8.

**Done when.**
- [ ] Script stages 1–8 exist with `--dry-run`.
- [ ] RED evidence names the failing stage.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** XR resource name for ResourceGroup (plural/group from the generated XRD) # VERIFY.

#### TK-1706 — Add the delete path to `tests/e2e/resourcegroup.sh`

| Field | Value |
|---|---|
| Parent | ST-17-02-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 1.5h |
| Depends on | TK-1705, TK-1703 |
| Refs | K-19, R5, R6, R7 |
| Files | `tests/e2e/resourcegroup.sh` |

**Goal.** Stage 9 for ResourceGroup: the delete PR removes the manifest, the XR, the Azure group and the Entity.

**Context.** Use the shared delete stage from TK-1703. Azure deletes take minutes; poll `az group exists` for up to 15 minutes. The cleanup trap also runs `az group delete --no-wait` for a tagged leftover only if the Request removal failed, and says so in the output.

**Steps.**
1. Add stage 9 and the trap.
2. Run (RED).

**TDD.**
- **RED** — Write: stage 9 checks (delete PR passes; render commit removes the manifest; one Source per commit; XR absent; `az group exists` false; Entity absent). Run: `task e2e:resourcegroup` → must FAIL (stage 9 or earlier).
- **GREEN** — Implement: script only. Run: `shellcheck tests/e2e/resourcegroup.sh && bash tests/e2e/resourcegroup.sh --dry-run` → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] Stage 9 and the trap exist.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1707 — Run `task e2e:resourcegroup` green on the live platform

| Field | Value |
|---|---|
| Parent | ST-17-02-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1706, TK-1704, ST-10-02-02, ST-09-06-01 |
| Refs | D-g, D-o, K-14, R4, R6, R7, R8, R9 |
| Files | `tests/e2e/resourcegroup.sh` |

**Goal.** `task e2e:resourcegroup` passes twice in a row and leaves no Azure leftovers.

**Context.** Cut-line safety (PRD 14.1): if this cannot be green by end of day 2026-12-10, ResourceGroup moves to the first hour of M2; record that decision in `tracker.md` instead of forcing it.

**Steps.**
1. Run preflight, then `task e2e:resourcegroup`; fix script faults, hand off product faults.
2. Run it twice back to back when green; record stage timings.
3. Run `task e2e:cleanup` and confirm it finds nothing.

**TDD.**
- **RED** — Write: nothing new; TK-1706's failing run is the RED. Run: `task e2e:resourcegroup` → must FAIL until dependencies are done.
- **GREEN** — Implement: script fixes only. Run: `task e2e:resourcegroup` (twice) then `task e2e:cleanup` → must PASS.
- **REFACTOR** — Tune timeouts from measured times.

**Done when.**
- [ ] Two consecutive green runs.
- [ ] `task e2e:cleanup` reports no `opencp-e2e=true` resources.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

## FT-17-03 — Demo readiness

Everything needed to run the 2026-12-11 09:00 demo calmly: reset, runbook, failure drill, rehearsal, fallback video and a go/no-go check.

### ST-17-03-01 — Demo script, rehearsal, failure drills (gate fail shown on purpose), recorded fallback

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | U |
| Tasks | TK-1708, TK-1709, TK-1710, TK-1711, TK-1712 |

**Story.** As the openCP lead, I want a rehearsed demo with a planned failure and a recorded backup, so that the live run on 2026-12-11 is safe even if the cloud is slow.

**Acceptance criteria.**
- Given the demo environment, when the reset script runs, then the demo preflight passes and the state is the agreed start state.
- Given the runbook, when followed step by step in a rehearsal, then the demo fits its time slot and every command in it exists.
- Given a deliberately bad Request, when its PR is opened, then the check run fails and the PR comment shows the gate number, rule and reason.
- Given the go/no-go script on 2026-12-10 evening, when it runs, then it prints `GO` or `NO-GO` with the failing items and the fallback decision.

#### TK-1708 — Write the demo reset and demo preflight scripts

| Field | Value |
|---|---|
| Parent | ST-17-03-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1701 |
| Refs | D-o, R4 |
| Files | `tests/e2e/demo/preflight.sh`, `tests/e2e/demo/reset.sh` |

**Goal.** One command puts the demo environment into its start state, and a check proves it.

**Context.** Start state: platform preflight (`tests/e2e/preflight.sh`) passes; the demo Request names chosen for the show (for example `team-payments-dev` TeamSpace and RG) do not exist anywhere (no open PR, no file in `requests/`, no manifest, no XR, no Entity, no Azure group); no open `e2e/*` branches; Argo CD #2 Applications Synced; browser tabs list is in the runbook. `reset.sh` closes leftover demo PRs and removes leftover demo Requests by PR (never by hand on the cluster), then waits for the delete flow to finish.

**Steps.**
1. Write `demo/preflight.sh` (RED while a leftover exists: create one on purpose with a prior e2e run that skips stage 9, or use a real leftover).
2. Write `demo/reset.sh`.
3. Run reset, then preflight (GREEN).

**TDD.**
- **RED** — Write: `tests/e2e/demo/preflight.sh`. Cases: platform preflight passes; each demo name absent from the requests repo, `rendered/`, `inventory/`, the cluster and Azure; no open demo PRs. Run: `bash tests/e2e/demo/preflight.sh` with a leftover demo Request present → must FAIL (names the leftover).
- **GREEN** — Implement: `tests/e2e/demo/reset.sh`. Run: `bash tests/e2e/demo/reset.sh && bash tests/e2e/demo/preflight.sh` → must PASS.
- **REFACTOR** — Reuse `lib.sh` stage 9 code for removals.

**Done when.**
- [ ] Reset then preflight passes from a dirty state.
- [ ] Reset uses only PRs and read-only `kubectl`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1709 — Write the demo runbook with timings

| Field | Value |
|---|---|
| Parent | ST-17-03-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1704, TK-1707, TK-1708 |
| Refs | D-g, D-o, K-01, K-16, R4, R6, R7, R8, R9 |
| Files | `tests/e2e/demo/runbook.md`, `tests/e2e/demo/runbook.bats` |

**Goal.** A step-by-step demo script that a rested or tired presenter can follow, with timings from the real runs.

**Context.** Order: (1) the idea in one diagram (Menu, Order, Inventory); (2) open the TeamSpace PR (prepared file); (3) show the check run and the comment with the final manifest; (4) merge; (5) show the render commit and its trace lines in `opencp-state`; (6) Argo CD #2 sync; (7) the namespace, quota and rolebinding; (8) the Entity file; (9) the gate-failure drill (TK-1710) while Azure works; (10) the ResourceGroup PR through to `az group show`; (11) the audit chain (PRD 11.4); (12) close. Each step: what to say in one line, the exact command or URL, the expected output, the measured duration (from TK-1704/TK-1707), and the fallback (which minute of the video to show). The runbook lives with the e2e scripts so lane U owns it.

**Steps.**
1. Write `runbook.bats` (RED).
2. Write `runbook.md`.

**TDD.**
- **RED** — Write: `tests/e2e/demo/runbook.bats`. Cases: (1) the runbook has the 12 numbered steps; (2) every `task <name>` it mentions is a frozen target (PRD 13.4); (3) every `tests/e2e/...` path it mentions exists; (4) every step has a "Fallback:" line; (5) total of step durations is within the slot length set at the top. Run: `bats tests/e2e/demo/runbook.bats` → must FAIL (no runbook).
- **GREEN** — Implement: `runbook.md`. Run: `bats tests/e2e/demo/runbook.bats` → must PASS.
- **REFACTOR** — Cut words; keep each step to a few lines.

**Done when.**
- [ ] Runbook passes its checks.
- [ ] Timings come from recorded real runs.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Demo slot length (ask the audience owner) # VERIFY.

#### TK-1710 — Build the deliberate gate-failure drill

| Field | Value |
|---|---|
| Parent | ST-17-03-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1701, ST-05-04-01, ST-03-01-01, ST-08-04-01 |
| Refs | K-04, K-11, K-24, R4 |
| Files | `tests/e2e/demo/gate-fail.sh`, `tests/e2e/demo/bad/` |

**Goal.** Prepared bad Requests that fail on purpose at chosen gates, and a script that proves the PR check fails with the right gate result.

**Context.** Bad Requests: `bad/gate1-unknown-field.yaml` (shape), `bad/gate3-target-not-allowed.yaml` (Source allow-list), `bad/gate5-location-not-allowed.yaml` (Policy `rg-location-allowed`, enforced). For each, the script opens a PR, waits for the check run conclusion `failure`, and checks the PR comment contains the gate result fields (`gate: <n>`, `rule: <rule>`, `field:`, `reason:`; frozen format PRD 8.2). Then it closes the PR and deletes the branch. In the demo, only the gate 5 case is shown live; the others are drills.

**Steps.**
1. Write the bad files and `gate-fail.sh`.
2. Run it (RED until the PR workflow and gates exist).
3. Run green.

**TDD.**
- **RED** — Write: `tests/e2e/demo/gate-fail.sh`. Cases per bad file: check run conclusion is `failure`; comment has the expected `gate` and `rule`; PR closed and branch deleted afterwards. Run: `bash tests/e2e/demo/gate-fail.sh` → must FAIL (before gates and comment work: no failing check run or wrong gate).
- **GREEN** — Implement: script fixes only; product faults go to EP-05/EP-08. Run: `bash tests/e2e/demo/gate-fail.sh` → must PASS.
- **REFACTOR** — Table-driven loop over `bad/*.yaml` with expected gate/rule in a header comment of each file.

**Done when.**
- [ ] All three bad Requests fail at the expected gate with the expected rule.
- [ ] No PR or branch left open.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Exact rule IDs printed by gates 1, 3 and 5 for these cases (`docs/interfaces.md`, EP-05) # VERIFY.

#### TK-1711 — Rehearse the full demo and record the fallback video

| Field | Value |
|---|---|
| Parent | ST-17-03-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2.5h |
| Depends on | TK-1709, TK-1710 |
| Refs | D-o, R4, R6 |
| Files | `tests/e2e/demo/fallback-check.sh`, `tests/e2e/demo/runbook.md` |

**Goal.** One timed rehearsal by the runbook, and a screen recording of a good full run kept as the fallback.

**Context.** The video is large and stays out of git. Its location (local path plus a second copy, for example a shared drive) and its `sha256` are written at the top of `runbook.md`. `fallback-check.sh` confirms both copies exist, the checksum matches and the duration is long enough to cover steps 2–10.

**Steps.**
1. Write `fallback-check.sh` (RED: no video yet).
2. Reset, then rehearse by the runbook with a timer; note every stumble and fix the runbook.
3. Reset, then record a clean run; store two copies; write path and checksum into the runbook.
4. Run `fallback-check.sh` (GREEN).

**TDD.**
- **RED** — Write: `tests/e2e/demo/fallback-check.sh`. Cases: both video paths from the runbook exist; `sha256sum` matches; duration at least the sum of steps 2–10. Run: `bash tests/e2e/demo/fallback-check.sh` → must FAIL (no video yet).
- **GREEN** — Implement: rehearse, record, store, update the runbook. Run: `bash tests/e2e/demo/fallback-check.sh && bats tests/e2e/demo/runbook.bats` → must PASS.
- **REFACTOR** — Trim the runbook where the rehearsal ran long.

**Done when.**
- [ ] One timed rehearsal done; its duration and fixes recorded in `tracker.md`.
- [ ] Fallback video stored twice; check passes.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Tool to read video duration on the operator machine (for example `ffprobe`) # VERIFY.

#### TK-1712 — Write and run the go/no-go check for 2026-12-10 evening

| Field | Value |
|---|---|
| Parent | ST-17-03-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 1.5h |
| Depends on | TK-1711, TK-1707 |
| Refs | D-o, D-p, R4, R6, R7, R8, R9 |
| Files | `tests/e2e/go-no-go.sh`, `tests/e2e/demo/go-no-go.md` |

**Goal.** A single script and a short checklist that decide, on the evening of 2026-12-10, whether the 09:00 demo runs live, partly live, or from the video.

**Context.** `go-no-go.sh` runs in order and records each result: platform preflight; `task e2e:teamspace`; `task e2e:resourcegroup`; `tests/e2e/demo/gate-fail.sh`; `task e2e:cleanup` (nothing left); `tests/e2e/demo/fallback-check.sh`; `tests/e2e/demo/reset.sh` then `tests/e2e/demo/preflight.sh`. Decision rule in `go-no-go.md`: all pass → `GO`; TeamSpace passes but ResourceGroup fails → `GO-PARTIAL` (TeamSpace live, ResourceGroup from the video, ResourceGroup moves to the first hour of M2 per PRD 14.1); TeamSpace fails → `NO-GO` (video). The checklist also lists human items: laptop charged, network, logins valid (`gh auth status`, `az account show`), App keys not near expiry, browser tabs open.

**Steps.**
1. Write `go-no-go.sh` and `go-no-go.md` (RED: run on a state with one failing item).
2. Run on 2026-12-10 evening; record the result and the decision in `tracker.md`.

**TDD.**
- **RED** — Write: `tests/e2e/go-no-go.sh`. Cases: each check above; final line `GO`, `GO-PARTIAL` or `NO-GO` by the decision rule; exit 0 only for `GO`. Run: `bash tests/e2e/go-no-go.sh` with the fallback video path temporarily pointed at a missing file → must FAIL (prints `NO-GO` naming the fallback check).
- **GREEN** — Implement: script and checklist. Run: `bash tests/e2e/go-no-go.sh` on 2026-12-10 evening → must PASS (prints `GO`).
- **REFACTOR** — Print a one-screen summary table at the end.

**Done when.**
- [ ] The script prints `GO` (or the recorded `GO-PARTIAL`/`NO-GO` decision with its reason) on 2026-12-10 evening.
- [ ] The demo environment is left in the reset start state afterwards.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

## FT-17-04 — v1 end to end

One script that proves all of v1 live: every Capability, the Blueprint, each deletion mode, both inventory stores, dashboards and cleanup.

### ST-17-04-01 — `task e2e:full`: every Capability, Blueprint, each deletion mode, inventory (git + Dolt), dashboards, cleanup

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | U |
| Tasks | TK-1713, TK-1714, TK-1715, TK-1716, TK-1717, TK-1718, TK-1725, TK-1726 |

**Story.** As the openCP lead, I want one command that proves every v1 result live, so that I can call v1 done on 2026-12-21 with evidence.

**Acceptance criteria.**
- Given an empty sandbox subscription and the live platform, when `task e2e:full` runs, then it passes the TeamSpace, ResourceGroup, K8sCluster, Database and TeamEnvironment stages, the three deletion modes, the inventory and signal checks, and ends with a clean cleanup.
- Given any stage fails, when the script stops, then it still runs cleanup and exits non-zero naming the stage.

#### TK-1713 — Write `tests/e2e/full.sh` skeleton with the M1 and K8sCluster stages

| Field | Value |
|---|---|
| Parent | ST-17-04-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2.5h |
| Depends on | TK-1704, TK-1707 |
| Refs | D-f, D-g, K-14, R2, R4, R6, R7, R8 |
| Files | `tests/e2e/full.sh`, `tests/e2e/requests/k8scluster.yaml.tmpl` |

**Goal.** The `e2e:full` script exists with a stage runner, the reused TeamSpace and ResourceGroup stages, and a K8sCluster stage that builds a private AKS cluster through a Request PR.

**Context.** Adapted from the archive plan's D12, with GitHub Actions on self-hosted runners instead of webhooks. `full.sh` runs stages in order, each a function, with an always-on cleanup trap. Stage A: `tests/e2e/teamspace.sh`; stage B: `tests/e2e/resourcegroup.sh`; stage C: K8sCluster Request (`size: small`, `ha: false`, `version` from the Target's allowed list) → stages 1–8 → `az aks show` `Succeeded`, private on, Entity outputs `apiEndpoint` and `kubeconfigSecretRef`. K8sCluster is not deleted in stage C; stage F uses it for the `block` mode check.

**Steps.**
1. Write the skeleton, stages A–C and the K8sCluster template.
2. Run (RED: K8sCluster stage fails before EP-10 M2 Blocks are live through GitOps).

**TDD.**
- **RED** — Write: `tests/e2e/full.sh` stages A–C. Cases: stage A and B scripts exit 0; stage C checks listed in Context. Run: `shellcheck tests/e2e/full.sh && task e2e:full` → must FAIL (stage C: no AKS Block or K8sCluster XRD through GitOps yet).
- **GREEN** — Implement: script only. Run: `bash tests/e2e/full.sh --dry-run` → must PASS (lists stages, touches nothing).
- **REFACTOR** — Generic `request_stage <kind> <template>` in `lib.sh`.

**Done when.**
- [ ] Stages A–C exist with dry-run and the cleanup trap.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Allowed Kubernetes versions on the sandbox region at run time (`az aks get-versions`) # VERIFY.

#### TK-1714 — Add the Database stage to `e2e:full`

| Field | Value |
|---|---|
| Parent | ST-17-04-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1713 |
| Refs | R2, R6, R7, R9 |
| Files | `tests/e2e/full.sh`, `tests/e2e/requests/database.yaml.tmpl` |

**Goal.** Stage D: a Database Request PR builds a reachable Postgres server and the secret reference resolves.

**Context.** Request: `engine: postgres`, `version` default, `size: small`, `ha: false`, dev Target. Checks after stages 1–8: `az postgres flexible-server show` Ready; Entity outputs `host`, `port`, `secretRef`; the `secretRef` Secret exists in `src-<source>` (read-only `kc get`, keys only, never values); a reachability probe with `pg_isready` that does not create objects on the cluster by hand (for example run from the operator machine or a runner if the network decision of TK-1018 allows it). Record which probe path is used. The Database is kept for stage F (orphan).

**Steps.**
1. Add stage D and the template.
2. Run (RED).

**TDD.**
- **RED** — Write: stage D checks. Run: `task e2e:full` → must FAIL (stage D not passing yet).
- **GREEN** — Implement: script only. Run: `bash tests/e2e/full.sh --dry-run` → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] Stage D exists and its probe path is recorded.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** A reachability probe for Postgres that needs no hand-made cluster object (network decision from TK-1018 in EP-10) # VERIFY.

#### TK-1715 — Add the TeamEnvironment Blueprint stage to `e2e:full`

| Field | Value |
|---|---|
| Parent | ST-17-04-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1713 |
| Refs | D-z, K-08, K-16, R5, R7 |
| Files | `tests/e2e/full.sh`, `tests/e2e/requests/teamenvironment.yaml.tmpl` |

**Goal.** Stage E: one `TeamEnvironment` Request builds a TeamSpace and a ResourceGroup.

**Context.** D-z: `TeamEnvironment` = one `TeamSpace` + one `ResourceGroup`. Checks: gates pass on the Blueprint Request; one state commit (one commit per trigger, K-16) adds two manifests under `rendered/<source>/` with the same trace lines; both XRs Ready; namespace and Azure group exist; two Entity files. Then delete the Request and check both parts are removed.

**Steps.**
1. Add stage E and the template (API group `blueprints.opencp.dev`, D-s).
2. Run (RED).

**TDD.**
- **RED** — Write: stage E checks (one commit, two files, same `Opencp-Request-Commit`, both XRs Ready, both real things, two Entities, then delete removes all). Run: `task e2e:full` → must FAIL (stage E not passing yet).
- **GREEN** — Implement: script only. Run: `bash tests/e2e/full.sh --dry-run` → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] Stage E exists including its delete check.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Names of the two part manifests produced by the expansion (ST-13-02-01 golden) # VERIFY.

#### TK-1716 — Add the deletion-modes stage to `e2e:full`

| Field | Value |
|---|---|
| Parent | ST-17-04-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-1714, TK-0945 |
| Refs | K-19, D-l, R5, R9 |
| Files | `tests/e2e/full.sh`, `tests/e2e/requests/database-prod.yaml.tmpl` |

**Goal.** Stage F proves each deletion mode live: `delete` removes, `orphan` keeps and marks the Entity `orphaned`, `block` fails the deletion PR until the named Actor group approves.

**Context.** `delete`: already proven by stages A, B, E; stage F re-asserts it on the ResourceGroup from stage B. `orphan`: Policy `stateful-prod-orphans` sets `orphan` for stateful kinds on prod Targets, so the e2e needs a prod-like Target in the sandbox (for example `Target/azure-sandbox-prod` in `bhhc-wc/opencp`, still tagged `opencp-e2e`); a Database on it is created, then its Request deleted; Azure server still exists; Entity `status.phase: orphaned`. `block`: Policy `deletion-protection-prod` on a prod K8sCluster (or the stage C cluster moved to the prod-like Target): the deletion PR's check fails; after an approval from a member of the named Actor group (checked through `get-approvals`), re-run the check; it passes; merge; cluster removed. The approval needs a second GitHub identity in that group.

**Steps.**
1. Add stage F and the prod-like Database template.
2. Confirm the prod-like Target and the approver identity exist (preflight item).
3. Run (RED).

**TDD.**
- **RED** — Write: stage F checks (delete; orphan kept + Entity orphaned; block fails without approval, passes with it, then removed). Run: `task e2e:full` → must FAIL (stage F not passing yet).
- **GREEN** — Implement: script only. Run: `bash tests/e2e/full.sh --dry-run` → must PASS.
- **REFACTOR** — Add the prod-like Target and approver to `preflight.sh` checks.

**Done when.**
- [ ] Stage F covers all three modes with the checks above.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The trigger name for the re-check after a review, which lives in the caller file (D-t, Q-41), and its check run name # VERIFY.

#### TK-1717 — Add inventory (git + Dolt) and signals stages to `e2e:full`

| Field | Value |
|---|---|
| Parent | ST-17-04-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1716 |
| Refs | K-15, K-20, R9, R10 |
| Files | `tests/e2e/full.sh` |

**Goal.** Stage G proves both inventory stores agree and record history, and stage H proves dashboards and alerts are present and fed.

**Context.** Stage G: for every Entity created in the run, the git file and the Dolt row in table `entities` agree on kind, phase and outputs; the Dolt history for the orphaned Database shows `provisioning` → `ready` → `orphaned` (PRD 10.2). Stage H: each Capability plugin's dashboard exists in Grafana and its alert rule exists (one per plugin, ST-12-02-01); the XR status metric for a stage C/D object has recent samples. Read-only API calls only.

**Steps.**
1. Add stages G and H.
2. Run (RED).

**TDD.**
- **RED** — Write: stage G checks (git vs Dolt per Entity; Dolt history order for the orphan) and stage H checks (five dashboards and five alert rules, one per Capability plugin: TeamSpace, ResourceGroup, K8sCluster, Database, ClusterAddons; recent XR metric samples). Run: `task e2e:full` → must FAIL (stages G/H not passing yet).
- **GREEN** — Implement: script only. Run: `bash tests/e2e/full.sh --dry-run` → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] Stages G and H exist.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Dolt query for row history (`dolt_history_entities` or equivalent) and how the script reaches Dolt # VERIFY. Grafana API paths for dashboard search and alert rules on the installed version, and the credential used # VERIFY. Metric name for XR status from ST-12-01-01 # VERIFY.

#### TK-1718 — Add the cleanup stage and run `task e2e:full` green from an empty subscription

| Field | Value |
|---|---|
| Parent | ST-17-04-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-1715, TK-1717, ST-10-03-02, ST-10-04-02, ST-10-05-01, ST-13-02-01, ST-06-03-01, ST-06-05-02, ST-03-01-02, ST-11-02-02, ST-12-02-01, ST-09-06-01 |
| Refs | D-p, K-19, R2, R4, R5, R6, R7, R8, R9, R10 |
| Files | `tests/e2e/full.sh` |

**Goal.** Stage I runs `task e2e:cleanup` and proves nothing is left; then the whole script passes from an empty sandbox subscription.

**Context.** Cleanup removes all remaining e2e Requests by PR (cluster, orphaned Database's Request already gone), then `task e2e:cleanup` removes Azure leftovers tagged `opencp-e2e=true` (including the orphaned server, on purpose). Final checks: `az resource list --tag opencp-e2e=true` is empty; no `e2e-*` files in `rendered/` or `inventory/`; no `e2e-*` XRs. Expect a long run (AKS and Postgres); run it unattended only in the capped sandbox subscription.

**Steps.**
1. Add stage I.
2. Confirm the subscription is empty of `opencp-e2e` resources; run `task e2e:full`.
3. Fix script faults; hand off product faults; repeat until green.

**TDD.**
- **RED** — Write: stage I checks. Run: `task e2e:full` → must FAIL until all dependencies are done (record the first failing stage).
- **GREEN** — Implement: script fixes only. Run: `task e2e:full` → must PASS (exit 0, cleanup clean).
- **REFACTOR** — Print per-stage durations at the end.

**Done when.**
- [ ] `task e2e:full` passes once from an empty subscription.
- [ ] Cleanup leaves no tagged resources, files or XRs.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1725 — Run the compiled Tekton `request-pr` pipeline once on the cluster

| Field | Value |
|---|---|
| Parent | ST-17-04-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | ST-08-06-01, ST-09-05-03 |
| Refs | D-e, K-25, R8 |
| Files | `tests/e2e/full/tekton-request-pr.sh` |

**Goal.** Prove the Tekton output of the workflow compiler really runs, not only matches a golden file (earlier plan result #8).

**Context.** `workflow:compile --engine tekton` (ST-08-06-01) writes `_generated/workflows/tekton/request-pr.yaml`. Tekton is installed in wave 4 (ST-09-05-03). Run it against a fixture Request with a PipelineRun in a test namespace; no GitHub status is posted (GitHub Actions stays the v1 engine).

**Steps.**
1. Write the check script first. 2. Apply the compiled Pipeline and a PipelineRun with a fixture Request. 3. Clean up.

**TDD.**
- **RED** — Write: `tests/e2e/full/tekton-request-pr.sh`. Cases: the PipelineRun succeeds for a valid fixture; it fails at the validate step for an invalid one, with the gate result in the step log. Run → must FAIL (Pipeline not applied).
- **GREEN** — Implement step 2. Run → must PASS.
- **REFACTOR** — Add the script as a stage in `task e2e:full`.

**Done when.**
- [ ] Both PipelineRuns behave as expected.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Tekton workspace and image settings needed by the compiled Pipeline.

#### TK-1726 — Add the workload-cluster add-on stage to `task e2e:full`

| Field | Value |
|---|---|
| Parent | ST-17-04-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 1h |
| Depends on | ST-10-07-02 |
| Refs | D-c, D-d, R6 |
| Files | `tests/e2e/full/stage-addons.sh` |

**Goal.** `task e2e:full` proves D-d end to end: a `ClusterAddons` Request installs an add-on on a cluster built by a `K8sCluster` Request.

**Context.** Reuses the cluster from the AKS stage and the registration from TK-1027. Uses the e2e helper library (TK-1701).

**Steps.**
1. Write the stage script first. 2. Wire it into `task e2e:full` after the AKS stage, before cleanup.

**TDD.**
- **RED** — Write: `tests/e2e/full/stage-addons.sh`. Cases: PR gates pass; merge renders the manifest; Argo CD #2 Application per add-on is Synced/Healthy on the workload cluster. Run → must FAIL (no add-on Request yet).
- **GREEN** — Implement step 2 and run the stage. Run → must PASS.
- **REFACTOR** — Share polling helpers with other stages.

**Done when.**
- [ ] The add-on stage passes inside `task e2e:full`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

## FT-17-05 — Close-out

Every open question answered or listed, every top-level folder explained, and the v1 tag pushed.

### ST-17-05-01 — Every `# VERIFY` answered or listed; README per top-level folder; v1 release tag

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | A, B |
| Tasks | TK-1719, TK-1720, TK-1721, TK-1722, TK-1723, TK-1724 |

**Story.** As the openCP lead, I want no unproven assumption left unaccounted for and a tagged release, so that v1 is a clean base for the next phase.

**Acceptance criteria.**
- Given the repo, when the close-out check runs, then every `# VERIFY` marker is either answered in `docs/decisions.md` or listed in `docs/open-verify.md` with a reason.
- Given the repo, when the README check runs, then every top-level folder has a non-empty `README.md`.
- Given all checks green and `task e2e:full` passed, when the release is cut, then the v1 tag exists and `task release:verify` passes on it.

#### TK-1719 — Write the close-out checker (`verify` and `readmes`)

| Field | Value |
|---|---|
| Parent | ST-17-05-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | ST-00-02-02 |
| Refs | K-25, R1, R15 |
| Files | `kernel/tools/closeout.py`, `kernel/tools/tests/test_closeout.py`, `kernel/tools/tests/fixtures/closeout/` |

**Goal.** A small offline tool that lists every unaccounted `# VERIFY` and every top-level folder without a README.

**Context.** `closeout.py verify`: scan all tracked files (`git ls-files`) except `donotuse-fable-draft-docs/` and `prompts.md`; find lines with `# VERIFY` or `VERIFY:`; a marker is accounted for when its normalised text (lowercased, whitespace collapsed, first 80 characters after `VERIFY`) appears in `docs/decisions.md` under a heading `VERIFY answers` or in `docs/open-verify.md`. Markers in `build-docs/` (PRD, task files) count too: they cannot be edited by lanes A/B, so they are listed or answered, never removed. Exit 0 when all accounted, 1 with a list `file:line: text` otherwise, 2 on tool error. `closeout.py readmes`: every top-level directory (not hidden, not the archive, not `build-docs/`) has a non-empty `README.md`; same exit codes. Use the pytest layout from ST-00-02-02.

**Steps.**
1. Write tests with fixture trees (RED).
2. Write `closeout.py`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_closeout.py`. Cases: (1) a fixture with one unlisted marker → exit 1 and the marker printed; (2) the marker listed in `open-verify.md` → exit 0; (3) answered under `VERIFY answers` in `decisions.md` → exit 0; (4) markers in the archive folder are ignored; (5) folder without README → `readmes` exit 1 naming it; (6) empty README counts as missing; (7) unreadable docs file → exit 2. Run: `pytest kernel/tools/tests/test_closeout.py` → must FAIL (no module).
- **GREEN** — Implement: `kernel/tools/closeout.py`. Run: `pytest kernel/tools/tests/test_closeout.py` → must PASS.
- **REFACTOR** — Share the file walk with other `kernel/tools` modules if one exists.

**Done when.**
- [ ] Tests pass offline.
- [ ] `python3 kernel/tools/closeout.py verify` and `... readmes` run on the real repo and print their lists.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1720 — Answer or list every `# VERIFY` in lane A folders

| Field | Value |
|---|---|
| Parent | ST-17-05-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2.5h |
| Depends on | TK-1719, TK-1718 |
| Refs | D-p, R15 |
| Files | `docs/open-verify.md`, `docs/decisions.md`, `kernel/schema/`, `kernel/ports/`, `capabilities/`, `blueprints/`, `workflows/`, `policies/`, `defaults/`, `agents/`, `interfaces/`, `plugins/*/blocks/`, `plugins/*/policies/` |

**Goal.** Every `# VERIFY` in lane A folders, and those in `build-docs/` about lane A topics, is answered or listed.

**Context.** For a marker proven by a passing test or live run (most EP-10 markers were proven by ST-17-04-01), remove the marker from code and add a short answer under `VERIFY answers` in `docs/decisions.md` with the proof (command and result, or tracker evidence link). For one still open, add it to `docs/open-verify.md` with file, text, reason and owner. `docs/` is lane S's folder (PRD 12.3); coordinate with lane B (TK-1721) by using separate sections (`## Lane A`, `## Lane B`) to avoid conflicts.

**Steps.**
1. Run `python3 kernel/tools/closeout.py verify` (RED) and filter lane A paths and topics.
2. Answer or list each.
3. Re-run until no lane A item is left.

**TDD.**
- **RED** — Write: no new test; the checker is the test. Run: `python3 kernel/tools/closeout.py verify` → must FAIL (exit 1, lane A markers listed).
- **GREEN** — Implement: answers, listings, marker removals. Run: `python3 kernel/tools/closeout.py verify` → no lane A item in the output; `task test` → must PASS.
- **REFACTOR** — Group answers by epic in `decisions.md`.

**Done when.**
- [ ] No lane A marker in the checker output.
- [ ] `task test`, `task lint:layers`, `task catalog:check` green.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1721 — Answer or list every `# VERIFY` in lane B and lane U folders

| Field | Value |
|---|---|
| Parent | ST-17-05-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-1719, TK-1718 |
| Refs | D-p, R15 |
| Files | `docs/open-verify.md`, `docs/decisions.md`, `kernel/tools/`, `.github/workflows/`, `images/`, `releases/`, `plugins/*/adapters/` |

**Goal.** Every remaining `# VERIFY` (lane B folders, plus `platform/`, `runtime/`, `plugins/*/install/`, `tests/e2e/` and `build-docs/` items) is answered or listed, so the checker exits 0.

**Context.** Lane B edits only its own folders. For markers in lane U folders, lane B does not edit the files: it records the answer (from lane U's tracker evidence) under `VERIFY answers`, or lists the item in `docs/open-verify.md` with owner `U`. Use the `## Lane B` section.

**Steps.**
1. Run the checker (RED).
2. Answer or list each remaining marker.
3. Re-run until exit 0 (after TK-1720 is merged).

**TDD.**
- **RED** — Write: no new test. Run: `python3 kernel/tools/closeout.py verify` → must FAIL (exit 1).
- **GREEN** — Implement: answers, listings, marker removals in lane B files. Run: `python3 kernel/tools/closeout.py verify` → must PASS (exit 0).
- **REFACTOR** — Sort `open-verify.md` by owner.

**Done when.**
- [ ] `closeout.py verify` exits 0 on `main`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1722 — Write READMEs for lane A top-level folders

| Field | Value |
|---|---|
| Parent | ST-17-05-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-1719 |
| Refs | K-01, K-02, K-07, K-22 |
| Files | `capabilities/README.md`, `blueprints/README.md`, `workflows/README.md`, `policies/README.md`, `defaults/README.md`, `agents/README.md`, `interfaces/README.md`, `plugins/README.md` |

**Goal.** Each lane A top-level folder has a short README: what lives here, who owns it, how to add one, which test proves it.

**Context.** Plain English, under about 40 lines each, with links to the PRD section. `kernel/` is shared by lanes A and B (schema/ports vs tools); lane B writes `kernel/README.md` in TK-1723 with a section from lane A.

**Steps.**
1. Run `closeout.py readmes` (RED).
2. Write the READMEs.

**TDD.**
- **RED** — Write: no new test. Run: `python3 kernel/tools/closeout.py readmes` → must FAIL (lists the lane A folders).
- **GREEN** — Implement: the READMEs. Run: `python3 kernel/tools/closeout.py readmes` → no lane A folder listed; `task docs:check` → must PASS.
- **REFACTOR** — Same section headings in every README.

**Done when.**
- [ ] No lane A folder in the `readmes` output.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1723 — Write READMEs for lane B top-level folders and `kernel/`

| Field | Value |
|---|---|
| Parent | ST-17-05-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 1.5h |
| Depends on | TK-1719, TK-1722 |
| Refs | K-05, K-25 |
| Files | `kernel/README.md`, `_generated/README.md`, `releases/README.md`, `images/README.md` |

**Goal.** Lane B folders and `kernel/` have READMEs; any remaining folder owned by lane S or U is handed over so the `readmes` check can reach exit 0.

**Context.** `_generated/README.md` must say "generated, never hand-edited" and must itself be excluded from the drift check or generated (coordinate with `catalog:check`). Folders owned by lane S or U (`docs/`, `platform/`, `runtime/`, `tests/`, `custom/` already has one; `build-docs/` is a planning folder that never reaches public `main`, Q-31) are not edited by lane B: if missing, open a backlog item for the owner and note it in `tracker.md`.

**Steps.**
1. Run `closeout.py readmes` (RED).
2. Write the four READMEs; raise backlog items for S/U folders still missing.

**TDD.**
- **RED** — Write: no new test. Run: `python3 kernel/tools/closeout.py readmes` → must FAIL.
- **GREEN** — Implement: the READMEs. Run: `python3 kernel/tools/closeout.py readmes` → must PASS (exit 0), or list only S/U folders that have open backlog items; `task catalog:check` → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] `closeout.py readmes` exits 0 on `main` (after S/U owners add theirs).
- [ ] `task catalog:check` still green.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether `_generated/README.md` breaks the drift check (`catalog:check`) # VERIFY.

#### TK-1724 — Cut the v1 release tag

| Field | Value |
|---|---|
| Parent | ST-17-05-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-1721, TK-1723, TK-1718, ST-15-01-01 |
| Refs | D-p, K-23, R11 |
| Files | `releases/` |

**Goal.** A verified v1 release exists: release manifest built, all checks green, annotated tag pushed.

**Context.** Pre-tag gate, in order: `task test`, `task lint:layers`, `task catalog:check`, `task docs:check`, `python3 kernel/tools/closeout.py verify`, `python3 kernel/tools/closeout.py readmes`, and the evidence that `task e2e:full` passed (tracker link). Then push the annotated tag on `main` of `opencpdev/opencp`. The tag starts `release.yml` (TK-1504), which runs `task release:build` and `task release:verify` on GitHub-hosted runners, signs keyless, and attaches the manifest, signature and SBOM to the GitHub release with `GITHUB_TOKEN` (D-ah). The manifest is not committed to the tree. `bhhc-wc/opencp` takes v1 through the `release:fetch` PR (TK-1508). Tag name follows the version scheme set in ST-15-01-01 (proposed `v1.0.0`). The human lead pushes or approves the tag.

**Steps.**
1. Run the pre-tag gate (RED if anything fails).
2. Push the tag on `opencpdev/opencp`; watch `release.yml` finish green.
3. Download the release assets and run `task release:verify` against them.

**TDD.**
- **RED** — Write: no new test; the release checks are the test. Run: `task release:verify` before the release manifest for v1 exists → must FAIL (no v1 manifest).
- **GREEN** — Implement: push the tag; `release.yml` builds, signs and publishes. Run: `task release:verify` on the tag and `git describe --exact-match` → must PASS (prints the v1 tag).
- **REFACTOR** — none.

**Done when.**
- [ ] All pre-tag checks green, with output recorded.
- [ ] Tag pushed on `opencpdev/opencp`; `release.yml` created the GitHub release with the manifest, signature and SBOM.
- [ ] `task release:verify` passes on the tagged commit.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Version scheme and tag name from ST-15-01-01 # VERIFY. Whether the tag must be signed # VERIFY.
