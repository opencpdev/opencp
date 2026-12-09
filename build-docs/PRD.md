# openCP — Product Requirements Document (PRD)

| | |
|---|---|
| Status | Active. This is the design and the requirements we build from. |
| Owner | You (openCP lead). Claude sessions work from it. |
| Created | 2026-11-28 |
| Replaces | `donotuse-fable-draft-docs/opencp-service-catalog-design-v5.md` and `donotuse-fable-draft-docs/opencp-full-scope-3-day-plan.md` (archive only, never edited, never needed) |
| Companion files | `build-docs/prd-tasks/EP-*.md` (every atomic task), `build-docs/tracker.md` (status), `build-docs/backlogs.md` (new items) |

---

## 0. How to use this document

### 0.1 The four files and their jobs

```
 build-docs/PRD.md            WHAT and WHY. Design, decisions, rules, and the index of every
                              epic, feature and story. Never holds status.
 build-docs/prd-tasks/EP-*.md HOW. Every atomic task, one file per epic, each with a TDD block.
                              Never holds status.
 build-docs/tracker.md        WHERE IS IT NOW. One row per ID. The only place status lives.
 build-docs/backlogs.md       NOT YET PLANNED. New ideas, bugs, questions, risks.
                              Items are promoted into PRD + prd-tasks + tracker.
 build-docs/questions-and-answers.md   Every design question Claude asks you, and your answer,
                              plus the Reminder-Tasks (RT-xx): things only you can bring.

        backlogs.md --promote--> PRD.md index + prd-tasks/EP-xx.md (new IDs)
                                         |
                                         +--> tracker.md (new rows, Status = Ready)
```

**One fact lives in one file.** Status only in `tracker.md`. Descriptions only in `PRD.md` and `prd-tasks/`.

### 0.2 Rules for Claude (also in CLAUDE.md Rule 4 and 5)

1. Read this whole file before changing anything. A hook enforces it on every prompt and after every compaction.
2. Before working on a task, read its block in `prd-tasks/` and its row in `tracker.md`.
3. Test first, always (section 13.1). No production code before a failing test.
4. Update `tracker.md` on every status change, with evidence.
5. Never renumber or reuse an ID. New work gets new IDs.
6. A new idea, bug or question goes to `backlogs.md` first, not straight into work.
7. If this PRD and reality disagree, stop and tell the user. Do not work around it.

### 0.3 Reading order when short on time

Section 1 (scope and dates), section 2 (decisions), section 3 (architecture), section 8 (request flow), section 14 (plan), section 16 (index).

---

## 1. Purpose, scope and dates

### 1.1 What openCP is

openCP is a platform-engineering control plane ("pestack"). Teams order infrastructure by opening a pull request with a small YAML file (a **Request**). openCP checks it, turns it into final manifests, stores them in git, and lets Argo CD and Crossplane build the real thing. Everything is GitOps, everything is checked before merge, and nothing names a tool where it does not need to.

The heart of v1 is the **service catalog**: what can be ordered (Menu), the orders (Requests), and what exists (Inventory).

### 1.2 Milestones

| ID | Name | Deadline | What "done" means |
|---|---|---|---|
| **M0** | Start | 2026-12-07 end of day | Decisions recorded, repo skeleton, spikes answered, interfaces frozen, docs tooling live. |
| **M1** | Demo (service catalog live run) | **2026-12-11 09:00** (all work finished by end of day 2026-12-10) | A Request PR for `TeamSpace` and one for `ResourceGroup` go through all five gates on GitHub, merge, render into the state repo, get applied by Argo CD #2 and built by Crossplane, and show up as Entity files. Live, on the private AKS control-plane cluster of the dev environment (D-af). |
| **M2** | openCP v1 | **2026-12-21** | Every result in section 15 is done, including everything the demo did not need. Nothing from the earlier plan is removed. |

### 1.3 In scope for v1 (all of it ships by M2)

- Kernel with all 11 kinds, ports and bindings.
- Contracts: `TeamSpace`, `ResourceGroup`, `K8sCluster`, `Database`, plus `ClusterAddons` (add-ons for workload clusters, D-d, FT-10-07).
- Catalog build: validation, references, OpenAPI, XRDs, index, docs, agent tool specs, drift check, layer check, provenance check.
- Gates 1 to 5 and the deterministic render, including Blueprint expansion, passthrough and all three deletion modes.
- Real Blocks: TeamSpace (Kubernetes objects), ResourceGroup (Azure), AKS cluster, Postgres database.
- State target in both modes: separate repo and `custom/state/`, with Argo CD #2 wiring generated from Sources.
- Automation on GitHub: self-hosted runners, PR checks and comments, bot commits by GitHub App.
- Status writer with Entity files in git and the Dolt adapter.
- Signals: OTel to the Grafana stack, dashboards and alerts.
- Release pipeline, OCI plugin packaging, lock and `requiresCue` checks.
- An agent Actor that writes Request PRs, and a small MCP server.
- The control-plane platform: Terraform, Task bootstrap, Argo CD #1 with all add-ons, Argo CD #2.

### 1.4 Out of scope for v1 (recorded in `backlogs.md`)

- Git platforms other than GitHub (Gitea, GitLab, Bitbucket, Azure DevOps). The `git-platform` port stays so they can plug in later.
- Karmada and multi-cluster placement.
- Publishing openCP's own schemas as CUE modules (v5 "option A").
- Argo CD source hydrator.

---

## 2. Decisions

"You" = decided by you in the brainstorm (2026-11-27/28, and 2026-12-03 to 2026-12-08 for section 2.2). Every question and answer is in `build-docs/questions-and-answers.md`. TK-0001 writes the final choices into `docs/decisions.md`. On 2026-12-03 the start moved to 2026-12-07 with the same scope; the dates below are the new ones.

### 2.1 Decisions from the brainstorm

| ID | Decision | Status |
|---|---|---|
| D-a | Layer 0 = Terraform CLI + Task. It builds the private AKS control-plane cluster and seeds Argo CD #1. Nothing else. | You |
| D-b | Argo CD #1 (`opencp-components-manager-argocd`) installs openCP's own add-ons from the openCP repo `plugins/`, plus Argo CD #2. | You |
| D-c | Argo CD #2 (`opencp-target-managed-clusters-argocd`) applies only what users order, from `rendered/` in the state target: Crossplane objects into the control plane, and add-ons into workload clusters. | You |
| D-d | Add-ons on workload clusters are ordered through the catalog. | You |
| D-e | GitHub only for now. The `git-platform` port stays, so other platforms can plug in later. Gitea is out. | You |
| D-f | Gates and render run on self-hosted GitHub runners inside the control-plane cluster. No inbound webhooks. | You |
| D-g | "Catalog done" = a live run. `TeamSpace` first, then `ResourceGroup`. AKS (`K8sCluster`) follows in v1. | You |
| D-h | Chiru's POC (`/home/cpaladugu/opencp-dev-repos/chirus-poc`) is reference only. We do not run it or depend on it. | You |
| D-i | One Crossplane. Duties are separated by namespaces, ProviderConfigs, identities, RBAC and AppProjects. | You |
| D-j | Karmada comes after v1. | You |
| D-k | State target: a separate state repo first (M1), and `custom/state/` mode also ships in v1 (M2). The render takes the state root as a setting. | You |
| D-l | GitHub App only, no PATs. Two Apps: `opencp-gates` (checks and PR comments) and `opencp-state-writer` (contents write on the state repo only). A third App for the runner controller is allowed. Keys live in Azure Key Vault and are rotated. Branch protection on the state repo. **Extended by D-ab** (one App per job type). | You |
| D-m | Secrets reach the cluster through External Secrets Operator (ESO). ESO is the `secret-store` adapter. | You |
| D-n | Two Claude lanes: **A = Model**, **B = Build + Flow**. You run lane **U** (cluster and platform). | You |
| D-o | Demo is the live run on 2026-12-11 at 09:00. All demo work is finished by end of day 2026-12-10. (Moved on 2026-12-03 from 2026-12-02; Q-01.) | You |
| D-p | Demo first, then v1 by 2026-12-21. Every one of the 15 earlier-plan results stays and is tracked (section 15). | You |
| D-q | The whole development is test-driven (TDD). Every task has a test written first. | You |
| D-r | Docs system: PRD + per-epic task files + tracker + backlogs, enforced by Claude hooks. | You |

### 2.2 Decisions made after the first PRD draft (all confirmed by you, 2026-12-03 to 2026-12-08)

