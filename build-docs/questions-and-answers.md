# openCP — Questions and answers tracker

> Every question Claude asks you, and your answer. Nothing is lost between turns.
> Rule: **2 questions per turn**, each with background, in plain English.
> When an answer changes the design, it is written into `PRD.md`, `prd-tasks/`, `tracker.md` and `backlogs.md` in one pass after the open design questions (the D-items) are closed.

## 1. How to read this

| Status | Meaning |
|---|---|
| Open | Not asked yet. Waiting for its batch. |
| Asked | Asked in the turn shown. Waiting for your answer. |
| Waiting on you | You will bring the answer later. Claude reminds you (section 4). |
| Answered | You answered. The answer is in the row. |
| Closed | No answer needed any more (reason in the row). |

## 2. Open and asked

| Q-ID | Topic | Question (short) | Batch | Status |
|---|---|---|---|---|
| Q-25 | BL-015 Layer 0 | You are testing your other Terraform repo separately. You will bring the results and useful details later; then Claude updates the PRD, EP-09 tasks and tracker. | 3 (Turn 29) | Waiting on you |
| Q-38 | Sandbox values | The name of the team-order sandbox subscription (once procurement gives it) and the region(s) for the demo. They go only into `custom/` of `bhhc-wc/opencp` (`Target/azure-sandbox-dev`) and into TK-0904 (`user_scope_id`). | 6 (Turn 32) | Waiting on you |

## 3. Answered or closed

