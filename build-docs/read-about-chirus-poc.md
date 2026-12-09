# Task: Learn the chirus-poc project from its generated documentation

## Goal
Read the documentation I point you to and build an accurate mental model of the project. Don't read the source code first. Afterwards you should be able to explain the project, locate things, and answer questions with file-level evidence.

## What the project is (one line, to orient you)
An Azure AKS "cluster vending machine" proof of concept. A team applies one `XAKSCluster` YAML. Crossplane plus Cluster API (CAPZ/ASO) then build a private AKS cluster. Scripts bootstrap the management cluster, identities, add-ons, tests and docs.

## Location
Project root: `/home/cpaladugu/opencp-dev-repos/chirus-poc`

The generated docs sit beside the source. There are 79 of them, with these names only:
- `explain.md` and `index.md` in every directory
- `<file>.explain.md` for loose root files (`README`, `Makefile`, `.gitignore`, `.gitleaks.toml`)
- `known-issues.md` at the root

Read only files with those names. Everything else is source code or the original project docs. Never modify anything.

## Reading order (follow it)
1. `/home/cpaladugu/opencp-dev-repos/chirus-poc/index.md`. It gives you the map and the full tree.
2. `/home/cpaladugu/opencp-dev-repos/chirus-poc/explain.md`. Read it fully. It covers the TL;DR, the big picture, the five bootstrap stages, the master relationship map (section 5A), the glossary, the "AI rules" section and the verification status.
3. `/home/cpaladugu/opencp-dev-repos/chirus-poc/known-issues.md`. It holds 30 verified problems (KI-01 to KI-30). Treat it as authoritative about where the docs and code disagree.
4. Follow the stages in order, reading each folder's `index.md` and then its `explain.md`:
   - `platform/` (then `01-azure-foundation`, `02-install-platform`, `03-configure-platform` with `platform-config`, and `crossplane`)
   - `policy/` (then `cue.mod`, `schema`, `rules`, `rules/integration_test`, `examples`)
   - `addons/` (then `argocd`, `external-dns`, `grafana`, `keda`, `loki`, `otel-collector`, `prometheus`, `tempo`, `traefik`)
   - `tests/` (then `load`, `provisioning-validation`)
   - `clusters/`, `config/`, `tools/`, `.github/` (then `workflows`)
   - `docs/` (then `audience`, `cookbook`, `design`, `design/gitops`, `history`)
5. Read the root-file docs: `README.explain.md`, `Makefile.explain.md`, `.gitignore.explain.md`, `.gitleaks.toml.explain.md`.

Read parents before children. A parent doc summarizes its children and shows how they relate.

## How to read each `explain.md`
Every one has the same sections:
- **TL;DR**: read it first. If you only had this, you'd get the point.
- **What is inside** and **How it works**: the files, then the order of operations.
- **Diagrams**: ASCII and Mermaid. Treat the edges as claims you can check against the tables.
- **Key facts**: exact names, versions, flags and variables. Quote these exactly and never paraphrase them.
- **Relationships**: the most important section. Table columns are *From | To | Relationship type | What passes between them | Why it exists | Significance*. "Significance" tells you what breaks if the two sides drift apart.
- **Gotchas**: real inconsistencies. They link to `known-issues.md#ki-nn`.

Follow the relative links to resolve cross-references.

## What to extract as you read
Keep running notes on:
- the five stages, their order and their hand-off markers (`CLEAN`, `ALL-PASS`, `ALL-STAGE-4-DONE`, `RESULT: PASS`)
- values duplicated in several files, which must stay in sync (see section 5A.3 in the root `explain.md`). The sizing bounds are one example: they appear in four places.
- the three identities (`id-platform-crossplane`, `id-platform-aso`, `id-platform-capz`) and their ServiceAccounts
- the `@@TOKEN@@` rendering flow (`make render`, `tools/render-config.sh`)
- every KI item and the files it touches

## Rules for trusting the docs
- The docs are an explanation layer. When a doc and the source disagree, the source wins. Say so, and cite the file and line.
- Anything marked **"not confirmed"**, **"inferred"** or **"STILL-UNRESOLVABLE"** is not established. Don't state it as fact.
- Some facts need a live cluster, Azure or CI and can't be proven from the repo. Examples are which account CAPZ uses to fetch the AKS kubeconfig, where `aso-controller-settings` comes from, the Cilium job label (KI-13), and whether Longhorn is on `aks-mgmt01`. Say "can't be determined from the repo" for these.
- `docs/design/` is the least reliable area. Many cited paths there don't exist. Use its D1–D33 traceability table in `docs/design/explain.md` before relying on any design doc.
- The docs claim no completeness guarantee.

## Verification step
After reading, spot-check at least 5 claims against the source. Choose ones from different directories, such as a version number, a flag name, a service account name and a sizing bound. Report any mismatch.


## Constraints
- Read-only. Don't edit, create or delete anything in the project.
- Cite a file path (plus a line number when you have one) for every claim.
- If a file is missing or unreadable, say so. Don't guess its contents.
