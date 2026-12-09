# openCP — Backlog

> New ideas, bugs, questions, risks and tech debt that are **not yet planned work**.
> Planned work lives in `build-docs/PRD.md` (index §16) + `build-docs/prd-tasks/EP-*.md`; status lives in `build-docs/tracker.md`.
> `python3 .claude/tools/docs.py check` validates this file.

## 1. How to use this file

1. **Add** an item: append one row to the table in section 3 with the next free `BL-NNN` ID (never reuse an ID). Or run `/backlog "<text>"`.
2. **Triage** it (you decide): set `Priority`, `MS` and `Status: Triaged`, and fill `Proposed parent` (the epic, feature or story it would belong to).
3. **Promote** it when it becomes planned work (`/promote BL-NNN`):
   - add the new story to the PRD index (§16.3) if needed, and the new task block(s) to the right `prd-tasks/EP-*.md` with the next free IDs in that epic's range (TDD block included);
   - run `python3 .claude/tools/docs.py sync` to add the tracker rows;
   - set this row's `Status: Promoted` and `Promoted to` = the new ID(s);
   - run `python3 .claude/tools/docs.py check`.
4. **Reject** it with a reason in `Notes` (`Status: Rejected`). Rejected rows stay; history is never deleted.
5. A v1 (M2) item from the PRD is **never** moved here to drop it. This file only holds new or out-of-scope things.

Long details for an item go in section 4 under a `### BL-NNN` heading. The table row stays one line.

## 2. Columns and allowed values

| Column | Meaning | Allowed values |
|---|---|---|
| BL-ID | Stable ID, never reused | `BL-001`, `BL-002`, ... |
| Type | What kind of item | `idea`, `bug`, `tech-debt`, `question`, `risk` |
| Title | One line, plain English | text, no `\|` |
| Raised | Who and when | `you 2026-11-28`, `claude lane A 2026-11-29`, `prompts.md Turn 18` |
| Proposed parent | Where it would live | an `EP-`, `FT-` or `ST-` ID, or `new epic` |
| MS | Target milestone | `M1`, `M2`, `after-v1`, `-` (not decided) |
| Priority | How urgent | `P0` (blocks the demo), `P1` (blocks v1), `P2` (nice to have), `-` |
| Status | Lifecycle | `New` → `Triaged` → `Promoted`, `Answered` (a question settled with no new work) or `Rejected` |
| Promoted to | The planned IDs it became | `TK-0412, ST-04-02-02`, or `-` |
| Notes | Short context or reason | text, no `\|` |

## 3. Items