| Q-ID | Topic | Answer | When | Status |
|---|---|---|---|---|
| Q-43 | Key-free PR checks | Option A: the upstream check and the state guard on `bhhc-wc/opencp` PRs run on GitHub-hosted runners with only `GITHUB_TOKEN` (PRD D-aj). | Turn 39 | Answered |
| Q-44 | Re-render after release / custom change | Option A: one workflow in `bhhc-wc/opencp`: a diff comment on the PR, then `state:rerender --write` after merge (PRD D-ak, TK-0717). The diff job runs on the `opencp-pr` runners (it must read private request repos), not on GitHub-hosted runners. | Turn 39 | Answered |
| Q-42 | TeamSpace name | Rename the examples (now `team-payments-dev`), and check the rule with extra care: rule kept, plus two catalog checks (Source-name prefix overlap, reserved prefixes) in PRD 6.1 and TK-0403. BL-027 closed. | Turn 38 | Answered |
| Q-29 | Personas and approver | As recommended: TeamSpace, ResourceGroup, Database visible to all six Personas; K8sCluster to platform-engineer, sre, secops, leadership; TeamEnvironment to platform-engineer, app-developer, ml-engineer, secops, leadership. Approver team `bhhc-wc/opencp-platform-admins` (≥ 2 members) behind `Actor/platform-admins` (PRD D-ai). | Turn 37 | Answered |
| Q-30 | Commit | You do every git commit and push yourself, later. Claude never commits (Reminder-Task RT-06, TK-1811). | Turn 37 | Answered |
| Q-39 | Scheduled jobs | Option B: a third runner group `opencp-ops-<env>` for drift, rerender and release fetch (PRD D-x; new task TK-0940). | Turn 36 | Answered |
| Q-28 | Bash guard | Rule only. Humans never touch those folders; just make sure no Claude agent does. The CLAUDE.md rule now names shell commands and subagents explicitly; deny rules stay. BL-018 closed. | Turn 36 | Answered |
| Q-41 | Merge side | Option A: the caller file (merge trigger + re-check after review) plus a guard in the required PR check. You asked why do B (event relay) ever: agreed, not needed; BL-025 rejected, poller task TK-0824 retired (PRD D-t). | Turn 35 | Answered |
| Q-33 | Releases | Option A: GitHub-hosted runners in `opencpdev/opencp`, `GITHUB_TOKEN`, keyless signing, `ghcr.io/opencpdev` (PRD D-ah). | Turn 35 | Answered |
| Q-40 | Environment names | Option A: every per-environment name ends with its environment, prod included, from the demo on (PRD D-ag). | Turn 34 | Answered |
| Q-32 | D-t scope | Option B: v1 keeps the PR-side org required workflow; the scheduled poller leaves v1. You asked why the merge side cannot simply be a workflow that runs on every merge: answered in Turn 34 (a merge event reaches only the repo it happened in; ruleset workflows run only on PR events). Follow-up: Q-41. | Turn 34 | Answered |
| Q-37 | Region choice | Option A (recommendation): the region comes from the Target; one Target = one subscription + one region; more regions = more Targets. Option B (optional `spec.region` checked against a list on the Target) recorded as a v2 enhancement, BL-024. | Turn 33 | Answered |
| Q-34 | Environments | Option A: one private AKS cluster per openCP environment (dev, test, prod), each a full separate install (PRD D-af). Names per environment asked as Q-40. Timing: test and prod after v1 (confirmed, Turn 38). | Turn 33 | Answered |
| Q-35 | Demo team orders | Option A: a separate sandbox subscription only for team orders. You asked that the place be the end user's input: it is. The user names a Target in the Request (`spec.target`); the admin registers Targets in `custom/targets/`; the Source allow-list decides which Targets each repo may use. Region and subscription name still to come (Q-37, Q-38). | Turn 32 | Answered |
| Q-36 | Onboarding group | Same as the recommendation: `mg-opencp-main-onboard` = Azure Management Group (folder holding `control-plane-pestack`); `role-opencp-main-onboard` = custom role with the needed rights; new Entra ID security group `grp-opencp-main-onboard` holds the users and service principals; the role is assigned to that group at the Management Group. | Turn 32 | Answered |
| Q-26 | Platform subscription | `control-plane-pestack`: a dedicated subscription for openCP itself (the private AKS control-plane cluster). At least 2 non-prod and 1 prod openCP environments will live in it. Onboarding: `mg-opencp-main-onboard` + `role-opencp-main-onboard` (created by hand). Broad vision recorded as BL-020. Regions and team-order location moved to Q-35. | Turn 31 | Answered |
| Q-27 | BL-001 Imports | For the demo, vendor a copy into `third_party/cue-imports/`. Later `bhhc-wc/plt-git-cue-imports` becomes public under `opencpdev` with OCI-artifact releases, fetched as part of openCP updates. | Turn 31 | Answered |
| Q-31 | Public planning docs | Keep pushing to a working branch of the public repo. Before merging to `main`, delete or ignore the files that should not be public. No sensitive info is in any file, so details on working branches are fine. | Turn 30 | Answered |
| Q-01 | Dates | M0 Mon 2026-12-07 (end of day), M1 Fri 2026-12-11 09:00 (work done by end of Thu 12-10), M2 Mon 2026-12-21. Same scope. | Turn 29 | Answered |
| Q-24 | `custom/` leak guard | No guard. You copy, commit and push the right things to the right repos by hand, with care. | Turn 29 | Answered |
| Q-15 | D-ab GitHub Apps | One dedicated robot (App) per job type: 4 for the demo (`opencp-gates`, `opencp-reader`, `opencp-state-writer`, `opencp-runners`), 2 more in v1 (`opencp-bot`, `opencp-agent`). | Turn 28 | Answered |
| Q-17 | D-ad Names | Capability = lowercase kind; Block = tool or cloud first; Composition = `opencp-` + Block. Table: `teamspace`/`k8s-namespace`, `resourcegroup`/`azure-resource-group`, `k8scluster`/`azure-aks`, `database`/`azure-postgres-flexible`. Plugin folder names unchanged. | Turn 28 | Answered |
| Q-02 | BL-014 Capacity | Do not track hours. You run the Claude lanes and do the hands-on and review work. Focus on the requirements. | Turn 27 | Closed |
| Q-03 | Domain | You own `opencp.dev` (GoDaddy). No technical issue: API groups and CUE module names do not use DNS. Settled. | Turn 27 | Answered |
| Q-04 | D-s API domain | `opencp.dev` and the API groups as proposed. | Turn 26 | Answered |
| Q-05 | D-t How a request repo starts the checks | Option 1: one small workflow file in each request repo, for PRs and for merges. Improve later only if needed. | Turn 27 | Answered |
| Q-06 | D-u Product repo | The open-source product repo is `https://github.com/opencpdev/opencp` (public). | Turn 27 | Answered |
| Q-07 | D-u Company copy name | Customers name their copy `opencp` too. Ours is `bhhc-wc/opencp` (private). Always write the org in front to avoid mix-ups. (Was `opencp-live`.) | Turn 27 | Answered |
| Q-08 | D-u Dev week | You push the code to both repos by hand. So the company copy is a full copy from day 1, not only `custom/`. | Turn 27 | Answered |
| Q-09 | D-v | `function-go-templating` in v1. | Turn 26 | Answered |
| Q-10 | D-w Order namespace | Option C: one namespace `src-<source>` per request repo (checked against safe, secure, scalable, reliable, modular, extensible in Turn 27). | Turn 27 | Answered |
| Q-11 | D-x | Two runner groups with "selected workflows". | Turn 26 | Answered |
| Q-12 | D-y | Argo CD #1 owns the CRDs; #2 in `argocd-targets`. | Turn 26 | Answered |
| Q-13 | D-z | `TeamEnvironment` = TeamSpace + ResourceGroup. | Turn 26 | Answered |
| Q-14 | D-aa | Render commits by App token in M1, by GitHub API (Verified) in M2. | Turn 26 | Answered |
| Q-16 | D-ac | Conventions as proposed. | Turn 26 | Answered |
| Q-18 | §6.5 RG names | `rg-<name>-<env>-aks`, `rg-<name>-<env>-pg`. | Turn 26 | Answered |
| Q-19 | BL-001 Imports repo | Imports live in `bhhc-wc/plt-git-cue-imports`. (Details still open: Q-27.) | Turn 26 | Answered |
| Q-20 | BL-004, BL-016 GitHub plan | GitHub Enterprise Cloud. Both features exist (checked in GitHub docs, Turn 26). | Turn 26 | Answered |
| Q-21 | BL-012 GitHub org | `bhhc-wc`. You and your helpers can create what is needed. New repos go through the git-governance repo. | Turn 26 | Answered |
| Q-22 | BL-013 Quota ceiling | 16 CPU / 64Gi / 200 pods approved. | Turn 26 | Answered |
| Q-23 | BL-017 | `custom/state/` lives in the company copy. Yes. | Turn 26 | Answered |

