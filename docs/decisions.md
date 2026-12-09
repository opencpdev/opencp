# openCP — Decisions

> Product documentation. The design and the reasons are in the project's planning records (decision IDs D-s..D-ak).
> This file names no company values: `<org>` is the GitHub org of an install, `<platform-subscription>` its openCP subscription.
> An install's real facts (org, repos, subscriptions, regions, groups, teams) live in that install's own records, never here.
> Later tasks append to sections 3 to 6; section 6 is append-only.

## 1. Decisions (PRD 2.2)

All confirmed by the lead in the requirements brainstorm, 2026-12-03 to 2026-12-08. The Q-IDs are labels of the brainstorm questions.

| ID | Decision | Status | Note |
|---|---|---|---|
| D-s | API domain `opencp.dev`; groups `catalog`, `tenancy`, `cloud`, `compute`, `data`, `blueprints` `.opencp.dev`; core CUE module `opencp.dev/core@v0`. | Confirmed | Q-03, Q-04 |
| D-t | Each request repo carries one small caller workflow that calls the reusable workflows in `<org>/opencp` at `@main`. An org ruleset makes the openCP PR check a required workflow (PR side only; rulesets cannot start on a merge). The caller file keeps the merge trigger and the re-check after a review; the required check fails any PR that deletes or edits it. No poller, no event relay. | Confirmed | Q-05, Q-32, Q-41 |
| D-u | The product repo is `opencpdev/opencp` (public, `custom/` ships empty). Each customer keeps a private full copy named `<org>/opencp` with its real `custom/`; the live install runs from that copy. Real `custom/` values never go to the public repo. | Confirmed | Q-06, Q-07, Q-08, Q-24, Q-31 |
| D-v | Compositions use `function-go-templating` in v1. | Confirmed | Q-09 |
| D-w | Requests live in a per-Source control-plane namespace `src-<source>`. | Confirmed | Q-10 |
| D-x | App keys reach runner pods only through ESO from Key Vault. Runner groups, each limited to listed workflows on `main` of `<org>/opencp`: `opencp-pr-<env>` (gates key), `opencp-merge-<env>` (state-writer and reader keys), `opencp-ops-<env>` (M2: scheduled jobs; state-writer, reader and bot keys). | Confirmed | Q-11, Q-20, Q-39 |
| D-y | Argo CD #1 owns the Argo CD CRDs; Argo CD #2 runs in `argocd-targets` with its own instance label. Provisional until the BL-003 spike (TK-0021). | Confirmed | Q-12 |
| D-z | Blueprint `TeamEnvironment` = one `TeamSpace` + one `ResourceGroup` (`target`, `cloudTarget`). | Confirmed | Q-13 |
| D-aa | Render commits use the state-writer installation token in M1, and the GitHub API (Verified commits) in M2. | Confirmed | Q-14 |
| D-ab | One GitHub App per job type: `opencp-gates`, `opencp-reader`, `opencp-state-writer`, `opencp-runners` (M1); `opencp-bot`, `opencp-agent` (M2). | Confirmed | Q-15 |
| D-ac | Conventions: lowercase `<kind>` folders in state paths; full 40-character commit SHAs; `Opencp-Trigger` values `request-merged`, `request-deleted`, `rerender`, `release`, `custom-changed`, `drift-restore`; secret scan = gate 4; refused `block` deletion = gate 5. | Confirmed | Q-16 |
| D-ad | Names: Capability = lowercase kind (`teamspace`, `resourcegroup`, `k8scluster`, `database`); Block = tool or cloud first (`k8s-namespace`, `azure-resource-group`, `azure-aks`, `azure-postgres-flexible`); Composition = `opencp-<block>`. | Confirmed | Q-17 |
| D-ae | Azure homes: openCP itself runs in a dedicated `<platform-subscription>`; team orders are built in a separate subscription, registered as a Target; the user picks where by naming a Target, and the Source allow-list fences it; one Target = one subscription + one region. Onboarding runs with a custom role assigned to an Entra ID group at the Management Group that holds the platform subscription. | Confirmed | Q-26, Q-35, Q-36, Q-37 |
| D-af | One private AKS cluster per openCP environment (dev, test, prod), each a full separate install; dev and test share one App set, prod has its own; one shared ACR. | Confirmed | Q-34 |
| D-ag | Every per-environment name ends with its environment (`-dev`, `-test`, `-prod`); GitHub App sets end with `-nonprod` (dev + test) or `-prod`; reusable workflows take the environment as an input. | Confirmed | Q-40 |
| D-ah | The public product's release pipeline runs in `opencpdev/opencp` on GitHub-hosted runners, signs keyless, publishes with `GITHUB_TOKEN`, and pushes packages to `ghcr.io/opencpdev`. | Confirmed | Q-33 |
| D-ai | Personas: `TeamSpace`, `ResourceGroup`, `Database` visible to all six; `K8sCluster` to platform-engineer, sre, secops, leadership; `TeamEnvironment` to platform-engineer, app-developer, ml-engineer, secops, leadership. `block` deletions are approved by `Actor/platform-admins`, linked to the GitHub team `<org>/opencp-platform-admins`. | Confirmed | Q-29 |
| D-aj | Key-free checks on PRs in `<org>/opencp` (upstream check, state guard) run on GitHub-hosted runners with only the built-in `GITHUB_TOKEN`; no App key. | Confirmed | Q-43 |
| D-ak | Re-render after a release or a `custom/` change: one workflow in `<org>/opencp`; the PR gets a diff comment (job on the PR runners, gates key), and after merge `state:rerender --write` runs on the ops runners (trigger `release` or `custom-changed`) and opens a PR on the state repo. | Confirmed | Q-44 |

## 2. Toolchain

Versions are not invented: TK-0006 pins each from the version actually installed and run.

| Tool | Version | Source |
|---|---|---|
| `cue` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `task` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `python` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `pytest` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `bats` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `yq` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `jq` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `kubectl` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `crossplane` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `actionlint` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `gh` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `oras` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `cosign` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `syft` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `docker` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `kind` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `helm` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `argocd` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `kyverno` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `promtool` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `terraform` | TO-BE-PINNED | .tool-versions (TK-0006) |
| `az` | TO-BE-PINNED | .tool-versions (TK-0006) |

## 3. Environment

Filled by TK-0002: the fact names, with `<placeholder>` values only.

## 4. Imports (BL-001)

Filled by TK-0003 / TK-0004. Decided for M1 (Q-27): a vendored copy in `third_party/cue-imports/`, source commit recorded in `SOURCE.md`.

## 5. Spike answers

Filled by TK-0013 .. TK-0022.

## 6. VERIFY answers

Append-only log.

| Date | ID | Question | Answer | Task |
|---|---|---|---|---|
