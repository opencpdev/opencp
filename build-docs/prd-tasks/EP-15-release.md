# EP-15 — Release pipeline

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Ship openCP releases that customers can trust and take safely. `release:build` writes a signed release manifest (checksums of every upstream file, CUE lock digests, plugin digests) with an SBOM; `release:verify` checks it; `upstream:check` fails any customer copy whose files outside `custom/` differ from the release (K-23). `release:fetch` turns a new release into a PR on the customer repo (`bhhc-wc/opencp`, D-u): verified, upstream copied, all of `custom/` and every Request re-validated, and a comment saying how many final manifests would change, opened through the `github` adapter.

**Lanes.** B   **Milestones.** M2   **Task range.** TK-1501..TK-1599

**Exit criteria (M1).** n/a

**Exit criteria (M2).**
- `release:build` output is byte-stable; `release:verify` passes on a good release and fails on a tampered manifest or signature.
- `upstream:check` fails and names an edited upstream file, passes on an edit under `custom/`, and runs in CI.
- `release:fetch` against two local repos (v0.1, v0.2 changing one default) opens a PR whose comment shows exactly one changed final manifest; a v0.2 that breaks a Request fails and names it.

```
 tag vX ──> release:build ──> releases/manifest.yaml (+ .sig, sbom) ──> release:verify
                                       |
 customer repo (bhhc-wc/opencp) <── release:fetch --tag vX
     1 verify   2 copy upstream (not custom/)   3 catalog:build   4 validate custom/ + every Request
     5 state:rerender diff   6 git-platform push + open-pr (comment: "N final manifests would change")
     CI on that PR: upstream:check against the new manifest
```

## FT-15-01 — Release manifest

The release manifest, its signature and SBOM, verification, the upstream-untouched check, and the CI that runs them.

### ST-15-01-01 — `release:build/verify` (checksums, lock digests, plugin digests, signature, SBOM) and `upstream:check` in CI

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B |
| Tasks | TK-1501, TK-1502, TK-1503, TK-1504 |

**Story.** As a customer admin, I want each release to carry a signed list of every upstream file, so that I can prove my copy is untouched outside `custom/`.

**Acceptance criteria.**
- Given a tagged tree, when `release:build` runs twice, then `releases/manifest.yaml` is identical and lists version, a SHA-256 per file outside `custom/`, CUE lock digests and plugin digests.
- Given the manifest, its signature and SBOM, when `release:verify` runs, then it passes; when one byte of the manifest or signature changes, it fails.
- Given a copy with an edited upstream file, when `upstream:check` runs, then it exits 1 naming the file; an edit under `custom/` passes.
- Given CI, when a release tag is pushed or a customer PR is opened, then these checks run through `task` targets only.

#### TK-1501 — Write the release manifest with `release:build`

| Field | Value |
|---|---|
| Parent | ST-15-01-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | ST-14-02-01, ST-00-02-02 |
| Refs | K-23, K-13, K-22, R11 |
| Files | `kernel/tools/release.py`, `kernel/tools/release_manifest.py`, `kernel/tools/tests/test_release_build.py`, `kernel/tools/tests/fixtures/release/` |

**Goal.** `task release:build -- --version vX.Y.Z` writes `releases/manifest.yaml` with the version, a sorted SHA-256 list of every git-tracked file outside `custom/` (and outside `releases/` itself), the entries of `cue.lock.yaml`, and the plugin digests from `plugin:pack`.

**Context.** Files: `git ls-files` (tracked only), excluding `custom/**` and `releases/manifest.yaml*`, `releases/sbom*`. Line endings as stored in git (hash the blob bytes from the working tree; record the choice). Plugin digests: from a `releases/plugins.yaml` input written by `plugin:pack` runs, or empty if no OCI plugins in this release (record). No timestamps; sorted keys and paths; GENERATED header. `task release:build` calls `kernel/tools/release.py` (stub from ST-00-02-02). Fixture: a small git repo built in `tmp_path` with upstream files, a `custom/` file and a `cue.lock.yaml`.

