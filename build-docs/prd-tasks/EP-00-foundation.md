# EP-00 — Foundation and start (choices, skeleton, spikes, frozen interfaces)

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Get the openCP repo ready for two Claude lanes (A, B) and the human lane (U) to work in parallel without waiting on each other. Record every open choice, build the repo skeleton and the Taskfile with all frozen target names, prove the risky tool commands with spikes, and freeze the interfaces and golden fixtures that every other epic builds against.
**Lanes.** S, U   **Milestones.** M0   **Task range.** TK-0001..TK-0099
**Exit criteria (M1).** n/a. EP-00 is M0 only. Its M0 exit criteria are:
- `docs/decisions.md` has D-s..D-ak confirmed or changed, the environment facts, the imports path (OCI or fallback) and every spike answer.
- A fresh clone runs `task --list`; every frozen target from PRD 13.4 exists; `task test` passes; CI on every PR calls only `task`.
- Worktrees `../opencp-lane-a` and `../opencp-lane-b` exist, each with its `.claude/.lane` file, rebased on the merged `docs/interfaces.md` and fixtures.
- `docs/interfaces.md` holds all 9 frozen items; `tests/fixtures/custom/` and `tests/golden/interfaces/` exist and pass their checks.
**Exit criteria (M2).** n/a

```
 TK-0001 decisions --> TK-0002 env facts --------------------------+
      |                                                            |
      +--> TK-0005 layout --> TK-0006 cue.mod + .tool-versions     |
      |         |                  |                               |
      |         +--> TK-0007 --> TK-0008 frozen targets --> TK-0009 test targets
      |                                   |                    |       |
      |                                   |   TK-0010 CI <-----+       +--> TK-0012 worktrees
      |                                   |   TK-0011 CI proof                     |
      |    TK-0013..0016 offline spikes <-+ (needs cue.mod)                        |
      |                                                                            |
      +--> TK-0017 spike cluster (U) --> TK-0018 D, TK-0020 H, TK-0021 BL-003      |
           TK-0019 G (U, docker)   TK-0003/0004 imports --> TK-0022 E (U)          |
                                                                                   v
 TK-0023 interfaces 1-3 --> TK-0024 items 4-7, TK-0025 items 8-9 --+       TK-0030 rebase lanes
 TK-0026 custom fixtures --> TK-0027 requests --> TK-0028 goldens -+------> (end of M0)
                         \-> TK-0029 fake Blocks ------------------+
```

## FT-00-01 — Choices

Every proposed decision and environment fact is written down once, in `docs/decisions.md`, before any lane starts. This includes the path for Chiru's CUE imports (OCI, or the fallback in PRD 7.2).

### ST-00-01-01 — Decisions D-s..D-ak confirmed and written to `docs/decisions.md` (domain, groups, toolchain versions, registry, Azure scope, repo names)

| Field | Value |
|---|---|
| Milestone | M0 |
| Lane | S |
| Tasks | TK-0001, TK-0002 |

**Story.** As the openCP lead, I want every proposed decision and environment fact confirmed and recorded in one file, so that both Claude lanes build on the same names and nobody guesses.

**Acceptance criteria.**
- Given PRD 2.2, when `docs/decisions.md` is read, then each of D-s..D-ak (D-s, D-t, D-u, D-v, D-w, D-x, D-y, D-z, D-aa, D-ab, D-ac, D-ad, D-ae, D-af, D-ag, D-ah, D-ai, D-aj, D-ak) has status `Confirmed` or `Changed` (with the new text), never `Proposed`.
- Given the toolchain list, when `docs/decisions.md` is read, then every tool has a row, and its version is either a real pinned version taken from `.tool-versions` or the literal `TO-BE-PINNED`.
- Given the environment section, when it is read, then GitHub org, repo names, Azure subscription and scope, region(s), budget cap and OCI registry are filled in (or marked `# VERIFY` with an owner).

#### TK-0001 — Record the confirmed decisions D-s..D-ak and the toolchain in docs/decisions.md

| Field | Value |
|---|---|
| Parent | ST-00-01-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 2h |
| Depends on | - |
| Refs | D-s, D-t, D-u, D-v, D-w, D-x, D-y, D-z, D-aa, D-ab, D-ac, D-ad, D-ae, D-af, D-ag, D-ah, D-ai, D-aj, D-ak, D-q, K-05, K-13, BL-002 |
| Files | `docs/decisions.md`, `tests/bats/docs/decisions.bats` |

**Goal.** `docs/decisions.md` exists and records every decision of PRD 2.2 (D-s..D-ak, all confirmed by the lead 2026-12-03 to 2026-12-08), plus the toolchain list with versions marked `TO-BE-PINNED`.

**Context.** PRD 2.2 lists 19 decisions (D-s..D-ak). The lead already confirmed every one in the brainstorm; each answer is in `build-docs/questions-and-answers.md` (Q-IDs in the PRD row). D-y stays provisional until the BL-003 spike (TK-0021) and may be updated there. `docs/decisions.md` is product documentation (PRD 12.1): it names no company values (no `bhhc`, no `control-plane-pestack`, no group or subscription names); write those parts with placeholders such as `<org>` and `<platform-subscription>`. Our install's real values go to `build-docs/install-facts.md` (TK-0002). The toolchain list is: `cue`, `task`, `python`, `pytest`, `bats`, `yq`, `jq`, `kubectl`, `crossplane` (CLI), `actionlint`, `gh`, `oras`, `cosign`, `syft`, `docker`, `kind`, `helm`, `argocd` (CLI), `kyverno` (CLI), `promtool`, `terraform`, `az`. Versions are NOT invented here: each row says `TO-BE-PINNED`; TK-0006 pins them from the versions actually installed and run. `docs/decisions.md` is also the home for every `# VERIFY` answer later (PRD 13.2), so give it a fixed structure other tasks append to.

**Steps.**
1. Write the RED bats test (below).
2. Create `docs/decisions.md` with these sections, in order: `## 1. Decisions (PRD 2.2)` (a table `ID | Decision | Status | Note`), `## 2. Toolchain` (table `Tool | Version | Source`), `## 3. Environment` (filled in TK-0002), `## 4. Imports (BL-001)` (filled in TK-0003/TK-0004), `## 5. Spike answers` (filled by TK-0013..TK-0022), `## 6. VERIFY answers` (an append-only log `date | ID | question | answer | task`).
3. One row per decision D-s..D-ak: a short product-level summary of the PRD 2.2 text (company values replaced by placeholders), Status `Confirmed`, Note = the Q-IDs. If the lead changes one later, set `Changed`, write the new text and add a backlog note for a PRD update.
4. Fill the toolchain table: 22 rows, Version `TO-BE-PINNED`, Source `.tool-versions (TK-0006)`.
5. Run GREEN.

**TDD.**
- **RED** — Write: `tests/bats/docs/decisions.bats`. Cases: (1) `docs/decisions.md` exists; (2) for each ID in D-s..D-ak a table row starting `| D-<x> |` exists; (3) no row in section 1 has status `Proposed`; (7) the file contains no company values (`bhhc`, `control-plane-pestack`, `mg-opencp-`, `grp-opencp-`, case-insensitive); (4) section 2 has exactly one row for each of the 22 tools; (5) each tool row's Version is `TO-BE-PINNED` or matches `^v?[0-9]+\.[0-9]+` (lets TK-0006 pin later without changing the test); (6) sections 1 to 6 headings exist. Run: `bats tests/bats/docs/decisions.bats` → must FAIL (file does not exist).
- **GREEN** — Implement: `docs/decisions.md` as in Steps. Run: `bats tests/bats/docs/decisions.bats` → must PASS.
- **REFACTOR** — Keep table columns aligned and IDs sorted; tests stay green.

**Done when.**
- [ ] `docs/decisions.md` has all 19 decisions (D-s..D-ak) with status `Confirmed` or `Changed`, and no company values.
- [ ] The toolchain table lists all 22 tools, none with an invented version.
- [ ] Any `Changed` decision has a matching entry in `build-docs/backlogs.md` asking for a PRD update.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none (this task records decisions; it proves no tool behaviour).

#### TK-0002 — Record our install's environment facts in build-docs/install-facts.md

| Field | Value |
|---|---|
| Parent | ST-00-01-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1h |
| Depends on | TK-0001 |
| Refs | D-e, D-k, D-l, D-s, D-u, D-ae, D-af, D-ag, D-ai, K-21, K-22 |
| Files | `build-docs/install-facts.md`, `docs/decisions.md`, `tests/bats/docs/install-facts.bats` |

**Goal.** `build-docs/install-facts.md` names our GitHub org, every repo, the Azure subscriptions and scopes, region(s), onboarding group and role, approver team, budget cap, OCI registry and the Capability naming rule, so lanes use real names; section 3 of `docs/decisions.md` lists the same fact names with placeholders only (product docs carry no company values, PRD 12.1).

**Context.** PRD 12.1 lists the repos: `opencpdev/opencp` (public product), `bhhc-wc/opencp` (company copy, D-u), `bhhc-wc/opencp-state-dev` (per environment, D-ag), `bhhc-wc/opencp-requests-demo`, plus Chiru's imports repo `bhhc-wc/plt-git-cue-imports`. All answers so far are in `build-docs/questions-and-answers.md`. PRD 11.3 and 3.3 need the team-order sandbox subscription (for `id-opencp-users`; D-ae, Q-35) and the platform scope (subscription `control-plane-pestack`, D-ae). PRD 13.2 needs a tag `opencp-e2e=true` and a budget alert (ST-09-06-01). Plugins and CUE modules need one OCI registry you control (ACR from Terraform, ST-09-01-01, is the likely answer). Capability, Block and Composition names are fixed by D-ad (PRD 2.2): Capability = lowercase kind (`teamspace`, `resourcegroup`, `k8scluster`, `database`); record them. Fixtures (TK-0026) use the Target region recorded here.

**Steps.**
1. Extend the RED test (below).
2. Write `build-docs/install-facts.md` with a table `Fact | Value | Owner` (and the same fact names with `<placeholder>` values in `docs/decisions.md` section 3): GitHub org; repo names (5, per-environment names with `-dev`, D-ag); Azure tenant (name only, no secrets); team-order sandbox subscription (name only); platform subscription `control-plane-pestack` and its resource group(s); onboarding Management Group, custom role and Entra ID group (D-ae); allowed region list and the default region; approver team for `block` deletions (D-ai); budget cap and alert email owner; OCI registry host; Capability `metadata.name` per kind; e2e tag `opencp-e2e=true`.
3. Any value not known yet: write `# VERIFY` and the owner (lane U for Azure and GitHub org facts).
4. Run GREEN.

**TDD.**
- **RED** — Write: `tests/bats/docs/install-facts.bats`: (1) `build-docs/install-facts.md` and section 3 of `docs/decisions.md` both have rows `github-org`, `repo-opencp`, `repo-company-copy`, `repo-state`, `repo-requests-demo`, `repo-cue-imports`, `azure-user-scope`, `azure-platform-scope`, `onboarding-group`, `regions-allowed`, `region-default`, `approver-team`, `budget-cap`, `oci-registry`, `capability-names`, `e2e-tag`; (2) `docs/decisions.md` still has no company values; (3) no secret-looking value (regex for GUID-like key material is not checked; only that no row contains `-----BEGIN` or `password`). Run: `bats tests/bats/docs/install-facts.bats` → must FAIL (file missing).
- **GREEN** — Implement: write both. Run: `bats tests/bats/docs/install-facts.bats` → must PASS.
- **REFACTOR** — Sort rows as listed; tests stay green.

**Done when.**
- [ ] All 16 fact rows exist in `build-docs/install-facts.md` with a value or `# VERIFY` plus owner (open values point at their Reminder-Task, RT-03 for the sandbox subscription and region).
- [ ] Capability names are recorded and confirmed by the lead.
- [ ] No secret values are in the file.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Azure subscription and region facts come from the lead (lane U); the OCI registry host depends on ST-09-01-01 (ACR) if not known today.

### ST-00-01-02 — Chiru's import facts captured (module paths, versions, registry, reachability, kinds included), or the fallback chosen (BL-001)

| Field | Value |
|---|---|
| Milestone | M0 |
| Lane | S |
| Tasks | TK-0003, TK-0004 |

**Story.** As the openCP lead, I want the facts about Chiru's CUE imports written down, or a fallback chosen in time, so that demo Blocks can be type-checked against real definitions (R15) without blocking M1.

