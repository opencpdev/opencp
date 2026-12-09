# EP-08 — GitHub automation (Apps, adapter, workflows, runners image)

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Make the Request flow run on GitHub with no person in the loop and no PAT anywhere. Three GitHub Apps carry the request flow's bot identity (D-ab): `opencp-gates` (PR checks and comments), `opencp-reader` (read-only clones and Argo CD) and `opencp-state-writer` (state commits); the fourth demo App, `opencp-runners`, is EP-09's (TK-0915). Their keys live only in Azure Key Vault and reach the runner pods through ESO. The `github` adapter implements the frozen `git-platform` commands with minted installation tokens. Two reusable workflows run on the self-hosted ARC runners: one checks a Request PR (gates 1 to 5, check run, PR comment), one renders and commits to the state repo after merge, one at a time. In M2 the Workflow objects compile to github-actions and tekton files, render commits become Verified, and an org required workflow takes over the PR side, while the caller file keeps only the merge trigger and the re-check after a review (D-t).

**Lanes.** B (adapter, image, workflows, compiler), U (Apps, Key Vault, branch protection, ACR push, rulesets)   **Milestones.** M1, M2   **Task range.** TK-0801..TK-0899

**Exit criteria (M1).**
- `opencp-gates`, `opencp-reader` and `opencp-state-writer` exist with the permissions in PRD 11.1, are installed, and their keys are only in Key Vault; ESO syncs them into `opencp-runners` and `opencp-system` (and the reader key into `argocd` and `argocd-targets`).
- `opencp-state` `main` refuses pushes from anyone but `opencp-state-writer`; no force push, no deletion.
- `plugins/github/adapters/git-platform` passes its offline test table for `comment-pr`, `set-status`, `open-pr`, `get-approvals`, `push`.
- The runner tools image is in ACR and both runner scale sets use it.
- `opencp-request-pr.yml` and `opencp-request-merge.yml` pass `actionlint`; the caller template exists in `plugins/github/templates/`.

**Exit criteria (M2).**
- `task workflow:compile` emits golden github-actions and tekton files for `request-pr` and `request-merge`; a non-`task` step is rejected.
- Render commits on `opencp-state` show as Verified; Argo CD #2 verifies them, or the gap is written down (BL-005).
- An org ruleset makes the openCP PR check a required workflow on every request repo; the caller file keeps only the merge trigger and the `pull_request_review` re-check, and the required check fails any PR that deletes or edits it (D-t, Q-41).

```
 overlay repo PR ──caller (D-t)──> opencp-request-pr.yml ──(runner label, image from ACR)──┐
                                     task request:validate / request:render --dry-run      │
                                     adapter: set-status + comment-pr  (opencp-gates key)  │
 merge to main ──caller──────────> opencp-request-merge.yml  concurrency: opencp-state     │
                                     task request:render ; task state:commit               │
                                     adapter: push        (opencp-state-writer key)        │
                                                                                            v
   Key Vault ──ESO──> Secret (read-only mount in runner pod) ──> JWT ──> installation token (1 h)
```

## FT-08-01 — Apps

Three least-privilege GitHub Apps (D-ab), installed where PRD 11.1 says, with keys only in Azure Key Vault, synced by ESO, a branch protection on the state repo and a tested key rotation.

### ST-08-01-01 — Repos `bhhc-wc/opencp`, `bhhc-wc/opencp-state-dev`, `bhhc-wc/opencp-requests-demo` exist; `opencp-gates`, `opencp-reader` and `opencp-state-writer` Apps created with least privilege, installed, keys in Key Vault; state repo branch protection on

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | U |
| Tasks | TK-0801, TK-0802, TK-0803, TK-0804, TK-0822 |

**Story.** As the openCP lead, I want one narrowly scoped GitHub App per job whose keys live only in Key Vault, so that every bot action is traceable and no long-lived token exists anywhere.

**Acceptance criteria.**
- Given the GitHub org, when I list its Apps, then `opencp-gates` has only Checks write, Pull requests write, Contents read, Metadata read and org Members read, `opencp-reader` has only Contents read and Metadata read, and `opencp-state-writer` has only Contents write and Metadata read (Pull requests write is added in M2, D-ab).
- Given the installations, when I list them, then `opencp-gates` is on `bhhc-wc/opencp` and the overlay repos, `opencp-reader` is on `bhhc-wc/opencp`, the overlay repos and `bhhc-wc/opencp-state-dev`, and `opencp-state-writer` is on `bhhc-wc/opencp-state-dev` only.
- Given Key Vault, when ESO syncs, then the runner namespace and `opencp-system` hold the keys as Secrets, and no key exists in git or in GitHub secrets.
- Given `opencp-state` `main`, when a human pushes or force-pushes, then GitHub refuses it.
- Given the rotation runbook, when it is followed, then tokens keep minting during and after the switch.

#### TK-0801 — Create and install the three GitHub Apps

| Field | Value |
|---|---|
| Parent | ST-08-01-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | ST-00-01-01, TK-0822, ST-09-01-01 |
| Refs | D-l, D-e, K-21, R8 |
| Files | `tests/e2e/github-apps.sh` |

**Goal.** The non-prod App set `opencp-gates-nonprod`, `opencp-reader-nonprod` and `opencp-state-writer-nonprod` (shared by dev and test; prod gets its own `-prod` set later; D-af, D-ag) exists in the org with exactly the permissions in PRD 11.1 (D-ab), are installed on exactly the right repos, and their private keys and IDs are in Azure Key Vault before the Argo CD seed needs them (TK-0907).

**Context.** The org name and repo names come from `build-docs/install-facts.md` (TK-0002). Apps are created in the GitHub UI (Org settings → Developer settings → GitHub Apps). No webhook is needed (D-f): untick "Active" under Webhook. `opencp-gates` installs on `bhhc-wc/opencp` and `opencp-requests-demo` (and later overlay repos). `opencp-reader` installs on `bhhc-wc/opencp`, `opencp-requests-demo` and `opencp-state`; Argo CD #1/#2 and the merge runners read with it (D-ab). `opencp-state-writer` installs on `opencp-state` only. New Apps and repos go through the git-governance repo (BL-012). The repos come from TK-0822. Key Vault comes from ST-09-01-01. Never download a key to a shared disk: generate it in the App settings page, `az keyvault secret set --file`, then delete the local file (`shred -u`). Key Vault secret names: `github-app-opencp-<app>-key` and `github-app-opencp-<app>-id` for `<app>` = `gates`, `reader`, `state-writer` (six secrets). The `opencp-runners` App is created by EP-09 (TK-0915), not this task.

**Steps.**
1. Write `tests/e2e/github-apps.sh` first (see TDD). It uses `gh api` with your own login, reads the App slugs and repo names from env vars (`OPENCP_ORG`, `GATES_APP_SLUG`, `READER_APP_SLUG`, `STATE_APP_SLUG`), and checks permissions and installation repo lists.
2. Create `opencp-gates-nonprod`: Checks read/write, Pull requests read/write, Contents read, Metadata read, org Members read; webhook off; "Only on this account".
3. Create `opencp-reader-nonprod`: Contents read, Metadata read; webhook off; "Only on this account".
3a. Create `opencp-state-writer-nonprod`: Contents read/write, Metadata read; webhook off; "Only on this account".
4. Install each App with "Only select repositories" and pick the repos above.
5. Generate one private key per App; upload keys and App IDs to Key Vault with `az keyvault secret set`; `shred -u` the local files.
6. Write the App IDs and installation IDs (not keys) into `docs/decisions.md` under a "GitHub Apps" heading.
7. Run the check script until it passes.

**TDD.**
- **RED** — Write: `tests/e2e/github-apps.sh`. Cases: App `opencp-gates` exists; its `permissions` object equals `{checks: write, pull_requests: write, contents: read, metadata: read, members: read}` exactly; App `opencp-reader` permissions equal `{contents: read, metadata: read}` exactly; App `opencp-state-writer` permissions equal `{contents: write, metadata: read}` exactly; `opencp-state-writer` installation repo list is exactly `[opencp-state-${OPENCP_ENV}]`; `opencp-gates` installation repo list contains `opencp` (that is `bhhc-wc/opencp`) and `opencp-requests-demo` and not `opencp-state-${OPENCP_ENV}`; `opencp-reader` installation repo list contains `opencp`, `opencp-requests-demo` and `opencp-state-${OPENCP_ENV}`; Key Vault has the six secrets (`az keyvault secret show`, names only). Run: `bash tests/e2e/github-apps.sh` → must FAIL (Apps do not exist yet; `gh api /orgs/$OPENCP_ORG/installations` lists neither).
- **GREEN** — Implement: create and install the three Apps per Steps. Run: `bash tests/e2e/github-apps.sh` → must PASS.
- **REFACTOR** — Move repeated `gh api ... --jq` calls into one helper function; make the script print one line per check (`ok`/`FAIL`).

**Done when.**
- [ ] The three Apps exist with exactly the PRD 11.1 permissions and no webhook.
- [ ] Installations match the repo lists above.
- [ ] App IDs and installation IDs are in `docs/decisions.md`; keys are in Key Vault only; no private key is in any repo or on disk.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The `gh api` endpoint that lists an App's installation repos with a user token (`GET /user/installations/{installation_id}/repositories` vs the org installations list) `# VERIFY`. The org Members permission name in the App settings. GitHub App names are unique across all of GitHub: check that the `-nonprod` names are free, otherwise add an org prefix, and record the final names and slugs in `docs/decisions.md` (D-ag) `# VERIFY`.

#### TK-0802 — Sync the App keys from Key Vault into the cluster with ESO

| Field | Value |
|---|---|
| Parent | ST-08-01-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2.5h |
| Depends on | TK-0801, ST-09-01-01, ST-09-03-01, TK-0908 |
| Refs | D-l, D-m, D-x, K-21, R8 |
| Files | `plugins/github/install/externalsecrets.yaml`, `plugins/github/install/application.yaml`, `tests/e2e/github-app-secrets.sh` |

**Goal.** ESO keeps the App keys (uploaded to Key Vault in TK-0801) as Secrets: `github-app-gates`, `github-app-reader` and `github-app-state-writer` in `opencp-runners`, and `github-app-state-writer` in `opencp-system`. This task is the only owner of these Secrets; the PR scale set mounts only `github-app-gates`, the merge scale set mounts `github-app-state-writer` and `github-app-reader` (D-x). The Argo CD repo credentials built from the reader key are owned by EP-09 (TK-0907, TK-0911, TK-0917).