| BL-ID | Type | Title | Raised | Proposed parent | MS | Priority | Status | Promoted to | Notes |
|---|---|---|---|---|---|---|---|---|---|
| BL-001 | question | Chiru's CUE import details: module paths, versions, OCI registry, reachability from runners and the private cluster, and whether ResourceGroup (azure.m.upbound.io) and provider-kubernetes Object are included | prompts.md Turn 17, 2026-11-28 | ST-00-01-02 | M1 | P0 | Triaged | - | M1 path decided (Q-27, 2026-12-05): vendor a copy into third_party/cue-imports. Later the imports repo becomes public under opencpdev with OCI releases. Facts (paths, versions, kinds included) are read when copying; Claude needs read access (gh login or a local clone) before the copy task |
| BL-002 | question | Confirm proposed decisions D-s to D-ak (API groups, caller workflow, bhhc-wc/opencp repo, go-templating, src-namespace, ESO key mounting, two Argo CDs, TeamEnvironment, commit method, App permissions incl. opencp-bot, conventions, names) | claude 2026-11-28 | ST-00-01-01 | M1 | P0 | Promoted | TK-0001 | All answered 2026-12-03 to 2026-12-08 (questions-and-answers.md Q-04 to Q-44) and written into PRD 2.2. TK-0001 records them in docs/decisions.md |
| BL-003 | risk | Two Argo CD instances on one cluster may fight over CRDs or tracked objects | claude 2026-11-28 | ST-00-03-02 | M1 | P0 | Triaged | - | Plan D-y: Argo CD #1 owns CRDs; #2 in argocd-targets, own instance label, namespace-scoped. Prove in the cluster spike |
| BL-004 | question | Are org-level required workflows (rulesets) available on the GitHub plan, so overlay repos need no workflow file? | claude 2026-11-28 | ST-08-07-02 | M2 | P1 | Answered | - | Answered (Q-20): GitHub Enterprise Cloud supports org rulesets with required workflows; used for the PR side only (D-t, Q-32, Q-41) |
| BL-005 | question | Can Argo CD verify commits that GitHub marks Verified (web-flow signature)? | claude 2026-11-28 | ST-08-07-01 | M2 | P1 | Triaged | - | If not, document the gap; branch protection and App-only push still hold |
| BL-006 | idea | Karmada for multi-cluster placement with Argo CD #2 (or an Argo CD #3) | you, prompts.md Turn 13 | new epic | after-v1 | P2 | Triaged | - | Decision D-j: after v1 |
| BL-007 | idea | Other git platforms: Gitea, GitLab, Bitbucket, Azure DevOps adapters for the git-platform port | you, prompts.md Turn 12 | new epic | after-v1 | P2 | Triaged | - | Decision D-e: GitHub only for now; the port stays |
| BL-008 | idea | Use function-cue in Compositions instead of function-go-templating, so Block mappings and runtime share CUE | claude 2026-11-28 | FT-10-06 | after-v1 | P2 | New | - | D-v keeps go-templating in v1 |
| BL-009 | idea | Publish openCP kernel and contracts as CUE modules so custom/ and third-party plugins can depend on them (earlier draft option A) | earlier draft, 2026-11-28 | new epic | after-v1 | P2 | Triaged | - | v1 uses the assembled workspace (ST-14-03-01) |
| BL-010 | idea | Argo CD source hydrator instead of openCP's own render | earlier draft, 2026-11-28 | new epic | after-v1 | P2 | Rejected | - | Rejected for v1: the render needs CUE, Target facts, Source allow-lists and Policy, and a second writer (status writer) on the same target |
| BL-011 | risk | Cluster and Azure work (lane U) is on the M1 critical path and depends on cloud waits | claude 2026-11-28 | EP-09 | M1 | P0 | Triaged | - | Start lane U on 2026-12-07 (M0); ResourceGroup slips to the first hour of M2 if needed, never out of v1 (PRD 14.1) |
| BL-012 | question | Your GitHub org name, and who may create GitHub Apps and org runners in it | claude 2026-11-28 | ST-08-01-01 | M1 | P0 | Answered | - | Answered (Q-21): org bhhc-wc; you and your helpers create Apps and runners; new repos and Apps go through the git-governance repo |
| BL-013 | question | Values only you can choose: allowed Azure regions, TeamSpace quota ceilings (proposed 16 CPU / 64Gi / 200 pods), which Personas see which Capabilities, the approver group for block deletions, the sandbox subscription | claude 2026-11-28 (writer agents) | ST-00-01-01 | M1 | P0 | Triaged | - | All values answered except the sandbox subscription name and region, which wait on you (Q-38, Reminder-Task RT-03 / TK-0943). Platform subscription (Q-26), team-order place (Q-35), region rule (Q-37), quota ceiling (Q-22), Personas and approver team (Q-29, D-ai) answered |
| BL-014 | risk | M1 load is about 294 estimated hours (lane B 126h, lane U 105h + 12h in M0, lane A 60h) for 3.5 days; lane U alone is about twice what one person can do | claude 2026-11-28 | EP-17 | M1 | P0 | Rejected | - | Closed by you 2026-12-03 (Q-02): do not track hours; you run the Claude lanes and do the hands-on and review work |
| BL-015 | question | Layer 0: reuse your existing Terraform CLI repo instead of writing new Terraform; EP-09 Layer 0 tasks (TK-0901..TK-0905) become check-only where your CLI already does the job | review 2026-11-28 | ST-09-01-01 | M1 | P0 | New | - | Waiting on you (Q-25, 2026-12-05): you are testing your other Terraform repo separately and will bring the results; then Claude updates EP-09 (TK-0901..TK-0905), the PRD and the tracker. Remind you at each status check |
| BL-016 | question | Does your GitHub plan support runner-group "selected workflows" (needed so PR code can never reach the state-writer key, D-x)? | review 2026-11-28 | ST-09-03-03 | M1 | P0 | Answered | - | Answered (Q-20): runner-group selected workflows are available on GitHub Enterprise Cloud (D-x) |
| BL-017 | question | Confirm custom/state/ lives in bhhc-wc/opencp (the customer copy of the openCP repo, D-u), as you said "custom/state/ folder in opencp repo" | review 2026-11-28 | ST-07-05-01 | M2 | P1 | Answered | - | Answered (Q-23): custom/state/ lives in bhhc-wc/opencp (D-u) |
| BL-018 | risk | The archive and Chiru POC deny rules cover only the Edit and Write tools; a shell command (Bash) could still write or delete there | claude 2026-11-29 (TK-1810 live test) | ST-18-03-01 | M1 | P2 | Rejected | - | Closed (Q-28, Turn 36): no hook and no read-only folders. Humans never touch these folders; for Claude the existing deny rules plus the CLAUDE.md rule are enough. The rule now says it covers shell commands and subagents too |
| BL-019 | question | Where the public product's release pipeline runs and which token publishes GitHub releases on opencpdev/opencp: our ARC runners and Apps live in bhhc-wc and cannot serve another org | claude 2026-12-05 (D-u update) | ST-15-01-01 | M2 | P1 | Promoted | TK-1502, TK-1504 | Decided (Q-33, Turn 35): option A, GitHub-hosted runners in opencpdev/opencp, GITHUB_TOKEN for release assets, keyless cosign signing, packages to ghcr.io/opencpdev (PRD D-ah). TK-1502 and TK-1504 updated |
| BL-020 | idea | Product vision: openCP as the one platform for any infra in a company: subscriptions, management groups, users and machine access, roles, networks, clusters, any cloud service, on-prem; multi-cloud, multi-region, hybrid; new or existing Targets in other networks, accounts, regions or clouds | you 2026-12-05 (Turn 31) | new epic | after-v1 | P1 | New | - | Design already fits (Capability + Block + Target + ports). Gaps to design later: per-Target identity and ProviderConfig generated from Target objects; reaching Targets in other networks (pull agent near the Target); landing-zone kinds (Subscription, ManagementGroup, RoleAssignment, VirtualNetwork, ...). v1 keeps the 4 contracts |
| BL-021 | question | Several openCP environments (at least 2 non-prod: dev, test; 1 prod) in subscription control-plane-pestack: one cluster each or shared, and what is per environment (Key Vault, identities, state repo, runner groups and labels, Apps, Sources) | you 2026-12-05 (Turn 31) | EP-09 | after-v1 | P1 | Answered | - | Answered (Q-34): one private AKS cluster per openCP environment (D-af); demo builds dev only; test and prod after v1 (confirmed); names per environment (Q-40, D-ag) |
| BL-022 | tech-debt | Task files drift from PRD decisions. Fixed 2026-12-08 (Turn 32): old D-ad names (resource-group, team-space, k8s-cluster, aks), the missing opencp.dev/owner annotation (six annotations, PRD 8.3), short commit SHAs, old Opencp-Trigger values (D-ac). Still to do: one full sweep of every task file against PRD sections 2 to 13 | claude 2026-12-08 (Turn 32) | EP-00 | M1 | P1 | Triaged | - | Sweep done 2026-12-08 (Turn 37): five read-only review agents compared every task file with the PRD; about 130 findings applied (names, App keys, runner labels with <env>, caller @main, gate shapes, owner fields, rules files, test folders per lane, D-ah release, D-ai personas). Open items moved to BL-026, BL-027, BL-028. Kept Triaged so a re-check runs after future decisions |
| BL-023 | question | Which runner group runs the scheduled drift and rerender workflows (EP-07 TK-0712): they need the state-writer key, but each runner group may run only its one reusable workflow (D-x); EP-07 still says runs-on the opencp label | claude 2026-12-08 (Turn 32) | ST-07-04-01 | M2 | P1 | Promoted | TK-0940 | Decided (Q-39, Turn 36): option B, a third runner group opencp-ops-<env> for drift, rerender and release fetch; it holds the state-writer, reader and bot keys, so the bot key never sits on PR or merge runners. TK-0712 and TK-1508 now run on it |
| BL-024 | idea | v2 enhancement: let a Request set an optional region (spec.region), checked against a list of allowed regions and a default on the Target, instead of one region per Target | you 2026-12-08 (Turn 33, Q-37 option B) | EP-01 | after-v1 | P2 | Triaged | - | v1 keeps one region per Target (D-ae). Adding an optional field later breaks no existing Request |
| BL-025 | idea | Merge side with no file in request repos: (a) event relay: an App subscribed to org push events sends a webhook to a small relay outside the cluster (for example an Azure Function), which calls workflow_dispatch in bhhc-wc/opencp; runners still only pull; or (b) the scheduled poller TK-0824 (removed from v1 by Q-32). Ruleset workflows cannot start on a merge (only pull_request, pull_request_target, merge_group) | you 2026-12-08 (Turn 34, Q-32 follow-up) | ST-08-07-02 | after-v1 | P2 | Rejected | - | Rejected (Q-41, Turn 35): the caller file plus the required-check guard is enough, now and later; a relay or poller adds a moving part for no real gain. TK-0824 (poller) retired from the plan, ID never reused; its text is kept in section 4 below |
| BL-026 | bug | No task creates the M2 Apps `opencp-bot` (release fetch, plugin vendor) and `opencp-agent` (request-author agent), although D-ab and TK-1508/TK-1604 need them | claude 2026-12-08 (Turn 37, BL-022 sweep) | FT-08-01 | M2 | P1 | Promoted | TK-0825 | Promoted 2026-12-08 (Turn 37): story ST-08-01-02, task TK-0825 (non-prod App set; the prod set comes with the prod environment, D-af) |
| BL-027 | question | PRD §6.1 says a TeamSpace `metadata.name` must start with `<source>-` (Policy `teamspace-namespace-allowed`), but every PRD and fixture example uses `payments-dev` in Source `team-payments`; the demo TeamSpace would fail gate 5 | claude 2026-12-08 (Turn 37, BL-022 sweep) | ST-03-01-01 | M1 | P0 | Rejected | - | Closed (Q-42, Turn 38): examples renamed to team-payments-dev in PRD and task files; the prefix rule was kept and hardened: catalog check refuses a Source name that is another Source name plus '-...' and a Source name that would form reserved namespaces (PRD 6.1, TK-0403). Closed as fixed, not as a new task |
| BL-028 | question | Key-less checks on `bhhc-wc/opencp` PRs (state guard TK-0715, upstream check TK-1504) need a runner, but each runner group allows only its listed workflows (D-x) | claude 2026-12-08 (Turn 37, BL-022 sweep) | ST-07-05-01 | M2 | P1 | Answered | - | Answered (Q-43, D-aj): GitHub-hosted runners with GITHUB_TOKEN only; TK-0715 and TK-1504 updated |
| BL-029 | bug | PRD 8.4 lists re-renders after a release PR merges and after a `custom/` change in `bhhc-wc/opencp` (M2, trigger `release` / `custom-changed`), but no task writes the workflow that starts them | claude 2026-12-08 (Turn 37, final cross-check) | ST-07-04-01 | M2 | P1 | Promoted | TK-0717 | Decided (Q-44, Turn 39): option A, one workflow in bhhc-wc/opencp with a diff job (opencp-pr runners) and an apply job (opencp-ops runners) (PRD D-ak); promoted to TK-0717 |
| BL-030 | question | Who merges the PRs that `state:rerender --write` opens on the state repo (drift-restore TK-0712, re-render TK-0717), when branch protection lets only the `opencp-state-writer` App push to `main`? A human merge is a push by that human, so it would be refused | claude 2026-12-09 (Turn 42, re-check) | ST-07-04-01 | M2 | P2 | New |  | Found by the re-check of D-ak. Options to bring to you: the App merges after a human approval, or the App commits directly like `state:commit`. M2 only; the demo is not affected |