**Acceptance criteria.**
- Given BL-001, when section 4 of `docs/decisions.md` is read, then module paths, versions, OCI registry, reachability from runners and the private cluster, and whether `ResourceGroup` (`azure.m.upbound.io`) and provider-kubernetes `Object` are included are each answered or marked unknown.
- Given the imports are not published by 2026-12-09, when the decision row is read, then the fallback (git ref pin, or vendored into `third_party/cue-imports/`) is chosen for M1 and the move to OCI is pointed at EP-14.

#### TK-0003 — Capture Chiru's import facts (BL-001) in docs/decisions.md

| Field | Value |
|---|---|
| Parent | ST-00-01-02 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1h |
| Depends on | TK-0001 |
| Refs | BL-001, R15, K-12, K-13, D-h |
| Files | `docs/decisions.md`, `tests/bats/docs/imports.bats` |

**Goal.** Section 4 of `docs/decisions.md` holds every BL-001 fact that Chiru can give today, each marked `known` or `unknown`.

**Context.** PRD 7.2: Chiru has imported CUE schemas for Crossplane, Kubernetes, CAPI/CAPZ, ASO, Crossplane providers (kubernetes and Azure family) and Argo CD, and plans OCI release. Facts needed: module path per tool, version or tag, OCI registry host, whether GitHub runners (ARC, inside the private cluster) and CI can reach that registry, and whether the kinds openCP needs first are included: Crossplane `Composition` and `CompositeResourceDefinition`; Upbound Azure `ResourceGroup` (`azure.m.upbound.io`, namespaced); provider-kubernetes `Object`; Argo CD `Application`, `AppProject`, `ApplicationSet`. Chiru's POC is reference only (D-h); do not depend on its repo. Send Chiru a short hand-off list of these kinds (copy section 4 into the message).

**Steps.**
1. Write the RED test.
2. Fill section 4 with a table `Fact | Value | Status (known/unknown) | Source (who/when)`: `module-path-<tool>` for crossplane, kubernetes, capi, capz, aso, provider-kubernetes, provider-azure, argocd; `version`; `registry`; `reachable-from-runners`; `reachable-from-private-cluster`; `kind-included-<kind>` for the six kinds above; `published` (yes/no, date).
3. Send the hand-off list to Chiru; record the date in the table.
4. Run GREEN.

**TDD.**
- **RED** — Write: `tests/bats/docs/imports.bats`. Cases: (1) section 4 heading exists; (2) each fact key listed in Steps has a row; (3) each row's Status is `known` or `unknown`; (4) a `published` row exists. Run: `bats tests/bats/docs/imports.bats` → must FAIL (section 4 is empty).
- **GREEN** — Implement: the table. Run: `bats tests/bats/docs/imports.bats` → must PASS.
- **REFACTOR** — Group rows by tool; tests stay green.

**Done when.**
- [ ] Every fact key has a row marked `known` or `unknown`.
- [ ] The hand-off list was sent to Chiru (date recorded).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Every module path and version is Chiru's answer, never a guess; unknown stays `unknown`.

#### TK-0004 — Choose the imports path for M1: OCI or the PRD 7.2 fallback

| Field | Value |
|---|---|
| Parent | ST-00-01-02 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1h |
| Depends on | TK-0003 |
| Refs | BL-001, R15, K-13 |
| Files | `docs/decisions.md`, `tests/bats/docs/imports.bats` |