**Context.** Path per PRD 11.2: Key Vault → `ClusterSecretStore azure-kv` (ST-09-03-01) → one `ExternalSecret` per consumer. Runner pods mount the Secret read-only (D-x); the mount path is frozen in `docs/interfaces.md` item 9 (ST-00-04-01). Each Secret has two keys: `app-id` and `private-key.pem`. Key Vault secret names: the six from TK-0801 (write the final names in `docs/decisions.md`). The keys are already in Key Vault (TK-0801). The namespaces exist from TK-0908 (base namespaces).

**Steps.**
1. Write `tests/e2e/github-app-secrets.sh` first (see TDD).
2. Confirm the six Key Vault secrets from TK-0801 exist (names only).
3. Write `plugins/github/install/externalsecrets.yaml`: `ExternalSecret` `github-app-gates`, `github-app-reader` and `github-app-state-writer` in `opencp-runners`, `github-app-state-writer` in `opencp-system`, all from `ClusterSecretStore azure-kv`, `refreshInterval` 1h.
4. Write `plugins/github/install/application.yaml`: Argo CD #1 `Application` for `plugins/github/install/`, sync wave 2.
5. Commit, let Argo CD #1 sync, run the check script.

**TDD.**
- **RED** — Write: `tests/e2e/github-app-secrets.sh`. Cases: Key Vault has the six secrets (`az keyvault secret show`); `ExternalSecret` objects report condition `Ready=True`; Secret `github-app-gates` in `opencp-runners` has keys `app-id` and `private-key.pem`; Secret `github-app-state-writer` exists in both namespaces; the key in the Secret can mint a JWT that `GET /app` accepts (use `openssl` + `curl`, print only the App slug); `git grep -I "BEGIN RSA PRIVATE KEY\|BEGIN PRIVATE KEY"` in the openCP repo finds nothing; `gh secret list` on `bhhc-wc/opencp` and the overlay repos shows no App key. Run: `bash tests/e2e/github-app-secrets.sh` → must FAIL (no Key Vault secrets, no ExternalSecrets).
- **GREEN** — Implement: Steps 2 to 5. Run: `bash tests/e2e/github-app-secrets.sh` → must PASS.
- **REFACTOR** — Keep one `ExternalSecret` template shape for all four objects; the check script uses the same helper for each namespace.

**Done when.**
- [ ] The Secrets come only from the six Key Vault secrets of TK-0801.
- [ ] Four `ExternalSecret` objects are `Ready`; the Secrets hold `app-id` and `private-key.pem`.
- [ ] A JWT made from the synced key is accepted by `GET /app`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `ExternalSecret` apiVersion on the pinned ESO version (`external-secrets.io/v1beta1` or `v1`) `# VERIFY`. Whether multi-line PEM survives Key Vault → ESO unchanged (test the JWT step; if not, store base64 and decode with `decodingStrategy`) `# VERIFY`. Whether `plugins/github/install/` is the right home versus `plugins/external-secrets/install/` (both lane U).

#### TK-0803 — Protect `main` on the state repo

| Field | Value |
|---|---|
| Parent | ST-08-01-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 1.5h |
| Depends on | TK-0801 |
| Refs | D-l, K-21, R8 |
| Files | `tests/e2e/state-branch-protection.sh` |

**Goal.** On `opencp-state`, only `opencp-state-writer` can push to `main`; force push and branch deletion are blocked for everyone.

**Context.** Use a repository ruleset (or classic branch protection with "Restrict who can push" listing the App). The App must be on the bypass list or the allowed-pushers list, so its installation token can push directly without a PR. Humans (including you) must be refused. Keep an admin break-glass path documented, not used.

**Steps.**
1. Write `tests/e2e/state-branch-protection.sh` first.
2. Create a ruleset on `opencp-state` targeting `main`: restrict updates, block force pushes, restrict deletions; bypass actor = the `opencp-state-writer` App only.
3. Write the ruleset ID and the break-glass procedure in `docs/decisions.md`.
4. Run the check script.

**TDD.**
- **RED** — Write: `tests/e2e/state-branch-protection.sh`. Cases: `gh api repos/$OPENCP_ORG/opencp-state-${OPENCP_ENV}/rulesets` shows a ruleset on `refs/heads/main` with rules `update`, `non_fast_forward`, `deletion`; its bypass list contains only the state-writer App; a push of a throwaway commit to `main` with your own credentials is refused (clone to a temp dir, commit, `git push` exit code non-zero); `git push --force` refused; a push with a state-writer installation token (minted with the Key Vault key, never printed) succeeds and is then reverted by the same token. Run: `bash tests/e2e/state-branch-protection.sh` → must FAIL (no ruleset; the human push succeeds).
- **GREEN** — Implement: Steps 2 and 3. Run: `bash tests/e2e/state-branch-protection.sh` → must PASS.
- **REFACTOR** — Clean up temp clones in a `trap`; make the token mint a shared function reused by TK-0804.

**Done when.**
- [ ] Human push and force push to `opencp-state` `main` are refused.
- [ ] A state-writer installation token push succeeds.
- [ ] Ruleset ID and break-glass steps are in `docs/decisions.md`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Ruleset rule type names and whether a GitHub App can be a bypass actor on your plan (`bypass_actors[].actor_type: Integration`) `# VERIFY`. If rulesets are not available on private repos for your plan, use classic branch protection `restrictions.apps` `# VERIFY`.

#### TK-0804 — Write and rehearse the App key rotation runbook

| Field | Value |
|---|---|
| Parent | ST-08-01-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 1.5h |
| Depends on | TK-0802 |
| Refs | D-l, D-m, K-21, R8 |
| Files | `docs/runbooks/github-app-key-rotation.md`, `tests/e2e/github-app-key-rotation.sh` |

**Goal.** A short runbook rotates an App key with no downtime (add a second key, switch Key Vault, wait for ESO, delete the old key), and one real rotation of `opencp-gates` proves it.

**Context.** PRD 11.1: "add a second key, switch Key Vault, delete the old key". GitHub accepts any of an App's active keys, so tokens keep minting while both exist. ESO picks up the new value at its refresh interval or when forced (annotate the `ExternalSecret`). Runner pods read the key at use time from the mounted file, so no restart is needed if the projected Secret updates. `docs/runbooks/` has no owner in PRD 12.3; this task writes only this one file.

**Steps.**
1. Write `tests/e2e/github-app-key-rotation.sh` first: it records the SHA-256 fingerprint of the key in Secret `github-app-gates`, and checks a JWT from that key works.
2. Write the runbook: preconditions, the six commands, how to check, how to roll back (keep the old key until step 6).
3. Rotate `opencp-gates` by following the runbook word for word.
4. Run the check script with `EXPECT_NEW_KEY=1`.

**TDD.**
- **RED** — Write: `tests/e2e/github-app-key-rotation.sh`. Cases: with `EXPECT_NEW_KEY=1` and `OLD_FINGERPRINT=<value recorded before>`, the Secret's key fingerprint differs from the old one; a JWT from the Secret's key is accepted by `GET /app`; the App's key list (UI check recorded in the script output as a manual step, or `gh api` if available) shows one key. Run: `EXPECT_NEW_KEY=1 OLD_FINGERPRINT=<fp> bash tests/e2e/github-app-key-rotation.sh` → must FAIL (key not rotated yet; fingerprints equal).
- **GREEN** — Implement: write the runbook and perform the rotation. Run: same command → must PASS.
- **REFACTOR** — Trim the runbook to numbered commands plus one check line each.

**Done when.**
- [ ] `docs/runbooks/github-app-key-rotation.md` exists with add, switch, wait, verify, delete, rollback steps.
- [ ] One real rotation of `opencp-gates` done; tokens minted before and after.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether the REST API lists or deletes App private keys (likely UI only) `# VERIFY`. The ESO force-refresh annotation name (`force-sync`) on the pinned ESO version `# VERIFY`. Whether the kubelet refreshes a mounted Secret file without a pod restart in the ARC runner pod spec (no `subPath`) `# VERIFY`.

#### TK-0822 — Create the state and demo repos and seed `custom/` in `bhhc-wc/opencp`

| Field | Value |
|---|---|
| Parent | ST-08-01-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 1.5h |
| Depends on | ST-00-01-01, ST-00-04-02 |
| Refs | D-k, D-t, D-u, D-l, BL-012 |
| Files | `tests/e2e/github/repos.sh` |

**Goal.** `bhhc-wc/opencp-state-dev`, `bhhc-wc/opencp` and `bhhc-wc/opencp-requests-demo` exist in the GitHub org with the right visibility, default branch `main` and protection, and `bhhc-wc/opencp` holds the real `custom/` content for the live install.

**Context.** PRD 12.1 lists the repos; no other task creates them. `bhhc-wc/opencp` is the company's full copy of the product (D-u); you request it through the git-governance repo and push the product code to it by hand. Its `custom/` content comes from the sample custom folder (ST-00-04-02) with real values: `bindings.yaml` (PRD 4.4), `Actor/team-payments` (its `identity.group` = a real GitHub team), `Target/aks-cp-dev` (type `cluster`), `Target/azure-sandbox-dev` (type `cloud-account`, the sandbox subscription region), `Source/team-payments` (repo `opencp-requests-demo`, `owner: Actor/team-payments`, `controlNamespace: src-team-payments`), and the M1 Policies (ST-03-01-01). `opencp-requests-demo` gets `requests/` and the caller workflow later (ST-08-05-01). The org is `bhhc-wc`; new repos are requested through the git-governance repo (BL-012). Company content never goes to the public `opencpdev/opencp` (Q-24: you push by hand, with care). Only the check script is committed here.

**Steps.**
1. Write `tests/e2e/github/repos.sh` first.
2. Request `bhhc-wc/opencp-state-dev` and `bhhc-wc/opencp-requests-demo` (private, README on `main`) through the git-governance repo; request `bhhc-wc/opencp` (private) through the git-governance repo too, then push the product code to it.
3. Push the `custom/` content to `bhhc-wc/opencp`.
4. Protect `main` on all three: PRs with one approval required on `bhhc-wc/opencp` and `opencp-requests-demo` (the e2e scripts never bypass this: they wait for your approval, which is also what the demo shows); on `opencp-state` the push restriction to `opencp-state-writer` is set in TK-0803 after the App exists.
5. Create the GitHub team used by `Actor/team-payments`.