## 4. Reminder-Tasks (things only you can do or bring)

Each Reminder-Task (RT-xx) is also a real task in the tracker, so its status is tracked and later tasks wait for it. Claude reminds you at the start of status and planning turns until each one is Done.

| RT | Since | What you do or bring | Task (status in `tracker.md`) | Waits on it | Q / BL |
|---|---|---|---|---|---|
| RT-01 | 2026-12-05 (Turn 30) | Results of testing your other Terraform repo, plus where it lives. Claude maps it to Layer 0 (`repo` or `new` per piece). | TK-0941 | TK-0901 (Layer 0 start) | Q-25, BL-015 |
| RT-02 | 2026-12-05 (Turn 31) | Read access to `bhhc-wc/plt-git-cue-imports`: run `! gh auth login`, or clone it and give the path. Copy planned for 2026-12-09; you said you will get access on 2026-12-09 (Turn 38). | TK-0942 | TK-1401 (vendored imports) | Q-27, BL-001 |
| RT-03 | 2026-12-08 (Turn 32) | The team-order sandbox subscription name (from procurement) and the demo region. | TK-0943 | TK-0904 (identities) | Q-38, BL-013 |
| RT-04 | 2026-12-08 (Turn 32) | Create the Entra ID group `grp-opencp-main-onboard`, add members, assign `role-opencp-main-onboard` to it at `mg-opencp-main-onboard`. | TK-0944 | TK-0901 (Layer 0 start) | Q-36 |
| RT-05 | 2026-12-08 (Turn 37) | Create the GitHub team `bhhc-wc/opencp-platform-admins` with at least 2 members (via git-governance). | TK-0945 | TK-1716 (v1 deletion-modes test) | Q-29 |
| RT-06 | 2026-12-08 (Turn 37) | Commit the planning files and push them to a working branch (you do all git commits). | TK-1811 | none | Q-30, Q-31 |
| RT-07 | before Turn 29 (docs tooling build) | Review and close the docs tooling task (status In review). | TK-1810 | none | - |
| RT-08 | 2026-12-08 (Turn 37) | Review `docs/decisions.md` and close TK-0001 (status In review). | TK-0001 | TK-0002 | BL-002 |