**Goal.** One row in `docs/decisions.md` says which path M1 uses for imports: `oci` (published and reachable), `git-ref` (pinned commit of Chiru's repo) or `vendor` (copied into `third_party/cue-imports/`), with the decision deadline 2026-12-09.

**Context.** **Decided 2026-12-05 (Q-27): `vendor` for M1.** Record `imports-path-m1: vendor`, the source repo as `<org>/plt-git-cue-imports` and the commit copied (the real repo name is row `repo-cue-imports` in `build-docs/install-facts.md`, TK-0002). Later the imports repo becomes public under `opencpdev` with OCI releases (BL-001). PRD 7.2 fallback: if the imports are not published by 2026-12-09, pin them by git ref or vendor them into `third_party/cue-imports/` for M1, and move to OCI in M2 (EP-14). This task only records the choice and the trigger date. The actual pin or vendoring is ST-14-01-01, and the typed mapping test is ST-10-06-01. If today the answer is "not yet published", record `pending` with the rule "on 2026-12-09 if `published` is still `no`, choose `vendor`" and re-run this task on that date (update the row, same task).

**Steps.**
1. Extend the RED test.
2. Add row `imports-path-m1` with value `oci`, `git-ref`, `vendor` or `pending`, a `decide-by: 2026-12-09` row, and a `m2-path: oci (EP-14)` row.
3. If `oci`: copy the module path and version into the row note so ST-14-01-01 can pin it. If `git-ref`/`vendor`: name the repo URL and commit.
4. Add a backlog note in `build-docs/backlogs.md` under BL-001 pointing at this row.
5. Run GREEN.

**TDD.**
- **RED** — Write: add cases to `tests/bats/docs/imports.bats`: (5) row `imports-path-m1` exists with a value in `oci|git-ref|vendor|pending`; (6) row `decide-by` equals `2026-12-09`; (7) if value is `pending`, the current date (`date +%F`) is not after `2026-12-09` (the test turns red on 2026-12-10 if nobody decided); (8) if value is `git-ref` or `vendor`, a commit SHA (40 hex) is recorded. Run: `bats tests/bats/docs/imports.bats` → must FAIL (rows missing).
- **GREEN** — Implement: the rows. Run: `bats tests/bats/docs/imports.bats` → must PASS.
- **REFACTOR** — none needed beyond wording; tests stay green.

**Done when.**
- [ ] `imports-path-m1` is recorded; if `pending`, the 2026-12-09 rule is written and the test enforces it.
- [ ] ST-14-01-01 can start from this row without asking anyone.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Reachability of Chiru's registry from the private AKS cluster and ARC runners is proven only in ST-14-01-01; here it is Chiru's statement.

## FT-00-02 — Skeleton

The repo layout from PRD 12.2, the pinned toolchain, a Taskfile with every frozen target, GitHub CI that only calls `task`, and one worktree per Claude lane.

### ST-00-02-01 — Repo layout, `cue.mod`, `.tool-versions`, `custom/README.md` exist and a fresh clone runs `task --list`

| Field | Value |
|---|---|
| Milestone | M0 |
| Lane | S |
| Tasks | TK-0005, TK-0006, TK-0007 |

**Story.** As a lane session, I want the full folder layout and pinned tools in place from the start, so that every task writes into a folder that already exists and uses the same tool versions.

**Acceptance criteria.**
- Given a fresh clone, when the skeleton test runs, then every folder in PRD 12.2 exists and `custom/` contains only `README.md`.
- Given `cue.mod/module.cue`, when read, then the module is `opencp.dev/core@v0` (D-s).
- Given `.tool-versions`, when read, then all 22 tools have a real version taken from the installed binary.
- Given a fresh clone into a temp folder, when `task --list` runs, then it exits 0.

#### TK-0005 — Create the repo folder layout and custom/README.md

| Field | Value |
|---|---|
| Parent | ST-00-02-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1h |
| Depends on | TK-0001 |
| Refs | K-23, D-u, K-22 |
| Files | `kernel/schema/.gitkeep`, `kernel/ports/.gitkeep`, `kernel/tools/.gitkeep`, `capabilities/tenancy/.gitkeep`, `capabilities/cloud/.gitkeep`, `capabilities/compute/.gitkeep`, `capabilities/data/.gitkeep`, `plugins/.gitkeep`, `blueprints/.gitkeep`, `workflows/.gitkeep`, `policies/.gitkeep`, `defaults/.gitkeep`, `agents/.gitkeep`, `interfaces/.gitkeep`, `platform/terraform/.gitkeep`, `platform/bootstrap/.gitkeep`, `runtime/.gitkeep`, `releases/.gitkeep`, `_generated/.gitkeep`, `images/runner/.gitkeep`, `docs/.gitkeep`, `custom/README.md`, `tests/fixtures/kernel/.gitkeep`, `tests/fixtures/requests/.gitkeep`, `tests/fixtures/custom/.gitkeep`, `tests/fixtures/plugins/.gitkeep`, `tests/golden/.gitkeep`, `tests/bats/.gitkeep`, `tests/e2e/.gitkeep`, `tests/bats/skeleton/layout.bats` |

**Goal.** Every folder in PRD 12.2 exists in git, and `custom/` ships with only a README.

**Context.** Git does not store empty folders, so each gets a `.gitkeep` (removed later by the lane that adds real files). `custom/` ships empty except `README.md` (K-23, D-u: a customer's real `custom/` lives in their own copy, `<org>/opencp`). The README says: customers edit only `custom/`; real content lives in the customer's own copy `<org>/opencp`; the release checksum list enforces it (M2). It names no company org: this repo is public. `.github/workflows/` is created in TK-0010. `cue.mod/` in TK-0006. `Taskfile.yml` in TK-0007.

**Steps.**
1. Write the RED test.
2. Create the folders with `.gitkeep` files and write `custom/README.md` (5 to 10 lines).
3. Run GREEN.

**TDD.**
- **RED** — Write: `tests/bats/skeleton/layout.bats`. Cases: (1) each folder in the Files list exists; (2) `custom/` contains exactly one tracked file, `custom/README.md` (`git ls-files custom/`); (3) `custom/README.md` mentions `<org>/opencp` and does not contain `bhhc`. Run: `bats tests/bats/skeleton/layout.bats` → must FAIL (folders missing).
- **GREEN** — Implement: the folders and README. Run: `bats tests/bats/skeleton/layout.bats` → must PASS.
- **REFACTOR** — Keep the folder list in the test as one array at the top so later tasks can extend it; tests stay green.

**Done when.**
- [ ] All PRD 12.2 folders exist in git.
- [ ] `custom/` holds only `README.md`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none.

#### TK-0006 — Initialise cue.mod and pin every tool in .tool-versions

| Field | Value |
|---|---|
| Parent | ST-00-02-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1h |
| Depends on | TK-0001, TK-0005 |
| Refs | D-s, K-13, D-q |
| Files | `cue.mod/module.cue`, `.tool-versions`, `docs/decisions.md`, `tests/bats/skeleton/toolchain.bats` |

**Goal.** `cue.mod/module.cue` declares `opencp.dev/core@v0`, and `.tool-versions` pins the 22 tools to the versions actually installed and run on the S machine.

**Context.** D-s fixes the core module path. `cue mod init` writes `module.cue` including a `language.version` field. `.tool-versions` uses the asdf/mise format `<tool> <version>`, one per line. Versions are read from the real binaries (`cue version`, `task --version`, `python3 --version`, `pytest --version`, `bats --version`, `yq --version`, `jq --version`, `kubectl version --client`, `crossplane version --client`, `actionlint -version`, `gh --version`, `oras version`, `cosign version`, `syft version`), never from memory. Install any missing tool first. The runner image (ST-08-03-01) and CI (TK-0010) read this file. After pinning, update section 2 of `docs/decisions.md` so each row shows the real version (the TK-0001 test accepts it).

**Steps.**
1. Write the RED test.
2. Run `cue mod init opencp.dev/core@v0` in the repo root.
3. For each tool, run its version command, copy the number into `.tool-versions` and into `docs/decisions.md` section 2.
4. Run GREEN, and `bats tests/bats/docs/decisions.bats` again.

**TDD.**
- **RED** — Write: `tests/bats/skeleton/toolchain.bats`. Cases: (1) `cue.mod/module.cue` contains `module: "opencp.dev/core@v0"`; (2) `cue eval ./cue.mod/...` or `cue mod tidy --check` exits 0; (3) `.tool-versions` has exactly the 22 tool names (the TK-0001 toolchain list: `cue`, `task`, `python`, `pytest`, `bats`, `yq`, `jq`, `kubectl`, `crossplane`, `actionlint`, `gh`, `oras`, `cosign`, `syft`, `docker`, `kind`, `helm`, `argocd`, `kyverno`, `promtool`, `terraform`, `az`); (4) no line contains `TO-BE-PINNED`; (5) for `cue`, `task`, `python`, `jq`, `yq`, the version in `.tool-versions` appears in the installed binary's version output. Run: `bats tests/bats/skeleton/toolchain.bats` → must FAIL (files missing).
- **GREEN** — Implement: `module.cue` and `.tool-versions`. Run: `bats tests/bats/skeleton/toolchain.bats` → must PASS.
- **REFACTOR** — Sort `.tool-versions` lines alphabetically; tests stay green.

**Done when.**
- [ ] `cue.mod/module.cue` declares `opencp.dev/core@v0`.
- [ ] `.tool-versions` pins all 22 tools, each matching an installed binary.
- [ ] `docs/decisions.md` section 2 shows the same versions.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Exact `cue mod init` output and the check flag (`cue mod tidy --check` or similar) on the pinned cue version; the tool names asdf/mise expect for `crossplane`, `bats`, `pytest` (some may have no plugin; then `.tool-versions` is the pin record and install is done by the runner image and CI setup step).

#### TK-0007 — Add a minimal Taskfile and prove a fresh clone runs task --list

| Field | Value |
|---|---|
| Parent | ST-00-02-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1h |
| Depends on | TK-0005 |
| Refs | K-25 |
| Files | `Taskfile.yml`, `tests/bats/skeleton/fresh-clone.bats` |

**Goal.** A fresh clone of the repo, in an empty temp folder, runs `task --list` with exit 0.

**Context.** This is the smallest Taskfile (`version: '3'`, the `CUSTOM` and `STATE_ROOT` vars, one `default` target that runs `task --list`). TK-0008 adds every frozen target. The test clones the local repo (`git clone "$PWD" "$BATS_TEST_TMPDIR/clone"`), so it needs no network. It must clone a committed state, so commit before running GREEN.

**Steps.**
1. Write the RED test.
2. Write `Taskfile.yml` with `version: '3'`, vars `CUSTOM: '{{.CUSTOM | default "tests/fixtures/custom"}}'` and `STATE_ROOT: '{{.STATE_ROOT | default ""}}'`, and target `default` with a `desc`.
3. Commit; run GREEN.

**TDD.**
- **RED** — Write: `tests/bats/skeleton/fresh-clone.bats`. Cases: (1) clone the repo into a temp folder; (2) `task --list` in the clone exits 0; (3) output lists `default`. Run: `bats tests/bats/skeleton/fresh-clone.bats` → must FAIL (no `Taskfile.yml`, `task` exits non-zero).
- **GREEN** — Implement: `Taskfile.yml`. Run: `bats tests/bats/skeleton/fresh-clone.bats` → must PASS.
- **REFACTOR** — none; tests stay green.

**Done when.**
- [ ] A fresh local clone runs `task --list` with exit 0.
- [ ] `Taskfile.yml` defines `CUSTOM` and `STATE_ROOT`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `task --list` only lists targets that have a `desc`; confirm on the pinned `task` version (use `task --list-all` in the test if needed).

### ST-00-02-02 — Taskfile has every frozen target name; `task test` runs bats + pytest; stubs exit 2 "not implemented"

| Field | Value |
|---|---|
| Milestone | M0 |
| Lane | S |
| Tasks | TK-0008, TK-0009 |

**Story.** As a lane session, I want every frozen `task` name to exist from day one, plus per-area test targets, so that I can call and test against the names now and fill in the bodies in my own epic.

**Acceptance criteria.**
- Given PRD 13.4, when `task --list-all` runs, then all 33 names are listed.
- Given any target except `test` and the `test:*` targets, when it runs before its epic fills it in, then it prints `not implemented: <name>` to stderr and exits 2.
- Given `task test`, when run, then it runs every bats file under `tests/bats/` and every pytest under `kernel/tools/`, and exits 0 when they pass.
- Given the per-area targets `test:kernel`, `test:contracts`, `test:tools`, `test:policies`, `test:blocks`, `test:docs`, when run with no tests yet in their folder, then they exit 0 and say "no tests".

#### TK-0008 — Add every frozen target as a stub that exits 2

| Field | Value |
|---|---|
| Parent | ST-00-02-02 |
| Milestone | M0 |
| Lane | S |
| Estimate | 2h |
| Depends on | TK-0007 |
| Refs | K-25, D-q |
| Files | `Taskfile.yml`, `tests/bats/skeleton/taskfile.bats` |

**Goal.** `Taskfile.yml` has all 33 frozen targets from PRD 13.4; every one except `test` is a stub that prints `not implemented: <name>` and exits 2.

**Context.** Frozen names (PRD 13.4): `test`, `lint:layers`, `catalog:build`, `catalog:check`, `request:validate`, `request:render`, `state:commit`, `state:rerender`, `state:drift`, `inventory:write`, `workflow:compile`, `plugin:pack`, `plugin:vendor`, `lock:check`, `release:build`, `release:verify`, `release:fetch`, `upstream:check`, `docs:check`, `docs:sync`, `docs:card`, `git:comment-pr`, `git:set-status`, `git:open-pr`, `git:get-approvals`, `git:push`, `platform:infra:plan`, `platform:infra:apply`, `platform:seed`, `e2e:teamspace`, `e2e:resourcegroup`, `e2e:full`, `e2e:cleanup`. Exit code 2 = tool error, our fault (PRD 8.2). Every target accepts `CUSTOM` and, where relevant, `STATE_ROOT`, and passes `{{.CLI_ARGS}}` through. Each stub has a `desc` naming the story that will fill it (for example `catalog:check` → ST-04-04-01, `docs:check` → ST-18-02-01). `test` is filled in TK-0009; here it is a stub too.

**Steps.**
1. Write the RED test.
2. Add the 33 targets. Stub body: `echo "not implemented: <name>" >&2; exit 2`.
3. Run GREEN.

**TDD.**
- **RED** — Write: `tests/bats/skeleton/taskfile.bats`. Cases: (1) `task --list-all` output contains each of the 33 names (array in the test); (2) for every name except `test`, `task <name>` exits 2 and stderr contains `not implemented: <name>`; (3) `task request:validate CUSTOM=x -- --json` still exits 2 (args accepted, not a parse error); (4) no extra target name collides with the frozen list. Run: `bats tests/bats/skeleton/taskfile.bats` → must FAIL (names missing).
- **GREEN** — Implement: the stubs. Run: `bats tests/bats/skeleton/taskfile.bats` → must PASS.
- **REFACTOR** — Use one internal helper target (for example `_stub`, with `internal: true`) to avoid 32 copies; tests stay green.

**Done when.**
- [ ] All 33 frozen names exist.
- [ ] Every stub exits 2 with `not implemented: <name>`.
- [ ] Each stub's `desc` names the story that implements it.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** How `task` reports the exit code of a failing command (it may wrap it); confirm `task <name>` returns exactly 2 on the pinned version, or use `exit 2` via a script file.

#### TK-0009 — Implement task test and the per-area test targets

| Field | Value |
|---|---|
| Parent | ST-00-02-02 |
| Milestone | M0 |
| Lane | S |
| Estimate | 2h |
| Depends on | TK-0008 |
| Refs | D-q, K-25 |
| Files | `Taskfile.yml`, `tests/bats/skeleton/test-targets.bats`, `tests/bats/kernel/.gitkeep`, `tests/bats/contracts/.gitkeep`, `tests/bats/tools/.gitkeep`, `tests/bats/policies/.gitkeep`, `tests/bats/blocks/.gitkeep`, `tests/bats/docs/.gitkeep`, `kernel/tools/test_smoke.py` |

**Goal.** `task test` runs all offline tests (bats + pytest), and six per-area targets run just one area, so other epics can name a precise RED/GREEN command.

**Context.** Folder contract (record it in `docs/interfaces.md` item 2 in TK-0023):

| Target | Runs | Area owner |
|---|---|---|
| `test:kernel` | `bats -r tests/bats/kernel` | lane A (EP-01) |
| `test:contracts` | `bats -r tests/bats/contracts` | lane A (EP-02) |
| `test:policies` | `bats -r tests/bats/policies` | lane A (EP-03) |
| `test:blocks` | `bats -r tests/bats/blocks` | lane A (EP-10) |
| `test:tools` | `pytest -q kernel/tools` then `bats -r tests/bats/tools` | lane B |
| `test:docs` | `bats -r tests/bats/docs` | lane S (EP-00, EP-18) |
| `test` | `bats -r tests/bats` then `pytest -q kernel/tools` | everyone |

Offline only: no cluster, no network (PRD 13.2). A per-area target with no `.bats` file must print `no tests in <folder>` and exit 0 (bats errors on a folder with no tests). pytest exits 5 when it collects no tests; treat 5 as pass only in that case. `kernel/tools/test_smoke.py` is one trivial test so pytest has something to collect; lane B may delete it once real tests exist.

**Steps.**
1. Write the RED test.
2. Implement `test` and the six `test:*` targets, with the empty-folder guard.
3. Add `.gitkeep` in each bats area folder and `kernel/tools/test_smoke.py` (`def test_smoke(): assert True`).
4. Run GREEN.

**TDD.**
- **RED** — Write: `tests/bats/skeleton/test-targets.bats`. Cases: (1) each of the 6 `test:*` names is listed; (2) `task test:kernel` exits 0 and prints `no tests in tests/bats/kernel` while the folder has no `.bats`; (3) a temp failing `.bats` copied into `tests/bats/contracts/` makes `task test:contracts` exit non-zero (clean up after); (4) `task test:tools` runs pytest and passes; (5) `task test` exits 0 and its output shows both bats and pytest ran. Note: this file must not be picked up recursively by case (5) in a loop; guard with an env var. Run: `bats tests/bats/skeleton/test-targets.bats` → must FAIL (`test` is still a stub, exit 2).
- **GREEN** — Implement: the targets. Run: `bats tests/bats/skeleton/test-targets.bats` → must PASS; then `task test` → must PASS.
- **REFACTOR** — Put the empty-folder guard in one internal helper target; tests stay green.

**Done when.**
- [ ] `task test` runs all bats and pytest tests and passes.
- [ ] The six per-area targets exist and pass on empty folders.
- [ ] A failing test in an area makes that area target and `task test` fail.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** bats behaviour on a folder with no `.bats` files; pytest exit code 5 on "no tests collected"; `bats -r` flag on the pinned version.

### ST-00-02-03 — GitHub CI runs `task test`, `lint:layers`, `catalog:check`, `docs:check` on every PR, calling only `task`

| Field | Value |
|---|---|
| Milestone | M0 |
| Lane | S |
| Tasks | TK-0010, TK-0011 |

**Story.** As the openCP lead, I want every PR to the openCP repo checked by the same `task` targets a developer runs locally, so that CI logic lives in the Taskfile (K-25) and is never duplicated in YAML.

**Acceptance criteria.**
- Given a PR to `main`, when CI runs, then it runs `task test`, `task lint:layers`, `task catalog:check` and `task docs:check`.
- Given the workflow file, when the check script reads it, then every `run:` step is a single `task ...` call (setup steps use `uses:` only).
- Given a PR with a failing bats test, when CI runs, then the check is red.

#### TK-0010 — Write the openCP repo CI workflow that calls only task

| Field | Value |
|---|---|
| Parent | ST-00-02-03 |
| Milestone | M0 |
| Lane | S |
| Estimate | 2h |
| Depends on | TK-0009 |
| Refs | K-25, D-q, D-f |
| Files | `.github/workflows/ci.yml`, `tests/bats/skeleton/ci-workflow.bats` |

**Goal.** `.github/workflows/ci.yml` runs the four required targets on every PR and push to `main`, using only `task` in `run:` steps.

**Context.** This is CI for the openCP repo itself. Its tests are offline (PRD 13.2), so GitHub-hosted runners (`ubuntu-latest`) are fine here; the self-hosted ARC runners (D-f) are for the Request gates and render (EP-08). Setup steps: `actions/checkout`, then a step that installs the tools pinned in `.tool-versions` (for example a mise/asdf setup action). Every `run:` line must be `task <target>`. Until their epics land, `lint:layers` (ST-04-04-02), `catalog:check` (ST-04-04-01) and `docs:check` (ST-18-02-01) are stubs that exit 2. To keep `main` mergeable, those three steps carry `continue-on-error: true` with a comment `# remove when <story> is Done`; `task test` never does. Each owning story removes its flag. Pin every action by full commit SHA.

**Steps.**
1. Write the RED test.
2. Write `ci.yml`: `on: pull_request` and `push` to `main`; one job; checkout; tool setup from `.tool-versions`; four `task` steps.
3. Run `actionlint` and GREEN.

**TDD.**
- **RED** — Write: `tests/bats/skeleton/ci-workflow.bats`. Cases: (1) `actionlint .github/workflows/ci.yml` exits 0; (2) `yq '.jobs[].steps[].run' ci.yml` gives exactly four non-null values: `task test`, `task lint:layers`, `task catalog:check`, `task docs:check`; (3) every `uses:` value is pinned to a 40-hex SHA; (4) the `task test` step has no `continue-on-error`; (5) each step with `continue-on-error: true` has a `# remove when ST-` comment. Run: `bats tests/bats/skeleton/ci-workflow.bats` → must FAIL (file missing).
- **GREEN** — Implement: `ci.yml`. Run: `bats tests/bats/skeleton/ci-workflow.bats` → must PASS.
- **REFACTOR** — Add a short header comment pointing at K-25; tests stay green.

**Done when.**
- [ ] `actionlint` passes.
- [ ] The only `run:` steps are the four `task` calls.
- [ ] All actions are SHA-pinned.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Which tool-setup action installs every tool in `.tool-versions` (some, like `bats` or `crossplane`, may need a plain `uses:` of a different action); its commit SHA. Note: `.github/workflows/` is lane B's folder after M0 (PRD 12.3); this skeleton file is created by lane S.

#### TK-0011 — Prove CI on a real PR (green, then red on purpose)

| Field | Value |
|---|---|
| Parent | ST-00-02-03 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1h |
| Depends on | TK-0010 |
| Refs | K-25, D-q |
| Files | `tests/bats/skeleton/ci-proof.sh` |

**Goal.** A real PR shows the CI check green, and a second commit with a deliberately failing bats test turns it red; both run URLs are recorded.

**Context.** Live proof by a PR (PRD 13.1, workflows). `tests/bats/skeleton/ci-proof.sh` uses `gh` to read the latest check conclusion for a PR number and exits 0 only if it matches the expected value (`success` or `failure`). It is not part of `task test` (it needs network); name it `.sh`, not `.bats`.

**Steps.**
1. Write `ci-proof.sh <pr> <expected>` using `gh pr checks` (or `gh api`) to read the CI conclusion.
2. RED: run it against a PR number that does not exist yet → fails.
3. Open a throwaway PR (branch `ci-proof`) with a trivial change; wait for CI; run `ci-proof.sh <pr> success`.
4. Push a commit adding `tests/bats/skeleton/zz-fail.bats` with `@test "fail" { false; }`; run `ci-proof.sh <pr> failure`.
5. Close the PR without merging; delete the branch. Keep only `ci-proof.sh` (merged by a normal PR).

**TDD.**
- **RED** — Write: `tests/bats/skeleton/ci-proof.sh`. Cases: no PR → exit 1. Run: `bash tests/bats/skeleton/ci-proof.sh 999999 success` → must FAIL (no such PR).
- **GREEN** — Implement: open the throwaway PR. Run: `bash tests/bats/skeleton/ci-proof.sh <pr> success` → must PASS; after the failing commit, `bash tests/bats/skeleton/ci-proof.sh <pr> failure` → must PASS.
- **REFACTOR** — Print the run URL in the script output; nothing else.

**Done when.**
- [ ] A green and a red CI run URL are recorded in `tracker.md`.
- [ ] The throwaway PR is closed and its branch deleted.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `gh pr checks` output format and exit codes on the pinned `gh` version.

### ST-00-02-04 — Worktrees and branches for lanes A and B exist; each session knows its lane

| Field | Value |
|---|---|
| Milestone | M0 |
| Lane | S |
| Tasks | TK-0012 |

**Story.** As a Claude lane session, I want my own worktree and a file that says which lane I am, so that I only touch my lane's folders and the docs tooling can show my lane.

**Acceptance criteria.**
- Given the main repo, when `git worktree list` runs, then `../opencp-lane-a` (branch `lane-a`) and `../opencp-lane-b` (branch `lane-b`) are listed.
- Given each worktree, when `.claude/.lane` is read, then it holds one line: `A` or `B`; the main checkout holds `S`.
- Given git, when `git check-ignore .claude/.lane` runs, then the file is ignored (never committed, so branches do not conflict).

#### TK-0012 — Create lane worktrees and the per-worktree .claude/.lane file

| Field | Value |
|---|---|
| Parent | ST-00-02-04 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1h |
| Depends on | TK-0009 |
| Refs | D-n |
| Files | `.gitignore`, `tests/bats/skeleton/lanes.sh` |

**Goal.** Two worktrees exist for lanes A and B, each with a git-ignored `.claude/.lane` file naming its lane.

**Context.** D-n: lane A = Model, lane B = Build + Flow, lane U = the lead. Worktrees are siblings of the main checkout: `../opencp-lane-a` on branch `lane-a`, `../opencp-lane-b` on branch `lane-b`. `.claude/.lane` holds exactly one line, `A`, `B` or `S` (main checkout). The docs tooling (ST-18-03-01: context card, `/lane` command) reads this file; that is the contract, and its format must not change. The file is per worktree, so it is in `.gitignore`. The check is a `.sh` script (it reads sibling folders, so it is not part of `task test`).

**Steps.**
1. Write `tests/bats/skeleton/lanes.sh` (RED).
2. Add `.claude/.lane` to `.gitignore`; commit to `main`.
3. `git worktree add ../opencp-lane-a -b lane-a` and `git worktree add ../opencp-lane-b -b lane-b`.
4. `echo A > ../opencp-lane-a/.claude/.lane`; `echo B > ../opencp-lane-b/.claude/.lane`; `echo S > .claude/.lane`.
5. Run GREEN.

**TDD.**
- **RED** — Write: `tests/bats/skeleton/lanes.sh`. Cases: (1) `git worktree list --porcelain` has both paths with branches `refs/heads/lane-a` and `refs/heads/lane-b`; (2) each `.claude/.lane` content is exactly `A`, `B`, `S`; (3) `git check-ignore -q .claude/.lane` exits 0 in each worktree; (4) `git status --porcelain` in each worktree shows no `.claude/.lane`. Run: `bash tests/bats/skeleton/lanes.sh` → must FAIL (no worktrees).
- **GREEN** — Implement: Steps 2 to 4. Run: `bash tests/bats/skeleton/lanes.sh` → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] Both worktrees and branches exist.
- [ ] Each checkout has the right `.claude/.lane`, and it is ignored by git.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none.

## FT-00-03 — Spikes

Prove the tool commands the plan depends on before lanes build on them. Offline CUE spikes (A, B, C, F) run in lane S as bats tests that stay in `task test` and catch tool upgrades. Cluster spikes (D, G, H, BL-003) run in lane U with check scripts. Spike E is answered from Chiru's docs. Every answer goes to `docs/decisions.md` section 5 (one line each) and the full commands and outputs to `docs/spikes.md`. If B, C or D fails, stop and tell the lead before lanes start.

### ST-00-03-01 — Offline CUE spikes answered: vet flags, OpenAPI export, defaults export, local registry + digest

| Field | Value |
|---|---|
| Milestone | M0 |
| Lane | S |
| Tasks | TK-0013, TK-0014, TK-0015, TK-0016 |

**Story.** As a lane session, I want the exact `cue` commands for vetting, OpenAPI export, defaults export and module publishing proven on the pinned version, so that EP-01, EP-04, EP-05 and EP-14 do not discover a wrong flag on day 2.

**Acceptance criteria.**
- Given the pinned `cue`, when each spike's bats file runs, then it passes and `docs/spikes.md` shows the exact command and an output sample.
- Given any spike that did not work as planned, when `docs/decisions.md` section 5 is read, then it names the workaround.

#### TK-0013 — Spike A: prove the cue vet command and flags for checking YAML against a definition

| Field | Value |
|---|---|
| Parent | ST-00-03-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1h |
| Depends on | TK-0006, TK-0009 |
| Refs | K-05, K-06, R3, R4 |
| Files | `tests/fixtures/spikes/cue/thing/schema.cue`, `tests/fixtures/spikes/cue/good.yaml`, `tests/fixtures/spikes/cue/bad-unknown-field.yaml`, `tests/fixtures/spikes/cue/bad-missing-field.yaml`, `tests/bats/spikes/a-vet.bats`, `docs/spikes.md`, `docs/decisions.md` |

**Goal.** The exact `cue vet` command that checks one YAML file against one definition, requires concreteness and rejects unknown fields is recorded with its error text.

**Context.** Gates 1 and 2 (EP-05) and catalog validation (EP-04) depend on this. The draft command is `cue vet -c -d '#Thing' ./tests/fixtures/spikes/cue/thing/ good.yaml`. Use a throwaway 5-line schema `#Thing: {name: string, size: *"small" | "medium", count: int & >=1}` (closed by being a definition). Things to learn: whether `-d` takes the definition with `#`; whether a definition rejects unknown fields; the exact error line for unknown and missing fields (gate result `reason` will carry it); exit code on failure.

**Steps.**
1. Write the RED bats test and the fixture YAML files (no schema yet).
2. Write `schema.cue`; adjust the command until the test passes.
3. Write `docs/spikes.md` section `## A — cue vet` (command, flags, exit codes, error lines) and a one-line answer in `docs/decisions.md` section 5.

**TDD.**
- **RED** — Write: `tests/bats/spikes/a-vet.bats`. Cases: (1) good.yaml passes (exit 0); (2) bad-unknown-field.yaml fails and stderr names the field; (3) bad-missing-field.yaml fails under `-c` (incomplete value); (4) exit code on failure is non-zero (record the value). Run: `bats tests/bats/spikes/a-vet.bats` → must FAIL (no `schema.cue`, cue errors on missing package).
- **GREEN** — Implement: `schema.cue` and the working command. Run: `bats tests/bats/spikes/a-vet.bats` → must PASS; `task test` → must PASS.
- **REFACTOR** — Put the proven command in one variable at the top of the bats file; tests stay green.

**Done when.**
- [ ] `docs/spikes.md` section A has the command, flags and exact error lines.
- [ ] `docs/decisions.md` section 5 has the one-line answer.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `cue vet -c -d` flag names and behaviour on the pinned cue version.

#### TK-0014 — Spike B: prove OpenAPI export from schema.cue and that rules.cue stays out

| Field | Value |
|---|---|
| Parent | ST-00-03-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 2h |
| Depends on | TK-0013 |
| Refs | K-05, K-06, R3 |
| Files | `tests/fixtures/spikes/cue/thing/rules.cue`, `tests/fixtures/spikes/cue/openapi-sample.yaml`, `tests/bats/spikes/b-openapi.bats`, `docs/spikes.md`, `docs/decisions.md` |

**Goal.** The command that exports OpenAPI v3 from `schema.cue` alone is recorded, with how defaults, open structs `{...}` and embedded definitions appear, and proof that `rules.cue` constraints are not in the output.

**Context.** K-05 and K-06: shape rules in `schema.cue` are exported to OpenAPI and XRDs; cross-field rules in `rules.cue` are not exported. ST-04-02-01 ("OpenAPI exported from `schema.cue` only") and the XRD generator (ST-04-02-02, structural schema, no `$ref`) depend on this. Draft command: `cue def tests/fixtures/spikes/cue/thing/schema.cue --out openapi+yaml`. Add to the throwaway schema: a default (`size`), an open struct (`extensions?: {...}`), an embedded definition (`#Base & {...}`). Put a cross-field rule in `rules.cue` (`if count > 10 { size: "medium" }`). Learn: whether passing one file keeps `rules.cue` out; whether the output uses `$ref` (XRDs must inline); how a default looks (`default:`); how `{...}` looks (`x-kubernetes-preserve-unknown-fields` is NOT expected from CUE; record what is).

**Steps.**
1. Write the RED bats test.
2. Add the schema features and `rules.cue`; find the working export command; save one output as `openapi-sample.yaml` (the sample becomes reference input for ST-04-02-02).
3. Write `docs/spikes.md` section B and the one-line answer.

**TDD.**
- **RED** — Write: `tests/bats/spikes/b-openapi.bats`. Cases: (1) export exits 0; (2) output has `components.schemas` (or the actual path, recorded) with `Thing`; (3) `size` has `default: small`; (4) no trace of the `rules.cue` constraint; (5) record whether `$ref` appears (test asserts the recorded truth); (6) output equals `openapi-sample.yaml` byte for byte (same input, same bytes). Run: `bats tests/bats/spikes/b-openapi.bats` → must FAIL (no sample, features missing).
- **GREEN** — Implement: schema additions, `rules.cue`, sample. Run: `bats tests/bats/spikes/b-openapi.bats` → must PASS.
- **REFACTOR** — none; tests stay green.

**Done when.**
- [ ] `docs/spikes.md` section B shows the command and how default, `{...}` and embedding appear.
- [ ] It states clearly whether `rules.cue` stays out and whether `$ref` appears (input for the XRD inliner).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `cue def --out openapi+yaml` (or `cue export --out openapi`) on the pinned version; behaviour when the whole package is passed instead of one file.

#### TK-0015 — Spike C: prove cue export fills defaults into a Request

| Field | Value |
|---|---|
| Parent | ST-00-03-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1h |
| Depends on | TK-0013 |
| Refs | K-05, K-16, R4 |
| Files | `tests/fixtures/spikes/cue/defaults-in.yaml`, `tests/fixtures/spikes/cue/defaults-out.yaml`, `tests/bats/spikes/c-defaults.bats`, `docs/spikes.md`, `docs/decisions.md` |

**Goal.** The command that unifies a Request YAML with its definition and exports the result with defaults filled, in stable key order, is recorded.

**Context.** Render step 5 "Fill" (PRD 8.3, EP-06) relies on CUE filling defaults like `quota.cpu: *"4"`. Draft command: `cue export ./tests/fixtures/spikes/cue/thing/ defaults-in.yaml -d '#Thing' --out yaml`. Learn: whether defaults appear; whether key order is stable across runs (K-16 same bytes); whether `-d` with a data file works or `-l`/`--path` placement is needed.

**Steps.**
1. Write the RED test and `defaults-in.yaml` (omits `size`).
2. Find the command; save output as `defaults-out.yaml`.
3. Write `docs/spikes.md` section C and the one-line answer.

**TDD.**
- **RED** — Write: `tests/bats/spikes/c-defaults.bats`. Cases: (1) export exits 0; (2) output has `size: small`; (3) two runs give identical bytes; (4) output equals `defaults-out.yaml`. Run: `bats tests/bats/spikes/c-defaults.bats` → must FAIL (no golden output file).
- **GREEN** — Implement: the command and golden. Run: `bats tests/bats/spikes/c-defaults.bats` → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] `docs/spikes.md` section C states whether defaults appear and whether order is stable.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `cue export -d` with a YAML data file on the pinned version.