**TDD.**
- **RED** — Write: `tests/e2e/github/repos.sh`. Cases: `gh repo view` succeeds for all three; default branch is `main`; `bhhc-wc/opencp` contains `custom/bindings.yaml`, `custom/sources/team-payments.yaml`, both Targets and the Actor; `gh api repos/bhhc-wc/opencp/branches/main/protection` shows required PR reviews; the team in `identity.group` exists. Run: `ORG=<org> bash tests/e2e/github/repos.sh` → must FAIL (repos missing).
- **GREEN** — Implement: steps 2 to 5. Run: `ORG=<org> bash tests/e2e/github/repos.sh` → must PASS.
- **REFACTOR** — Run `task catalog:build CUSTOM=<clone of bhhc-wc/opencp>/custom` once; it validates every object and resolves every reference.

**Done when.**
- [ ] `bhhc-wc/opencp`, `bhhc-wc/opencp-state-dev` and `bhhc-wc/opencp-requests-demo` exist with `main` protected.
- [ ] `bhhc-wc/opencp/custom/` validates with `task catalog:build`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Org name and who can create repos and teams (BL-012).

### ST-08-01-02 — The M2 Apps `opencp-bot` (release-fetch and plugin-vendor PRs) and `opencp-agent` (request-author agent PRs) are created with least privilege, installed, keys in Key Vault (D-ab, BL-026)

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | U |
| Tasks | TK-0825 |

**Story.** As the openCP lead, I want the two v1 robots to exist before the release fetch and the agent need them, so that no M2 task stalls on a missing App.

**Acceptance criteria.**
- Given the non-prod App set, when the check runs, then `opencp-bot-nonprod` is installed on `bhhc-wc/opencp` only and `opencp-agent-nonprod` on the request repos only, each with Contents: write, Pull requests: write, Metadata: read and nothing more, and both keys are in Key Vault.

#### TK-0825 — Create and install the `opencp-bot` and `opencp-agent` Apps (non-prod set)

| Field | Value |
|---|---|
| Parent | ST-08-01-02 |
| Milestone | M2 |
| Lane | U |
| Estimate | 1h |
| Depends on | ST-08-01-01 |
| Refs | D-ab, D-af, D-ag, D-l, BL-026 |
| Files | `tests/e2e/platform/apps-m2.sh` |