| ID | Decision | Why | Status |
|---|---|---|---|
| D-s | API domain `opencp.dev`. Groups: `catalog.opencp.dev` (kernel kinds), `tenancy.opencp.dev` (`TeamSpace`), `cloud.opencp.dev` (`ResourceGroup`), `compute.opencp.dev` (`K8sCluster`), `data.opencp.dev` (`Database`), `blueprints.opencp.dev` (Blueprint kinds). Core CUE module `opencp.dev/core@v0`. You own the domain; API groups and CUE module names do not need DNS. | Matches the earlier draft. One group per domain. | You (Q-03, Q-04) |
| D-t | Each overlay repo carries one small caller workflow (about 10 lines) for PRs and for pushes to `main`. It calls the reusable workflows in `bhhc-wc/opencp`. Kept simple on purpose; improved later only if needed. v1 adds only the PR side of ST-08-07-02: an org ruleset makes the openCP PR check a required workflow on every request repo, so no team can skip the checks (Q-32, option B). The merge side stays the caller file, for good (Q-41, option A): it then holds only the merge trigger and the re-check after a review, and the required PR check fails any PR that deletes or edits it. A ruleset workflow cannot start on a merge (GitHub runs ruleset workflows only for `pull_request`, `pull_request_target` and `merge_group`), and the poller and an event relay were rejected (BL-025): each adds a moving part for no real gain. Callers use `@main` of `bhhc-wc/opencp` (the runner groups only allow `main`), so the file never needs updating. | Simplest path that works with no inbound webhooks (D-f). | You (Q-05, Q-32, Q-41) |
| D-u | The product repo is `opencpdev/opencp` (public); its `custom/` ships empty (README only). A customer's copy is also named `opencp`, in the customer's own org. Ours is `bhhc-wc/opencp` (private): a full copy of the product plus our real `custom/`, from day 1. During the dev week you copy, commit and push to both repos by hand; real `custom/` content goes only to `bhhc-wc/opencp` (Q-24: no automated guard, you push with care). Planning files may sit on public working branches and are removed or ignored before anything merges to public `main` (Q-31). The live install (Argo CD #1, catalog and wiring apps, reusable request workflows) runs from `bhhc-wc/opencp`, because a runner group can only run workflows from its own org. In M2 the release auto-fetch opens release PRs on `bhhc-wc/opencp`. | Keeps the product repo clean, and is the real customer shape. | You (Q-06, Q-07, Q-08, Q-24, Q-31) |
| D-v | Compositions use `function-go-templating` in v1. | Known to work on your Crossplane version (Chiru's POC uses it). `function-cue` is a backlog idea. | You (Q-09) |
| D-w | Requests live in a per-Source control-plane namespace `src-<source>`. A `TeamSpace` creates its own team namespace, so it cannot live inside it. Checked against safe, secure, scalable, reliable, modular, extensible. | Avoids a chicken-and-egg problem with namespaced XRs; one repo's bad order cannot touch another's. | You (Q-10) |
| D-x | ESO syncs the GitHub App keys into Secrets mounted read-only into runner pods. **Two** runner scale sets in **two** runner groups: `opencp-pr` mounts only the `opencp-gates` key and may run only its listed PR workflows (the reusable PR workflow; in M2 also the ruleset entry workflow and the re-render diff job, D-ak); `opencp-merge` mounts the `opencp-state-writer` key plus the read-only `opencp-reader` key (to clone `bhhc-wc/opencp`) and may run only the reusable merge workflow (runner-group "selected workflows" pinned to `main` of `bhhc-wc/opencp`; GitHub Enterprise Cloud supports it). A PR author who edits their caller workflow therefore cannot reach the state-writer key. A **third** runner group, `opencp-ops` (M2, Q-39), runs only openCP's scheduled and re-render jobs (drift check, rerender after a release or `custom/` change, release fetch): it mounts the `opencp-state-writer`, `opencp-reader` and `opencp-bot` keys, so the bot key never sits on PR or merge runners. All three are per environment (D-ag: `opencp-pr-dev`, ...). | One secret path (Key Vault → ESO), no keys in GitHub secrets, and the write key is never reachable from PR code (K-21). | You (Q-11, Q-20, Q-39) |
| D-y | Argo CD #1 owns the Argo CD CRDs. Argo CD #2 runs in namespace `argocd-targets` with its own instance label, and keeps its own Application/AppProject objects only in that namespace. It deploys into the `src-*` namespaces (and, later, workload clusters) that each AppProject allows. | Two Argo CD instances on one cluster must not fight over objects. | You (Q-12) |
| D-z | Blueprint `TeamEnvironment` = one `TeamSpace` + one `ResourceGroup`. Its own input has `target` (the cluster Target for the TeamSpace) and `cloudTarget` (the cloud Target for the ResourceGroup, defaults to `target`). | Cheap to run live, uses the two demo contracts. | You (Q-13) |
| D-aa | Render commits are pushed with the `opencp-state-writer` installation token in M1. In M2 they are made through the GitHub API, so GitHub marks them Verified. | Verified commits with no GPG key to manage. | You (Q-14) |
| D-ab | One GitHub App per job type (section 11.1). Demo (M1): `opencp-gates` (PR check runs and comments, `block` approvals; key only on PR runners), `opencp-reader` (read-only: Argo CD #1/#2 and merge-runner clones), `opencp-state-writer` (state repo writes: merge runners and status writer), `opencp-runners` (ARC runner registration). v1 (M2): `opencp-bot` (release-fetch and plugin-vendor PRs on `bhhc-wc/opencp`), `opencp-agent` (the request-author agent opens PRs in request repos; a human approves every PR). Extends D-l. | A key that sits in a risky place must open very little: a stolen key opens one door, not all. | You (Q-15) |
| D-ac | Conventions: the `<kind>` folder in state paths is the lowercase kind (`rendered/team-payments/teamspace/team-payments-dev.yaml`); request commits are full 40-character SHAs in annotations and trace lines; `Opencp-Trigger` values are `request-merged`, `request-deleted`, `rerender`, `release`, `custom-changed`, `drift-restore`; the secret scan reports as gate 4 and a refused `block` deletion as gate 5. | One frozen spelling for every tool and test. | You (Q-16) |
| D-ad | Names. Capability = the kind in lowercase: `teamspace`, `resourcegroup`, `k8scluster`, `database` (folder `capabilities/<domain>/<capability>/`). Block = tool or cloud first, then what it makes: `k8s-namespace`, `azure-resource-group`, `azure-aks`, `azure-postgres-flexible` (folder `plugins/<plugin>/blocks/<block>/`; plugin folder names unchanged). Composition = `opencp-` + Block name (`opencp-k8s-namespace`, ...); each generated XRD names its Block's Composition as its default. A later virtual-cluster Block for TeamSpace would be `vcluster`. | Says *what* (Capability) and *how* (Block) without clashes; stable references across catalog, XRDs and Blocks. | You (Q-17) |
| D-ae | Azure homes. (1) **openCP itself:** the dedicated subscription `control-plane-pestack` holds the private AKS control-plane cluster and openCP's own resources only. You plan at least 2 non-prod openCP environments (dev, test) and 1 prod environment in it, one private AKS cluster each (D-af). (2) **Team orders:** for the demo, a separate sandbox subscription used only for team orders (Q-35, option A; its name and region: Q-38). It is registered as a Target (`Target/azure-sandbox-dev`) in `custom/targets/`. The end user chooses where an order is built by naming a Target in the Request (`spec.target`); the Source allow-list decides which Targets each request repo may use (gate 3). The region comes from the Target: one Target = one subscription + one region; more regions = more Targets (Q-37). An optional region in the Request is a v2 enhancement (BL-024). (3) **Onboarding (Q-36):** `mg-opencp-main-onboard` is an Azure Management Group, the folder that holds `control-plane-pestack`. `role-opencp-main-onboard` is a custom role with the rights the onboarding steps need. A Microsoft Entra ID security group `grp-opencp-main-onboard` holds the people and service principals that run those steps, and the role is assigned to that group at the Management Group. The group also needs the right to give `id-opencp-users` its role on the sandbox subscription (`# VERIFY` in TK-0904). | One fenced home for the platform; team orders never land next to it; onboarding rights flow down to any future openCP subscription placed in the same folder. | You (Q-26, Q-35, Q-36, Q-37) |
| D-af | openCP's own environments (Q-34, option A): **one private AKS cluster per openCP environment** (dev, test, prod), each a full, separate install in its own resource group in `control-plane-pestack`. Each environment has its own Key Vault, identities, Argo CD #1 and #2, Crossplane, runner groups and state repo. dev and test share one set of GitHub Apps; prod has its own set. One ACR (runner image) is shared by all three. Changes move dev → test → prod by git ref of `bhhc-wc/opencp`. These are openCP's *own* environments; team environments are Targets (`env: dev/test/prod`), and the prod install builds into team dev and prod Targets alike. The demo builds dev only. Names per environment: D-ag. Test and prod are built after v1 (confirmed, Q-34, 2026-12-08) (BL-021). | A bad change in dev can never touch prod; changes are proven before they reach prod; the same Terraform builds each environment. | You (Q-34) |
| D-ag | Names per openCP environment (Q-40, option A): every per-environment name ends with its environment, prod included, from the demo on: Azure resource group, AKS cluster, Key Vault, identities (`id-opencp-users-dev`), state repo (`bhhc-wc/opencp-state-dev`), runner groups and labels (`opencp-pr-dev`, `opencp-merge-dev`). The App sets end with `-nonprod` (dev + test) or `-prod`; GitHub App names are unique across all of GitHub, so an org prefix may be needed (`# VERIFY` in TK-0801). Not suffixed: things that exist once (`bhhc-wc/opencp`, the ACR, `bhhc-wc/opencp-requests-demo`), names inside one cluster or one Key Vault (namespaces, Secrets), and team Targets (their `-dev` is the team's environment). In this PRD and the task files, a plain role name (`opencp-state`, `opencp-pr`, `opencp-gates`, `id-opencp-users`) means that environment's name; the demo uses the `-dev` form. The product (`opencpdev/opencp`) never hard-codes an environment: the reusable workflows take it as an input. | A name tells you which environment you touch; nothing is renamed when test and prod arrive. | You (Q-40) |
| D-ah | The public product's release pipeline (Q-33, option A) runs in `opencpdev/opencp` on GitHub-hosted runners: free for public repos, signing is keyless (cosign with GitHub's OIDC token), release assets are published with the built-in short-lived `GITHUB_TOKEN` (not a PAT, no App), and packages go to `ghcr.io/opencpdev`. No company runner or key touches the public repo. Customer copies (ours: `bhhc-wc/opencp`) fetch public releases on their own runners and open the release PR with `opencp-bot`; reading a public release needs no secret. | Self-hosted runners on a public repo would let anyone's PR try to run code inside our network; a cross-org App would mix the company install with the public product. | You (Q-33) |
| D-ai | Personas and approvals (Q-29). Who sees what in the Menu (a view, not a fence; the fences stay gate 3, gate 5 and PR approval): `TeamSpace`, `ResourceGroup`, `Database` → all six default Personas; `K8sCluster` → platform-engineer, sre, secops, leadership; `TeamEnvironment` → platform-engineer, app-developer, ml-engineer, secops, leadership. secops and leadership see everything, read-only. The `block` deletion approver group is `Actor/platform-admins`, linked to the GitHub team `<org>/opencp-platform-admins` (ours: `bhhc-wc/opencp-platform-admins`, at least 2 members, created through the git-governance repo; its name lives only in `custom/`). | Clusters stay a platform and SRE item; risky deletions need a named, real group. | You (Q-29) |
| D-aj | Key-free checks on PRs in `bhhc-wc/opencp` (Q-43, option A): the upstream check (TK-1504) and the state guard (TK-0715) run on GitHub-hosted runners with only the built-in `GITHUB_TOKEN` (`contents: read`). They hold no App key and cannot reach the cluster. `# VERIFY` that the org allows GitHub-hosted runners for private repos and that the Actions minutes fit; if not, a key-less self-hosted runner group instead. D-f is unchanged: gates and render still run on our own runners. | No key sits near these checks, and there are no extra runners to run or patch. | You (Q-43) |
| D-ak | Re-render after a release or a `custom/` change (Q-44, option A): one workflow in `bhhc-wc/opencp` with two jobs (TK-0717). On the PR (paths `custom/**`, `releases/**`): render the affected Requests with the base and the PR version and comment the difference. This job must read the private request repos, so it runs on `opencp-pr-<env>` with the gates key (read overlay repos, comment), never next to a write key. After merge: `task state:rerender --write` on `opencp-ops-<env>` with trigger `release` or `custom-changed` (D-ac); it opens a PR on the state repo (TK-0710; who merges it: BL-030). The workflow is reusable and a short caller file starts it, so the runner-group pin on `main` matches (same pattern as the release fetch). | You see the effect before you merge, and the update is proposed right after; PR code never sits next to a write key. | You (Q-44) |

### 2.3 Design rules kept from the earlier draft (still true)

| ID | Rule |
|---|---|
| K-01 | The catalog has three parts: Menu (what can be ordered), Order (Requests), Inventory (what exists). |
| K-02 | A small fixed kernel defines 11 kinds and names no tool. |
| K-03 | Every object uses the Kubernetes-style envelope. `spec` is in git. `status` is machine-written only. |
| K-04 | References are typed (`Kind/name`). A broken reference fails the PR. |
| K-05 | CUE is the only hand-written schema. OpenAPI, XRDs, docs and tool specs are generated, committed, and drift-checked. |
| K-06 | Shape rules go in `schema.cue`, cross-field rules in `rules.cue`, context rules in `Policy` objects. |
| K-07 | A Capability says what. A Block says how, with one tool. Users only ask for the what. |
| K-08 | A Request's `kind` is the Capability or Blueprint kind. No wrapper kind. |
| K-09 | Platform tools are chosen through ports and `custom/bindings.yaml`. |
| K-10 | Block choice is rule-based. Exactly one Block must match, or the PR fails. No AI. |
| K-11 | Every overlay repo is registered as a `Source` with an allow-list, checked in CI (gate 3) and at runtime (AppProject). |
| K-12 | Layer rule: kernel, contracts and global Policies never import a tool module. Only Blocks and tool rules do. CI enforces it. |
| K-13 | Pins: `cue.mod/module.cue` (minimum versions) plus `cue.lock.yaml` (OCI digests). CI checks both. |
| K-14 | Final manifests are stored in git as the desired state. Argo CD watches only `rendered/`. |
| K-15 | Four kinds of state (intent, desired, inventory, runtime), four homes. One-way rule: inventory and runtime are never read to decide desired state. |
| K-16 | Render: one fixed six-step pipeline. Deterministic, single writer, one commit per trigger, locked inputs, no AI inside. |
| K-17 | In v1 the render stops at Request level. Crossplane does the last expansion in the cluster. |
| K-18 | Passthrough of raw manifests: off by default, enabled per Source and kind, still passes gates 3 and 5. |
| K-19 | Deletion has three modes: `delete`, `orphan`, `block`. Block default, made stricter by Policy. |
| K-20 | Inventory goes to git files and/or Dolt, written by a debounced status writer on meaningful change only. Signals go to the Grafana stack through OTel. |
| K-21 | The state target is a production key: bot-only writes, short-lived tokens, branch protection, one AppProject per Source. |
| K-22 | A plugin is one flat folder per tool with a `provides` list. Plugins ship as folders and as signed OCI packages. |
| K-23 | Customers edit only `custom/`. A release checksum list enforces it. Releases arrive as a verified PR. |
| K-24 | Policies have tiers: `enforced`, `default`, `optional`. Customers cannot weaken `enforced`. |
| K-25 | CI logic lives in Taskfile targets. CI platforms only call them. |
| K-26 | Agents are Actors. They only open PRs. Generated content carries a provenance header. |
| K-27 | In v1 Crossplane is the composition engine and every Block is wrapped as a Composition. |
| K-28 | In v1 each XRD names one default Composition (one Block per Capability per cloud). |

---

## 3. Architecture

### 3.1 The three layers of the control plane

```
 LAYER 0  (your laptop / CI, once)          LAYER 1  (Argo CD #1)                    LAYER 2  (Argo CD #2)
 +------------------------------+          +-------------------------------+        +------------------------------+
 | Terraform CLI                |  builds  | opencp-components-manager-    | installs| opencp-target-managed-       |
 |  - private AKS control plane |--------->| argocd   (namespace: argocd)  |-------->| clusters-argocd              |
 |  - identities, Key Vault,    |          |  watches: openCP repo plugins/|        | (namespace: argocd-targets)  |
 |    ACR, network              |          |  installs ~27 add-ons in      |        |  watches: state repo         |
 | Task (platform:seed)         |  seeds   |  sync waves, incl. ESO,       |        |           rendered/<source>/ |
 |  - installs Argo CD #1       |--------->|  Crossplane, ARC runners,     |        |  applies: XRs (TeamSpace,    |
 |  - points it at plugins/     |          |  Argo CD #2, generated        |        |  ResourceGroup, K8sCluster,  |
 +------------------------------+          |  AppProjects + ApplicationSet |        |  Database), workload add-ons |
                                           +-------------------------------+        +------------------------------+
```

- **Why two Argo CDs:** the platform's own add-ons and the users' orders have different owners, blast radius and change rates. A bad user order must never be able to touch the platform, and the platform can be rebuilt without touching user state.
- **Chicken and egg:** Terraform cannot install things that need the cluster, and Argo CD cannot install itself. So Layer 0 does the minimum (cluster + Argo CD #1 seed). Argo CD #1 then installs everything else, including Argo CD #2.

### 3.2 The whole system on one page

```
  Actor (person or agent)
        |  opens PR with requests/<name>.yaml
        v
  +--------------------+     caller workflow (D-t)      +------------------------------------+
  | overlay repo       |------------------------------->| self-hosted GitHub runners (ARC)   |
  | (a registered      |                                | inside the control-plane cluster   |
  |  Source, GitHub)   |<---- check run + PR comment ---| runs: task request:validate        |
  +--------------------+     (opencp-gates App)         |       task request:render --dry-run|
        | merge                                          +------------------------------------+
        v                                                              |
  push to main -> render workflow (serial, concurrency group)          |
        |   task request:render ; task state:commit                    |
        v   (opencp-state-writer App)                                  |
  +--------------------------+                                         |
  | state repo (bot-only)    |                                         |
  |  rendered/<source>/...   |<----------------------------------------+
  |  inventory/...           |<-------- status writer (Entity files) -----------+
  +--------------------------+                                                  |
        | Argo CD #2 ApplicationSet: one Application per rendered/<source>/     |
        v                                                                       |
  +---------------------------+     +-------------------------------+           |
  | XR in src-<source>        |---->| Crossplane Composition        |-----------+
  | (TeamSpace, ResourceGroup)|     | provider-kubernetes / Azure   |   watches status
  +---------------------------+     +-------------------------------+
                                           |
                                           v
                          Namespace + ResourceQuota + RoleBinding   |   Azure Resource Group
```

### 3.3 One Crossplane, duties separated (D-i)

| Duty | Namespace(s) | ProviderConfig | Identity | Who applies objects |
|---|---|---|---|---|
| Platform infra (openCP's own needs) | `crossplane-system`, `opencp-infra` | `pc-k8s-infra`, `pc-azure-infra` | `id-opencp-infra` (workload identity) | Argo CD #1 |
| User orders | `src-<source>` (one per Source) | `pc-k8s-users`, `pc-azure-users` | `id-opencp-users` (workload identity, scoped to the user subscription or resource scope) | Argo CD #2 |

- RBAC: the provider-kubernetes service account behind `pc-k8s-users` may create only Namespace, ResourceQuota, LimitRange and RoleBinding (to a fixed set of ClusterRoles). `# VERIFY: bind/escalate rights needed for RoleBinding creation`
- AppProject per Source limits Argo CD #2 to that Source's namespace and kinds (runtime half of gate 3).

### 3.4 The add-on list (installed by Argo CD #1 from `plugins/<tool>/install/`)

| Wave | Add-ons | Needed for |
|---|---|---|
| 0 | argocd (CRDs + #1 self-manage), cert-manager, external-secrets (ESO) + `ClusterSecretStore` for Key Vault | Everything after |
| 1 | crossplane, provider-kubernetes, provider-family-azure (`azure.m.upbound.io`), function-go-templating | M1 |
| 2 | actions-runner-controller (GitHub runners) + two runner scale sets (`opencp-pr`, `opencp-merge`; the third, `opencp-ops`, comes in M2, TK-0940), argocd #2 (`argocd-targets`), **opencp catalog** (generated XRDs from `_generated/xrd/` + Block Compositions from `plugins/*/blocks/*/composition/`, synced from `bhhc-wc/opencp`), **opencp wiring** (generated AppProjects + ApplicationSet + `src-*` Namespaces from `bhhc-wc/opencp`), status writer (its install is ST-11-01-02) | M1 |
| 3 | prometheus, grafana, loki, tempo, mimir, otel collector, dolt, CAPI + CAPZ + ASO (for the AKS Block) | M2 |
| 4 | traefik, dex, paralus, keda, linkerd, longhorn, rustfs, falco, kubearmor, kubescape, external-dns, descheduler, tekton, kyverno (admission is M2) | M2 |
| n/a | cilium | Chosen at cluster create (AKS "Azure CNI powered by Cilium") by Terraform, not by Argo CD. `# VERIFY` |

M1 needs only waves 0 to 2. Everything is still delivered in v1.

---

## 4. The catalog model

### 4.1 Menu, Order, Inventory

| Part | Plain meaning | Who writes it | Where it lives |
|---|---|---|---|
| Menu | What can be ordered | Platform engineers, plugin authors, agents (by PR) | openCP repo + `custom/` |
| Order | A Request: "I want this" | Any Actor | Overlay repos (registered Sources) |
| Inventory | What exists and who owns it | Machines only | State target `inventory/`, and/or Dolt |

### 4.2 The envelope

```
+------------------------------------------------------+
| apiVersion                                           |
| kind                                                 |
| metadata:  name, namespace, owner, labels,           |
|            annotations                               |
|  +------------------------------------------------+  |
|  | spec    what you WANT. People and agents. Git. |  |
|  +------------------------------------------------+  |
|  | status  what IS. Machines only. Never in a PR. |  |
|  +------------------------------------------------+  |
+------------------------------------------------------+
```

- `metadata.name`: DNS label, lowercase, max 63 characters (`#Name`).
- References are typed strings `Kind/name`, for example `Target/aks-cp-dev`. Patterns with `*` are allowed only where the schema says so (`#RefPattern`).

### 4.3 The 11 kernel kinds (API group `catalog.opencp.dev/v1alpha1`)

| Group | Kind | Plain meaning | Key `spec` fields | Lives in | Milestone |
|---|---|---|---|---|---|
| Who | `Actor` | A human, a team or an AI agent | `type` (human, team, agent), `identity.group` | `custom/actors/` | M1 |
| Who | `Persona` | A view of the Menu for one type of person | `title`, `description` | `defaults/personas/`, `custom/personas/` | M2 |
| Where | `Target` | A place things get built | `type` (cloud-account, cluster, on-prem-site), `cloud`, `region` (exactly one; more regions = more Targets, D-ae), `env`, `credentialsRef` | `custom/targets/` | M1 |
| Where | `Source` | An overlay repo openCP watches, and what it may ask for | `repo`, `branch`, `path`, `owner` (the Actor that owns Requests from this repo), `controlNamespace` (`src-<source>`), `allow.{kinds,targets,namespaces,rawManifests}` | `custom/sources/` | M1 |
| Menu | `Capability` | The contract. Inputs and outputs. No tool named. | `title`, `domain`, `lifecycle`, `schema`, `outputs`, `visibleTo` | `capabilities/` | M1 |
| Menu | `Block` | One tool's way to deliver a Capability | `implements`, `supports`, `provisioner`, `requires`, `deletion.default`, `source`, `mapping?` | `plugins/*/blocks/` | M1 |
| Menu | `Blueprint` | Several Capabilities wired together | `title`, `kind`, `apiVersion`, `package`, `parts[{id, capability, dependsOn}]`, `visibleTo` | `blueprints/` | M2 |
| Menu | `Workflow` | Ordered tool-neutral steps; each step calls one `task` target | `inputs`, `steps[{id, run, args, needs}]` | `workflows/` | M2 |
| Menu | `Policy` | A rule and how strict it is | `tier`, `appliesTo.{kinds,targets}`, `rule.{engine,ref}`, `effect?` | `policies/`, `plugins/*/policies/`, `custom/policies/` | M1 |
| Box | `Plugin` | The shipping box for one tool | `version`, `lifecycle`, `requiresKernel`, `dependsOn`, `requiresCue?`, `provides`, `permissions` | `plugins/*/plugin.yaml` | M1 |
| Inventory | `Entity` | One thing that exists. Machine-written. | `spec.{kind,target,request,deliveredBy}`, `status.{phase,outputs,lastChanged}` | inventory store | M1 |

Not kinds: a **Request** (a file whose `kind` is a Capability or Blueprint kind), a **Port** (a named job slot), and **`bindings.yaml`** (one config file).

Field shapes that several epics share (frozen in `docs/interfaces.md`):

```yaml
# Source.spec.allow
allow:
  kinds: [TeamSpace, ResourceGroup]          # Capability or Blueprint kinds
  targets: [Target/aks-cp-dev, Target/azure-sandbox-*]   # * patterns allowed
  namespaces: [src-team-payments]            # allowed metadata.namespace of Requests; default [controlNamespace]
  rawManifests: [apps/v1/Deployment, v1/ConfigMap]       # <group>/<version>/<Kind>; core group = v1/<Kind>; [] = off
# Policy.spec.effect (optional; only for deletion rules)
effect:
  deletion: orphan | block                   # makes the Block default stricter, never looser
  approvers: Actor/platform-admins           # one Actor of type team; required when deletion is block (D-ai)
# bindings.yaml blockPreference
blockPreference:
  k8scluster: [azure-aks]                    # Capability name -> ordered Block names
```

### 4.4 Ports and adapters (choice 1: platform tools)

| Port | Job | v1 adapter(s) | How many active | Milestone |
|---|---|---|---|---|
| `git-platform` | Read repos, open PRs, post checks and comments, push | `github` (GitHub Apps) | One | M1 |
| `pipeline-engine` | Run CI | `github-actions` (self-hosted runners); `tekton` compiled target | One per environment | M1 (gh), M2 (tekton) |
| `gitops-actuator` | Sync state to clusters | `argocd` (#2) | One | M1 |
| `composition-engine` | Turn a final manifest into resources | `crossplane` | One | M1 |
| `policy-engine` | Check rules | `cue` (PR time), `kyverno` (admission) | Several | M1 (cue), M2 (kyverno) |
| `inventory-store` | Store records of what exists | `git-files`, `dolt` | One or both | M1 (git-files), M2 (dolt) |
| `telemetry` | Carry live signals out of the cluster | `grafana-stack` (OTel) | One | M2 |
| `identity` | Resolve Actors to users and groups | `dex` (GitHub teams as the source) | One | M2 |
| `secret-store` | Hold secrets by reference | `external-secrets` (Azure Key Vault backend) | One per environment | M1 |
| `workflow-engine` | Long durable workflows | none in v1 (port defined only) | One | M2 (port only) |
| `event-bus` | Events between parts | none in v1 (port defined only) | One | M2 (port only) |
| `agent-runtime` | Run AI agents | any MCP client | Several | M2 |
| `provisioner` | Create real things | `crossplane` providers (kubernetes, azure family), `capi-capz-aso` | Several | M1 (crossplane), M2 (capi-capz-aso) |

```yaml
# custom/bindings.yaml   (example for the live install, repo bhhc-wc/opencp)
ports:
  git-platform:       {default: github}
  pipeline-engine:    {default: github-actions}
  gitops-actuator:    {default: argocd}
  composition-engine: {default: crossplane}
  policy-engine:      {default: [cue]}
  inventory-store:    {default: [git-files]}
  secret-store:       {default: external-secrets}
provisioners:
  enabled: [crossplane]
blockPreference: {}
state:
  mode: separate-repo            # separate-repo | in-repo
  gitPlatform: github
  repo: https://github.com/bhhc-wc/opencp-state-dev   # per environment (D-ag)
  branch: main
  # in-repo mode (M2):
  #   mode: in-repo
  #   path: custom/state/
```

### 4.5 Block choice (choice 2: implementation per Request)

1. Take every Block that `implements` the requested Capability.
2. Keep Blocks whose `supports` matches the Request's Target (for example `cloud: azure`, or `targetType: cluster`).
3. Keep Blocks whose `provisioner` is enabled in `bindings.yaml`.
4. Exactly one left: use it.
5. More than one: use `blockPreference`. Still more than one: the PR fails and lists the candidates.
6. None left: the PR fails and says which condition removed each Block.

---

## 5. Schemas: CUE in, everything else generated

| Format | Job | Hand-written? |
|---|---|---|
| CUE | The one source for every schema and rule | Yes |
| YAML | Catalog entries and Requests | Yes (people or agents) |
| OpenAPI v3 | Shape check, editor autocomplete, tool specs | No, generated |
| Crossplane XRD | Makes a final manifest a real Kubernetes resource | No, generated (structural schema, no `$ref`) |
| Catalog index, docs, tool specs, Argo CD wiring | What people, agents and Argo CD #2 read | No, generated |

| Rule type | Example | Home | Checked |
|---|---|---|---|
| Shape | `size` is small, medium or large | `schema.cue`, exported to OpenAPI and XRD | Editor, CI gate 1, API server |
| Cross-field | TeamSpace `access: admin` needs an `opencp.dev/admin-reason` label | `rules.cue`, not exported | CI gate 2 |
| Context | prod Targets need HA; RG location must be allowed | `Policy` object | CI gate 5, admission (M2) |

Generated output rules: committed in the same PR as the change that caused it (any lane may regenerate `_generated/` with `task catalog:build`; nobody hand-edits it); every file starts with a provenance header and **no timestamp** (YAML: `# GENERATED by <task or Actor> from <source>`; JSON: `"$comment": "GENERATED by ..."`; Markdown: `<!-- GENERATED by ... -->`); `task catalog:check` rebuilds into a temp folder and fails on any difference; core output in `_generated/`, merged customer catalog in `custom/_generated/`.

---

## 6. Capability contracts

All four live under `capabilities/<domain>/<name>/` with `schema.cue`, `rules.cue`, `capability.yaml`. All embed the kernel `#Envelope` and `#RequestSpec`. None imports a tool.

### 6.1 `TeamSpace` (M1) — `tenancy.opencp.dev/v1alpha1`

A team's own space on a cluster: a namespace with a quota and access for the team's group.

CUE definitions are **closed**, so contracts **embed** `#RequestSpec` inside `spec` instead of unifying with `&` (unifying a closed definition with new fields fails with "field not allowed"). TK-0102 proves the exact form.

```cue
#TeamSpace: {
	apiVersion: "tenancy.opencp.dev/v1alpha1"
	kind:       "TeamSpace"
	metadata: #Metadata                      // namespace = the Source's control namespace (D-w)
	spec: {
		#RequestSpec                         // embedded: target, extensions?, resolved?
		team:  #Ref                          // Actor/<team>, type team
		quota: {
			cpu:    *"4" | =~"^[0-9]+m?$"     // Kubernetes quantity
			memory: *"8Gi" | =~"^[0-9]+(Mi|Gi)$"
			pods:   *20 | int & >=1 & <=500
		}
		access: *"edit" | "view" | "admin"   // which ClusterRole the team group gets
		labels?: [string]: string
	}
}
```

- Rules (`rules.cue`, gate 2): `if spec.access == "admin" { spec.labels: "opencp.dev/admin-reason": string & != "" }` (admin access needs a written reason). "No admin on prod" needs the Target, so it is a **Policy** (`teamspace-no-admin-on-prod`), not a rule.
- Namespace safety: the namespace a TeamSpace creates is `metadata.name`, which must start with `<source>-` (the Source name). Enforced Policy `teamspace-namespace-allowed` also denies reserved names (`default`, `kube-*`, `argocd*`, `crossplane-system`, `external-secrets`, `cert-manager`, `opencp-*`, `src-*`, `arc-*`), and the Composition must never adopt an existing namespace (`# VERIFY` provider-kubernetes management policy). Two catalog checks keep the prefix rule safe (Q-42): no Source name may be another Source name plus `-...` (otherwise Source `team` could create `team-payments-x` and step into team-payments' names), and no Source name may make `<source>-...` look like a reserved name (a Source named `kube`, `opencp`, `src`, `arc`, `crossplane`, `external`, `cert`, or starting with `kube-`, `opencp-`, `src-`, `arc-` or `argocd`, is refused). The name stays within 63 characters (`#Name`), so Source names should stay short. Example: Source `team-payments` → TeamSpace `team-payments-dev`.
- Policy `teamspace-quota-ceiling` (enforced): at most 16 CPU / 64Gi / 200 pods per TeamSpace (Q-22).
- Outputs: `namespace`, `quotaName`.
- Block (M1): `plugins/kubernetes-tenancy/blocks/k8s-namespace/`, provisioner `crossplane`, supports `targetType: [cluster]`. Composition creates, through provider-kubernetes `Object`: Namespace `metadata.name`, ResourceQuota, LimitRange, RoleBinding (group from the Actor's `identity.group` → ClusterRole `access`).

### 6.2 `ResourceGroup` (M1) — `cloud.opencp.dev/v1alpha1`

A named container for cloud resources (Azure resource group; other clouds map it to their own grouping).

```cue
#ResourceGroup: {
	apiVersion: "cloud.opencp.dev/v1alpha1"
	kind:       "ResourceGroup"
	metadata: #Metadata
	spec: {
		#RequestSpec
		purpose: string & =~"^[a-z0-9-]{3,40}$"
		tags: {
			applicationname: string & !=""
			businessowner:   string & !=""
			environment:     string & !=""
			...                              // more tags allowed; Policy can require more
		}
		lock: *false | bool                  // delete lock on the group
	}
}
```

- Rules (`rules.cue`, gate 2): `if spec.lock { spec.purpose: !~"^tmp-" }` (a temporary group cannot be delete-locked).
- Outputs: `id`, `name`, `location`.
- Block (M1): `plugins/azure-resource-group/blocks/azure-resource-group/`, provisioner `crossplane`, supports `cloud: [azure]`. Composition creates `ResourceGroup` from `azure.m.upbound.io` (namespaced managed resource) with `location` from the Target's region and name `rg-<name>-<env>`; optional `ManagementLock` when `lock: true`. `# VERIFY: exact apiVersion/kind of the namespaced ResourceGroup on the pinned provider version (Chiru's KI-24 warns about azure.upbound.io vs azure.m.upbound.io)`
- Policies (M1): `rg-location-allowed` (enforced: region must be in an allowed list), `rg-mandatory-tags` (enforced).

### 6.3 `K8sCluster` (M2) — `compute.opencp.dev/v1alpha1`

```cue
#K8sCluster: {
	apiVersion: "compute.opencp.dev/v1alpha1"
	kind:       "K8sCluster"
	metadata:   #Metadata
	spec: {
		#RequestSpec
		version: string
		size:    *"small" | "medium" | "large"
		ha:      *false | bool
		private: *true | bool
	}
}
// rules.cue: if spec.ha { spec.size: "medium" | "large" }
```

- Outputs: `apiEndpoint`, `kubeconfigSecretRef`.
- Field map built from Chiru's `XAKSCluster` XRD as reference only (bucket A contract / B Target or Block defaults / C `extensions`), written to `docs/k8s-cluster-field-map.md`.
- Block (M2): `plugins/azure-aks/blocks/azure-aks/`. Uses Upbound Azure (network, identity) and ASO/CAPZ wrapped by provider-kubernetes `Object`, following the shape of Chiru's POC but written fresh. Size table lives in the Block.

### 6.4 `Database` (M2) — `data.opencp.dev/v1alpha1`

```cue
#Database: {
	apiVersion: "data.opencp.dev/v1alpha1"
	kind:       "Database"
	metadata:   #Metadata
	spec: {
		#RequestSpec
		engine:  "postgres"
		version: *"16" | string
		size:    *"small" | "medium" | "large"
		ha:      *false | bool
	}
}
```

- Outputs: `host`, `port`, `secretRef`.
- Proof rule: adding `Database` must need **no change under `kernel/`**.
- Block (M2): `plugins/azure-postgres/blocks/azure-postgres-flexible/`.

### 6.5 Shared request fields (`#RequestSpec`)

```cue
#RequestSpec: {
	target:      #Ref                         // Target/<name>
	extensions?: {...}                        // escape hatch; reported by Policy
	resolved?:   #Resolved                    // filled by render; a Request that sets it fails gate 1
}
#Resolved: {
	cloud?:   string                          // from Target
	region?:  string
	env:      string
	targetType: "cloud-account" | "cluster" | "on-prem-site"
	block:    string                          // Block name, e.g. "k8s-namespace" (not "Block/k8s-namespace")
	deletion: "delete" | "orphan" | "block"
	owner: {                                  // from spec.team when the contract has one (TeamSpace), else Source.owner
		actor: #Ref                           // Actor/<name>
		group: string                         // the Actor's identity.group (TeamSpace RoleBinding uses it)
	}
}
```

Resource-group placement for M2 contracts (confirmed, Q-18): a `K8sCluster` lands in `rg-<name>-<env>-aks`, a `Database` in `rg-<name>-<env>-pg`, created by their Blocks.

---

## 7. Plugins, Blocks and tool imports

### 7.1 Plugin folder

```
plugins/<tool>/
├── plugin.yaml          # kind: Plugin — the only required file
├── install/             # what Argo CD #1 installs (Helm values, manifests, Application)
├── adapters/            # port implementations
├── blocks/<block>/      # block.yaml, composition/, mapping.cue (typed against imports)
├── policies/            # tool-specific rules
├── observability/       # dashboards, alerts
├── tests/
└── docs/
```

Plugin rules: a plugin only adds; plugins talk only through ports and typed references; every kind a plugin adds is in its own API group; every plugin ships tests written first.

### 7.2 Tool imports (Chiru's work)

Chiru has imported CUE schemas for: Crossplane, Kubernetes, CAPI/CAPZ, ASO, Crossplane providers (kubernetes and Azure family) and Argo CD, and is preparing to release them as OCI artifacts. This moves the **join** early: demo Blocks can be type-checked against real imports.

- Open facts (BL-001): module paths, versions, OCI registry and whether runners and the private cluster can reach it; confirm `ResourceGroup` (`azure.m.upbound.io`) and provider-kubernetes `Object` are included.
- **M1 decision (You, 2026-12-05, Q-27):** vendor a copy into `third_party/cue-imports/` (source commit recorded in `SOURCE.md`). Later `bhhc-wc/plt-git-cue-imports` becomes a public open-source repo under `opencpdev`, released as OCI artifacts, so customer installs fetch import updates with openCP updates (EP-14, M2).
- How a Block uses them in v1: `mapping.cue` + a test that runs `crossplane render` on the Block's Composition and `cue vet`s every composed resource against the imported definitions. A renamed field upstream becomes a red test.
- M2: lock checks (`cue.lock.yaml`: every resolved module locked, digest matches, signature valid, no unused entries) and `requiresCue` subset checks; `custom/cue-deps.yaml` assembled workspace.

### 7.3 Plugin manifest (example)

```yaml
apiVersion: catalog.opencp.dev/v1alpha1
kind: Plugin
metadata: {name: azure-resource-group, version: 0.1.0, owner: Actor/opencp-core}
spec:
  lifecycle: experimental
  requiresKernel: ">=0.1 <1.0"
  dependsOn: [crossplane]
  requiresCue:                     # optional until EP-14 lock checks (M2)
    - {module: "<chiru-module-path>/provider-azure@v0", minVersion: v0.1.0}   # VERIFY BL-001
  provides:
    install: false
    adapters: []
    blocks: [{name: azure-resource-group, implements: Capability/resourcegroup}]
  permissions: {namespaces: ["src-*"], apiGroups: [cloud.opencp.dev]}
```

---

## 8. The Request flow

### 8.1 End to end

```
 1 Actor writes requests/<name>.yaml in an overlay repo, opens a PR
 2 caller workflow -> reusable workflow "opencp-request-pr" on runners (label opencp-pr: gates key only)
 3   task request:validate   gates 1, 2, 3
 4   task request:render --dry-run   gate 4 (+ gate 5 Policy on the result)
 5   adapter github: set-status (check run) + comment-pr (final manifests, or the reason)
 6 human approves, merges
 7 push to main -> reusable workflow "opencp-request-merge" on runners (label opencp-merge), one at a time;
     it re-runs gates 1-3 and 5 on the pushed files before rendering
 8   task request:render   ->  task state:commit   (opencp-state-writer token)
 9 Argo CD #2 syncs rendered/<source>/ into src-<source>   (no webhooks: #2's reconcile interval is lowered, or the merge job asks #2 to refresh)
10 Crossplane composes; provider builds the real thing
11 status writer sees the change, writes inventory/<ns>/<kind>/<name>.yaml (Entity)
```

### 8.2 The five gates (before merge)

| Gate | Question | Fails when | Task |
|---|---|---|---|
| 1 Shape | Does the YAML match `schema.cue`? | wrong type, unknown field, missing field, `resolved` set by hand | `request:validate` |
| 2 CUE rules | Do the fields agree with each other? | a `rules.cue` constraint fails | `request:validate` |
| 3 Source allow-list | May this repo ask for this? | kind, Target or namespace outside `allow` | `request:validate` |
| 4 Dry-run render | Do references resolve, and does exactly one Block match? | unknown Target, no Block, two Blocks with no preference | `request:render --dry-run` |
| 5 Policy | Do org rules pass on the rendered result? | an `enforced` or `default` Policy reports a violation | `request:render --dry-run` |

Every run prints the **gate result** (frozen format, `--json` gives the same data as JSON). One run can report several failures, and optional Policies add report lines without failing:

```yaml
result: fail            # pass | fail  (fail if any item in failures)
failures:
  - gate: 3             # 1..5
    rule: source-allow-targets
    file: requests/team-payments-dev.yaml
    field: spec.target
    reason: "Target/aks-cp-prod is not in Source/team-payments allow.targets [Target/aks-cp-dev]"
reports:                # optional-tier Policy findings; never fail the gate
  - rule: report-extensions
    file: requests/team-payments-dev.yaml
    reason: "uses spec.extensions; this Request is not portable"
```

Policy tiers at gate 5: an `enforced` or `default` Policy violation **fails**; an `optional` Policy only adds a `reports` line. (`default` means the customer may change the Policy's *values* in `custom/overrides/`, not ignore it.)

Exit codes for every task: `0` pass, `1` gate fail (user's fault), `2` tool error (our fault).

### 8.3 The render: six steps

| Step | What it does |
|---|---|
| 1 Read | Load the Request and find its Source (by repo + path). |
| 2 Resolve | Look up every reference: Target, Actor, other objects. |
| 3 Expand | Blueprint kind → run its `#Expand`, get parts in `order`. Capability kind → one part. (Expand is M2; M1 passes Capability kinds straight through.) |
| 4 Pick | Choose exactly one Block per part (section 4.5). |
| 5 Fill | Defaults, Target facts, chosen Block, deletion mode into `spec.resolved`. Parts link to each other by reference, never by value. |
| 6 Write | One final manifest per part into `<state root>/rendered/<source>/<kind>/<name>.yaml` with annotations. `--dry-run` prints and writes nothing. Unchanged bytes → no write. |

Final manifest annotations: `opencp.dev/source`, `opencp.dev/owner`, `opencp.dev/request-repo`, `opencp.dev/request-path`, `opencp.dev/request-commit` (full SHA), `opencp.dev/release`, and on passthrough files `opencp.dev/passthrough: "true"`, plus `# GENERATED by task request:render. Do not edit.`

Render rules: same inputs give the same bytes (sorted keys, no clocks, no random); one writer per state target (GitHub concurrency group `opencp-state` serializes runs **within one repo only**; across overlay repos, `state:commit`'s fetch-rebase-retry on push conflict is what keeps writes safe); one commit per trigger; never reads `inventory/` or runtime state; secrets are references only (secret scan fails the render); no AI inside; locked CUE inputs only (M2 lock checks); the state root is a setting (`--state-root`, from `bindings.yaml`).

### 8.4 What triggers a render

| Event | Re-rendered | Milestone |
|---|---|---|
| Request merged or changed | That Request | M1 |
| Request file deleted | Its manifest is removed after the deletion check | M1 (delete mode), M2 (orphan, block) |
| Release PR merges | Everything (diff shown in the PR first; workflow TK-0717, D-ak) | M2 |
| `custom/` change in `bhhc-wc/opencp` | Everything that references it (diff in PR first; workflow TK-0717, D-ak) | M2 |
| Scheduled drift check finds a difference | Files that differ: alert + PR that restores state | M2 |

The render never starts from a push to the state target. That breaks every loop.

### 8.5 Passthrough (M2)

A raw manifest whose kind is in the Source's `allow.rawManifests` skips steps 3 to 5, still passes gates 3 and 5, and is copied to `rendered/` unchanged with annotations. `report-passthrough` Policy reports it.

### 8.6 Deletion modes

| Mode | Real thing | Default for |
|---|---|---|
| `delete` | Deleted | dev/test Targets; everything in M1 |
| `orphan` | Kept; Entity marked `orphaned` | stateful kinds on prod (M2) |
| `block` | Deletion PR fails unless the named Actor group approved | prod clusters (M2) |

The render never deletes files of more than one Source in one commit. The generated ApplicationSet sets `preserveResourcesOnDeletion: true`, so deleting or renaming it can never cascade-delete every team's resources; deletions only happen by pruning a removed file. `orphan` maps to Crossplane `managementPolicies` without `Delete` in the Composition (M2). `# VERIFY`

---

## 9. The state target

### 9.1 Layout (same in both modes)

```
<state root>/                    # the state repo root (M1), or custom/state/ (M2 in-repo mode)
├── rendered/                    # Argo CD #2 watches ONLY this
│   └── <source>/<kind>/<name>.yaml
└── inventory/                   # status writer only; nobody watches it
    ├── <namespace>/<kind>/<name>.yaml
    └── index/                   # generated lookups: by-owner, by-kind, by-target
```

### 9.2 Commit trace lines

```
render: team-payments/TeamSpace/team-payments-dev

Opencp-Source: team-payments
Opencp-Request-Repo: https://github.com/<org>/opencp-requests-demo
Opencp-Request-Commit: 4f2a9c1d3e5b7a90c1d2e3f4a5b6c7d8e9f0a1b2
Opencp-Release: v0.1.0
Opencp-Trigger: request-merged
```

### 9.3 Modes

| | Separate repo (M1, default) | `custom/state/` in `bhhc-wc/opencp` (M2) |
|---|---|---|
| Writer | `opencp-state-writer` App only | same App; humans blocked by CI check |
| Argo CD | #2 watches `rendered/*` in the state repo | #2 watches `custom/state/rendered/*`; #1 excludes `custom/state/**` |
| Guardrails | branch protection: only the App may push | (1) Argo CD #1 Application excludes `custom/state/`; (2) CI fails any human commit touching `custom/state/**` |

### 9.4 Four kinds of state

| # | Kind | Example | Written by | Home |
|---|---|---|---|---|
| 1 | Intent | `requests/team-payments-dev.yaml` | people and agents, by PR | overlay repos |
| 2 | Desired | final manifest | render (bot) | `rendered/` |
| 3 | Inventory | Entity | status writer (bot) | `inventory/` and/or Dolt |
| 4 | Runtime | metrics, logs, traces, events | running components | Grafana stack via OTel |

One-way rule: information flows 1 → 2 → real world → 3 and 4. Nothing in 3 or 4 is read to decide 1 or 2.

---

## 10. Inventory and signals

### 10.1 Status writer

- A small controller (Python, kopf or a plain watch loop; decided at TK in EP-11) in namespace `opencp-system`.
- Watches XRs of openCP kinds (by API group) for phase, outputs and owner changes.
- Writes Entity files through the `inventory-store` adapter. Debounced (changes in a short window → one commit). Commits touch only `inventory/`.
- On delete: `delete` removes the Entity, `orphan` marks it `orphaned`.
- Credential: `opencp-state-writer` App token (from the ESO-synced key).
- Entity `metadata.owner` comes from the final manifest's `opencp.dev/owner` annotation.
- Commit message: `inventory: <namespace>/<Kind>/<name> <phase>` with trailers `Opencp-Entity: <namespace>/<Kind>/<name>` and `Opencp-Phase: <phase>`; a debounced batch uses `inventory: <n> entities` and one trailer pair per Entity. Index files: `inventory/index/by-owner.yaml`, `by-kind.yaml`, `by-target.yaml`.

```yaml
# inventory/src-team-payments/teamspace/team-payments-dev.yaml
# GENERATED by the status writer. Do not edit.
apiVersion: catalog.opencp.dev/v1alpha1
kind: Entity
metadata: {name: team-payments-dev, namespace: src-team-payments, owner: Actor/team-payments}
spec:
  kind: TeamSpace
  target: Target/aks-cp-dev
  request: {source: Source/team-payments, path: requests/team-payments-dev.yaml, commit: 4f2a9c1d3e5b7a90c1d2e3f4a5b6c7d8e9f0a1b2}
  deliveredBy: Block/k8s-namespace
status:
  phase: ready          # provisioning | ready | failed | deleting | orphaned
  outputs: {namespace: team-payments-dev, quotaName: team-payments-dev-quota}
  lastChanged: "2026-12-01T18:00:00Z"
```

### 10.2 Dolt (M2)

Second `inventory-store` adapter: one row per Entity in table `entities`, one Dolt commit per write. Both adapters can be on at once. "How did this Entity's phase change over time?" is a Dolt history query.

### 10.3 Signals (M2)

OTel collector → Prometheus/Mimir (metrics), Loki (logs, Kubernetes events), Tempo (traces of pipeline/render). Each Capability's plugin ships a dashboard and an alert (for example: XR stuck in `provisioning` for more than N minutes).

---

## 11. Security

### 11.1 GitHub Apps (D-l, D-ab)

| App | Installed on | Permissions | Used by |
|---|---|---|---|
| `opencp-gates` (M1) | `bhhc-wc/opencp`, overlay repos | Checks: write; Pull requests: write; Contents: read; Metadata: read; org Members: read | PR workflow (check runs, comments, `get-approvals`). Key only on PR runners. |
| `opencp-reader` (M1) | `bhhc-wc/opencp`, overlay repos, state repo | Contents: read; Metadata: read; Pull requests: read; org Members: read | Argo CD #1 and #2 repo reads; merge workflow and ops-runner clones (drift, rerender); the merge job's re-check of `block` approvals (reviews, team membership) `# VERIFY` |
| `opencp-state-writer` (M1) | state repo only (and `bhhc-wc/opencp` in M2 in-repo mode) | Contents: write; Metadata: read; Pull requests: write (M2, drift-restore PRs) | merge workflow (render commit), ops workflows (drift-restore and rerender PRs, M2), status writer |
| `opencp-runners` (M1) | org | Self-hosted runners: read/write (org) | actions-runner-controller |
| `opencp-bot` (M2) | `bhhc-wc/opencp` | Contents: write; Pull requests: write; Metadata: read | release-fetch PRs, plugin-vendor PRs |
| `opencp-agent` (M2) | overlay repos | Contents: write; Pull requests: write; Metadata: read | request-author agent PRs (a human approves every PR) |

- Installation tokens live 1 hour and are minted from the App's private key at use time.
- Private keys live only in Azure Key Vault. ESO syncs them into Secrets in `opencp-runners` and `opencp-system`. Never in git, never in GitHub secrets.
- Rotation: add a second key, switch Key Vault, delete the old key. No downtime.
- Branch protection on the state repo `main`: only `opencp-state-writer` may push; no force push; no deletion.
- Argo CD #1 and #2 read repos with `opencp-reader` (Contents: read only). Argo CD never holds a write key.
- Releases of the public product use no App and no company runner: `GITHUB_TOKEN` and keyless signing in `opencpdev/opencp` (D-ah).
- Per openCP environment (D-af): dev and test share one set of these Apps; prod has its own set. Each environment's Key Vault holds the keys of the set it uses.
- If a key is stolen: gates → fake check results (the merge job re-runs every check); reader → read only; state-writer → changes what gets built (never on PR runners, 1-hour tokens, rotated keys); runners → fake runners that can only run openCP's own workflows; bot, agent → PRs that a human must approve. `# VERIFY: Argo CD GitHub App repo credential fields`

### 11.2 Secrets path (D-m)

```
 Azure Key Vault  --(workload identity: id-opencp-eso)-->  ESO ClusterSecretStore "azure-kv"
        |                                                         |
        |                                         ExternalSecret per consumer
        v                                                         v
  github-app keys, repo creds,           Secrets in: opencp-runners (gates key for PR runners;
  Azure ids                                state-writer + reader keys for merge runners; state-writer + reader + bot keys for ops runners (M2); runners key for ARC),
                                         opencp-system (state-writer key),
                                         argocd, argocd-targets (reader key)
```

Rules: final manifests carry secret **references** only. The render's secret scan fails on anything that looks like a secret value.

### 11.3 Identities (workload identity, federated to Kubernetes service accounts)

| Identity | Kubernetes SA | Scope |
|---|---|---|
| `id-opencp-eso` | `external-secrets/external-secrets` | Key Vault secrets get/list |
| `id-opencp-infra` | Crossplane Azure provider (infra ProviderConfig) | platform resource group(s) in `control-plane-pestack` (D-ae) |
| `id-opencp-users` | Crossplane Azure provider (users ProviderConfig) | the team-order sandbox subscription only (D-ae, Q-35). Later: one identity and ProviderConfig per Target (BL-020) |
| (CAPZ/ASO identities) | per Chiru's pattern, written fresh | M2, AKS Block |
| `id-opencp-dns` | `external-dns/external-dns` | the DNS zone(s) it manages (M2) |

### 11.4 Other guards

- One AppProject per Source (namespaces and kinds) — runtime half of gate 3.
- Three runner groups (D-x): `opencp-pr` and `opencp-merge` (M1), each limited to `bhhc-wc/opencp` and the registered overlay repos, and each restricted to its listed workflows on `main` of `bhhc-wc/opencp` (PR group: the reusable PR workflow, plus the ruleset entry workflow and the re-render diff job in M2; merge group: the reusable merge workflow); `opencp-ops` (M2) limited to `bhhc-wc/opencp` and restricted to the scheduled and re-render workflows (drift, rerender after release or `custom/` change, release fetch) on `main` (GitHub Enterprise Cloud supports this, BL-016; a runner group can only run workflows from its own org). Residual risk: a PR author could misuse the gates key to post a fake check on their own PR; required checks are therefore also re-run by the merge workflow before rendering.
- Key-free checks on `bhhc-wc/opencp` PRs (upstream check, state guard) run on GitHub-hosted runners with only `GITHUB_TOKEN`, no App key (D-aj).
- Kyverno admission Policy (M2): an object of an openCP kind must carry `opencp.dev/source`; hand-applied objects are rejected.
- The audit chain: Request commit → PR approvals → render commit → Argo CD sync → provider events → Entity history.

---

## 12. Where things live

### 12.1 Repos

| Repo | Holds | Who writes | Milestone |
|---|---|---|---|
| `opencpdev/opencp` (public; this local repo's `origin`) | The product: kernel, capabilities, plugins (incl. add-on installs), tools, Taskfile, reusable workflows, platform IaC under `platform/`. `custom/` ships empty. | Claude lanes write the changes; you commit, push and open the PR (Q-30) | M0 |
| `bhhc-wc/opencp` (private) | Our company's full copy of the product, plus our real `custom/`: bindings, Actors, Targets, Sources, Policies. Our live install runs from it: Argo CD #1, the catalog and wiring apps, and the reusable request workflows. | You (copy and push by hand during the dev week) | M1 |
| `bhhc-wc/opencp-state-<env>` (demo: `-dev`) | `rendered/`, `inventory/`. One state repo per openCP environment (D-af, D-ag). | `opencp-state-writer` only | M1 |
| `bhhc-wc/opencp-requests-demo` | Requests for the demo team (`requests/`) + the caller workflow | Any Actor, by PR | M1 |
| `bhhc-wc/plt-git-cue-imports` | Chiru's CUE imports. Vendored into `third_party/cue-imports/` for M1. Later public under `opencpdev`, released as OCI artifacts. | Chiru | external |

- "The openCP repo" in this PRD means the product code. Our live install reads it from `bhhc-wc/opencp`.
- Always write the org in front of `opencp`, so the two copies are never mixed up.
- Real `custom/` values never go to `opencpdev/opencp`. You copy and push by hand, with care (D-u, Q-24).
- Planning files (`prompts.md`, `build-docs/`, `CLAUDE.md`, `.claude/`) are pushed to a working branch of `opencpdev/opencp`. Before you merge to public `main`, you delete or ignore them. They hold no secrets, so their presence on working branches is accepted (Q-31).
- New repos and Apps in `bhhc-wc` (GitHub Enterprise Cloud) go through the git-governance repo.
- `docs/decisions.md` is product documentation: it names no company values (no `bhhc`, no subscription names) and uses placeholders such as `<org>`. Our install's real facts (org, repos, subscriptions, regions, groups, teams) live in the planning file `build-docs/install-facts.md` until `bhhc-wc/opencp` exists, then in its `custom/` (D-u).

### 12.2 The openCP repo layout

```
opencp/
├── CLAUDE.md  prompts.md  Taskfile.yml  .tool-versions
├── cue.mod/module.cue            # module opencp.dev/core@v0
├── cue.lock.yaml                 # M2 lock checks
├── .claude/                      # hooks/, commands/, tools/docs.py (check, sync, card, show, set)
├── build-docs/                   # PRD, prd-tasks/, tracker, backlogs
├── docs/                         # decisions.md, interfaces.md, spikes.md, field maps, runbooks
├── kernel/
│   ├── schema/                   # envelope, refs, 11 kinds          (lane A)
│   ├── ports/                    # port definitions, bindings schema (lane A)
│   └── tools/                    # Python: catalog, request, state, inventory, workflow,
│                                 #   plugin, release, layers, lock    (lane B)
├── capabilities/{tenancy,cloud,compute,data}/<name>/   (lane A)
├── plugins/<tool>/               # blocks (A), adapters (B), install/ (U)
├── blueprints/  workflows/  policies/  defaults/  agents/  interfaces/   (lane A)
├── platform/
│   ├── terraform/                # Layer 0 (U) — only if your existing Terraform CLI repo lacks a piece (BL-015)
│   ├── bootstrap/                # Task seed for Argo CD #1 (U)
│   └── Taskfile.yml              # platform:* targets, included by the root Taskfile (U)
├── runtime/                      # Argo CD #1 root app-of-apps; runtime/apps/ one Application per add-on (U)
├── third_party/cue-imports/      # vendored copy of Chiru's imports for M1 (Q-27) (S, B)
├── releases/                     # release manifest (B, M2)
├── _generated/                   # committed, never hand-edited (B)
├── custom/                       # ships EMPTY (README only)
├── .github/workflows/            # CI + reusable request workflows (B)
├── images/runner/                # runner tools image Dockerfile (B)
└── tests/
    ├── fixtures/{kernel,requests,custom,plugins}/
    ├── golden/
    ├── bats/
    └── e2e/                      # live checks (U)
```

### 12.3 Lane ownership (who may touch what)

| Lane | Owner | Owns |
|---|---|---|
| S | You + Claude, one session | `docs/` (decisions, interfaces, open-verify, READMEs), root skeleton files (`Taskfile.yml`, `.tool-versions`, `cue.mod/` at M0), `tests/fixtures/custom/`, the M0 seed files in `tests/fixtures/requests/` (flow fixtures, TK-0027) and `tests/fixtures/plugins/` (TK-0029), `tests/golden/interfaces/`, `tests/bats/skeleton/`, `build-docs/`, `.claude/`, `.github/workflows/ci.yml` (M0) |
| A Model | Claude session A (worktree `../opencp-lane-a`) | `kernel/schema/`, `kernel/ports/`, `capabilities/`, `blueprints/`, `workflows/`, `policies/`, `defaults/`, `agents/`, `interfaces/`, `plugins/*/blocks/`, `plugins/*/policies/`, `plugin.yaml` of plugins that ship Blocks, `tests/fixtures/{kernel,requests,policies,blueprints}/`, `tests/golden/blueprints/`, `tests/bats/{kernel,contracts,policies,blocks}/` |
| B Build+Flow | Claude session B (worktree `../opencp-lane-b`) | `kernel/tools/` (incl. `kernel/tools/tests/`: pytest, bats, goldens, fixtures), `_generated/`, `releases/`, `plugins/*/adapters/`, `plugins/github/templates/`, `.github/workflows/` (after M0), `images/`, `tests/golden/{render,xrd,openapi,index,argocd}/`, `cue.mod/` + `cue.lock.yaml` after M0, `third_party/` |
| U Platform | You | `platform/`, `runtime/`, `plugins/*/install/`, `plugin.yaml` of install-only plugins, `plugins/*/observability/`, `tests/e2e/` (incl. demo runbook), `docs/spikes.md`, the Azure subscription, GitHub org settings, Apps, Key Vault, the repos `opencp-state`, `bhhc-wc/opencp`, `opencp-requests-demo` |

Shared-file rules:
- `Taskfile.yml` (lane S skeleton): a lane may fill in the body of the targets it owns (a one-line change per target); `platform:*` and `e2e:*` live in `platform/Taskfile.yml` and `tests/e2e/Taskfile.yml`, included from the root.
- `tests/bats/<area>/` belongs to the lane that owns that area (table above); files directly in `tests/bats/` belong to lane S.
- `_generated/`: any lane regenerates it with `task catalog:build` in the PR that caused the change; nobody edits it by hand.
- `docs/decisions.md`: any task writes the answers to its own `# VERIFY` items there, in its own PR.

Only lane U changes the cluster, Azure or GitHub org settings.

---

## 13. Engineering rules

### 13.1 TDD (mandatory, D-q)

Every task follows RED → GREEN → REFACTOR:

1. **RED** — write the test(s) first. Run them. They **must fail**, and fail for the expected reason. Record the command and the failure line.
2. **GREEN** — write the smallest code that makes them pass. Run them. They **must pass**. Record the command and the pass line.
3. **REFACTOR** — clean up with tests green. Golden files change only on purpose (and the diff is reviewed).

Test kinds:
- CUE schemas/rules: valid and invalid YAML fixtures; each invalid fixture is named for the rule it breaks (`ha-on-small.yaml`).
- Python tools: `pytest` unit tests + golden files; bats tests for `task` targets.
- Generated output: golden files byte for byte; build twice = identical.
- Compositions: `crossplane render` golden output + `cue vet` against imports.
- Cluster and Azure (lane U): a check script written first (`tests/e2e/*.sh` or bats with `kubectl`/`az`) that fails before the change and passes after. Infra is not exempt from TDD.
- Workflows: `actionlint` + a dry run with recorded inputs where possible; live proof by a PR.

### 13.2 Other rules

- Offline tests need no cluster and no network.
- Same input, same bytes: sorted keys, no timestamps in generated files.
- No tool imports under `kernel/`, `capabilities/`, `blueprints/`, `policies/` (layer check).
- One small PR per task. Merge only when `task test`, `task lint:layers`, `task catalog:check` and `task docs:check` are green.
- Build against `docs/interfaces.md` and `tests/golden/`, never against another lane's unfinished code.
- `# VERIFY:` marks anything not yet proven; the task that proves it writes the answer in `docs/decisions.md`.
- Azure resources made by tests are tagged `opencp-e2e=true`; `task e2e:cleanup` removes them.

### 13.3 Frozen interfaces (TK in EP-00; changing one needs a PR both lanes rebase on)

1. Folder layout (12.2). 2. Every `task` name, its arguments, and exit codes. 3. Gate result format (8.2). 4. Catalog index format. 5. Final manifest format and annotations (8.3). 6. State target layout and commit trace lines (9). 7. Entity format (10.1). 8. Policy `#Check`, Blueprint `#Expand`, git-platform adapter commands. 9. Reusable workflow inputs/outputs and runner label.

```cue
// kernel/schema/interfaces.cue (#Check written by TK-0301, #Expand by TK-1304)
// `in` is a CUE keyword, so the input field is named `input`.
#Check: {                      // a Policy rule file (engine: cue); gate fails if violations non-empty
	input: {manifest: _, target: _, source: _}
	violations: [...string]
}
#Expand: {                     // a Blueprint: its own input in, Capability Requests out
	input: _
	out:   [ID=string]: _
	order: [...string]
}
```

```
git-platform adapter commands (github): comment-pr  set-status  open-pr  get-approvals  push  pr-for-commit  credential
(`pr-for-commit` finds the merged PR of a commit, for `block` approvals; `credential` is a git credential helper so clones never print a token.)
Runner labels: `opencp-pr-<env>` (PR workflow), `opencp-merge-<env>` (merge workflow) and `opencp-ops-<env>` (scheduled and re-render jobs, M2); `<env>` is a reusable-workflow input (D-ag); the demo uses `-dev`.
```

### 13.4 Taskfile targets (names frozen in EP-00)

`test`, `lint:layers`, `catalog:build`, `catalog:check`, `request:validate`, `request:render`, `state:commit`, `state:rerender`, `state:drift`, `inventory:write`, `workflow:compile`, `plugin:pack`, `plugin:vendor`, `lock:check`, `release:build`, `release:verify`, `release:fetch`, `upstream:check`, `docs:check`, `docs:sync`, `docs:card`, `git:comment-pr`, `git:set-status`, `git:open-pr`, `git:get-approvals`, `git:push` (each calls the bound `git-platform` adapter, so Workflow steps can reach it through `task`), `platform:infra:plan`, `platform:infra:apply`, `platform:seed`, `e2e:teamspace`, `e2e:resourcegroup`, `e2e:full`, `e2e:cleanup`.

Every target takes `CUSTOM` (custom folder) and, where relevant, `STATE_ROOT` as parameters.

---

## 14. Work plan

### 14.1 Lanes and the critical path to the demo

```
 Mon 12-07        Tue 12-08                 Wed 12-09                  Thu 12-10                Fri 12-11 09:00
 ---------        ---------                 ---------                  ---------                ---------------
 M0 START (S)
 EP-00, EP-18
     |
     +--> Lane A: EP-01 kernel --> EP-02 TeamSpace, RG --> EP-03 demo Policies --> EP-10 demo Blocks (offline)
     |
     +--> Lane B: EP-04 catalog build --> EP-05 gates --> EP-06 render --> EP-07 state + wiring --> EP-08 workflows
     |                                                                         EP-11 status writer
     |
     +--> Lane U: EP-09 Terraform + seed --> Argo CD #1 waves 0-2 --> Apps + ESO + runners --> EP-17 live runs
                                                                                               TeamSpace, then RG
                                                                                               rehearsal + fallback
 M2 (12-11 .. 12-21): all remaining M2 stories in every epic, then EP-17 v1 full e2e.
```

- **Critical path for M1:** EP-09 (cluster + Argo CD #1 + ESO + runners + Argo CD #2) and EP-08 (workflows + Apps). Start lane U on day 1, not after the code.
- **Join with Chiru's imports:** as soon as BL-001 is answered; fallback in 7.2.
- **Cut line safety:** if M1 slips, ResourceGroup moves to the first hour of M2, never out of v1.

### 14.2 How Claude lanes work a task

1. `/start TK-xxxx` → read the task block, its tracker row and linked backlog items; set status `In progress`.
2. Resolve the task's `# VERIFY` items first (real command; write the answer in `docs/decisions.md`).
3. RED: write tests, run, record failure. GREEN: implement, run, record pass. REFACTOR.
4. Leave the change uncommitted: you review, commit, push and open the PR (Q-30; Claude never commits). Report each "Done when" item as pass/fail.
5. `/done TK-xxxx` → runs the done checks, records RED+GREEN evidence, sets status `In review` (you set `Done` after merge, or Claude after you merge).

---

## 15. The 15 results of the earlier plan (nothing removed)

| # | Result | M1 (demo) part | M2 (v1) part | Stories |
|---|---|---|---|---|
| R1 | Kernel: envelope, refs, all 11 kinds, ports, bindings schema | envelope, refs, 8 kinds, ports, bindings | Persona, Blueprint, Workflow kinds | ST-01-* |
| R2 | Contracts | `TeamSpace`, `ResourceGroup` | `K8sCluster`, `Database` | ST-02-* |
| R3 | Catalog build: OpenAPI, XRDs, index, docs, tool specs, drift, layer check | validate, refs, OpenAPI, XRD, index, drift, layer | docs, tool specs, merged customer catalog, tiers, provenance | ST-04-* |
| R4 | Gates 1–5: validate and render | all five | — | ST-05-* |
| R5 | Blueprint expansion, passthrough, all three deletion modes | `delete` mode | Blueprint, passthrough, `orphan`, `block` | ST-06-03..05, ST-13-02 |
| R6 | Real Blocks from Requests to Azure | TeamSpace Block, ResourceGroup Block | AKS Block, Postgres Block | ST-10-* |
| R7 | State target in both modes, Argo CD wiring from Sources | separate repo, wiring for Argo CD #2 | `custom/state/` mode + guardrails, rerender, drift | ST-07-* |
| R8 | Automation: PR check + comment, bot commit to state | GitHub Actions on self-hosted runners, Apps | workflow compiler (github-actions, tekton), org required workflow, Verified commits | ST-08-* |
| R9 | Status writer (git) and Dolt adapter | git-files | Dolt | ST-11-* |
| R10 | Signals: OTel to Grafana, dashboard, alert | — | all | ST-12-* |
| R11 | Release pipeline: manifest, checksum, auto-fetch PR with re-check and render diff | — | all | ST-15-* |
| R12 | OCI plugin packaging: pack, sign, lock, vendor by bot PR | — | all | ST-14-04 |
| R13 | Agents: request-author agent Actor and a small MCP server | — | all | ST-16-* |
| R14 | Lock and `requiresCue` checks (dummy module) | — | all | ST-14-02, ST-14-03 |
| R15 | The join step with the imports | vendored copy of Chiru's imports (Q-27) + demo mappings | OCI pinning under lock checks | ST-14-01, ST-10-06 |

Also: D-d (workload-cluster add-ons through the catalog) is delivered by FT-10-07 in M2. Plus new v1 scope not in the earlier plan: EP-09 (control-plane platform), D-l Apps, D-m ESO, EP-18 (docs tooling).

---

## 16. Work breakdown index

Task IDs are flat, 4 digits, and each epic owns a range: EP-00 → `TK-0001..0099`, EP-01 → `TK-0101..0199`, … EP-18 → `TK-1801..1899`. A task's full block lives in `build-docs/prd-tasks/<epic file>`. Dependencies across epics point at **story IDs** (`ST-…`), or at one task ID (`TK-…`) when only that task is needed (this avoids false loops between epics). A story dependency is met when all its tasks are Done. `docs.py check` rejects any dependency loop.

### 16.1 Milestones

| ID | Name | Deadline |
|---|---|---|
| M0 | Start | 2026-12-07 |
| M1 | Demo | 2026-12-11 09:00 |
| M2 | v1 | 2026-12-21 |

### 16.2 Epics

| Epic | Title | Lane | Milestones | Task file |
|---|---|---|---|---|
| EP-00 | Foundation and start (choices, skeleton, spikes, frozen interfaces) | S, U | M0 | `prd-tasks/EP-00-foundation.md` |
| EP-01 | Kernel model (envelope, 11 kinds, ports, bindings) | A | M1, M2 | `prd-tasks/EP-01-kernel.md` |
| EP-02 | Capability contracts | A, U | M1, M2 | `prd-tasks/EP-02-contracts.md` |
| EP-03 | Policies (global rules, runtime admission) | A, U | M1, M2 | `prd-tasks/EP-03-policies.md` |
| EP-04 | Catalog build | B | M1, M2 | `prd-tasks/EP-04-catalog-build.md` |
| EP-05 | Request validation and gates | B | M1 | `prd-tasks/EP-05-gates.md` |
| EP-06 | Render engine | B | M1, M2 | `prd-tasks/EP-06-render.md` |
| EP-07 | State target and GitOps wiring | B, U | M1, M2 | `prd-tasks/EP-07-state.md` |
| EP-08 | GitHub automation (Apps, adapter, workflows, runners image) | B, U | M1, M2 | `prd-tasks/EP-08-github-automation.md` |
| EP-09 | Control-plane platform (Layer 0, Argo CD #1, add-ons, Argo CD #2) | U | M1, M2 | `prd-tasks/EP-09-platform.md` |
| EP-10 | Blocks and Compositions | A, U | M1, M2 | `prd-tasks/EP-10-blocks.md` |
| EP-11 | Inventory (status writer, git-files, Dolt) | B, U | M1, M2 | `prd-tasks/EP-11-inventory.md` |
| EP-12 | Observability signals | U, B | M2 | `prd-tasks/EP-12-observability.md` |
| EP-13 | Blueprints, Workflows, Personas | A | M2 | `prd-tasks/EP-13-blueprints-workflows.md` |
| EP-14 | Imports join, lock checks, plugin packaging | B, S | M1, M2 | `prd-tasks/EP-14-imports-plugins.md` |
| EP-15 | Release pipeline | B | M2 | `prd-tasks/EP-15-release.md` |
| EP-16 | Agents and MCP | A | M2 | `prd-tasks/EP-16-agents-mcp.md` |
| EP-17 | Acceptance: live runs, demo, v1 end-to-end | U, all | M1, M2 | `prd-tasks/EP-17-acceptance.md` |
| EP-18 | Dev workflow and docs tooling (hooks, checks, commands) | S | M0 | `prd-tasks/EP-18-docs-tooling.md` |

### 16.3 Features and stories

Format: `ST-EE-FF-NN` = story NN of feature FF of epic EE. "MS" = milestone.

**EP-00 Foundation and start**

| Feature | Story | MS | Lane | Story (outcome) |
|---|---|---|---|---|
| FT-00-01 Choices | ST-00-01-01 | M0 | S | Decisions D-s..D-ak confirmed and written to `docs/decisions.md` (domain, groups, toolchain versions, registry, Azure scope, repo names). |
| | ST-00-01-02 | M0 | S | Chiru's import facts captured (module paths, versions, registry, reachability, kinds included), or the fallback chosen (BL-001). |
| FT-00-02 Skeleton | ST-00-02-01 | M0 | S | Repo layout, `cue.mod`, `.tool-versions`, `custom/README.md` exist and a fresh clone runs `task --list`. |
| | ST-00-02-02 | M0 | S | Taskfile has every frozen target name; `task test` runs bats + pytest; stubs exit 2 "not implemented". |
| | ST-00-02-03 | M0 | S | GitHub CI runs `task test`, `lint:layers`, `catalog:check`, `docs:check` on every PR, calling only `task`. |
| | ST-00-02-04 | M0 | S | Worktrees and branches for lanes A and B exist; each session knows its lane. |
| FT-00-03 Spikes | ST-00-03-01 | M0 | S | Offline CUE spikes answered: vet flags, OpenAPI export, defaults export, local registry + digest. |
| | ST-00-03-02 | M0 | U | Cluster spikes answered: XRD accepted by server dry-run, `crossplane render` offline, ApplicationSet reads a GitHub repo, provider kinds confirmed, and a namespaced provider-kubernetes `Object` can create a cluster-scoped Namespace plus objects in it. |
| FT-00-04 Frozen interfaces | ST-00-04-01 | M0 | S | `docs/interfaces.md` merged with all 9 frozen items. |
| | ST-00-04-02 | M0 | S | Golden fixtures and the sample custom folder (`tests/fixtures/custom/`) exist and are what lanes build against. |

**EP-01 Kernel model**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-01-01 Envelope | ST-01-01-01 | M1 | A | `#Name`, `#Ref`, `#RefPattern`, `#Metadata`, `#Envelope`, `#RequestSpec`, `#Resolved` validate good and reject bad fixtures. |
| FT-01-02 Kinds | ST-01-02-01 | M1 | A | `Actor`, `Target`, `Source` schemas with fixtures (Source has `controlNamespace` and `allow` incl. `rawManifests`). |
| | ST-01-02-02 | M1 | A | `Capability`, `Block`, `Policy` schemas with fixtures. |
| | ST-01-02-03 | M1 | A | `Plugin`, `Entity` schemas with fixtures. |
| | ST-01-02-04 | M2 | A | `Persona`, `Blueprint`, `Workflow` schemas with fixtures (Workflow steps may only call a `task`). |
| | ST-01-02-05 | M1 | A | Every kind rejects unknown fields; every example object in this PRD passes unchanged. |
| FT-01-03 Ports and bindings | ST-01-03-01 | M1 | A | 13 port definitions with job and adapter cardinality. |
| | ST-01-03-02 | M1 | A | `#Bindings` schema incl. the `state` block for both modes; bad bindings fail. |

**EP-02 Capability contracts**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-02-01 TeamSpace | ST-02-01-01 | M1 | A | `TeamSpace` contract (schema, rules, capability.yaml) with valid/invalid Requests. |
| FT-02-02 ResourceGroup | ST-02-02-01 | M1 | A | `ResourceGroup` contract with valid/invalid Requests. |
| FT-02-03 K8sCluster | ST-02-03-01 | M2 | A, you | Field map from Chiru's XRD (reference only) in `docs/k8s-cluster-field-map.md`. |
| | ST-02-03-02 | M2 | A | `K8sCluster` contract with valid/invalid Requests. |
| FT-02-04 Database | ST-02-04-01 | M2 | A | `Database` contract; no file under `kernel/` changed. |

**EP-03 Policies**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-03-01 Global policies | ST-03-01-01 | M1 | A | `#Check` interface + demo Policies: `rg-location-allowed`, `rg-mandatory-tags`, `teamspace-quota-ceiling`, `teamspace-no-admin-on-prod`, `teamspace-namespace-allowed` (enforced), `report-extensions` (optional). |
| | ST-03-01-02 | M2 | A | v1 Policies: `prod-clusters-must-be-ha`, `deletion-protection-prod` (block), `stateful-prod-orphans` (orphan), `report-passthrough`. |
| FT-03-02 Runtime admission | ST-03-02-01 | M2 | A | Kyverno policy "openCP kinds must carry `opencp.dev/source`", tested offline with the Kyverno CLI. |
| | ST-03-02-02 | M2 | U | Kyverno policy applied; hand-applied XR rejected, rendered XR accepted. |

**EP-04 Catalog build**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-04-01 Validate | ST-04-01-01 | M1 | B | `catalog:build` finds every catalog YAML (repo + CUSTOM), validates each against its kind, and fails on broken references naming file and field. |
| FT-04-02 OpenAPI and XRD | ST-04-02-01 | M1 | B | OpenAPI exported from `schema.cue` only, per Capability. |
| | ST-04-02-02 | M1 | B, U | Structural XRDs generated (inline refs, merged allOf, defaults, status from outputs); server dry-run accepts them. |
| FT-04-03 Index | ST-04-03-01 | M1 | B | `_generated/catalog-index.yaml` in the frozen format. |
| FT-04-04 Checks | ST-04-04-01 | M1 | B | `catalog:check` drift check fails on stale generated files. |
| | ST-04-04-02 | M1 | B | `lint:layers` fails when a contract/kernel/global policy imports a non-core module. |
| FT-04-05 Docs and tool specs | ST-04-05-01 | M2 | B | Capability docs and Persona pages generated. |
| | ST-04-05-02 | M2 | B | Agent tool specs (JSON Schema per Capability) generated. |
| FT-04-06 Customer catalog | ST-04-06-01 | M2 | B | Merged catalog (core + custom + vendor) into `custom/_generated/`; tiers enforced (no weakening `enforced`). |
| FT-04-07 Provenance | ST-04-07-01 | M2 | B | Generated files without a provenance header fail the build. |

**EP-05 Request validation and gates**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-05-01 Gates 1–3 | ST-05-01-01 | M1 | B | Gate 1 (shape, `resolved` forbidden) and gate 2 (rules) with a fixture table. |
| | ST-05-01-02 | M1 | B | Gate 3 Source allow-list (kinds, targets, namespaces, patterns). |
| FT-05-02 Gate 4 | ST-05-02-01 | M1 | B | `request:render --dry-run` as gate 4: unknown refs and Block-choice failures reported. |
| FT-05-03 Gate 5 | ST-05-03-01 | M1 | B | Policy gate: matching Policies run `#Check`; enforced fails, optional reports. |
| FT-05-04 Results | ST-05-04-01 | M1 | B | Frozen gate result (`--json`) + one-line human message + exit codes 0/1/2. |

**EP-06 Render engine**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-06-01 Six steps | ST-06-01-01 | M1 | B | Read, resolve, fill, write for Capability kinds; golden output; twice = same bytes; `--dry-run`; `--state-root`. |
| FT-06-02 Block choice | ST-06-02-01 | M1 | B | Six-line Block selection rule with the four cases (one, none, two+preference, two without). |
| FT-06-03 Blueprint expansion | ST-06-03-01 | M2 | B | Blueprint Request → several final manifests in order, same trace. |
| FT-06-04 Passthrough | ST-06-04-01 | M2 | B | Raw manifests allowed per Source/kind; gates 3 and 5 still apply. |
| FT-06-05 Deletion | ST-06-05-01 | M1 | B | Removed Request → manifest removed (`delete`); never more than one Source per commit. |
| | ST-06-05-02 | M2 | B | `orphan` and `block` modes, Policy makes stricter, approvals via `get-approvals`. |

**EP-07 State target and GitOps wiring**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-07-01 Commit | ST-07-01-01 | M1 | B | `state:commit`: one commit per trigger with trace lines, no change → no commit, push-conflict retry. |
| FT-07-02 Secret scan | ST-07-02-01 | M1 | B | Render fails on secret-looking values in final manifests. |
| FT-07-03 Argo CD #2 wiring | ST-07-03-01 | M1 | B, U | AppProject per Source + ApplicationSet + `src-<source>` Namespace generated from Sources; server dry-run accepts them. |
| FT-07-04 Rerender and drift | ST-07-04-01 | M2 | B | `state:rerender` (diff, `--write` opens a PR) and `state:drift` (exit 1 on difference); scheduled drift workflow. |
| FT-07-05 In-repo mode | ST-07-05-01 | M2 | B, U | `custom/state/` mode with both guardrails (incl. Argo CD #1 excluding `custom/state/**`); same bytes as separate-repo mode. |

**EP-08 GitHub automation**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-08-01 Apps | ST-08-01-01 | M1 | U | Repos `bhhc-wc/opencp`, `bhhc-wc/opencp-state-dev`, `bhhc-wc/opencp-requests-demo` exist; `opencp-gates`, `opencp-reader` and `opencp-state-writer` Apps created with least privilege, installed, keys in Key Vault; state repo branch protection on. |
| | ST-08-01-02 | M2 | U | The M2 Apps `opencp-bot` (release-fetch and plugin-vendor PRs) and `opencp-agent` (request-author agent PRs) are created with least privilege, installed, keys in Key Vault (D-ab, BL-026). |
| FT-08-02 Adapter | ST-08-02-01 | M1 | B | `plugins/github/adapters/git-platform` with the frozen commands (PRD 13.3), App-token based, tested offline with recorded HTTP. |
| FT-08-03 Runner image | ST-08-03-01 | M1 | B, U | Runner tools image (cue, task, python, kubectl, yq, jq, gh, crossplane CLI, bats) built, pushed to ACR, used by every runner scale set (`opencp-pr`, `opencp-merge`; `opencp-ops` in M2). |
| FT-08-04 PR workflow | ST-08-04-01 | M1 | B | Reusable `opencp-request-pr` workflow: validate + dry-run render → check run + PR comment. |
| FT-08-05 Merge workflow | ST-08-05-01 | M1 | B | Reusable `opencp-request-merge` workflow: render + state commit, serialized; caller workflow template for overlay repos. |
| FT-08-06 Workflow compiler | ST-08-06-01 | M2 | B | `workflow:compile` emits github-actions and tekton files from Workflow objects; non-`task` steps rejected. |
| FT-08-07 Hardening | ST-08-07-01 | M2 | B, U | Render commits via the GitHub API (Verified); Argo CD #2 verifies, or the gap is documented. |
| | ST-08-07-02 | M2 | U, B | Org required workflow (ruleset) for the PR side, so no team can skip openCP's checks (Q-32); it also fails any PR that deletes or edits the caller file, which keeps the merge side (Q-41). |

**EP-09 Control-plane platform**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-09-01 Layer 0 | ST-09-01-01 | M1 | U | Terraform builds the private AKS cluster (Cilium dataplane, workload identity, OIDC issuer), Key Vault, ACR, identities; `platform:infra:apply` is repeatable. |
| | ST-09-01-02 | M1 | U | Operator access to the private cluster documented and scripted (`az aks command invoke` or jump host). |
| FT-09-02 Seed | ST-09-02-01 | M1 | U | `task platform:seed` installs Argo CD #1 and the root app-of-apps pointing at `runtime/`. |
| FT-09-03 Argo CD #1 waves 0–2 | ST-09-03-01 | M1 | U | Wave 0: cert-manager, ESO + `ClusterSecretStore azure-kv` healthy; a test ExternalSecret syncs. |
| | ST-09-03-02 | M1 | U | Wave 1: Crossplane, provider-kubernetes, Azure provider family, function-go-templating, ProviderConfigs (infra/users) healthy. |
| | ST-09-03-03 | M1 | U | Wave 2: `opencp-runners` App, ARC + the two runner scale sets (`opencp-pr`, `opencp-merge`) registered to GitHub; Argo CD #2 in `argocd-targets`; opencp wiring app syncing generated objects. |
| | ST-09-03-04 | M1 | U | Wave 2: opencp catalog app syncs the generated XRDs and the Block Compositions from the openCP repo, so no Block is applied by hand. |
| FT-09-04 Duty separation | ST-09-04-01 | M1 | U | Namespaces, RBAC, identities and AppProjects per section 3.3; negative tests prove a user ProviderConfig cannot touch infra. |
| FT-09-05 Remaining add-ons | ST-09-05-01 | M2 | U | Observability add-ons (prometheus, grafana, loki, tempo, mimir, otel) + dolt installed healthy. |
| | ST-09-05-02 | M2 | U | Network/security add-ons (traefik, dex, paralus, linkerd, falco, kubearmor, kubescape, external-dns) installed healthy. |
| | ST-09-05-03 | M2 | U | Ops add-ons (keda, longhorn, rustfs, descheduler, tekton, kyverno policies sync) installed healthy; the `opencp-ops-<env>` runner group for scheduled jobs (TK-0940, D-x). |
| | ST-09-05-04 | M2 | U | CAPI, CAPZ and ASO installed with their own workload identities, ready for the AKS Block. |
| FT-09-06 Cost and cleanup | ST-09-06-01 | M1 | U | Tagging, budget alert, `task e2e:cleanup`; cleanup runs clean. |
| FT-09-07 Reminder-Tasks (inputs only you can bring) | ST-09-07-01 | M1 | U | The demo inputs only you can bring are in place: Terraform repo results mapped to Layer 0 (RT-01), read access to Chiru's imports (RT-02), the sandbox subscription name and region (RT-03), the onboarding Entra group and its role assignment (RT-04). |
| | ST-09-07-02 | M2 | U | The `block` approver team `bhhc-wc/opencp-platform-admins` exists with at least 2 members (RT-05). |

**EP-10 Blocks and Compositions**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-10-01 TeamSpace Block | ST-10-01-01 | M1 | A | Plugin `kubernetes-tenancy`, Block `k8s-namespace`, Composition (provider-kubernetes Objects); `crossplane render` golden. |
| | ST-10-01-02 | M1 | U | XRD + Composition live; a hand-applied rendered TeamSpace builds namespace, quota, limit range, rolebinding; delete removes them. |
| FT-10-02 ResourceGroup Block | ST-10-02-01 | M1 | A | Plugin `azure-resource-group`, Block `azure-resource-group`, Composition (Upbound namespaced ResourceGroup, optional lock); render golden. |
| | ST-10-02-02 | M1 | U | Live: a hand-applied rendered ResourceGroup creates the Azure RG with tags; delete removes it. |
| FT-10-03 AKS Block | ST-10-03-01 | M2 | A | Plugin `azure-aks`, Block `azure-aks`, Composition written fresh (Chiru's shape as reference); render golden. |
| | ST-10-03-02 | M2 | U | Live: a `K8sCluster` builds a private AKS cluster; delete removes it. |
| FT-10-04 Postgres Block | ST-10-04-01 | M2 | A | Plugin `azure-postgres`, Block `azure-postgres-flexible`; render golden; outputs host/port/secretRef. |
| | ST-10-04-02 | M2 | U | Live: a `Database` creates a reachable server; secret reference resolves. |
| FT-10-05 Deletion in Compositions | ST-10-05-01 | M2 | A, U | `orphan` → managementPolicies without Delete; proven live on dev. |
| FT-10-06 Typed mappings | ST-10-06-01 | M1 | A | `mapping.cue` + test: every composed resource of the demo Blocks passes `cue vet` against Chiru's imports (or the fallback copy). |
| FT-10-07 Workload-cluster add-ons (D-d) | ST-10-07-01 | M2 | A | `ClusterAddons` contract (`compute.opencp.dev`) and Block: a Request lists add-ons for a `K8sCluster`; the Block creates Argo CD #2 Applications targeting that cluster. |
| | ST-10-07-02 | M2 | U | New AKS clusters are registered with Argo CD #2 (cluster Secret from the Block's connection secret via ESO or Crossplane), including reaching the private API server. |

**EP-11 Inventory**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-11-01 Status writer | ST-11-01-01 | M1 | B | Status writer core + `git-files` adapter, tested offline with recorded events (debounce, phase change, delete). |
| | ST-11-01-02 | M1 | U | Deployed in `opencp-system` with the state-writer key; demo XRs produce Entity files. |
| FT-11-02 Dolt | ST-11-02-01 | M2 | B | `dolt` adapter (one row per Entity, one Dolt commit per write), tested against a local Dolt. |
| | ST-11-02-02 | M2 | U | Both adapters on live; Dolt history shows phase changes. |

**EP-12 Observability**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-12-01 Pipeline | ST-12-01-01 | M2 | U | OTel collector ships Kubernetes events and XR status to Loki/Prometheus(Mimir); render/pipeline traces to Tempo. |
| | ST-12-01-02 | M2 | B | The render, gates and state commit emit OTel spans (OTLP, off when no endpoint is set) so their traces reach Tempo. |
| FT-12-02 Dashboards and alerts | ST-12-02-01 | M2 | U | One dashboard + one alert per Capability plugin; alert fires in a forced test. |

**EP-13 Blueprints, Workflows, Personas**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-13-01 Personas | ST-13-01-01 | M2 | A | Six default Personas; `visibleTo` set on every Capability and Blueprint. |
| FT-13-02 Blueprint | ST-13-02-01 | M2 | A | `TeamEnvironment` Blueprint (`#Expand` → TeamSpace + ResourceGroup) with golden expansion. |
| FT-13-03 Workflows | ST-13-03-01 | M2 | A | `request-pr` and `request-merge` as Workflow objects (input to the compiler in ST-08-06-01). |

**EP-14 Imports join, lock checks, plugin packaging**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-14-01 Join | ST-14-01-01 | M1 | S, B | Chiru's imports vendored into `third_party/cue-imports/` (source commit in `SOURCE.md`, Q-27), resolvable by runners and CI. |
| FT-14-02 Lock checks | ST-14-02-01 | M2 | B | `lock:check`: 4 lock checks + 2 `requiresCue` checks against a dummy module, then the real modules. |
| FT-14-03 Custom imports | ST-14-03-01 | M2 | B | `custom/cue-deps.yaml` assembled workspace. |
| FT-14-04 OCI plugins | ST-14-04-01 | M2 | B | `plugin:pack` (OCI, cosign, SBOM) and `plugin:vendor` (verify, vendor, bot PR). |

**EP-15 Release pipeline**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-15-01 Release manifest | ST-15-01-01 | M2 | B | `release:build/verify` (checksums, lock digests, plugin digests, signature, SBOM) and `upstream:check` in CI. |
| FT-15-02 Auto-fetch | ST-15-02-01 | M2 | B | `release:fetch` opens a PR with re-validation and a render diff comment. |

**EP-16 Agents and MCP**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-16-01 Agent | ST-16-01-01 | M2 | A | `request-author` agent (Actor type agent + skill) opens a Request PR that passes all gates without hand edits. |
| FT-16-02 MCP | ST-16-02-01 | M2 | A | MCP server with list-catalog, validate, dry-run-render tools wrapping `task` targets. |

**EP-17 Acceptance**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-17-01 Live TeamSpace | ST-17-01-01 | M1 | U | A TeamSpace PR in `opencp-requests-demo` goes PR → gates → merge → state → Argo CD #2 → namespace → Entity, with no manual cluster step; scripted check `task e2e:teamspace`. |
| FT-17-02 Live ResourceGroup | ST-17-02-01 | M1 | U | Same for ResourceGroup → Azure RG; `task e2e:resourcegroup`. |
| FT-17-03 Demo readiness | ST-17-03-01 | M1 | U | Demo script, rehearsal, failure drills (gate fail shown on purpose), recorded fallback. |
| FT-17-04 v1 end to end | ST-17-04-01 | M2 | U | `task e2e:full`: every Capability, Blueprint, each deletion mode, inventory (git + Dolt), dashboards, cleanup. |
| FT-17-05 Close-out | ST-17-05-01 | M2 | A, B | Every `# VERIFY` answered or listed; README per top-level folder; v1 release tag. |

**EP-18 Dev workflow and docs tooling**

| Feature | Story | MS | Lane | Story |
|---|---|---|---|---|
| FT-18-01 Docs system | ST-18-01-01 | M0 | S | `build-docs/` with PRD, prd-tasks, tracker, backlogs; archive folder; Chiru reading guide moved. |
| FT-18-02 Checks and card | ST-18-02-01 | M0 | S | `docs:check` (IDs, parents, statuses, TDD blocks, R1–R15 coverage) and `docs:sync`/`docs:card` scripts. |
| FT-18-03 Hooks and commands | ST-18-03-01 | M0 | S | Hooks: prompt log Stop gate, PRD read gate, context card, docs check; slash commands `/status /next /start /done /backlog /promote /lane`. |

---

## 17. Task block format (used in every `prd-tasks/` file)

Every epic file has this structure. `docs:check` parses it.

```markdown
# EP-01 — Kernel model
<epic summary: goal, lanes, milestones, exit criteria>

## FT-01-01 — Envelope and references
<what the feature delivers>

### ST-01-01-01 — <story title, same as the PRD index>
| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | A |
| Tasks | TK-0101, TK-0102 |

**Story.** As a <role>, I want <thing>, so that <value>.
**Acceptance criteria.**
- Given ..., when ..., then ...

#### TK-0101 — Short imperative title (one task block, below)
```

Every task uses exactly this shape:

```markdown
#### TK-0101 — Short imperative title

| Field | Value |
|---|---|
| Parent | ST-01-01-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-0003, ST-00-04-02 |
| Refs | D-s, K-03, R1 |
| Files | `kernel/schema/envelope.cue`, `tests/fixtures/kernel/envelope/` |

**Goal.** One or two sentences: the outcome.

**Context.** What the implementer needs to know, in plain English, with exact names.

**Steps.**
1. ...
2. ...

**TDD.**
- **RED** — Write: `<test file(s)>`. Cases: <list>. Run: `<command>` → must FAIL (<expected reason>).
- **GREEN** — Implement: <what>. Run: `<command>` → must PASS.
- **REFACTOR** — <what to tidy>; tests stay green; goldens unchanged unless intended.

**Done when.**
- [ ] ...
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** <items to prove first, or "none">
```

Status values (tracker only): `Backlog` → `Ready` → `In progress` → `In review` → `Done`, plus `Blocked`. v1 items are never dropped.

---

## 18. Glossary

| Term | Meaning |
|---|---|
| Actor | Who asks: a human, a team or an AI agent. |
| AppProject | Argo CD object that limits what an Application may deploy and where. |
| ApplicationSet | Argo CD object that creates Applications from a generator (here: one per `rendered/<source>/`). |
| ARC | actions-runner-controller: runs self-hosted GitHub runners as pods. |
| Block | One tool's way to deliver a Capability (for example a Crossplane Composition). |
| Capability | The tool-free contract for something orderable. |
| Composition | Crossplane template that turns a composite resource (XR) into real resources. |
| CUE | The schema and configuration language used as the single source of truth. |
| Entity | Machine-written record of one thing that exists. |
| ESO | External Secrets Operator: copies secrets from Key Vault into Kubernetes Secrets. |
| Gate | One of the five checks a Request PR must pass. |
| Golden file | A committed expected output; tests compare byte for byte. |
| Installation token | A 1-hour GitHub App token minted from the App's private key. |
| Overlay repo | A repo where Actors open Requests; registered as a Source. |
| Port / adapter | A job slot (port) and the plugin that fills it (adapter). |
| Render | The deterministic step that turns a Request into final manifests. |
| Request | A YAML file whose `kind` is a Capability or Blueprint kind. |
| State target | Where final manifests and Entities live (state repo or `custom/state/`). |
| Target | A place where things get built (cloud account, cluster, on-prem site). |
| TDD | Test-driven development: RED (failing test) → GREEN (pass) → REFACTOR. |
| XR / XRD | Crossplane composite resource / its definition (generated from CUE). |
| Workload identity | Azure identity federated to a Kubernetes service account; no stored passwords. |

---

## 19. Open items (live in `backlogs.md`)

| ID | Item |
|---|---|
| BL-001 | Chiru's import details (paths, versions, registry, reachability, kinds included). |
| BL-002 | Decisions D-s..D-ak: all confirmed (2026-12-03 to 2026-12-08); TK-0001 records them in `docs/decisions.md`. |
| BL-003 | Two Argo CD instances on one cluster: CRD ownership and instance label (D-y). Spike in EP-00. |
| BL-004 | Org required workflows (rulesets): available on GitHub Enterprise Cloud (Q-20); used for the PR side only (D-t, ST-08-07-02). |
| BL-005 | Argo CD verifying GitHub "Verified" commits (D-aa). |
| BL-006 | Karmada (after v1). |
| BL-007 | Other git platforms (after v1). |
| BL-008 | `function-cue` instead of go-templating (idea). |
| BL-015 | Layer 0: reuse your existing Terraform CLI repo; EP-09 Layer 0 tasks become check-only where it already does the job. |
| BL-016 | Runner-group "selected workflows" restriction: available on GitHub Enterprise Cloud (Q-20) (D-x). |
| BL-020 | Product vision: openCP as the one platform for any infra in a company (subscriptions, management groups, access, networks, clusters, any cloud service, on-prem; multi-cloud, multi-region, hybrid), with per-Target identities and reach into other networks. Roadmap after v1. |
| BL-021 | Several openCP environments (2 non-prod + 1 prod) in `control-plane-pestack`: decided, one private AKS cluster each (D-af). Test and prod are built after v1 (confirmed). |
| BL-019 | Release pipeline home: decided (D-ah, Q-33): GitHub-hosted runners in `opencpdev/opencp`, `GITHUB_TOKEN`, keyless signing. |
| BL-017 | `custom/state/` lives in `bhhc-wc/opencp` (D-u). Confirmed (Q-23). |
| BL-022 | Task files must match the PRD decisions: full sweep done 2026-12-08 (Turn 37); re-check after future decisions. |
| BL-025 | Merge side without a file in request repos (event relay or scheduled poller): rejected (Q-41). The caller file plus the guard is enough. TK-0824 (poller) is retired; its ID is never reused. |
| BL-024 | v2 enhancement: an optional `region` in the Request, checked against a list of allowed regions on the Target (Q-37 option B). |
| BL-026 | `opencp-bot` and `opencp-agent` Apps (D-ab, M2): promoted to TK-0825 (ST-08-01-02). |
| BL-027 | TeamSpace example names: fixed (Q-42): examples renamed to `team-payments-dev`; prefix rule hardened with two Source-name checks (§6.1, TK-0403). |
| BL-028 | Key-less checks on `bhhc-wc/opencp` PRs: decided (Q-43, D-aj): GitHub-hosted runners, `GITHUB_TOKEN` only. |
| BL-029 | Re-render after a release or `custom/` change: decided (Q-44, D-ak); promoted to TK-0717. |
| BL-023 | Scheduled jobs (drift, rerender, release fetch): decided (Q-39), a third runner group `opencp-ops-<env>` (D-x); promoted to TK-0940. |
| BL-030 | Who merges the state-repo PRs that `state:rerender --write` opens (drift-restore, re-render) under App-only branch protection. Open question, M2 only. |