#### TK-0016 — Spike F: publish a dummy CUE module to a local OCI registry and read its digest

| Field | Value |
|---|---|
| Parent | ST-00-03-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 2h |
| Depends on | TK-0006, TK-0002 |
| Refs | K-13, K-22, R12, R14 |
| Files | `tests/fixtures/spikes/cue/dummy-module/cue.mod/module.cue`, `tests/fixtures/spikes/cue/dummy-module/dummy.cue`, `tests/fixtures/spikes/cue/consumer/cue.mod/module.cue`, `tests/fixtures/spikes/cue/consumer/use.cue`, `tests/bats/spikes/f-registry.bats`, `docs/spikes.md`, `docs/decisions.md` |

**Goal.** The commands to run a local OCI registry, publish a 5-line CUE module, import it from a second module with `CUE_REGISTRY` set, and read the module's digest are recorded.

**Context.** Lock checks (ST-14-02-01: `cue.lock.yaml` digests), the dummy module for `requiresCue` checks (R14) and OCI plugin packaging (R12) depend on this. Offline means no internet at test time: the registry runs on `localhost`. Options: `cue mod registry` (if the pinned cue has it) or a registry container (`registry:2` style, image pulled once beforehand). Digest: read with `oras manifest fetch --descriptor` or from the registry API. The test is skipped unless `OPENCP_SPIKE_REGISTRY=1`, because it needs a running registry; record that in the bats file and `docs/spikes.md`.