## 4. Details

### BL-001

Asked in the brainstorm (Turns 16–18). Needed by ST-00-01-02, ST-14-01-01 and ST-10-06-01. Ask Chiru for:
- the module path of each import (Crossplane, Kubernetes, CAPI/CAPZ, ASO, provider-kubernetes, provider-family-azure, Argo CD);
- the version tags and OCI registry (and whether it is public or needs credentials);
- whether the self-hosted runners and the private AKS cluster can reach that registry;
- confirmation that `ResourceGroup` from `azure.m.upbound.io` and `Object` from provider-kubernetes are included.

### BL-002

The proposed decisions are in PRD §2.2. Each one has a reason. Changing one may change task blocks; if so, add a BL row for the change and promote it.

### BL-014

Ways to protect the 2026-12-02 demo without dropping anything from v1:
1. Claude writes lane U's files (Terraform, Argo CD Applications, Helm values, check scripts) in lane A/B sessions as reviewed PRs, and you only run, watch and fix. You stay the only one who touches the cluster, Azure and GitHub settings.
2. Run lane U's cloud waits (AKS create, Argo CD syncs) in parallel with your review of lane A/B PRs.
3. Keep the agreed cut line (PRD 14.1): if needed, ResourceGroup moves to the first hour of M2; TeamSpace alone is still a full live run.