**Steps.**
1. Write tests first.
2. Implement `release_manifest.py` (collect, hash, render) and `release.py build`.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_release_build.py`. Cases: manifest lists exactly the tracked non-custom files with correct SHA-256 (compare to `hashlib`); `custom/` files absent; untracked files absent; lock entries copied from `cue.lock.yaml`; version field set; build twice → identical bytes; missing `--version` → exit 1; not a git repo → exit 2. Run: `pytest -q kernel/tools/tests/test_release_build.py` → must FAIL (stub exits 2 "not implemented").
- **GREEN** — Implement: `release_manifest.py`, `release.py build`. Run: `pytest -q kernel/tools/tests/test_release_build.py` → must PASS.
- **REFACTOR** — Keep "collect file list" separate so `upstream:check` reuses it.

**Done when.**
- [ ] Manifest is complete, excludes `custom/`, and is byte-stable.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Where plugin digests come from for a release (PRD 15 R11 lists them; the input file is not defined) — record the choice in `docs/decisions.md`.

#### TK-1502 — Sign the manifest, attach an SBOM, and implement `release:verify`

| Field | Value |
|---|---|
| Parent | ST-15-01-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | TK-1501 |
| Refs | K-23, R11 |
| Files | `kernel/tools/release.py`, `kernel/tools/release_sign.py`, `kernel/tools/tests/test_release_verify.py` |

**Goal.** `release:build --sign` writes `releases/manifest.yaml.sig` (cosign blob signature) and `releases/sbom.spdx.json` (syft); `task release:verify` checks the signature, re-hashes the tree against the manifest, and checks the SBOM exists and is referenced.

**Context.** `cosign sign-blob --key <key> --output-signature releases/manifest.yaml.sig releases/manifest.yaml` with no transparency log upload in tests; `cosign verify-blob --key <pub>`. The manifest records the SBOM's SHA-256 so the SBOM is covered by the signature (write SBOM first, then the manifest, then sign). Real releases sign **keyless** (cosign with GitHub's OIDC token in `release.yml`, D-ah); offline tests use a throwaway local key pair. `release:verify` exit codes: 0 ok, 1 mismatch or bad signature, 2 tool error.

**Steps.**
1. Write tests first.
2. Implement `release_sign.py` and the `verify` subcommand.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_release_verify.py`. Cases: build `--sign` then verify → exit 0; flip one byte in `manifest.yaml` → exit 1 `signature`; replace `.sig` with another key's signature → exit 1; modify the SBOM → exit 1 `sbom-digest`; edit a tracked upstream file after build → exit 1 naming it; missing `.sig` → exit 1. Run: `pytest -q kernel/tools/tests/test_release_verify.py` → must FAIL (`--sign` unknown; `verify` not implemented).
- **GREEN** — Implement: signing, SBOM, verify. Run: `pytest -q kernel/tools/tests/test_release_build.py kernel/tools/tests/test_release_verify.py` → must PASS.
- **REFACTOR** — Share the cosign wrapper with `plugin_oci.py` (ST-14-04-01) if it exists.

**Done when.**
- [ ] Signed manifest and SBOM produced; verify catches tampering of manifest, signature, SBOM and files.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `cosign sign-blob` / `verify-blob` flags without transparency log on the pinned version (`--tlog-upload=false`, `--insecure-ignore-tlog`) `# VERIFY`. `syft` command and SPDX JSON output flag on the pinned version `# VERIFY`. Keyless flags on the pinned cosign version: `sign-blob` with `id-token: write`, and `verify-blob --certificate-identity ... --certificate-oidc-issuer https://token.actions.githubusercontent.com` `# VERIFY`.

#### TK-1503 — Implement `upstream:check`

| Field | Value |
|---|---|
| Parent | ST-15-01-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-1502 |
| Refs | K-23, D-u, R11 |
| Files | `kernel/tools/release.py`, `kernel/tools/tests/test_upstream_check.py` |

**Goal.** `task upstream:check` compares the working tree outside `custom/` with `releases/manifest.yaml` and fails on any changed, missing or extra upstream file.

**Context.** Runs in customer repos such as `bhhc-wc/opencp` (a full customer copy from day 1, D-u). Verify the manifest signature first (reuse `release:verify` logic), then compare. Report every difference: `changed`, `missing`, `extra`, one line each, then exit 1. Files under `custom/` are ignored. The `release:fetch` PR is the only legitimate way to change upstream files; its CI run compares against the new manifest it brings.