**Steps.**
1. Write the RED test.
2. Write the dummy module (`module: "opencp.dev/spike-dummy@v0"`) and the consumer.
3. Start the local registry; `cue mod publish v0.0.1` with `CUE_REGISTRY=localhost:<port>`; in the consumer, `cue mod tidy` and `cue export`.
4. Read the digest; compare with what `cue mod tidy` wrote in the consumer's module file.
5. Write `docs/spikes.md` section F and the one-line answer.

**TDD.**
- **RED** — Write: `tests/bats/spikes/f-registry.bats` (skips unless `OPENCP_SPIKE_REGISTRY=1`). Cases: (1) registry answers on `localhost`; (2) publish exits 0; (3) consumer `cue export` shows the dummy value; (4) digest from `oras` equals the digest recorded by cue in the consumer. Run: `OPENCP_SPIKE_REGISTRY=1 bats tests/bats/spikes/f-registry.bats` → must FAIL (no registry, no module).
- **GREEN** — Implement: modules and registry start. Run: `OPENCP_SPIKE_REGISTRY=1 bats tests/bats/spikes/f-registry.bats` → must PASS; `task test` (skipped case) → must PASS.
- **REFACTOR** — Put registry start/stop in bats `setup_file`/`teardown_file`; tests stay green.

**Done when.**
- [ ] `docs/spikes.md` section F has the registry, publish, import and digest commands.
- [ ] It records where cue stores the digest (for ST-14-02-01).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `cue mod publish`, `CUE_REGISTRY` syntax for an insecure localhost registry, whether `cue mod registry` exists on the pinned version, `oras manifest fetch --descriptor` output, where the digest is stored (`module.cue` deps or a lock file).

### ST-00-03-02 — Cluster spikes answered: XRD accepted by server dry-run, `crossplane render` offline, ApplicationSet reads a GitHub repo, provider kinds confirmed, and a namespaced provider-kubernetes `Object` can create a cluster-scoped Namespace plus objects in it

| Field | Value |
|---|---|
| Milestone | M0 |
| Lane | U |
| Tasks | TK-0017, TK-0018, TK-0019, TK-0020, TK-0021, TK-0022, TK-0031 |

**Story.** As the openCP lead, I want the cluster-side assumptions proven on a throwaway cluster with the planned versions, so that the XRD generator, Block tests, Argo CD #2 wiring and the two-Argo-CD design are safe before lanes build them.

**Acceptance criteria.**
- Given Crossplane v2 on a spike cluster, when a hand-written 3-field namespaced XRD is applied with `--dry-run=server`, then it is accepted and the working `apiVersion` and default-Composition field are recorded.
- Given the crossplane CLI and Docker, when `crossplane render` runs on a go-templating Composition, then it produces output offline and its needs (Docker, function image) are recorded.
- Given Argo CD on the spike cluster, when an ApplicationSet git directory generator points at a private GitHub repo, then one Application per directory syncs one ConfigMap.
- Given two Argo CD instances on one cluster, when both run, then neither touches the other's objects, and D-y is confirmed or changed (BL-003).
- Given Chiru's docs, when spike E is recorded, then the provider kinds and function for the demo Blocks are listed.

#### TK-0017 — Stand up a throwaway spike cluster with Crossplane v2 and Argo CD

| Field | Value |
|---|---|
| Parent | ST-00-03-02 |
| Milestone | M0 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0001 |
| Refs | D-i, D-b, D-c, K-27 |
| Files | `tests/e2e/spikes/cluster-up.sh`, `tests/e2e/spikes/cluster-down.sh`, `tests/e2e/spikes/check-cluster.sh` |

**Goal.** A local throwaway cluster (kind, or any dev cluster) runs the Crossplane and Argo CD versions planned for EP-09, so spikes D, H and BL-003 have somewhere to run.

**Context.** The private AKS cluster (ST-09-01-01) is not built yet on M0 day. The spikes need only the API server, Crossplane v2 and Argo CD, at the same versions that EP-09 will pin (record them in `docs/decisions.md` section 2 as extra rows: `crossplane-helm-chart`, `argocd`). This cluster has no Azure credentials and is deleted after the spikes (`cluster-down.sh`).

**Steps.**
1. Write `check-cluster.sh` (RED): kube context `kind-opencp-spike` reachable; Crossplane pods Ready in `crossplane-system`; `kubectl api-resources` lists `compositeresourcedefinitions`; Argo CD pods Ready in `argocd`.
2. Write `cluster-up.sh`: create the kind cluster, install Crossplane by Helm (pinned chart version), install Argo CD (pinned manifest version) cluster-wide in `argocd`.
3. Run GREEN; record versions.

**TDD.**
- **RED** — Write: `tests/e2e/spikes/check-cluster.sh`. Cases: context exists; Crossplane Ready; XRD API present; Argo CD Ready. Run: `bash tests/e2e/spikes/check-cluster.sh` → must FAIL (no cluster).
- **GREEN** — Implement: `cluster-up.sh`. Run: `bash tests/e2e/spikes/cluster-up.sh && bash tests/e2e/spikes/check-cluster.sh` → must PASS.
- **REFACTOR** — Make `cluster-up.sh` idempotent (re-run is a no-op).

**Done when.**
- [ ] The spike cluster runs Crossplane v2 and Argo CD at the versions recorded for EP-09.
- [ ] `cluster-down.sh` removes it.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Crossplane v2 Helm chart version and Argo CD version to pin (the same ones EP-09 uses); kind availability on the lead's machine.

#### TK-0018 — Spike D: prove a namespaced XRD is accepted by server dry-run on Crossplane v2

| Field | Value |
|---|---|
| Parent | ST-00-03-02 |
| Milestone | M0 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0017, TK-0014 |
| Refs | K-05, K-27, K-28, D-w, R3 |
| Files | `tests/e2e/spikes/d-xrd/xrd.yaml`, `tests/e2e/spikes/d-xrd/check.sh`, `docs/spikes.md`, `docs/decisions.md` |

**Goal.** A hand-written 3-field XRD (namespaced, with a default, an enum and an open object) is accepted by `kubectl apply --dry-run=server`, and the accepted `apiVersion`, scope field and default-Composition field are recorded.

**Context.** ST-04-02-02 generates structural XRDs from CUE (inline refs, merged allOf, defaults, status from outputs) and must match what this Crossplane accepts. D-w: XRs live in namespace `src-<source>`, so XRDs must be namespaced. K-28: each XRD names one default Composition. Use the OpenAPI shape from Spike B (`tests/fixtures/spikes/cue/openapi-sample.yaml`) as the schema body, hand-inlined. Also test a negative: an XRD with a `$ref` is rejected (proves inlining is required).

**Steps.**
1. Write `check.sh` (RED): server dry-run of `xrd.yaml` exits 0; server dry-run of a `$ref` variant exits non-zero.
2. Write `xrd.yaml`; adjust fields until accepted.
3. Record in `docs/spikes.md` section D: accepted `apiVersion`, scope field and value, default-Composition field, how `default:` is kept, how the open object must be declared (for example `x-kubernetes-preserve-unknown-fields`).

**TDD.**
- **RED** — Write: `tests/e2e/spikes/d-xrd/check.sh`. Cases: good XRD accepted; `$ref` XRD rejected. Run: `bash tests/e2e/spikes/d-xrd/check.sh` → must FAIL (no `xrd.yaml`).
- **GREEN** — Implement: `xrd.yaml`. Run: `bash tests/e2e/spikes/d-xrd/check.sh` → must PASS.
- **REFACTOR** — Keep `xrd.yaml` minimal; it becomes the reference input for ST-04-02-02.

**Done when.**
- [ ] `docs/spikes.md` section D records `apiVersion`, scope, default-Composition field and open-object handling.
- [ ] The `$ref` rejection is recorded.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** XRD `apiVersion` on Crossplane v2 (expected `apiextensions.crossplane.io/v2`), `spec.scope: Namespaced`, `spec.defaultCompositionRef.name`, and whether v2 still requires `claimNames` (expected not for namespaced XRs).

#### TK-0019 — Spike G: prove crossplane render runs offline on a go-templating Composition

| Field | Value |
|---|---|
| Parent | ST-00-03-02 |
| Milestone | M0 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0006 |
| Refs | K-27, D-v, R6, R15 |
| Files | `tests/e2e/spikes/g-render/xr.yaml`, `tests/e2e/spikes/g-render/composition.yaml`, `tests/e2e/spikes/g-render/functions.yaml`, `tests/e2e/spikes/g-render/expected.yaml`, `tests/e2e/spikes/g-render/check.sh`, `docs/spikes.md`, `docs/decisions.md` |

**Goal.** `crossplane render xr.yaml composition.yaml functions.yaml` produces the composed resources for a tiny `function-go-templating` Composition with no cluster, and its needs are recorded.

**Context.** Every Block test (ST-10-01-01, ST-10-02-01, ST-10-06-01) runs `crossplane render` and compares to a golden (PRD 13.1). D-v: Compositions use `function-go-templating`. `crossplane render` runs functions as containers, so it likely needs Docker; that decides whether lane A can run Block tests in `task test` (offline) and whether the ARC runners need Docker (ST-08-03-01). The Composition composes one provider-kubernetes `Object` wrapping a `ConfigMap` (no provider needed at render time). Record: Docker needed or not; can the function image be pre-pulled so the test runs with no network; exact CLI form (`crossplane render` or `crossplane beta render`); output order stability.

**Steps.**
1. Write `check.sh` (RED): render exits 0; output equals `expected.yaml`; second run identical; with network disabled (or image pre-pulled and `--pull` off) it still works.
2. Write `xr.yaml`, `composition.yaml`, `functions.yaml` (function-go-templating at a pinned version).
3. Run, save `expected.yaml`, record answers in `docs/spikes.md` section G.