**Goal.** `opencp-bot-nonprod` (release-fetch and plugin-vendor PRs on `bhhc-wc/opencp`, used by TK-1508 and TK-1410 on the `opencp-ops-<env>` runners) and `opencp-agent-nonprod` (the request-author agent's PRs in request repos, TK-1603/TK-1604) exist with least privilege, and their keys are in Key Vault.

**Context.** Same way as TK-0801: created through the git-governance repo; names carry the App-set suffix (`-nonprod`, D-ag); GitHub App names are unique across GitHub, so use the org prefix if a name is taken and record the final slugs in `build-docs/install-facts.md`. Permissions (PRD 11.1): both Contents: write, Pull requests: write, Metadata: read. Install `opencp-bot` only on `bhhc-wc/opencp`; `opencp-agent` only on the request repos (today `bhhc-wc/opencp-requests-demo`). Keys go only to Key Vault as `github-app-opencp-bot-key`/`-id` and `github-app-opencp-agent-key`/`-id` (the bot key is synced by TK-0940); never to git or GitHub secrets. A human approves every PR either App opens.

**Steps.**
1. Write the RED check first.
2. Create both Apps, install them, store the keys in Key Vault.
3. Run GREEN.

**TDD.**
- **RED** — Write: `tests/e2e/platform/apps-m2.sh`. Cases: both Apps exist (`gh api /orgs/bhhc-wc/installations` lists their slugs); `opencp-bot-nonprod` repo list is exactly `[opencp]`; `opencp-agent-nonprod` repo list is exactly the request repos and does not include `opencp` or any state repo; each App's permissions are exactly contents=write, pull_requests=write, metadata=read; the four Key Vault secrets exist (`az keyvault secret show`). Run: `bash tests/e2e/platform/apps-m2.sh` → must FAIL (Apps missing).
- **GREEN** — Implement: steps 2. Run: `bash tests/e2e/platform/apps-m2.sh` → must PASS.
- **REFACTOR** — Share the installation-check helper with TK-0801's check script.

**Done when.**
- [ ] Both Apps exist, installed only where stated, with exactly the stated permissions.
- [ ] Both keys are in Key Vault, nowhere else.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The final App slugs (org prefix if the names are taken) `# VERIFY`.

## FT-08-02 — Adapter

The `github` adapter for the `git-platform` port: one Python CLI with the seven frozen commands (PRD 13.3: the five originals plus `pr-for-commit` and `credential`), minting installation tokens from an App key, tested offline with recorded HTTP responses.

### ST-08-02-01 — `plugins/github/adapters/git-platform` with the frozen commands, App-token based, tested offline with recorded HTTP

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0805, TK-0806, TK-0807, TK-0808 |

**Story.** As the render and gate tooling, I want one adapter that speaks to GitHub through short-lived App tokens, so that no other code knows GitHub's API and no PAT is needed.

**Acceptance criteria.**
- Given an App key file and App ID, when a command runs, then the adapter mints a JWT, finds the installation for the target repo, exchanges it for an installation token, and never prints the token.
- Given recorded HTTP responses, when the test table runs offline, then `comment-pr`, `set-status`, `open-pr`, `get-approvals` and `push` produce the expected requests and outputs.
- Given any GitHub error, when a command fails, then it exits `2` with a one-line reason; a bad user input exits `1`.

#### TK-0805 — Mint installation tokens from an App key

| Field | Value |
|---|---|
| Parent | ST-08-02-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | ST-00-04-01, ST-00-02-02 |
| Refs | D-l, D-x, K-09, K-21, R8 |
| Files | `plugins/github/plugin.yaml`, `plugins/github/adapters/git-platform/git_platform/__init__.py`, `plugins/github/adapters/git-platform/git_platform/auth.py`, `plugins/github/adapters/git-platform/git_platform/http.py`, `plugins/github/adapters/git-platform/tests/test_auth.py`, `plugins/github/adapters/git-platform/tests/fixtures/http/auth/` |

**Goal.** A small library mints a GitHub App JWT, resolves the installation for `owner/repo`, and returns a cached installation token, using only recorded HTTP in tests.

**Context.** The App key and App ID are read from the mounted Secret path frozen in `docs/interfaces.md` item 9 (D-x), passed as `--app-dir <path>` (files `app-id`, `private-key.pem`) or env `OPENCP_GITHUB_APP_DIR`. Flow: JWT (RS256, `iss` = App ID, `iat` = now − 60 s, `exp` = now + 9 min) → `GET /repos/{owner}/{repo}/installation` → `POST /app/installations/{id}/access_tokens` → token valid about 1 hour. Cache per installation until 5 minutes before `expires_at`. All HTTP goes through one `http.py` transport class so tests swap in a recorder that replays JSON files from `tests/fixtures/http/`. Base URL is a setting (`--api-url`, default `https://api.github.com`). Python deps: `PyJWT` and `cryptography` (must also be in the runner image, TK-0809). Tests generate a throwaway RSA key at test time; no key is committed. `plugin.yaml` declares `provides.adapters: [git-platform]` (see PRD 7.3 shape).

**Steps.**
1. Write the tests and the recorded fixtures first.
2. `http.py`: `Transport` with `request(method, path, json=None, token=None) -> (status, json)`; a `ReplayTransport` for tests that matches method + path and fails on any unrecorded call.
3. `auth.py`: `make_jwt(app_id, key_pem, now)`, `installation_id(transport, owner, repo, jwt)`, `installation_token(...)` with cache; clock injected for tests.
4. Write `plugins/github/plugin.yaml` (`kind: Plugin`, name `github`, `provides.adapters: [git-platform]`, `install: true` for the ESO objects in TK-0802).

**TDD.**
- **RED** — Write: `plugins/github/adapters/git-platform/tests/test_auth.py`, fixtures `tests/fixtures/http/auth/installation.json`, `access_tokens.json`, `installation_404.json`. Cases: JWT header `alg=RS256`; claims `iss` = app id, `iat` = now−60, `exp` = now+540; JWT verifies with the public half of the test key; installation lookup sends `Authorization: Bearer <jwt>` to `/repos/o/r/installation`; token exchange returns the token from the fixture; second call within validity makes no HTTP call (cache); call after `expires_at − 5 min` makes a new exchange; 404 on installation raises `AdapterError` with exit code 2 and message naming `o/r`; the token string never appears in `repr()` or log output (caplog). Run: `pytest -q plugins/github/adapters/git-platform/tests/test_auth.py` → must FAIL (`ModuleNotFoundError: git_platform`).
- **GREEN** — Implement: `http.py`, `auth.py`, `plugin.yaml`. Run: `pytest -q plugins/github/adapters/git-platform/tests/test_auth.py` → must PASS.
- **REFACTOR** — One `Token` dataclass with a redacting `__repr__`; constants for the clock skew and refresh margin.

**Done when.**
- [ ] JWT, installation lookup, token exchange and cache are tested offline; no network call in tests (replay fails on unrecorded calls).
- [ ] No private key or token is committed; tokens are redacted in logs.
- [ ] `plugins/github/plugin.yaml` declares the `git-platform` adapter.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** JWT `exp` maximum (GitHub documents 10 minutes) and recommended `iat` back-dating `# VERIFY`. Whether `PyJWT` + `cryptography` are acceptable deps versus `openssl` subprocess (record in `docs/decisions.md`). `plugins/*/plugin.yaml` has no owning lane in PRD 12.3; this task writes it for the adapter-only part.

#### TK-0806 — Implement `comment-pr` and `set-status`

| Field | Value |
|---|---|
| Parent | ST-08-02-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | TK-0805 |
| Refs | K-25, R4, R8 |
| Files | `plugins/github/adapters/git-platform/git_platform/cli.py`, `plugins/github/adapters/git-platform/git_platform/pulls.py`, `plugins/github/adapters/git-platform/git_platform/checks.py`, `plugins/github/adapters/git-platform/tests/test_comment_status.py`, `plugins/github/adapters/git-platform/tests/fixtures/http/comment_status/` |

**Goal.** `comment-pr` posts or updates one openCP comment per PR, and `set-status` creates or updates a check run on a commit, with the arguments frozen in `docs/interfaces.md` item 8.

**Context.** Command shape (use the exact flags from `docs/interfaces.md`; these are the expected ones): `git-platform comment-pr --repo o/r --pr N --body-file F` and `git-platform set-status --repo o/r --sha S --name opencp-gates --conclusion success|failure|neutral --title T --summary-file F`. `comment-pr` finds an earlier comment by the `opencp-gates` App that starts with the hidden marker `<!-- opencp:gates -->` and edits it (`PATCH /repos/{o}/{r}/issues/comments/{id}`) instead of posting a new one each push; else `POST /repos/{o}/{r}/issues/{n}/comments`. `set-status` uses `POST /repos/{o}/{r}/check-runs` with `status: completed`. GitHub limits check-run output and comment body size; truncate with a clear "truncated, see job log" line. Exit codes: 0 ok, 1 bad input (missing file, bad conclusion), 2 GitHub/tool error.

**Steps.**
1. Write tests and fixtures first.
2. `cli.py`: `argparse` with five subcommands (the other three stubbed to exit 2 "not implemented" until TK-0807/TK-0808).
3. `pulls.py`: list comments (paginate), find marker, create or update.
4. `checks.py`: create check run with output title/summary.

**TDD.**
- **RED** — Write: `plugins/github/adapters/git-platform/tests/test_comment_status.py` with replay fixtures. Cases: first `comment-pr` posts a new comment whose body starts with the marker; second `comment-pr` on the same PR patches the existing comment id (no POST recorded → replay fails if POST happens); comments from other users with the marker are ignored; pagination over two pages finds the marker on page 2; body over the size limit is truncated with the notice; `set-status --conclusion failure` sends `status=completed`, `conclusion=failure`, `head_sha`, `name`, `output.title`, `output.summary`; invalid conclusion exits 1; GitHub 422 exits 2 with one-line reason. Run: `pytest -q plugins/github/adapters/git-platform/tests/test_comment_status.py` → must FAIL (no `cli`, `pulls`, `checks`).
- **GREEN** — Implement: `cli.py`, `pulls.py`, `checks.py`. Run: `pytest -q plugins/github/adapters/git-platform/tests/` → must PASS.
- **REFACTOR** — Shared pagination helper in `http.py`; one place for exit-code mapping.

**Done when.**
- [ ] `comment-pr` creates once, then updates the same comment.
- [ ] `set-status` creates a completed check run with title and summary.
- [ ] Exit codes 0/1/2 follow PRD 8.2.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Check-run `output.summary` and issue comment body size limits (believed 65535 characters) `# VERIFY`. Whether a check run created by an App on a commit in a fork PR is allowed (only same-repo PRs are in scope for v1) `# VERIFY`.

#### TK-0807 — Implement `open-pr` and `get-approvals`

| Field | Value |
|---|---|
| Parent | ST-08-02-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0806 |
| Refs | K-19, K-26, R5, R8 |
| Files | `plugins/github/adapters/git-platform/git_platform/cli.py`, `plugins/github/adapters/git-platform/git_platform/pulls.py`, `plugins/github/adapters/git-platform/tests/test_open_pr_approvals.py`, `plugins/github/adapters/git-platform/tests/fixtures/http/open_pr_approvals/` |

**Goal.** `open-pr` opens (or reuses) a PR from an existing branch, and `get-approvals` prints the current approvers of a PR as YAML.

**Context.** `open-pr --repo o/r --head B --base main --title T --body-file F` → `POST /repos/{o}/{r}/pulls`; if GitHub answers 422 "A pull request already exists", find it with `GET /repos/{o}/{r}/pulls?head=o:B&state=open` and update its body; print `{number, url}` as YAML. `get-approvals --repo o/r --pr N` → `GET /repos/{o}/{r}/pulls/{n}/reviews` (paginated); keep the latest review per user; print `approvers: [login...]` sorted, with `dismissed`/`changes_requested` users excluded. Group membership for deletion `block` mode is checked by the caller in ST-06-05-02 (M2), not here. Used in M2 by release fetch (EP-15), plugin vendor (EP-14), rerender (EP-07) and deletion approvals (EP-06).

**Steps.**
1. Write tests and fixtures first.
2. Add both subcommands to `cli.py` and the API calls to `pulls.py`.

**TDD.**
- **RED** — Write: `plugins/github/adapters/git-platform/tests/test_open_pr_approvals.py`. Cases: `open-pr` posts title/head/base/body and prints number and url; existing PR (422 fixture) is found and its body patched, same number printed; `get-approvals` with reviews `[alice APPROVED, bob CHANGES_REQUESTED, alice COMMENTED, carol APPROVED then DISMISSED]` prints `approvers: [alice]`; empty reviews prints `approvers: []`; output is sorted and stable byte for byte. Run: `pytest -q plugins/github/adapters/git-platform/tests/test_open_pr_approvals.py` → must FAIL (subcommands exit 2 "not implemented").
- **GREEN** — Implement: `open-pr`, `get-approvals`. Run: `pytest -q plugins/github/adapters/git-platform/tests/` → must PASS.
- **REFACTOR** — Reuse the YAML printer (sorted keys) from one helper.

**Done when.**
- [ ] `open-pr` is idempotent for the same head branch.
- [ ] `get-approvals` reflects the latest review per user.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** How a COMMENTED review after an APPROVED one affects "latest state" (GitHub keeps approval) — test fixture must match real behaviour `# VERIFY`. Checking Actor-group membership in M2 uses the org Members read permission that `opencp-gates` has (PRD 11.1).

#### TK-0808 — Implement `push` and a git credential helper

| Field | Value |
|---|---|
| Parent | ST-08-02-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0806 |
| Refs | D-l, D-aa, K-16, K-21, R7, R8 |
| Files | `plugins/github/adapters/git-platform/git_platform/cli.py`, `plugins/github/adapters/git-platform/git_platform/push.py`, `plugins/github/adapters/git-platform/bin/git-platform`, `plugins/github/adapters/git-platform/tests/test_push.py` |

**Goal.** `push` pushes a local branch to GitHub with an installation token that never appears in output, and a `credential` helper lets plain `git clone`/`git fetch` in workflows use App tokens.

**Context.** `push --repo o/r --dir D --branch main [--remote-url URL]`: runs `git -C D push <url> HEAD:refs/heads/<branch>` with the token passed through a git credential helper (`git -c credential.helper='!git-platform credential --app-dir ...'`), not in the URL, so it is never in `ps` output or logs. A rejected non-fast-forward push exits 1 with reason `push-rejected` so `state:commit` (ST-07-01-01) can fetch, re-apply and retry. `credential` implements git's credential helper protocol (`get` → prints `username=x-access-token` and `password=<token>` for host `github.com`; ignores `store`/`erase`). `--remote-url` lets tests push to a local bare repo. `bin/git-platform` is a tiny shell wrapper calling `python3 -m git_platform.cli`. In M1 render commits are pushed this way (D-aa); M2 API commits are TK-0818.

**Steps.**
1. Write tests first, using `tmp_path` bare repos and a fake token source.
2. `push.py`: build the git command with the helper; map exit status and stderr (`[rejected]`, `non-fast-forward`) to exit codes.
3. `credential` subcommand in `cli.py`.
4. `bin/git-platform` wrapper (executable).

**TDD.**
- **RED** — Write: `plugins/github/adapters/git-platform/tests/test_push.py`. Cases: push of a new commit to a local bare repo via `--remote-url file://...` succeeds and the bare repo's `main` equals the local HEAD; a push behind the remote exits 1 with `push-rejected`; a missing `--dir` exits 1; the fake token string appears nowhere in captured stdout/stderr or in the git command line list; `credential get` with `host=github.com` on stdin prints `username=x-access-token` and `password=<token>`; `credential get` for another host prints nothing. Run: `pytest -q plugins/github/adapters/git-platform/tests/test_push.py` → must FAIL (`push` exits 2 "not implemented").
- **GREEN** — Implement: `push.py`, `credential`, wrapper. Run: `pytest -q plugins/github/adapters/git-platform/tests/` → must PASS (whole adapter table green).
- **REFACTOR** — Put the seven commands' argument specs in one table that `docs/interfaces.md` item 8 can be checked against; remove dead stubs.

**Done when.**
- [ ] All seven commands implemented (incl. `pr-for-commit`: `GET /repos/{repo}/commits/{sha}/pulls`, `# VERIFY`); the full adapter test suite passes offline.
- [ ] Rejected pushes exit 1 with `push-rejected`; tokens never logged.
- [ ] `bin/git-platform` runs `--help` listing exactly the seven frozen commands `comment-pr set-status open-pr get-approvals push pr-for-commit credential` (PRD 13.3).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `credential` and `pr-for-commit` are frozen in PRD 13.3 (both are frozen git-platform adapter commands; check their arguments against `docs/interfaces.md` item 8 and record any answer in `docs/decisions.md`).

## FT-08-03 — Runner image

One container image with every tool the gates and render need, built from `images/runner/Dockerfile`, pushed to ACR and used by the ARC runner scale set.

### ST-08-03-01 — Runner tools image (cue, task, python, kubectl, yq, jq, gh, crossplane CLI, bats) built, pushed to ACR, used by every runner scale set (`opencp-pr`, `opencp-merge`; `opencp-ops` in M2)

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B, U |
| Tasks | TK-0809, TK-0810 |

**Story.** As the workflows, I want a runner image with pinned tools and the `github` adapter inside, so that every job runs the same tool versions as local development.

**Acceptance criteria.**
- Given the Dockerfile, when the container test runs, then every tool exists and reports the version in `.tool-versions`.
- Given ACR, when the scale set starts a runner, then the runner pod uses the image from ACR.

#### TK-0809 — Write the runner tools image and its container test

| Field | Value |
|---|---|
| Parent | ST-08-03-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | ST-00-02-01, TK-0808 |
| Refs | D-f, D-x, K-25, R8 |
| Files | `images/runner/Dockerfile`, `images/runner/requirements.txt`, `images/runner/tests/runner-image.bats`, `images/runner/README.md` |

**Goal.** `images/runner/Dockerfile` builds an ARC-compatible runner image with cue, task, python (with pytest, PyYAML, PyJWT, cryptography), kubectl, yq, jq, gh, crossplane CLI, bats and actionlint at the versions in `.tool-versions`, plus the `github` adapter at `/opt/opencp/git-platform`.

**Context.** Base on the official ARC runner image (`ghcr.io/actions/actions-runner:<tag>`, tag pinned). Tool versions come from `.tool-versions` (ST-00-02-01) via build args; the test reads `.tool-versions` too, so they cannot drift. Build context is the repo root so the Dockerfile can `COPY plugins/github/adapters/git-platform /opt/opencp/git-platform` and put `bin/git-platform` on `PATH`. This solves "how does a workflow get a token before the openCP repo is checked out". Download binaries over HTTPS with a pinned checksum per tool (`sha256sum -c`). Runs as the non-root `runner` user. No secrets in the image.

**Steps.**
1. Write `images/runner/tests/runner-image.bats` first.
2. Write the Dockerfile (multi-stage: download/verify stage, final stage), `requirements.txt` with pinned versions.
3. `README.md`: build command, test command, how versions flow from `.tool-versions`.

**TDD.**
- **RED** — Write: `images/runner/tests/runner-image.bats`. Cases: image `opencp-runner:test` exists; for each tool in `cue task python3 kubectl yq jq gh crossplane bats actionlint` the binary runs inside the container and its version output contains the version from `.tool-versions`; `python3 -c 'import jwt, cryptography, yaml, pytest'` succeeds; `git-platform --help` lists the seven frozen commands (PRD 13.3); `id -u` is not 0; `/home/runner/run.sh` exists. Run: `docker build -f images/runner/Dockerfile -t opencp-runner:test . ; bats images/runner/tests/runner-image.bats` → must FAIL (no Dockerfile; build fails, first test fails).
- **GREEN** — Implement: Dockerfile, requirements, README. Run: `docker build -f images/runner/Dockerfile -t opencp-runner:test . && bats images/runner/tests/runner-image.bats` → must PASS.
- **REFACTOR** — One build-arg block generated from `.tool-versions` order; drop unused layers; image size noted in README.

**Done when.**
- [ ] Image builds locally from the repo root.
- [ ] Container test passes for every tool and the adapter.
- [ ] No tool is installed without a pinned version and checksum.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** ARC runner base image name, tag and the runner entrypoint path `/home/runner/run.sh` `# VERIFY`. Download URLs and checksum files for cue, task, crossplane CLI, actionlint, yq on the pinned versions `# VERIFY`. Whether `.tool-versions` (asdf format) holds every one of these tools (ST-00-02-01).

#### TK-0810 — Push the runner image to ACR and wire the scale set

| Field | Value |
|---|---|
| Parent | ST-08-03-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0809, ST-09-01-01, TK-0916 |
| Refs | D-f, D-x, R8 |
| Files | `plugins/actions-runner-controller/install/runner-set-values.yaml`, `tests/e2e/runner-image.sh` |

**Goal.** The image is in ACR with an immutable tag, the ARC runner scale set (installed in ST-09-03-03) runs it, and the App key Secrets are mounted read-only at the frozen path.

**Context.** Build in Azure with `az acr build --registry <acr> --image opencp-runner:<git-sha> --file images/runner/Dockerfile .` so no local Docker push is needed. AKS pulls from ACR through the kubelet identity's `AcrPull` role (ST-09-01-01). In the scale set Helm values, set the `runner` container image to `<acr>.azurecr.io/opencp-runner:<git-sha>`, and add read-only volumes at the path frozen in `docs/interfaces.md` item 9: the `opencp-pr` scale set mounts only Secret `github-app-gates`; the `opencp-merge` scale set mounts `github-app-state-writer` and `github-app-reader` (TK-0802, D-x). The scale set itself (controller, GitHub registration, runner label) is EP-09; this task only changes the image and mounts.

**Steps.**
1. Write `tests/e2e/runner-image.sh` first.
2. `az acr build` with the current commit SHA as tag.
3. Edit `runner-set-values.yaml`: image, volumes, volumeMounts (`readOnly: true`), no `subPath`.
4. Commit; Argo CD #1 syncs; trigger one job (any workflow on the runner label) so a runner pod starts.

**TDD.**
- **RED** — Write: `tests/e2e/runner-image.sh`. Cases: `az acr repository show-tags --name <acr> --repository opencp-runner` contains `$EXPECTED_TAG`; a runner pod in `opencp-runners` (label of the scale set) has `runner` container image equal to `<acr>.azurecr.io/opencp-runner:$EXPECTED_TAG`; the `opencp-pr-<env>` pod mounts only `github-app-gates`, and the `opencp-merge-<env>` pod mounts only `github-app-state-writer` and `github-app-reader`, all `readOnly: true` at the frozen path; `kubectl exec` in a running runner pod: `git-platform --help` works and `cue version` prints the pinned version. Run: `EXPECTED_TAG=<sha> bash tests/e2e/runner-image.sh` → must FAIL (tag not in ACR; pod uses the default image).
- **GREEN** — Implement: Steps 2 to 4. Run: `EXPECTED_TAG=<sha> bash tests/e2e/runner-image.sh` → must PASS.
- **REFACTOR** — Put the build-and-bump commands in the check script header (the image README is lane B's file); keep the values file to image and mounts only.

**Done when.**
- [ ] `opencp-runner:<sha>` is in ACR.
- [ ] Runner pods use it and mount their App Secrets read-only (PR: gates only; merge: state-writer + reader).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** ARC `gha-runner-scale-set` values path for the runner container (`template.spec.containers[name=runner].image`) on the pinned chart version `# VERIFY`. Whether ARC ephemeral runner pods exist between jobs (scale to zero means the exec check must run during a job) `# VERIFY`.

## FT-08-04 — PR workflow

The reusable workflow that checks a Request PR: gates 1 to 5, then one check run and one PR comment through the adapter.

### ST-08-04-01 — Reusable `opencp-request-pr` workflow: validate + dry-run render → check run + PR comment

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0811, TK-0812 |

**Story.** As an Actor opening a Request PR, I want a check and a comment that show the final manifests or the exact gate failure, so that I can fix my Request before anyone reviews it.

**Acceptance criteria.**
- Given gate result JSON files and dry-run manifests, when the adapter builds the report, then pass shows each final manifest and fail shows gate, rule, file, field and reason.
- Given the reusable workflow file, when `actionlint` runs, then it passes, the trigger is only `workflow_call`, and the job runs on the self-hosted runner label.
- Given a PR, when the workflow runs, then each step calls only `task` or the adapter (K-25).

#### TK-0811 — Build the PR report from gate results

| Field | Value |
|---|---|
| Parent | ST-08-04-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0806, ST-05-04-01 |
| Refs | K-25, R4, R8 |
| Files | `plugins/github/adapters/git-platform/git_platform/report.py`, `plugins/github/adapters/git-platform/git_platform/cli.py`, `plugins/github/adapters/git-platform/tests/test_report.py`, `plugins/github/adapters/git-platform/tests/fixtures/report/` |

**Goal.** `comment-pr --results-dir D` and `set-status --results-dir D` build the markdown body and the conclusion from the frozen gate result files and dry-run manifests, so the workflow needs no inline scripting.

**Context.** The workflow writes, per changed Request, the `--json` gate result (frozen format, PRD 8.2) and, on pass, the dry-run manifest into `D/` (naming frozen in `docs/interfaces.md` item 9; for example `D/<request-file-stem>.result.json` and `D/<request-file-stem>.manifest.yaml`). Conclusion is `failure` if any result is `fail` or any exit code was 2, else `success`. Comment layout: marker line, one summary table (file, result, gate), then per Request either a collapsed `<details>` with the YAML manifest, or the gate result block. Output must be byte-stable (sorted by file name). This is GitHub-flavoured markdown, so it belongs in the GitHub adapter.

**Steps.**
1. Write fixtures (two passing results with manifests, one gate-3 fail, one tool error) and golden markdown first.
2. `report.py`: read dir, sort, render markdown, compute conclusion.
3. Wire `--results-dir` into both subcommands (mutually exclusive with `--body-file` / `--conclusion`).

**TDD.**
- **RED** — Write: `plugins/github/adapters/git-platform/tests/test_report.py`, `tests/fixtures/report/{all-pass,one-fail,tool-error}/` with `expected-comment.md`. Cases: all-pass → conclusion `success`, body equals golden byte for byte; one gate-3 fail → conclusion `failure`, body contains `gate: 3`, rule, field and reason; tool error (result missing, exit 2 marker file) → conclusion `failure` with "tool error, see job log"; empty dir (no Request changed) → conclusion `neutral` and body "No Request files changed"; running twice gives identical bytes. Run: `pytest -q plugins/github/adapters/git-platform/tests/test_report.py` → must FAIL (`report` module missing).
- **GREEN** — Implement: `report.py`, CLI flags. Run: `pytest -q plugins/github/adapters/git-platform/tests/` → must PASS.
- **REFACTOR** — Templates as plain strings in one place; goldens unchanged.

**Done when.**
- [ ] Report goldens pass for the four cases; output is deterministic.
- [ ] `comment-pr` and `set-status` accept `--results-dir`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The result-file naming in `docs/interfaces.md` item 9; if not frozen there, raise a backlog item before coding.

#### TK-0812 — Write the reusable PR workflow

| Field | Value |
|---|---|
| Parent | ST-08-04-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | TK-0811, TK-0808, ST-00-04-01 |
| Refs | D-f, D-t, D-x, D-u, K-25, R4, R8 |
| Files | `.github/workflows/opencp-request-pr.yml`, `kernel/tools/tests/bats/workflows-request-pr.bats` |

**Goal.** `.github/workflows/opencp-request-pr.yml` is a `workflow_call` workflow that runs gates 1 to 5 for every changed `requests/*.yaml` and reports through the adapter.

**Context.** Inputs and the runner label are frozen in `docs/interfaces.md` item 9 (expected inputs: `env`, `opencp-ref`, `source-name`, `requests-path` default `requests/`). `runs-on` is the self-hosted label `opencp-pr-${{ inputs.env }}` (PRD 13.3: `opencp-pr-<env>`, `<env>` is a reusable-workflow input, D-ag; the demo passes `dev`). Steps: (1) `actions/checkout` the caller repo (its own `GITHUB_TOKEN` is enough) with `fetch-depth: 0`; (2) `git clone` `bhhc-wc/opencp` at `opencp-ref` (product code and `custom/`, D-u) using `git-platform credential` with the gates App dir; (3) list changed Request files against the PR base; (4) for each: `task request:validate CUSTOM=<live>/custom -- --json <file>` and `task request:render CUSTOM=<live>/custom -- --dry-run --json <file>`, writing to `out/`, never stopping on exit 1; (5) `git-platform set-status --results-dir out/` and `git-platform comment-pr --results-dir out/`; (6) fail the job if any exit code was 1 or 2. App keys come only from the mounted path (D-x); the workflow uses no `secrets.*`. Set `permissions: contents: read` (the App token does the writes). Live proof by a real PR is EP-17 (ST-17-01-01).

**Steps.**
1. Write `kernel/tools/tests/bats/workflows-request-pr.bats` first.
2. Write the workflow. Keep each `run:` to one `task` or `git-platform` call (plus a short loop over files).
3. Run actionlint and the bats test.

**TDD.**
- **RED** — Write: `kernel/tools/tests/bats/workflows-request-pr.bats`. Cases: file exists; `actionlint .github/workflows/opencp-request-pr.yml` exits 0; `yq '.on | keys'` equals `[workflow_call]`; every input named in `docs/interfaces.md` item 9 is declared; `runs-on` equals the frozen runner label; `yq` finds no `secrets.` reference; top-level `permissions.contents` is `read`; every `run:` line that is not a loop or `git clone` starts with `task ` or `git-platform `; no `pull_request_target`. Run: `bats kernel/tools/tests/bats/workflows-request-pr.bats` → must FAIL (file does not exist).
- **GREEN** — Implement: the workflow. Run: `bats kernel/tools/tests/bats/workflows-request-pr.bats` → must PASS.
- **REFACTOR** — Move repeated env (`CUSTOM`, app dir path) to job-level `env`; actionlint stays clean.

**Done when.**
- [ ] `actionlint` passes; bats structure test passes.
- [ ] No GitHub secrets used; App keys read from the mounted path.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether a private openCP repo's reusable workflow can be called from overlay repos (repo setting "Accessible from repositories in the organization", lane U to set) `# VERIFY`. The bats file lives in `kernel/tools/tests/bats/` (lane B, PRD 12.3).

## FT-08-05 — Merge workflow

The reusable workflow that renders and commits to the state repo after merge, one run at a time, and the caller template overlay repos copy (D-t).

### ST-08-05-01 — Reusable `opencp-request-merge` workflow: render + state commit, serialized; caller workflow template for overlay repos

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | B |
| Tasks | TK-0813, TK-0814 |

**Story.** As the platform, I want every merge to an overlay repo to render and commit exactly once, one run at a time, so that the state repo has a single writer and a clean history.

**Acceptance criteria.**
- Given the merge workflow, when `actionlint` runs, then it passes, uses `concurrency` group `opencp-state` with `cancel-in-progress: false`, and runs on the runner label.
- Given a merge, when the workflow runs, then it calls `task request:render` with the state root and `task state:commit`, using the `opencp-state-writer` key from the mounted path.
- Given the caller template, when copied into an overlay repo, then it is about 10 lines, calls both reusable workflows at `@main` of `bhhc-wc/opencp` (D-t), and passes `actionlint`.

#### TK-0813 — Write the reusable merge workflow

| Field | Value |
|---|---|
| Parent | ST-08-05-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 2h |
| Depends on | TK-0808, ST-00-04-01 |
| Refs | D-f, D-k, D-x, D-aa, K-14, K-16, K-21, R7, R8 |
| Files | `.github/workflows/opencp-request-merge.yml`, `kernel/tools/tests/bats/workflows-request-merge.bats` |

**Goal.** `.github/workflows/opencp-request-merge.yml` renders the merged Requests into a clone of `opencp-state` and commits once, serialized by a concurrency group.

**Context.** Trigger: `workflow_call` only (the caller fires it on `push` to `main`). `runs-on: opencp-merge-${{ inputs.env }}` (D-x, PRD 13.3; input `env`, demo `dev`). Before rendering, re-run `task request:validate` and the gate-5 dry run on the pushed files and abort on any failure, so a forged PR check cannot get a bad Request rendered. `concurrency: {group: opencp-state, cancel-in-progress: false}` (PRD 8.3). Steps: checkout caller with `fetch-depth: 0` and diff `${{ github.event.before }}..${{ github.sha }}` (all commits of the push, so rebase-merges and multi-commit pushes are not missed); on any render or commit failure, comment on the merged PR (`git-platform pr-for-commit` then `comment-pr`) so the failure is visible; clone `bhhc-wc/opencp` at `opencp-ref` with the reader App dir (D-x); clone `opencp-state` with the state-writer App dir via `git-platform credential`; `task request:render CUSTOM=... STATE_ROOT=state/ -- <files>` (deleted files go through the delete path, ST-06-05-01); `task state:commit STATE_ROOT=state/ -- --trigger request-merged --request-commit ${{ github.sha }}` which pushes with `git-platform push` and retries on `push-rejected` (ST-07-01-01). The state repo URL comes from `custom/bindings.yaml` `state.repo` (read by the tools, not hard-coded in YAML). Important: GitHub concurrency groups are per repository, so two different overlay repos merging at once are not serialized by this group; the `state:commit` fetch-and-retry is what keeps cross-repo pushes safe (see VERIFY).

**Steps.**
1. Write `kernel/tools/tests/bats/workflows-request-merge.bats` first.
2. Write the workflow; one `task`/`git-platform`/`git clone` call per step.
3. Run actionlint and the bats test.

**TDD.**
- **RED** — Write: `kernel/tools/tests/bats/workflows-request-merge.bats`. Cases: file exists; `actionlint` exits 0; `on` keys equal `[workflow_call]`; `concurrency.group` equals `opencp-state` and `cancel-in-progress` is `false`; `runs-on` equals the frozen label; steps contain `task request:render` before `task state:commit`; no `secrets.` reference; checkout `fetch-depth` is 2 or more; no `--force` anywhere. Run: `bats kernel/tools/tests/bats/workflows-request-merge.bats` → must FAIL (file does not exist).
- **GREEN** — Implement: the workflow. Run: `bats kernel/tools/tests/bats/workflows-request-merge.bats` → must PASS.
- **REFACTOR** — Share the clone steps' shape with the PR workflow (same env names); keep both files readable side by side.

**Done when.**
- [ ] `actionlint` and bats pass.
- [ ] Concurrency group `opencp-state`, no cancel in progress.
- [ ] State-writer key used only from the mounted path; no `secrets.*`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Concurrency scope: GitHub documents concurrency groups as scoped to one repository, so cross-repo serialization relies on `state:commit` retry; confirm and record in `docs/decisions.md` `# VERIFY`. In a called workflow, whether `concurrency` at the called workflow's job level applies to the caller's repository `# VERIFY`.

#### TK-0814 — Write the caller workflow template for overlay repos

| Field | Value |
|---|---|
| Parent | ST-08-05-01 |
| Milestone | M1 |
| Lane | B |
| Estimate | 1.5h |
| Depends on | TK-0812, TK-0813 |
| Refs | D-t, K-11, K-25, R8 |
| Files | `plugins/github/templates/opencp-caller.yml`, `plugins/github/templates/README.md`, `kernel/tools/tests/bats/workflows-caller-template.bats` |

**Goal.** A short caller workflow that an overlay repo copies to `.github/workflows/opencp.yml`, which calls the PR workflow on `pull_request` and the merge workflow on `push` to `main`.

**Context.** D-t: about 10 lines in M1. In M2 the org ruleset (ST-08-07-02) takes over the PR side; this file then keeps only the merge side (`push` to `main`) and the re-check after a review (`pull_request_review`, for `block` approvals), and the required check guards it (Q-32, Q-41). Two jobs: `pr` (`if: github.event_name != 'push'`, so it runs on `pull_request` and `pull_request_review`) → `uses: <org>/opencp/.github/workflows/opencp-request-pr.yml@main`; `merge` (`if: github.event_name == 'push'`) → `uses: .../opencp-request-merge.yml@main` (D-t: callers always use `@main`, because the runner groups allow only `main`). Placeholders `<org>`, `<env>`, `<source-name>` are filled when copying (the README shows the `sed` line); `env` is passed to both reusable workflows (PRD 13.3). `permissions: contents: read`. `plugins/github/templates/` is the folder the lead chose; it is not listed in PRD 7.1 (flagged).

**Steps.**
1. Write the bats test first.
2. Write the template and README (copy steps, placeholders, how to register the repo as a Source).

**TDD.**
- **RED** — Write: `kernel/tools/tests/bats/workflows-caller-template.bats`. Cases: template exists; it has at most 20 non-comment lines; `on` has `pull_request`, `pull_request_review` (so `block` approvals re-run the check, M2) and `push` with `branches: [main]`; both `uses:` lines point at the two reusable workflows and end in `@main`; after `sed` fills placeholders with test values into a temp `.github/workflows/opencp.yml`, `actionlint` on it exits 0; no `secrets:` key. Run: `bats kernel/tools/tests/bats/workflows-caller-template.bats` → must FAIL (template missing).
- **GREEN** — Implement: template and README. Run: `bats kernel/tools/tests/bats/workflows-caller-template.bats` → must PASS.
- **REFACTOR** — Trim comments to one line per job.

**Done when.**
- [ ] Template passes actionlint after placeholder fill; at most 20 lines.
- [ ] README explains the copy and the Source registration.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether `actionlint` can resolve a remote reusable workflow reference offline (it may skip input checks for remote `uses:`) `# VERIFY`.

## FT-08-06 — Workflow compiler

`task workflow:compile` turns tool-neutral Workflow objects into github-actions and tekton files. Gitea Actions is out (D-e).

### ST-08-06-01 — `workflow:compile` emits github-actions and tekton files from Workflow objects; non-`task` steps rejected

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B |
| Tasks | TK-0815, TK-0816, TK-0817 |

**Story.** As a platform engineer, I want Workflows written once and compiled for each CI engine, so that CI stays engine-neutral and every step is a `task` call.

**Acceptance criteria.**
- Given a Workflow whose steps all call `task` targets, when compiled for `github-actions` or `tekton`, then the output equals the golden file byte for byte.
- Given a step whose `run` is not a known `task` target, when compiled, then the compiler exits 1 and names the step.
- Given the real `request-pr` and `request-merge` Workflows, when compiled twice, then outputs are identical and the drift check covers them.

#### TK-0815 — Compile Workflows to GitHub Actions

| Field | Value |
|---|---|
| Parent | ST-08-06-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 3h |
| Depends on | ST-01-02-04, ST-00-02-02 |
| Refs | K-25, K-05, R8 |
| Files | `kernel/tools/workflow.py`, `kernel/tools/workflow_engines/__init__.py`, `kernel/tools/workflow_engines/github_actions.py`, `kernel/tools/tests/test_workflow_compile.py`, `kernel/tools/tests/fixtures/workflow/` |

**Goal.** `task workflow:compile -- --engine github-actions` reads Workflow objects, checks every step, orders them by `needs`, and writes `_generated/workflows/github-actions/<name>.yml`.

**Context.** Workflow kind (ST-01-02-04): `spec.inputs`, `spec.steps[{id, run, args, needs}]`, where `run` names a `task` target. The allowed targets are the frozen names (PRD 13.4) read from `Taskfile.yml` (`task --list-all --json`, or parse YAML). Output rules: `# GENERATED by task workflow:compile. Do not edit.` header, sorted keys, no timestamps. Each step becomes one job step `run: task <target> <args>`; `needs` becomes step order inside one job (or jobs with `needs`; pick one, record in `docs/decisions.md`). Cycles in `needs` and unknown `needs` ids exit 1. The compiled file uses `workflow_call` and the frozen runner label so it can replace the hand-written workflows later. Build against fixtures until ST-13-03-01 lands. `task workflow:compile` calls `kernel/tools/workflow.py` (stub from ST-00-02-02).

**Steps.**
1. Write fixtures (`ok-two-steps.yaml`, `not-a-task.yaml`, `cycle.yaml`, `unknown-needs.yaml`) and goldens first.
2. `workflow.py compile --engine E --in workflows/ --out _generated/workflows/` with engine registry.
3. `github_actions.py` emitter.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_workflow_compile.py`. Cases: `ok-two-steps` → equals `golden/github-actions/ok-two-steps.yml`; compile twice → identical bytes; `not-a-task` (step `run: curl ...`) → exit 1, message names step id; `cycle` → exit 1 "cycle"; `unknown-needs` → exit 1 naming the id; unknown engine → exit 1; output starts with the GENERATED header; output passes `actionlint` (skip test if actionlint is not installed, but CI has it). Run: `pytest -q kernel/tools/tests/test_workflow_compile.py` → must FAIL (stub exits 2 "not implemented").
- **GREEN** — Implement: `workflow.py`, engine registry, `github_actions.py`. Run: `pytest -q kernel/tools/tests/test_workflow_compile.py` → must PASS.
- **REFACTOR** — Engine interface `emit(workflow) -> dict` so tekton plugs in without touching the core.

**Done when.**
- [ ] Goldens pass; non-`task` steps, cycles and unknown needs exit 1.
- [ ] Generated files carry the header and are byte-stable.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** How the Workflow `args` field maps to `task` arguments (`-- ARGS` vs `VAR=value`) per `docs/interfaces.md` item 2 `# VERIFY`.

#### TK-0816 — Compile Workflows to Tekton

| Field | Value |
|---|---|
| Parent | ST-08-06-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | TK-0815 |
| Refs | K-25, R8 |
| Files | `kernel/tools/workflow_engines/tekton.py`, `kernel/tools/tests/test_workflow_compile_tekton.py`, `kernel/tools/tests/fixtures/workflow/golden/tekton/` |

**Goal.** `--engine tekton` writes one Tekton `Pipeline` with one inline task per step, each running `task <target>` in the runner image, to `_generated/workflows/tekton/<name>.yaml`.

**Context.** Tekton is installed in M2 (wave 4, ST-09-05-03) as a compiled target for the `pipeline-engine` port; no Tekton Triggers in v1 (D-f, no inbound webhooks). Each step → `spec.tasks[]` entry with `taskSpec.steps[0].image` = the runner image reference (a compiler parameter `--image`, default from `docs/decisions.md`), `script: task <target> <args>`, and `runAfter` from `needs`. Workflow `inputs` → Pipeline `params`. Same header, sorting and no-timestamp rules.

**Steps.**
1. Write the test and golden first.
2. Implement `tekton.py` and register it.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_workflow_compile_tekton.py`. Cases: `ok-two-steps` → equals `golden/tekton/ok-two-steps.yaml`; `runAfter` matches `needs`; params match inputs; every step script starts with `task `; compile twice identical; output parses as YAML with `apiVersion` and `kind: Pipeline`. Run: `pytest -q kernel/tools/tests/test_workflow_compile_tekton.py` → must FAIL (engine `tekton` unknown, exit 1).
- **GREEN** — Implement: `tekton.py`. Run: `pytest -q kernel/tools/tests/` → must PASS.
- **REFACTOR** — Share the topological sort with the github-actions engine.

**Done when.**
- [ ] Tekton golden passes; byte-stable.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Tekton `Pipeline` apiVersion (`tekton.dev/v1`) and inline `taskSpec` field names on the version installed in ST-09-05-03 `# VERIFY`. A server dry-run of the golden on the live cluster is a lane U check (note it for ST-09-05-03).

#### TK-0817 — Compile the real request Workflows and add them to the drift check

| Field | Value |
|---|---|
| Parent | ST-08-06-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 1.5h |
| Depends on | TK-0816, ST-13-03-01, ST-04-04-01 |
| Refs | K-05, K-25, R8 |
| Files | `_generated/workflows/github-actions/request-pr.yml`, `_generated/workflows/github-actions/request-merge.yml`, `_generated/workflows/tekton/request-pr.yaml`, `_generated/workflows/tekton/request-merge.yaml`, `kernel/tools/catalog_check.py`, `kernel/tools/tests/test_workflow_drift.py` |

**Goal.** The four generated files for `workflows/request-pr.yaml` and `workflows/request-merge.yaml` are committed, and `task catalog:check` fails when they are stale.

**Context.** The Workflow objects come from lane A (ST-13-03-01). The drift check (ST-04-04-01) rebuilds into a temp folder and diffs; extend it to also run the compiler for both engines. Use the real module name of the drift check from ST-04-04-01 (`kernel/tools/catalog_check.py` is the expected name; adjust if different).

**Steps.**
1. Write the drift test first.
2. Run the compiler, commit the four files.
3. Extend the drift check.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_workflow_drift.py`. Cases: in a temp copy of the repo, `task catalog:check` passes with the committed files; after editing one byte of `_generated/workflows/tekton/request-pr.yaml` it exits 1 naming the file; after changing a step in `workflows/request-pr.yaml` without recompiling it exits 1. Run: `pytest -q kernel/tools/tests/test_workflow_drift.py` → must FAIL (generated files missing; drift check ignores workflows).
- **GREEN** — Implement: generate and commit; extend the drift check. Run: `pytest -q kernel/tools/tests/test_workflow_drift.py && task catalog:check` → must PASS.
- **REFACTOR** — One list of generators in the drift check instead of special cases.

**Done when.**
- [ ] Four generated files committed with headers.
- [ ] `task catalog:check` catches stale workflow output.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether the hand-written M1 workflows (TK-0812, TK-0813) are replaced by the compiled ones in v1 or stay as the entry points; record the choice in `docs/decisions.md`.

## FT-08-07 — Hardening

Verified render commits through the GitHub API, and an org required workflow for the PR side, so no team can skip openCP's checks; the caller file stays for the merge side, guarded by the required check (D-t, Q-41).

### ST-08-07-01 — Render commits via the GitHub API (Verified); Argo CD #2 verifies, or the gap is documented

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B, U |
| Tasks | TK-0818, TK-0819, TK-0820 |

**Story.** As a security reviewer, I want render commits signed by GitHub and checked by Argo CD #2, so that nothing but the bot can change what gets applied.

**Acceptance criteria.**
- Given the adapter in API mode, when it pushes a render, then it creates the commit through the Git Data API and moves `main` only by fast-forward.
- Given a render commit made this way, when I read it through the API, then `verification.verified` is `true`.
- Given Argo CD #2, when a commit is not Verified, then it is not synced, or the reason it cannot be enforced is in `docs/decisions.md` and BL-005.

#### TK-0818 — Add API commit mode to `push`

| Field | Value |
|---|---|
| Parent | ST-08-07-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 3h |
| Depends on | TK-0808 |
| Refs | D-aa, D-l, K-16, K-21, R8 |
| Files | `plugins/github/adapters/git-platform/git_platform/api_commit.py`, `plugins/github/adapters/git-platform/git_platform/push.py`, `plugins/github/adapters/git-platform/tests/test_api_commit.py`, `plugins/github/adapters/git-platform/tests/fixtures/http/api_commit/` |

**Goal.** `push --mode api` turns the local commit (diff against the remote head) into blobs, a tree, a commit and a ref update through the GitHub REST API, so GitHub signs it.

**Context.** Flow: read the local commit's message and the list of added, changed and deleted paths versus `origin/main`; `GET /repos/{o}/{r}/git/ref/heads/main` (remote head); `POST .../git/blobs` per changed file (base64); `POST .../git/trees` with `base_tree` = remote head tree and entries (deleted paths with `sha: null`); `POST .../git/commits` with message (keeping the frozen trace lines, PRD 9.2) and parent = remote head; `PATCH .../git/refs/heads/main` with `force: false`. If the remote head moved (422 on PATCH), exit 1 `push-rejected` so `state:commit` retries. Do not set `author`/`committer` (GitHub signs only when it sets them for the App). Default mode stays `git` until TK-0819 switches it.

**Steps.**
1. Write tests with recorded fixtures first.
2. Implement `api_commit.py`; `push.py` selects mode.

**TDD.**
- **RED** — Write: `plugins/github/adapters/git-platform/tests/test_api_commit.py`. Cases: one added and one changed file → two blob POSTs, one tree POST with `base_tree`, one commit POST whose message equals the local message byte for byte, one ref PATCH with `force: false`; one deleted file → tree entry with `sha: null`; no changes → no HTTP calls, exit 0 "nothing to push"; PATCH 422 → exit 1 `push-rejected`; commit POST body has no `author`, `committer` or `signature` key; binary file content is base64 and round-trips. Run: `pytest -q plugins/github/adapters/git-platform/tests/test_api_commit.py` → must FAIL (`--mode` unknown).
- **GREEN** — Implement: `api_commit.py`, mode switch. Run: `pytest -q plugins/github/adapters/git-platform/tests/` → must PASS.
- **REFACTOR** — Batch blob creation in one function; keep `push.py` thin.

**Done when.**
- [ ] API mode passes the test table offline; ref moves only by fast-forward.
- [ ] Commit messages keep the trace lines unchanged.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** That commits created through the Git Data API with an App installation token and no author/committer are marked Verified (D-aa) `# VERIFY`. Tree entry deletion with `sha: null` `# VERIFY`. Blob size limit for the API `# VERIFY`.

#### TK-0819 — Use API commits in `state:commit` and the merge workflow

| Field | Value |
|---|---|
| Parent | ST-08-07-01 |
| Milestone | M2 |
| Lane | B |
| Estimate | 1.5h |
| Depends on | TK-0818, ST-07-01-01 |
| Refs | D-aa, K-16, R7, R8 |
| Files | `kernel/tools/state.py`, `kernel/tools/tests/test_state_commit_api_mode.py`, `.github/workflows/opencp-request-merge.yml`, `kernel/tools/tests/bats/workflows-request-merge.bats` |

**Goal.** `task state:commit` calls the adapter with `--mode api` when `bindings.yaml` (or a `--commit-mode api` flag) says so, and the merge workflow turns it on.

**Context.** `state:commit` (ST-07-01-01) builds one local commit with trace lines and pushes through the `git-platform` port. This task only passes the mode through and keeps the retry loop (fetch, re-apply, push) working for `push-rejected` in API mode. The workflow gets a `commit-mode` input defaulting to `api` in M2.

**Steps.**
1. Write tests first.
2. Add the flag/setting in `state.py`; add the input to the workflow; extend the bats test.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_state_commit_api_mode.py`; extend `kernel/tools/tests/bats/workflows-request-merge.bats`. Cases: with `--commit-mode api` the adapter is called with `push --mode api` (adapter faked); a first `push-rejected` then success → exactly one commit lands, retried once; default mode unchanged when the flag is absent; bats: workflow declares input `commit-mode` default `api` and passes it to `task state:commit`; actionlint passes. Run: `pytest -q kernel/tools/tests/test_state_commit_api_mode.py && bats kernel/tools/tests/bats/workflows-request-merge.bats` → must FAIL (flag unknown; input missing).
- **GREEN** — Implement: flag, workflow input. Run: same command → must PASS.
- **REFACTOR** — None beyond naming; existing state tests stay green.

**Done when.**
- [ ] `state:commit --commit-mode api` works with retry.
- [ ] Merge workflow uses API mode by default.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether the commit mode belongs in `bindings.yaml` (lane A schema, ST-01-03-02) or only as a flag; if in bindings, raise a backlog item for lane A.

#### TK-0820 — Prove Verified commits live and set Argo CD #2 verification

| Field | Value |
|---|---|
| Parent | ST-08-07-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2.5h |
| Depends on | TK-0819, TK-0803, ST-07-03-01, ST-09-03-03 |
| Refs | D-aa, D-c, K-21, BL-005, R8 |
| Files | `tests/e2e/verified-commits.sh`, `plugins/argocd-targets/install/argocd-gpg-keys.yaml` |

**Goal.** The latest render commit on `opencp-state` is Verified, the state repo ruleset requires signed commits, and Argo CD #2 refuses unverified commits, or the gap is written down.

**Context.** Argo CD verifies GPG signatures when an AppProject lists `signatureKeys` and the public keys are in `argocd-gpg-keys-cm`. GitHub signs API commits with its own web-flow GPG key; importing that public key may let Argo CD #2 verify them. The AppProjects are generated per Source by lane B (ST-07-03-01); adding `signatureKeys` there is a lane B change, so if it works, raise a backlog item for the generator. The Argo CD #2 install folder name comes from ST-09-03-03 (`plugins/argocd-targets/install/` is the expected name; use the real one).

**Steps.**
1. Write `tests/e2e/verified-commits.sh` first.
2. First make sure every writer of `opencp-state` commits through the GitHub API (render: TK-0819; status writer and rerender branches: change them to API commits, or raise a backlog item and stop). Only then turn on "require signed commits" in the `opencp-state` ruleset, otherwise plain `git push` writers break.
3. Import GitHub's web-flow public key into Argo CD #2's GPG key ConfigMap; on one hand-edited AppProject test `signatureKeys`.
4. If verification works: record key ID, raise backlog for the generator. If not: write the gap and the reason in `docs/decisions.md` and update BL-005 in `build-docs/backlogs.md`.

**TDD.**
- **RED** — Write: `tests/e2e/verified-commits.sh`. Cases: `gh api repos/$OPENCP_ORG/opencp-state-${OPENCP_ENV}/commits/main --jq .commit.verification.verified` is `true`; the ruleset contains `required_signatures`; a test push of an unsigned commit (by the App through `git push`, mode `git`) is refused; either (a) Argo CD #2 Application on a test AppProject with `signatureKeys` shows a sync error for an unsigned commit and syncs a Verified one, or (b) `docs/decisions.md` contains a heading "Argo CD #2 commit verification" with the outcome. Run: `bash tests/e2e/verified-commits.sh` → must FAIL (ruleset has no signature rule; git-mode push accepted).
- **GREEN** — Implement: Steps 2 to 4. Run: `bash tests/e2e/verified-commits.sh` → must PASS.
- **REFACTOR** — Split the script into "GitHub" and "Argo CD" sections with clear output.

**Done when.**
- [ ] Render commits on `opencp-state` are Verified; unsigned pushes refused.
- [ ] Argo CD #2 verification on, or the gap recorded in `docs/decisions.md` and BL-005.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** GitHub web-flow GPG public key location and whether Argo CD accepts it for `signatureKeys` `# VERIFY`. `argocd-gpg-keys-cm` name for the second instance in `argocd-targets` `# VERIFY`. Rule name `required_signatures` in rulesets `# VERIFY`.

### ST-08-07-02 — Org required workflow (ruleset) for the PR side, so no team can skip openCP's checks (Q-32); it also fails any PR that deletes or edits the caller file, which keeps the merge side (Q-41)

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | U, B |
| Tasks | TK-0821, TK-0823 |

**Story.** As the openCP lead, I want openCP's PR check required on every request repo by an org ruleset, so that no team can skip the checks and the small caller file (merge side) cannot be deleted or edited unnoticed.

**Acceptance criteria.**
- Given BL-004 answered, when the org ruleset targets overlay repos, then a Request PR in a repo with no `.github/workflows/` gets the openCP check and comment.
- Given a merge, when it lands on `main`, then the small caller file (merge side only, Q-41) starts the render as before.
- Given a PR that deletes or edits the caller file, when the required check runs, then it fails and names the file.

#### TK-0821 — Configure the org required workflow ruleset

| Field | Value |
|---|---|
| Parent | ST-08-07-02 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2.5h |
| Depends on | TK-0814, TK-0801, TK-0823 |
| Refs | D-t, K-11, BL-004, R8 |
| Files | `tests/e2e/org-required-workflow.sh` |

**Goal.** An org ruleset requires the openCP PR workflow on all overlay repos, and a test overlay repo without any workflow file still gets the openCP check and comment.

**Context.** First answer BL-004: is "Require workflows to pass before merging" in org rulesets available on your plan for private repos? Required workflows run on pull request events, so they cover the PR half. The merge half (render on `push` to `main`) stays in the caller file for good (D-t, Q-41): ruleset workflows run only on `pull_request`, `pull_request_target` and `merge_group`, and the poller and event relay were rejected (BL-025). The required workflow entry file must have a `pull_request` trigger and live in a repo the ruleset can reference (for example a small entry file in the openCP repo that calls `opencp-request-pr.yml`). That file is `.github/workflows/opencp-required-pr.yml`, written by lane B in TK-0823; it also fails any PR that deletes or edits the caller file.

**Steps.**
1. Write `tests/e2e/org-required-workflow.sh` first.
2. Answer BL-004; record it in `docs/decisions.md` and `build-docs/backlogs.md`.
3. Create the org ruleset: target repos by name pattern or custom property `opencp-overlay=true`; require the entry workflow.
4. Request a throwaway overlay repo `bhhc-wc/opencp-requests-ruleset-test` through the git-governance repo with only `requests/` and no workflow; register it as a Source in `bhhc-wc/opencp`; open a Request PR.
5. In `bhhc-wc/opencp-requests-demo`, open a PR that edits `.github/workflows/opencp.yml`; the required check fails and names the file.

**TDD.**
- **RED** — Write: `tests/e2e/org-required-workflow.sh`. Cases: `gh api orgs/$OPENCP_ORG/rulesets` contains a ruleset with a `workflows` rule pointing at the entry workflow; the test repo has no `.github/workflows` directory; the test PR has a check run named `opencp-gates` with a conclusion; the PR has a comment starting with `<!-- opencp:gates -->`; a PR in `opencp-requests-demo` that edits `.github/workflows/opencp.yml` gets a failing `opencp-gates` check naming the file. Run: `bash tests/e2e/org-required-workflow.sh` → must FAIL (no ruleset; no check on the test PR).
- **GREEN** — Implement: Steps 2 to 5. Run: `bash tests/e2e/org-required-workflow.sh` → must PASS.
- **REFACTOR** — Delete the throwaway repo after the evidence is recorded, or keep it registered as a test Source (record which).

**Done when.**
- [ ] BL-004 answered in `docs/decisions.md` and `backlogs.md`.
- [ ] A Request PR in a repo with no workflow file gets the openCP check and comment.
- [ ] A PR that deletes or edits the caller file fails the required check.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Org ruleset `workflows` rule availability on the plan and for private repos (BL-004) `# VERIFY`. Whether the required workflow can call a reusable workflow in another private repo `# VERIFY`.

#### TK-0823 — Write the entry workflow for the org ruleset (PR side)

| Field | Value |
|---|---|
| Parent | ST-08-07-02 |
| Milestone | M2 |
| Lane | B |
| Estimate | 1.5h |
| Depends on | ST-08-04-01 |
| Refs | D-t, K-25, R8, BL-004 |
| Files | `.github/workflows/opencp-required-pr.yml`, `kernel/tools/tests/bats/workflows-required-pr.bats` |

**Goal.** The workflow file that an org ruleset runs on every PR of an overlay repo, calling the reusable PR workflow, so overlay repos need no file of their own for the PR side.

**Context.** D-t (M2). A ruleset "required workflow" points at a workflow file in a repo (here the openCP repo). It runs on `pull_request` events in the target repos on the `opencp-pr-<env>` runners (through the reusable PR workflow, PRD 13.3). The runner group `opencp-pr-<env>` must list this workflow ref too (extend TK-0915's script).

**Steps.**
1. Write the bats test first.
2. Write the workflow: `on: pull_request` only (ruleset workflows run only on `pull_request`, `pull_request_target` and `merge_group`, with the default activity types; `pull_request_review` is not possible here, so the re-check after a `block` approval comes from the caller file). One job calling `opencp-request-pr.yml` with the overlay repo's Source name resolved by the tools from `custom/sources/`.
3. Trim `plugins/github/templates/opencp-caller.yml` for M2: remove `pull_request` from `on`; keep `pull_request_review` and `push` to `main` (Q-41), so the PR check is not run twice. The guard compares against this trimmed template.
4. Guard (Q-41): the same job fails when the PR deletes `.github/workflows/opencp.yml` or changes it away from the template in `plugins/github/templates/` (byte compare after filling the placeholders).

**TDD.**
- **RED** — Write: `kernel/tools/tests/bats/workflows-required-pr.bats`. Cases: file exists; `actionlint` exits 0; `on` contains only `pull_request`; the job `uses:` the reusable PR workflow at `@main` (D-t); no `secrets.*` used; the trimmed template's `on` has no `pull_request`; the guard step fails on a fixture PR that deletes the caller file and on one that edits it, and passes on an unchanged one. Run: `bats kernel/tools/tests/bats/workflows-required-pr.bats` → must FAIL.
- **GREEN** — Implement step 2. Run → must PASS.
- **REFACTOR** — Share the input names with the caller template (one source of truth).

**Done when.**
- [ ] The entry workflow passes actionlint and the bats test.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** How the ruleset workflow learns the calling repo name (`github.repository` in the target repo's context). Event support is answered (Turn 34): only `pull_request`, `pull_request_target`, `merge_group`.