**Steps.**
1. Write tests first.
2. Implement `upstream-check` subcommand.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_upstream_check.py`. Cases: clean copy → exit 0; edit `kernel/schema/envelope.cue` → exit 1, output `changed kernel/schema/envelope.cue`; delete an upstream file → `missing`; add `plugins/x/new.yaml` → `extra`; edit `custom/bindings.yaml` → exit 0; bad manifest signature → exit 1 before comparing. Run: `pytest -q kernel/tools/tests/test_upstream_check.py` → must FAIL (`upstream:check` exits 2 "not implemented").
- **GREEN** — Implement: `upstream-check`. Run: `pytest -q kernel/tools/tests/test_upstream_check.py` → must PASS.
- **REFACTOR** — Sort output lines for stable logs.

**Done when.**
- [ ] Changed, missing and extra upstream files fail with names; `custom/` edits pass.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether `.github/` files in a customer copy count as upstream (customer may need its own workflows) — record the rule in `docs/decisions.md`.

#### TK-1504 — Run release and upstream checks in CI

| Field | Value |
|---|---|
| Parent | ST-15-01-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 1.5h |
| Depends on | TK-1503 |
| Refs | K-23, K-25, D-ah, D-aj, R11 |
| Files | `.github/workflows/release.yml`, `.github/workflows/opencp-upstream-check.yml`, `tests/bats/workflows-release.bats` |

**Goal.** A tag `v*` on the openCP repo runs `task release:build` and `task release:verify` and attaches the manifest, signature and SBOM to the GitHub release; a reusable workflow lets customer repos run `task upstream:check` on every PR.

**Context.** K-25: the workflows only call `task`. `release.yml` triggers on `push: tags: ['v*']`, runs in `opencpdev/opencp` on **GitHub-hosted runners** (`runs-on: ubuntu-latest`, D-ah, Q-33), with `permissions: contents: write` (release assets), `id-token: write` (keyless signing) and `packages: write` (it also runs the product plugin packaging push to `ghcr.io/opencpdev`, D-ah), and publishes with `gh release` using the built-in `GITHUB_TOKEN` (not a PAT, no App). No company runner or key touches the public repo. `opencp-upstream-check.yml` is `workflow_call`, called from the customer repo's caller workflow on `pull_request`; it runs on GitHub-hosted runners (`runs-on: ubuntu-latest`) with `permissions: contents: read` and only `GITHUB_TOKEN`, no App key (D-aj, Q-43). Committing `releases/manifest.yaml` back to `main` is not done by CI (no bot writes to the openCP repo); the manifest is a release asset and is copied into customer repos by `release:fetch`.

**Steps.**
1. Write the bats test first.
2. Write both workflows.

**TDD.**
- **RED** — Write: `tests/bats/workflows-release.bats`. Cases: both files exist; `actionlint` passes on both; `release.yml` triggers only on `v*` tags, `runs-on` a GitHub-hosted label, sets `permissions` to exactly `contents: write`, `id-token: write` and `packages: write` (OCI plugin packages to `ghcr.io/opencpdev`, D-ah), and runs `task release:build` then `task release:verify`; `opencp-upstream-check.yml` `on` keys equal `[workflow_call]`, `runs-on: ubuntu-latest`, `permissions` exactly `contents: read` (D-aj), and runs `task upstream:check`; no `secrets.` references; every `run:` starts with `task ` or `gh release` or `git-platform `. Run: `bats tests/bats/workflows-release.bats` → must FAIL (files missing).
- **GREEN** — Implement: both workflows. Run: `bats tests/bats/workflows-release.bats` → must PASS.
- **REFACTOR** — Same env names as the request workflows.

**Done when.**
- [ ] Release workflow builds, verifies and publishes on a tag; upstream check workflow is callable.
- [ ] `actionlint` clean.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** That `GITHUB_TOKEN` with `contents: write` can create the release and upload assets on `opencpdev/opencp` (decided: D-ah, Q-33) `# VERIFY`. That the org allows GitHub-hosted runners for private repos (`opencp-upstream-check.yml`, D-aj) `# VERIFY`.

## FT-15-02 — Auto-fetch

A new release arrives in the customer repo as a verified PR with re-validation and a render diff.

### ST-15-02-01 — `release:fetch` opens a PR with re-validation and a render diff comment

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B |
| Tasks | TK-1505, TK-1506, TK-1507, TK-1508 |

**Story.** As a customer admin, I want each new openCP release delivered as a PR that shows what it would change, so that I can upgrade knowing the blast radius before merge.

**Acceptance criteria.**
- Given upstream v0.1 and v0.2 in two local repos, when `release:fetch --tag v0.2` runs on a v0.1 customer copy, then a branch has the v0.2 upstream files, `custom/` is unchanged, and the release is verified first.
- Given a v0.2 that changes one default, when the fetch completes, then the PR comment says exactly one final manifest would change and shows its diff.
- Given a v0.2 that breaks a Request in a Source, when the fetch runs, then it fails and names the Request.
- Given the github adapter, when the PR is opened, then it is opened through `git-platform open-pr`, never by direct API calls.

#### TK-1505 — Fetch, verify and copy a release onto a branch