**TDD.**
- **RED** — Write: `tests/e2e/spikes/g-render/check.sh`. Cases: as Step 1. Run: `bash tests/e2e/spikes/g-render/check.sh` → must FAIL (no Composition files).
- **GREEN** — Implement: the three input files and `expected.yaml`. Run: `bash tests/e2e/spikes/g-render/check.sh` → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] `docs/spikes.md` section G records the command, Docker need, offline method and function version.
- [ ] `docs/decisions.md` section 5 says whether Block render tests can run in `task test` and what runners need.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `crossplane render` subcommand name and flags on the pinned CLI (for example a flag to skip image pull); `function-go-templating` version and its input `apiVersion`; provider-kubernetes namespaced `Object` `apiVersion` on Crossplane v2.

#### TK-0020 — Spike H: prove an ApplicationSet git directory generator reads a private GitHub repo

| Field | Value |
|---|---|
| Parent | ST-00-03-02 |
| Milestone | M0 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0017, TK-0002 |
| Refs | D-c, D-e, D-l, K-14, K-21, R7 |
| Files | `tests/e2e/spikes/h-appset/appset.yaml`, `tests/e2e/spikes/h-appset/check.sh`, `docs/spikes.md`, `docs/decisions.md` |

**Goal.** One ApplicationSet with a git directory generator over `rendered/*` in a private GitHub repo creates one Application per directory, and each syncs one ConfigMap.

**Context.** ST-07-03-01 generates the Argo CD #2 ApplicationSet (one Application per `rendered/<source>/`, K-14). Use a throwaway private repo in the org (for example `opencp-spike-h`) with `rendered/team-a/cm.yaml` and `rendered/team-b/cm.yaml`. Repo credential: a read-only credential as in PRD 11.1 (GitHub App with Contents: read is preferred, D-l; a short-lived fine-grained token is acceptable for the spike only, then revoked). Learn: the generator fields that work; the template expression for the directory name; the repo credential Secret fields for a GitHub App.

**Steps.**
1. Create the throwaway repo and the credential (lane U, GitHub org).
2. Write `check.sh` (RED): two Applications `spike-team-a`, `spike-team-b` exist, Synced and Healthy; ConfigMaps exist in their target namespaces.
3. Write `appset.yaml`; apply; iterate until GREEN.
4. Record fields in `docs/spikes.md` section H; delete the repo and revoke the credential.

**TDD.**
- **RED** — Write: `tests/e2e/spikes/h-appset/check.sh`. Cases: as Step 2. Run: `bash tests/e2e/spikes/h-appset/check.sh` → must FAIL (no ApplicationSet).
- **GREEN** — Implement: `appset.yaml` and the repo credential. Run: `bash tests/e2e/spikes/h-appset/check.sh` → must PASS.
- **REFACTOR** — Remove anything not needed from `appset.yaml` so it is the smallest working reference for ST-07-03-01.

**Done when.**
- [ ] `docs/spikes.md` section H records the working generator, template and credential fields.
- [ ] The throwaway repo is deleted and the credential revoked.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** ApplicationSet git generator `directories[].path` glob behaviour; template field for the directory basename; Argo CD repo Secret fields for GitHub App (`githubAppID`, `githubAppInstallationID`, `githubAppPrivateKey` expected) on the pinned Argo CD version.

#### TK-0021 — Spike BL-003: prove two Argo CD instances can share one cluster (D-y)

| Field | Value |
|---|---|
| Parent | ST-00-03-02 |
| Milestone | M0 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-0017, TK-0020 |
| Refs | D-y, D-b, D-c, BL-003, K-21 |
| Files | `tests/e2e/spikes/bl003-two-argocd/install-2.sh`, `tests/e2e/spikes/bl003-two-argocd/check.sh`, `docs/spikes.md`, `docs/decisions.md` |

**Goal.** A second Argo CD in `argocd-targets` runs beside the first without either one changing, pruning or showing the other's objects, and D-y is confirmed or changed in `docs/decisions.md`.

**Context.** D-y (confirmed, Q-12; this spike may still change it): Argo CD #1 owns the Argo CD CRDs; Argo CD #2 runs in `argocd-targets`, has its own instance label, and watches only its own namespace. Questions to answer: (1) CRD ownership: install #2 without CRDs so #1 is the only owner; what happens when #1 upgrades CRDs. (2) Instance label: #2 sets a different `application.instanceLabelKey` so neither instance treats the other's resources as its own (prune risk). (3) Namespace scope: #2's controller only reconciles `Application` objects in `argocd-targets`, yet it must deploy into many `src-<source>` namespaces (D-w) and later to workload clusters (D-c); find the install mode that allows that (cluster-scoped deploy rights with its own namespace for Applications, versus the namespace-install mode that limits destinations). (4) ClusterRole name clashes between the two installs.

**Steps.**
1. Write `check.sh` (RED): #2 pods Ready in `argocd-targets`; #2 has no CRDs of its own (CRD owner label/annotation points at #1's app); an Application in `argocd` (from #1) and one in `argocd-targets` (from #2) both Synced; each deployed ConfigMap carries only its own instance label; a sync with prune on #1 leaves #2's ConfigMap in place and vice versa; #2 lists no Applications from `argocd`; #2 can deploy into a namespace `src-spike`.
2. Write `install-2.sh` with the chosen install mode and settings.
3. Iterate until GREEN; record answers to questions 1 to 4 in `docs/spikes.md` section BL-003.
4. Update D-y in `docs/decisions.md` section 1 to `Confirmed` or `Changed` with the chosen label key and install mode; mark BL-003 answered in `build-docs/backlogs.md`.