### BL-025

Retired task, kept for history (removed from v1 by Q-32 and Q-41 on 2026-12-08; the ID TK-0824 is never reused):

##### (retired) TK-0824 — Write the scheduled merge-side poller in `bhhc-wc/opencp`

| Field | Value |
|---|---|
| Parent | ST-08-07-02 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | ST-08-05-01, ST-07-01-01 |
| Refs | D-t, D-f, K-16, R8, BL-004 |
| Files | `plugins/github/templates/opencp-poller.yml`, `kernel/tools/poller.py`, `kernel/tools/tests/test_poller.py` |

**Goal.** A scheduled workflow in `bhhc-wc/opencp` renders new commits of every Source's branch, so overlay repos need no merge-side workflow either.

**Context.** Required workflows run only on PR events (D-t), so the render after merge needs another trigger with no inbound webhooks (D-f). The poller keeps, per Source, the last rendered commit in a small file in the state repo under `rendered/.cursor/<source>` (written in the same render commit, never read by Argo CD because it is not under `rendered/<source>/`; `# VERIFY` the ApplicationSet directory pattern excludes dot-folders). It runs on `opencp-merge` every few minutes and calls the same steps as the merge workflow for `cursor..HEAD`.

**Steps.**
1. Write the tests first.
2. `poller.py`: for each Source, read the cursor, list changed Request files from the cursor to the branch head, hand them to the render and commit steps, update the cursor in the same commit.
3. Template workflow `opencp-poller.yml` (`on: schedule` + `workflow_dispatch`, `runs-on: opencp-merge`, `concurrency: opencp-state`).

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_poller.py` with two local git repos (overlay and state). Cases: first run with no cursor renders all Requests and writes the cursor; second run with no new commits makes no commit; two new commits (one change, one delete) give one render commit and an updated cursor; a render failure leaves the cursor unchanged. Run: `task test:tools` → must FAIL (module missing).
- **GREEN** — Implement steps 2 and 3. Run: `task test:tools` → must PASS.
- **REFACTOR** — Reuse the merge workflow's file-diff helper.

**Done when.**
- [ ] All four cases pass offline.
- [ ] The template passes actionlint.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Smallest reliable schedule interval for GitHub Actions; the ApplicationSet directory pattern ignores `rendered/.cursor/`.