| Field | Value |
|---|---|
| Parent | ST-15-02-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-1503 |
| Refs | K-23, D-u, R11 |
| Files | `kernel/tools/release.py`, `kernel/tools/release_fetch.py`, `kernel/tools/tests/test_release_fetch_copy.py`, `kernel/tools/tests/fixtures/release/upstream-v0.1/`, `kernel/tools/tests/fixtures/release/upstream-v0.2/` |

**Goal.** `task release:fetch CUSTOM=custom -- --tag vX --upstream <git url>` fetches the tag, verifies its manifest, and replaces every upstream file in the customer working copy on branch `opencp/release-vX`, leaving `custom/` untouched.

**Context.** Steps inside: `git fetch <upstream> refs/tags/vX`; read the manifest, signature and SBOM for vX (from the GitHub release assets of `vX` in `opencpdev/opencp`; D-ah, TK-1504 never commits the manifest to the tree); verify (TK-1502 logic) before touching anything; create branch; delete upstream files that are not in the new manifest, write those that are, never touch `custom/**`; commit `release: vX` with trace lines `Opencp-Release: vX`. Tests build two local repos from the fixtures (v0.2 changes one default value in a capability `schema.cue`) and a customer copy at v0.1 with a populated `custom/`.

**Steps.**
1. Write fixtures and tests first.
2. Implement `release_fetch.py` copy phase and the CLI.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_release_fetch_copy.py`. Cases: fetch v0.2 on a v0.1 copy → branch `opencp/release-v0.2` exists, upstream files equal v0.2 byte for byte, `custom/` identical to before, a file removed in v0.2 is removed; `upstream:check` on the branch passes against the v0.2 manifest; tampered v0.2 manifest → exit 1, no branch created; unknown tag → exit 1; fetch same tag twice → no new commit. Run: `pytest -q kernel/tools/tests/test_release_fetch_copy.py` → must FAIL (`release:fetch` exits 2 "not implemented").
- **GREEN** — Implement: copy phase. Run: `pytest -q kernel/tools/tests/test_release_fetch_copy.py` → must PASS.
- **REFACTOR** — Separate "plan file changes" (pure) from "apply" for testability.

**Done when.**
- [ ] Verified-before-copy; upstream replaced, `custom/` untouched; idempotent.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Where release artifacts live for fetch (GitHub release assets vs files at the tag) — assets are published with `GITHUB_TOKEN` and need no secret to read (D-ah); confirm the download command and the keyless `verify-blob` identity to check; record in `docs/decisions.md`.

#### TK-1506 — Re-validate `custom/` and every Request against the new release

| Field | Value |
|---|---|
| Parent | ST-15-02-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | TK-1505, ST-05-01-01, ST-05-04-01, ST-04-06-01 |
| Refs | K-23, K-11, R4, R11 |
| Files | `kernel/tools/release_fetch.py`, `kernel/tools/tests/test_release_fetch_validate.py`, `kernel/tools/tests/fixtures/release/sources/` |

**Goal.** After the copy, `release:fetch` runs `catalog:build` on the branch and `request:validate` for every Request in every Source, and fails naming each broken Request.

**Context.** Sources are read from `custom/sources/*.yaml` (`repo`, `branch`, `path`). For each Source, clone (or, in tests, read a local path given by a `--source-override name=path` option) and validate every `<path>/*.yaml` with `task request:validate --json`. Collect gate results; any `fail` → exit 1 with a list `Source/<name> <file>: gate <n> <rule>`; tool error → exit 2. Live cloning uses the `git-platform credential` helper with the `opencp-reader` App (Contents: read on overlay repos); the `opencp-ops-<env>` runners mount the reader, state-writer and bot keys, never the gates key (D-x, D-ab). Fixture: v0.2-breaking variant that makes a field required, so one fixture Request fails gate 1.

**Steps.**
1. Write tests first.
2. Add the validate phase.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_release_fetch_validate.py`. Cases: v0.2 (default change only) → all Requests pass, exit 0; v0.2-breaking → exit 1, output names `Source/team-payments requests/team-payments-dev.yaml: gate 1`; a `custom/` object invalid under v0.2 → `catalog:build` failure reported, exit 1; Source repo unreachable → exit 2. Run: `pytest -q kernel/tools/tests/test_release_fetch_validate.py` → must FAIL (no validate phase; breaking release passes).
- **GREEN** — Implement: validate phase. Run: `pytest -q kernel/tools/tests/test_release_fetch_validate.py` → must PASS.
- **REFACTOR** — Reuse the gate result reader from the request tools.

**Done when.**
- [ ] Breaking releases fail and name each broken Request or custom object.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1507 — Add the render diff and open the PR through the adapter

| Field | Value |
|---|---|
| Parent | ST-15-02-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | TK-1506, ST-07-04-01, ST-08-02-01 |
| Refs | K-23, K-16, R7, R11 |
| Files | `kernel/tools/release_fetch.py`, `kernel/tools/tests/test_release_fetch_pr.py`, `kernel/tools/tests/fixtures/release/golden/pr-body-one-change.md` |

**Goal.** `release:fetch` runs `state:rerender` on the branch, writes a PR body "N final manifests would change" with the diff, pushes the branch with `git-platform push` and opens the PR with `git-platform open-pr`.

**Context.** `state:rerender` (ST-07-04-01) renders every Request of every Source into a temp folder and diffs against the state target; call it with the branch as the openCP root and the current state target as comparison. PR body: summary line, list of changed final manifests (`rendered/<source>/<kind>/<name>.yaml`), unified diff in a collapsed block, truncated past a size limit with a note; also the release version, manifest digest and verified signer. Use the adapter through the `git-platform` port only. Tests: fake adapter recording calls (or adapter replay transport) and a local state repo.

**Steps.**
1. Write the golden PR body and tests first.
2. Add the diff and PR phases.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_release_fetch_pr.py`. Cases: v0.2 with one changed default → body equals `golden/pr-body-one-change.md` ("1 final manifest would change", one path, its diff); adapter called `push` then `open-pr` with head `opencp/release-v0.2`, base `main`; v0.2 that changes nothing rendered → body says "0 final manifests would change" and the PR is still opened; huge diff → truncated with notice; adapter `open-pr` failing → exit 2. Run: `pytest -q kernel/tools/tests/test_release_fetch_pr.py` → must FAIL (no diff/PR phase).
- **GREEN** — Implement: diff and PR phases. Run: `pytest -q kernel/tools/tests/` → must PASS.
- **REFACTOR** — Share the branch-and-PR helper with `plugin:vendor --open-pr` (ST-14-04-01).

**Done when.**
- [ ] PR body golden passes with exactly one changed manifest for the one-default change.
- [ ] PR opened through `git-platform` only.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1508 — Add the scheduled release fetch workflow for customer repos

| Field | Value |
|---|---|
| Parent | ST-15-02-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 1.5h |
| Depends on | TK-1507, TK-0825, TK-0940 |
| Refs | K-23, K-25, D-u, D-x, D-ag, R11 |
| Files | `.github/workflows/opencp-release-fetch.yml`, `plugins/github/templates/opencp-release-fetch-caller.yml`, `tests/bats/workflows-release-fetch.bats` |

**Goal.** A reusable workflow runs `task release:fetch` on a schedule or on demand in the customer repo (`bhhc-wc/opencp`), and a short caller template triggers it.

**Context.** `opencp-release-fetch.yml`: `workflow_call` with inputs `env` (the openCP environment, D-ag), `tag` (default: latest release) and `opencp-ref`; runs on the `opencp-ops-${{ inputs.env }}` runner label (D-x, Q-39; that runner group mounts the `opencp-bot` key and allows this workflow, TK-0940); one `task release:fetch` step. The caller template (`schedule` daily + `workflow_dispatch`) calls it. The workflow pushes a branch and opens a PR in `bhhc-wc/opencp`; that needs Contents: write and Pull requests: write there. The `opencp-bot` App does it (D-ab, PRD 11.1); the workflow takes the App key dir as an input.

**Steps.**
1. Write the bats test first.
2. Write the reusable workflow and the caller template.

**TDD.**
- **RED** — Write: `tests/bats/workflows-release-fetch.bats`. Cases: both files exist; `actionlint` passes on the reusable workflow and on the template after placeholder fill; reusable `on` keys equal `[workflow_call]`; it runs `task release:fetch`; inputs `env`, `tag`, `opencp-ref`, `app-dir` declared; `runs-on` is `opencp-ops-${{ inputs.env }}`; template has `schedule` and `workflow_dispatch`; no `secrets.` references. Run: `bats tests/bats/workflows-release-fetch.bats` → must FAIL (files missing).
- **GREEN** — Implement: both files. Run: `bats tests/bats/workflows-release-fetch.bats` → must PASS.
- **REFACTOR** — Align input names with the request workflows.

**Done when.**
- [ ] Reusable fetch workflow and caller template pass actionlint and structure tests.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The `opencp-bot` App (D-ab, PRD 11.1) pushes the release branch and opens the PR in `bhhc-wc/opencp`; confirm its token works from the runner label used here `# VERIFY`.