**TDD.**
- **RED** — Write: `tests/e2e/spikes/bl003-two-argocd/check.sh`. Cases: as Step 1. Run: `bash tests/e2e/spikes/bl003-two-argocd/check.sh` → must FAIL (no #2).
- **GREEN** — Implement: `install-2.sh`. Run: `bash tests/e2e/spikes/bl003-two-argocd/install-2.sh && bash tests/e2e/spikes/bl003-two-argocd/check.sh` → must PASS.
- **REFACTOR** — Reduce `install-2.sh` to the settings that matter; it is the reference for ST-09-03-03.

**Done when.**
- [ ] All four questions are answered in `docs/spikes.md`.
- [ ] D-y status is updated in `docs/decisions.md` with the label key and install mode.
- [ ] BL-003 is marked answered in `build-docs/backlogs.md`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `application.instanceLabelKey` setting in `argocd-cm`; whether Argo CD's namespace-scoped install includes CRDs; how to limit the application controller to Applications in one namespace while allowing cluster-wide destinations; ClusterRole names in both installs.

#### TK-0022 — Spike E: record provider kinds and function from Chiru's docs

| Field | Value |
|---|---|
| Parent | ST-00-03-02 |
| Milestone | M0 |
| Lane | U |
| Estimate | 1h |
| Depends on | TK-0003 |
| Refs | D-h, D-v, R6, R15, BL-001 |
| Files | `tests/e2e/spikes/e-kinds/check.sh`, `docs/spikes.md`, `docs/decisions.md` |

**Goal.** `docs/spikes.md` section E lists the function and the `apiVersion`/`kind` of every resource the demo and v1 Blocks will compose, taken from Chiru's docs; no POC is run.

**Context.** D-h: Chiru's POC is reference only; do not run it. From Chiru's docs (and `build-docs/read-about-chirus-poc.md` as the reading guide): Compositions use `function-go-templating`; Azure resources use the Upbound provider family with namespaced `azure.m.upbound.io` kinds (Chiru's KI-24 warns about `azure.upbound.io` vs `azure.m.upbound.io`); ASO/CAPZ resources are wrapped in provider-kubernetes `Object`. Needed rows: TeamSpace Block (provider-kubernetes `Object` wrapping `Namespace`, `ResourceQuota`, `LimitRange`, `RoleBinding`); ResourceGroup Block (`ResourceGroup`, optional `ManagementLock`); AKS Block (M2: network, identity, ASO/CAPZ kinds); Postgres Block (M2). Copy the M1 rows into the hand-off to Chiru (BL-001) so the imports include them. The check script only checks the doc rows exist; live confirmation happens in ST-09-03-02 and ST-10-02-02.

**Steps.**
1. Write `check.sh` (RED): `docs/spikes.md` section E exists with rows for the four Blocks, each row has `apiVersion`, `kind`, `source` (doc file and section in Chiru's repo).
2. Read Chiru's docs; fill the table; mark every `apiVersion` `# VERIFY` until proven live.
3. Send the M1 rows to Chiru; note the date in `docs/decisions.md` section 4.

**TDD.**
- **RED** — Write: `tests/e2e/spikes/e-kinds/check.sh`. Cases: as Step 1. Run: `bash tests/e2e/spikes/e-kinds/check.sh` → must FAIL (section E missing).
- **GREEN** — Implement: section E. Run: `bash tests/e2e/spikes/e-kinds/check.sh` → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] Section E lists function and kinds for all four Blocks, each with a source reference.
- [ ] M1 kinds were sent to Chiru.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Every `apiVersion` in section E (for example the namespaced `ResourceGroup` group/version on the pinned provider version, provider-kubernetes `Object` group on Crossplane v2) until proven live in EP-09/EP-10.

#### TK-0031 — Spike I: a namespaced provider-kubernetes `Object` creates a Namespace and objects in it

| Field | Value |
|---|---|
| Parent | ST-00-03-02 |
| Milestone | M0 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0017 |
| Refs | D-i, D-w, K-27, R6 |
| Files | `docs/spikes.md`, `tests/e2e/spikes/spike-i-object.sh` |

**Goal.** Prove, before any TeamSpace code is written, that the whole TeamSpace design works: a provider-kubernetes `Object` that lives in `src-<source>` can create a cluster-scoped Namespace and then a ResourceQuota and RoleBinding inside that new namespace, using a ProviderConfig whose service account is limited to those kinds.

**Context.** The TeamSpace Block (ST-10-01-01) rests on this. Crossplane v2 makes managed resources namespaced; whether a namespaced `Object` may manage a cluster-scoped object or one in another namespace, and which ProviderConfig kind it needs (`ProviderConfig` vs `ClusterProviderConfig`), is not proven (`# VERIFY`). Run on the throwaway spike cluster (TK-0017) with the same Crossplane and provider-kubernetes versions you will pin. If it fails, stop and tell the lead: the fallback is a cluster-scoped TeamSpace XRD, which changes D-w.

**Steps.**
1. Write the check script first.
2. Install provider-kubernetes; create a ServiceAccount limited to Namespace, ResourceQuota, LimitRange, RoleBinding (+ `bind` on ClusterRoles `edit`, `view`); a ProviderConfig using it.
3. In namespace `src-demo`, apply three `Object`s: Namespace `demo-ts`, ResourceQuota in `demo-ts`, RoleBinding in `demo-ts` to a group.
4. Delete the Objects; check the namespace is gone. Try an `Object` for an existing namespace (`default`) and record whether it adopts it.
5. Write the exact apiVersions, ProviderConfig kind and results in `docs/spikes.md`.

**TDD.**
- **RED** — Write: `tests/e2e/spikes/spike-i-object.sh`. Cases: Namespace `demo-ts` exists; ResourceQuota and RoleBinding exist in it; all three Objects are `Ready=True`; after deleting the Objects, `demo-ts` is gone. Run: `bash tests/e2e/spikes/spike-i-object.sh` → must FAIL (nothing applied).
- **GREEN** — Implement: steps 2 to 4. Run → must PASS (or record the failure and the fallback for the lead).
- **REFACTOR** — Keep the manifests as reference snippets in `docs/spikes.md` for lane A.

**Done when.**
- [ ] The result (works / does not work, with exact kinds) is in `docs/spikes.md`.
- [ ] Adoption behaviour for an existing namespace is recorded.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Namespaced `Object` apiVersion; `ProviderConfig` vs `ClusterProviderConfig`; `bind`/`escalate` rights needed to create RoleBindings; adoption of existing objects.

## FT-00-04 — Frozen interfaces

The nine frozen interfaces from PRD 13.3 written in `docs/interfaces.md`, plus golden fixtures and a sample custom folder that both lanes build against instead of each other's unfinished code.

### ST-00-04-01 — `docs/interfaces.md` merged with all 9 frozen items

| Field | Value |
|---|---|
| Milestone | M0 |
| Lane | S |
| Tasks | TK-0023, TK-0024, TK-0025 |

**Story.** As a lane session, I want every shared format and command written down and frozen, so that lane A and lane B can build their halves independently and meet without surprises.

**Acceptance criteria.**
- Given `docs/interfaces.md`, when read, then it has nine numbered sections matching PRD 13.3, in order.
- Given the task list in item 2, when compared with `Taskfile.yml`, then the names match exactly.
- Given the CUE blocks in item 8, when extracted and run through `cue vet`, then they compile.
- Given a change to any item after merge, when proposed, then it goes through a PR both lanes rebase on (stated at the top of the file).

#### TK-0023 — Write interfaces items 1 to 3: layout, task names and exit codes, gate result

| Field | Value |
|---|---|
| Parent | ST-00-04-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 2h |
| Depends on | TK-0009 |
| Refs | K-25, K-23, R4 |
| Files | `docs/interfaces.md`, `tests/bats/docs/interfaces.bats` |

**Goal.** `docs/interfaces.md` exists with the change rule and items 1 (folder layout and lane ownership), 2 (every `task` name, its arguments, exit codes and the per-area test targets) and 3 (gate result format).

**Context.** Item 1: copy PRD 12.2 and 12.3, plus the test folder contract from TK-0009 (`tests/bats/<area>/`, `kernel/tools/` pytest) and `tests/golden/interfaces/` (lane S seed) vs `tests/golden/render/` (lane B). Item 2: table `Target | Args | Exit codes | Owner story`. Args from the PRD: every target takes `CUSTOM`, and `STATE_ROOT` where relevant (render, state, inventory); `request:validate` and `request:render` take a file path and `--json`; `request:render` also `--dry-run` and `--state-root`; `state:rerender` takes `--write`. Anything else an owner story needs is added by that story's PR (additive only; renaming is a frozen-interface change). Exit codes for all: `0` pass, `1` gate fail (user's fault), `2` tool error (our fault). Item 3: the gate result YAML from PRD 8.2 (`result`, `gate`, `rule`, `file`, `field`, `reason`), printed by `--json` as JSON with the same keys, plus the one-line human message format.

**Steps.**
1. Write the RED test.
2. Write the file header ("Frozen. Change only by a PR that lanes A and B rebase on.") and items 1 to 3; leave headings 4 to 9 with `TODO` (TK-0024, TK-0025 fill them).
3. Run GREEN.

**TDD.**
- **RED** — Write: `tests/bats/docs/interfaces.bats`. Cases: (1) headings `## 1.` to `## 9.` exist in order; (2) the target names in item 2's table equal the names from `task --list-all` that are frozen (33) plus the six `test:*` targets; (3) item 2 states exit codes `0`, `1`, `2`; (4) item 3 has a YAML block with exactly the keys `result, gate, rule, file, field, reason`; (5) item 3's example parses with `yq`. Run: `bats tests/bats/docs/interfaces.bats` → must FAIL (file missing).
- **GREEN** — Implement: header and items 1 to 3. Run: `bats tests/bats/docs/interfaces.bats` → must PASS (cases for items 4 to 9 are added by later tasks).
- **REFACTOR** — Keep each item short with a pointer to the PRD section; tests stay green.

**Done when.**
- [ ] Items 1 to 3 are written; the task table matches the Taskfile.
- [ ] The change rule is at the top.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none.

#### TK-0024 — Write interfaces items 4 to 7: catalog index, final manifest, state layout and trace lines, Entity

| Field | Value |
|---|---|
| Parent | ST-00-04-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 2h |
| Depends on | TK-0023, TK-0002 |
| Refs | K-03, K-14, K-15, K-16, K-20, D-k, R3, R7, R9 |
| Files | `docs/interfaces.md`, `tests/bats/docs/interfaces.bats` |

**Goal.** Items 4 (catalog index), 5 (final manifest and annotations), 6 (state target layout and commit trace lines) and 7 (Entity) are written with one example each.

**Context.** Item 4: PRD names `_generated/catalog-index.yaml` but does not spell out its format. Define it here (adapted from the earlier draft, GitHub only, demo contracts): top keys `capabilities`, `blueprints`, `policies`, `ports`, sorted. Each capability entry: `kind`, `apiVersion`, `package`, `visibleTo`, `blocks[{name, plugin, provisioner, supports, deletionDefault}]`. Each policy: `name`, `tier`, `engine`, `kinds`, `targets`. Each port: `adapters`. First line `# GENERATED`. Example with `teamspace` and `resourcegroup` (D-ad). Item 5: PRD 8.3: path `<state root>/rendered/<source>/<kind>/<name>.yaml`; annotations (six) `opencp.dev/source`, `opencp.dev/owner`, `opencp.dev/request-repo`, `opencp.dev/request-path`, `opencp.dev/request-commit` (full 40-character SHA, D-ac), `opencp.dev/release`; first line `# GENERATED by task request:render. Do not edit.`; `spec.resolved` filled per `#Resolved` (PRD 6.5); keys sorted. State the lowercase rule for `<kind>` in paths (PRD 10.1 example uses `teamspace`). Item 6: PRD 9.1 layout and 9.2 trace lines (`Opencp-Source`, `Opencp-Request-Repo`, `Opencp-Request-Commit`, `Opencp-Release`, `Opencp-Trigger`), subject `render: <source>/<Kind>/<name>`; list the six `Opencp-Trigger` values (D-ac): `request-merged`, `request-deleted`, `rerender`, `release`, `custom-changed`, `drift-restore`. Item 7: PRD 10.1 Entity, `status.phase` values `provisioning | ready | failed | deleting | orphaned`, path `inventory/<namespace>/<kind>/<name>.yaml`.

**Steps.**
1. Extend the RED test.
2. Write items 4 to 7 with examples.
3. Run GREEN.

**TDD.**
- **RED** — Write: add cases to `tests/bats/docs/interfaces.bats`: (6) item 4 example parses with `yq`, starts with `# GENERATED`, has the four top keys; (7) item 5 example has exactly the six `opencp.dev/*` annotations and the header line; (8) item 6 lists the five trace keys and the six trigger values; (9) item 7 example has `spec.{kind,target,request,deliveredBy}` and `status.{phase,outputs,lastChanged}`, and lists the five phases. Run: `bats tests/bats/docs/interfaces.bats` → must FAIL (items are `TODO`).
- **GREEN** — Implement: items 4 to 7. Run: `bats tests/bats/docs/interfaces.bats` → must PASS.
- **REFACTOR** — Make the examples use the same names as the fixtures in TK-0026 (`team-payments`, `team-payments-dev`, `aks-cp-dev`); tests stay green.

**Done when.**
- [ ] Items 4 to 7 are written with parseable examples.
- [ ] The catalog index format is fully defined (it was not in the PRD).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none (these are openCP's own formats; this task defines them).

#### TK-0025 — Write interfaces items 8 and 9: #Check, #Expand, adapter commands, reusable workflows

| Field | Value |
|---|---|
| Parent | ST-00-04-01 |
| Milestone | M0 |
| Lane | S |
| Estimate | 2h |
| Depends on | TK-0023 |
| Refs | K-06, K-24, K-09, K-25, D-e, D-f, D-l, D-t, R4, R5, R8 |
| Files | `docs/interfaces.md`, `tests/bats/docs/interfaces.bats` |

**Goal.** Item 8 (Policy `#Check`, Blueprint `#Expand`, git-platform adapter commands) and item 9 (reusable workflow inputs/outputs and runner label) are written, and the CUE snippets compile.

**Context.** Item 8: copy `#Check` and `#Expand` from PRD 13.3 exactly. Adapter (github, `plugins/github/adapters/git-platform`, ST-08-02-01): one executable with seven commands `comment-pr`, `set-status`, `open-pr`, `get-approvals`, `push`, `pr-for-commit`, `credential` (PRD 13.3). PRD gives names only; define each command's arguments, stdout and exit codes here (for example `set-status --repo --sha --name --conclusion --summary-file`; `get-approvals --repo --pr` prints a YAML list of approver logins and teams). Exit codes `0` ok, `2` tool/API error. Credentials come from an App installation token minted at use time (D-l); the adapter never reads a PAT. Item 9: reusable workflows `opencp-request-pr` and `opencp-request-merge` (PRD 8.1, ST-08-04-01, ST-08-05-01); runner labels `opencp-pr-<env>` and `opencp-merge-<env>` (and `opencp-ops-<env>` for scheduled jobs, M2), where `<env>` is a reusable-workflow input; the demo uses `-dev` (PRD 13.3, D-x, D-ag); concurrency group `opencp-state` for merge (PRD 8.3). Define inputs (for example `env`, `custom-repo`, `custom-ref`, `request-path-glob`, `state-repo`) and outputs (`gate-result` JSON for PR; `state-commit` SHA for merge), and the caller workflow shape (D-t, about 10 lines). Mark which inputs ST-08-04-01/ST-08-05-01 may add (additive only).

**Steps.**
1. Extend the RED test.
2. Write items 8 and 9.
3. Run GREEN.

**TDD.**
- **RED** — Write: add cases to `tests/bats/docs/interfaces.bats`: (10) extract every ```` ```cue ```` block in item 8 into a temp file and `cue vet` it → exit 0; (11) item 8 lists the seven adapter commands, each with an args line and exit codes; (12) item 9 names both workflows, the labels `opencp-pr-<env>` and `opencp-merge-<env>`, the `env` input, the group `opencp-state`, and has an inputs and outputs table for each; (13) no `TODO` remains in the file. Run: `bats tests/bats/docs/interfaces.bats` → must FAIL (items 8 and 9 are `TODO`).
- **GREEN** — Implement: items 8 and 9. Run: `bats tests/bats/docs/interfaces.bats` → must PASS; `task test:docs` → must PASS.
- **REFACTOR** — Tidy wording; open the PR and merge `docs/interfaces.md` to `main`.

**Done when.**
- [ ] Items 8 and 9 are written; CUE blocks compile.
- [ ] `docs/interfaces.md` has all nine items, no `TODO`, and is merged to `main`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** GitHub reusable workflow limits relevant to the inputs (for example input types allowed in `workflow_call`), checked with `actionlint` when ST-08-04-01 writes the real files.

### ST-00-04-02 — Golden fixtures and the sample custom folder (`tests/fixtures/custom/`) exist and are what lanes build against

| Field | Value |
|---|---|
| Milestone | M0 |
| Lane | S |
| Tasks | TK-0026, TK-0027, TK-0028, TK-0029, TK-0030 |

**Story.** As a lane session, I want a complete sample custom folder, sample Requests, golden examples of every frozen format and two fake Blocks, so that I can write tests on day 1 without waiting for the other lane.

**Acceptance criteria.**
- Given `tests/fixtures/custom/`, when listed, then it has `bindings.yaml`, Actor `team-payments`, Targets `aks-cp-dev` (cluster) and `azure-sandbox-dev` (cloud-account), Source `team-payments`.
- Given every typed reference in the fixtures, when checked, then it points at an object that exists in the fixtures (or at a Capability/Block name recorded in `docs/decisions.md`).
- Given `tests/golden/interfaces/`, when read, then it has one example of the gate result, final manifest, commit message, Entity and catalog index, consistent with the fixtures and `docs/interfaces.md`.
- Given the two fake Blocks, when used by render tests, then they cover the Block-choice cases (one, none, two with preference, two without).
- Given lanes A and B, when M0 ends, then both worktrees are rebased on `main` with the interfaces and fixtures.

#### TK-0026 — Create the sample custom folder: bindings, Actor, Targets, Source

| Field | Value |
|---|---|
| Parent | ST-00-04-02 |
| Milestone | M0 |
| Lane | S |
| Estimate | 2h |
| Depends on | TK-0002, TK-0005 |
| Refs | K-03, K-04, K-09, K-11, D-k, D-w, R1 |
| Files | `tests/fixtures/custom/bindings.yaml`, `tests/fixtures/custom/actors/team-payments.yaml`, `tests/fixtures/custom/actors/opencp-core.yaml`, `tests/fixtures/custom/targets/aks-cp-dev.yaml`, `tests/fixtures/custom/targets/azure-sandbox-dev.yaml`, `tests/fixtures/custom/sources/team-payments.yaml`, `tests/bats/docs/fixtures-custom.bats` |

**Goal.** `tests/fixtures/custom/` is a complete, small custom folder that every `task` target uses by default (`CUSTOM` default from TK-0007).

**Context.** All objects use `apiVersion: catalog.opencp.dev/v1alpha1` and the envelope (K-03). Contents:
- `bindings.yaml`: the PRD 4.4 example, `state.mode: separate-repo`, `repo: https://github.com/example-org/opencp-state-dev` (fixtures use the fake org `example-org`, never the real one), `blockPreference: {}`.
- Actor `team-payments`: `type: team`, `identity.group` (a fixture group name, for example `example-org/team-payments`).
- Actor `opencp-core`: `type: team`; it is the owner in the PRD 7.3 Plugin example, so plugin fixtures can reference it.
- Target `aks-cp-dev`: `type: cluster`, `cloud: azure`, `region` = the default region in `build-docs/install-facts.md` (TK-0002), `env: dev`.
- Target `azure-sandbox-dev`: `type: cloud-account`, `cloud: azure`, same region, `env: dev`, `credentialsRef` (a reference, never a secret).
- Source `team-payments`: `repo: https://github.com/example-org/opencp-requests-demo`, `branch: main`, `path: requests/`, `owner: Actor/team-payments`, `controlNamespace: src-team-payments` (D-w), `allow.kinds: [TeamSpace, ResourceGroup]`, `allow.targets: [Target/aks-cp-dev, Target/azure-sandbox-dev]`, `allow.namespaces: [src-team-payments]`, `allow.rawManifests: []`.
The kernel schemas do not exist yet (EP-01); ST-01-02-05 later proves these files pass the real schemas. Field names follow PRD 4.3; any field not named in the PRD is `# VERIFY` against EP-01.

**Steps.**
1. Write the RED test.
2. Write the six YAML files, keys sorted.
3. Run GREEN.

**TDD.**
- **RED** — Write: `tests/bats/docs/fixtures-custom.bats`. Cases: (1) each file exists and parses with `yq`; (2) each has `apiVersion: catalog.opencp.dev/v1alpha1`, `kind`, `metadata.name` equal to its file name; (3) every `Target/<n>` and `Actor/<n>` reference in the folder resolves to a file in the folder; (4) Targets have the right `type`; (5) the Source's `controlNamespace` is `src-team-payments`; (6) no file contains a secret-looking value (`-----BEGIN`, `password:`); (7) no file contains the real org name from `build-docs/install-facts.md`. Run: `bats tests/bats/docs/fixtures-custom.bats` → must FAIL (files missing).
- **GREEN** — Implement: the six files. Run: `bats tests/bats/docs/fixtures-custom.bats` → must PASS.
- **REFACTOR** — Sort keys (`yq -P 'sort_keys(..)'`); tests stay green.

**Done when.**
- [ ] The six files exist, parse, and all references resolve.
- [ ] Nothing real (org, secrets) is in the fixtures.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Exact field names of Actor, Target, Source beyond those in PRD 4.3 (EP-01 owns the schemas; mismatches are fixed in ST-01-02-05 by updating these fixtures through a lane S PR).

#### TK-0027 — Add sample Request fixtures for TeamSpace and ResourceGroup

| Field | Value |
|---|---|
| Parent | ST-00-04-02 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1h |
| Depends on | TK-0026 |
| Refs | K-08, K-04, D-w, R2, R4 |
| Files | `tests/fixtures/requests/team-payments-dev.yaml`, `tests/fixtures/requests/payments-rg-dev.yaml`, `tests/fixtures/requests/bad-target-not-allowed.yaml`, `tests/bats/docs/fixtures-requests.bats` |

**Goal.** Two valid Requests (one `TeamSpace`, one `ResourceGroup`) and one gate-3 failure Request exist for lanes to test against.

**Context.** A Request's `kind` is the Capability kind (K-08). `team-payments-dev.yaml`: `tenancy.opencp.dev/v1alpha1` `TeamSpace`, `metadata.namespace: src-team-payments`, `spec.target: Target/aks-cp-dev`, `spec.team: Actor/team-payments`, defaults left out on purpose (render fills them). `payments-rg-dev.yaml`: `cloud.opencp.dev/v1alpha1` `ResourceGroup`, `spec.target: Target/azure-sandbox-dev`, `purpose: payments-dev`, tags `applicationname`, `businessowner`, `environment`. `bad-target-not-allowed.yaml`: TeamSpace with `spec.target: Target/aks-cp-prod` (the PRD 8.2 example; gate 3 `source-allow-targets`). Contract-specific valid/invalid fixtures belong to EP-02 under `tests/fixtures/requests/<name>/`; these are cross-lane flow fixtures.

**Steps.**
1. Write the RED test.
2. Write the three files.
3. Run GREEN.

**TDD.**
- **RED** — Write: `tests/bats/docs/fixtures-requests.bats`. Cases: (1) files parse; (2) valid ones have `spec.target` resolving to a Target in `tests/fixtures/custom/`; (3) their `kind` is in the Source's `allow.kinds`; (4) none sets `spec.resolved`; (5) the bad one's target is not in `allow.targets`. Run: `bats tests/bats/docs/fixtures-requests.bats` → must FAIL (files missing).
- **GREEN** — Implement: the three files. Run: `bats tests/bats/docs/fixtures-requests.bats` → must PASS.
- **REFACTOR** — Sort keys; tests stay green.

**Done when.**
- [ ] Two valid and one invalid Request exist and pass their checks.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none.

#### TK-0028 — Write golden examples of every frozen output format

| Field | Value |
|---|---|
| Parent | ST-00-04-02 |
| Milestone | M0 |
| Lane | S |
| Estimate | 2h |
| Depends on | TK-0024, TK-0027 |
| Refs | K-14, K-16, K-20, R3, R4, R7, R9 |
| Files | `tests/golden/interfaces/gate-result-source-allow-targets.yaml`, `tests/golden/interfaces/gate-result-source-allow-targets.json`, `tests/golden/interfaces/rendered/team-payments/teamspace/team-payments-dev.yaml`, `tests/golden/interfaces/commit-message-team-payments-dev.txt`, `tests/golden/interfaces/inventory/src-team-payments/teamspace/team-payments-dev.yaml`, `tests/golden/interfaces/catalog-index.yaml`, `tests/bats/docs/golden-interfaces.bats` |

**Goal.** `tests/golden/interfaces/` holds one example of each frozen output (gate result YAML and JSON, final manifest, commit message, Entity, catalog index), built from the fixtures and matching `docs/interfaces.md`.

**Context.** These are reference shapes for lane A and lane B, not test outputs of real code. Lane B's real render goldens go in `tests/golden/render/` (lane B owns it) and must match these shapes. Gate result: `bad-target-not-allowed.yaml` → gate 3 `source-allow-targets` (PRD 8.2). Final manifest: `team-payments-dev` with defaults filled (`quota.cpu: "4"`, `memory: 8Gi`, `pods: 20`, `access: edit`), `spec.resolved` (`cloud: azure`, `region`, `env: dev`, `targetType: cluster`, `block: k8s-namespace` (the plain name, PRD 6.5), `deletion: delete`, `owner: {actor: Actor/team-payments, group: example-org/team-payments}`), the six annotations with fixed fake values (`opencp.dev/owner: Actor/team-payments`, `opencp.dev/request-commit: 4f2a9c1d3e5b7a90c1d2e3f4a5b6c7d8e9f0a1b2`, `opencp.dev/release: v0.1.0`). Commit message: PRD 9.2 with `Opencp-Trigger: request-merged`. Entity: PRD 10.1. Catalog index: item 4 example with `teamspace` and `resourcegroup`.

**Steps.**
1. Write the RED test.
2. Write the six golden files by hand from the fixtures.
3. Run GREEN.

**TDD.**
- **RED** — Write: `tests/bats/docs/golden-interfaces.bats`. Cases: (1) all files exist; YAML/JSON parse; (2) gate result YAML and JSON have the same keys and values; (3) final manifest starts with the GENERATED header, has exactly the six annotations, and `opencp.dev/request-path` equals `requests/team-payments-dev.yaml`; (4) the Entity's `spec.request.commit` equals the manifest's `opencp.dev/request-commit` and `spec.target` equals the Request's `spec.target`; (5) the commit message subject is `render: team-payments/TeamSpace/team-payments-dev` and has the five trace lines; (6) catalog index starts with `# GENERATED`; (7) every YAML file has sorted keys (`yq 'sort_keys(..)'` gives the same bytes). Run: `bats tests/bats/docs/golden-interfaces.bats` → must FAIL (files missing).
- **GREEN** — Implement: the golden files. Run: `bats tests/bats/docs/golden-interfaces.bats` → must PASS; `task test` → must PASS.
- **REFACTOR** — none; golden files change only on purpose.

**Done when.**
- [ ] One golden per frozen output format exists and is consistent with fixtures and `docs/interfaces.md`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none (`spec.resolved.block` is the plain Block name `k8s-namespace`, PRD 6.5).

#### TK-0029 — Add two fake Blocks for render tests

| Field | Value |
|---|---|
| Parent | ST-00-04-02 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1h |
| Depends on | TK-0026 |
| Refs | K-07, K-10, K-22, R4, R6 |
| Files | `tests/fixtures/plugins/fake-tenancy/plugin.yaml`, `tests/fixtures/plugins/fake-tenancy/blocks/fake-teamspace-a/block.yaml`, `tests/fixtures/plugins/fake-tenancy/blocks/fake-teamspace-b/block.yaml`, `tests/fixtures/plugins/README.md`, `tests/bats/docs/fixtures-plugins.bats` |

**Goal.** One fake plugin with two Blocks that both implement `Capability/teamspace` exists, so the render's Block-choice tests (ST-06-02-01) can build every case without real plugins.

**Context.** PRD 4.5 Block choice: filter by `implements`, then `supports` against the Target, then `provisioner` enabled in bindings; exactly one wins, else `blockPreference`, else fail. Both fake Blocks: `implements: Capability/teamspace`, `supports: {targetType: [cluster]}`, `provisioner: crossplane`, `deletion.default: delete`. Cases they give: Target `aks-cp-dev` → two match → fail without preference, pass with `blockPreference` naming one; Target `azure-sandbox-dev` (cloud-account) → none match; a test that removes one Block from a temp copy → one match. `README.md` lists these cases. Plugin owner: `Actor/opencp-core`. No Composition is needed (render stops at Request level, K-17).

**Steps.**
1. Write the RED test.
2. Write `plugin.yaml` (PRD 7.3 shape, `provides.blocks` lists both) and the two `block.yaml` files, and the README.
3. Run GREEN.

**TDD.**
- **RED** — Write: `tests/bats/docs/fixtures-plugins.bats`. Cases: (1) files parse; (2) `plugin.yaml` `provides.blocks` names exactly the two Block folders; (3) both Blocks implement `Capability/teamspace` and support `targetType: [cluster]`; (4) `aks-cp-dev` is `type: cluster` and `azure-sandbox-dev` is not (so the "none" case holds); (5) `metadata.owner` resolves to an Actor fixture. Run: `bats tests/bats/docs/fixtures-plugins.bats` → must FAIL (files missing).
- **GREEN** — Implement: the files. Run: `bats tests/bats/docs/fixtures-plugins.bats` → must PASS.
- **REFACTOR** — Sort keys; tests stay green.

**Done when.**
- [ ] Two fake Blocks exist and the README lists the four Block-choice cases they enable.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Block field names beyond PRD 4.3 (`supports` sub-keys) against EP-01 ST-01-02-02; fix the fixtures there if they differ.

#### TK-0030 — Rebase both lane worktrees on the frozen interfaces and fixtures

| Field | Value |
|---|---|
| Parent | ST-00-04-02 |
| Milestone | M0 |
| Lane | S |
| Estimate | 1h |
| Depends on | TK-0012, TK-0025, TK-0028, TK-0029 |
| Refs | D-n, D-q |
| Files | `tests/bats/skeleton/lanes-rebased.sh` |

**Goal.** Branches `lane-a` and `lane-b` contain the merged `docs/interfaces.md` and all fixtures from `main`, and `task test` passes in both worktrees.

**Context.** The lanes build against `docs/interfaces.md` and `tests/golden/`, never against each other's unfinished code (PRD 13.2). This is the hand-off point from M0 to the lanes. The check is a `.sh` script (it reads sibling worktrees).

**Steps.**
1. Write `lanes-rebased.sh` (RED): for `lane-a` and `lane-b`, `git merge-base --is-ancestor main <branch>` exits 0; `task test` passes in each worktree.
2. In each worktree: `git fetch` (if remote) and `git rebase main`.
3. Run GREEN.

**TDD.**
- **RED** — Write: `tests/bats/skeleton/lanes-rebased.sh`. Cases: as Step 1. Run: `bash tests/bats/skeleton/lanes-rebased.sh` → must FAIL (lane branches were cut before interfaces and fixtures merged).
- **GREEN** — Implement: rebase both branches. Run: `bash tests/bats/skeleton/lanes-rebased.sh` → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] Both lane branches contain current `main`.
- [ ] `task test` passes in both worktrees.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none.
