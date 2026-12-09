# EP-09 — Control-plane platform (Layer 0, Argo CD #1, add-ons, Argo CD #2)

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Build the private AKS control-plane cluster and everything openCP itself runs on, the same way every time. Layer 0 (Terraform + Task) builds the cluster, Key Vault, ACR and identities and seeds Argo CD #1. Argo CD #1 then installs every add-on from `plugins/<tool>/install/` in sync waves, including ESO, Crossplane, the GitHub runners and Argo CD #2. This epic is the M1 critical path (PRD 14.1): start it on day 1.
**Lanes.** U   **Milestones.** M1, M2   **Task range.** TK-0901..TK-0999
**Exit criteria (M1).**
- `task platform:infra:apply` builds the private AKS cluster, Key Vault, ACR and identities; a second run shows no changes.
- `task platform:seed` installs Argo CD #1 and the root app-of-apps; waves 0, 1 and 2 are Synced and Healthy.
- A test ExternalSecret syncs a dummy Key Vault secret; Crossplane providers and the four ProviderConfigs are Healthy; runners with labels `opencp-pr-dev` and `opencp-merge-dev` are online (PRD 13.3, D-ag); Argo CD #2 runs in `argocd-targets` and the opencp wiring Application is Synced.
- The duty separation negative tests in `tests/e2e/platform/duty-separation.bats` pass.
- `task e2e:cleanup` runs clean; the budget alert exists.
**Exit criteria (M2).**
- Every add-on in PRD 3.4 waves 3 and 4 is installed by Argo CD #1 and Healthy, with a check script per add-on group.

```
 Layer 0 (laptop)                   Argo CD #1 (namespace argocd), app-of-apps over runtime/
 ----------------                   ------------------------------------------------------
 task platform:infra:apply  ---->   wave -1  opencp-namespaces
   AKS (private, OIDC, WI,          wave 0   argocd (self), cert-manager, external-secrets + azure-kv
        Cilium dataplane)           wave 1   crossplane, provider-kubernetes, provider-family-azure,
   Key Vault, ACR, identities,               function-go-templating, ProviderConfigs (4)
   federated credentials            wave 2   ARC + scale sets opencp-pr-dev / opencp-merge-dev, argocd-targets (#2),
 task platform:seed         ---->            opencp-wiring (from bhhc-wc/opencp)
   Argo CD #1 + root app            wave 3/4 (M2) observability, dolt, network, security, ops add-ons
```

**Conventions used by every task in this epic.**
- Check scripts are bats files under `tests/e2e/platform/`, written first (PRD 13.1). They share `tests/e2e/lib/common.bash` (created in TK-0901, extended in TK-0906).
- Every `kubectl` call against the private cluster goes through the `kc` helper from TK-0906, never plain `kubectl`.
- Each add-on has one child Argo CD Application in `runtime/apps/<wave>-<tool>.yaml` (sync-wave annotation) that points at `plugins/<tool>/install/` (Helm values and plain manifests). The PRD 7.1 phrase "install/ holds the Application" is met by keeping the values and manifests there; the child Application lives in `runtime/apps/` so the root app-of-apps stays one folder.
- Chart and image versions and exact Helm values are never taken from this file as fact. Every version is written `<pinned>` with `# VERIFY`, and the task pins it in `docs/decisions.md` (allowed by PRD 13.2).
- The root `Taskfile.yml` frozen targets `platform:*` and `e2e:*` delegate to `platform/Taskfile.yml` and `tests/e2e/Taskfile.yml` (lane U owns both). If the EP-00 stub does not include them, ask lane S for the one-line include (ST-00-02-02).
- `plugin.yaml` of install-only plugins is owned by lane U (PRD 12.3); a task that adds an install-only plugin also writes its `plugin.yaml`.

## FT-09-01 — Layer 0

Terraform builds the private AKS control-plane cluster and its Azure neighbours with a remote state backend, and the operator has a scripted way to reach the private API server.

### ST-09-01-01 — Terraform builds the private AKS cluster (Cilium dataplane, workload identity, OIDC issuer), Key Vault, ACR, identities; `platform:infra:apply` is repeatable

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | U |
| Tasks | TK-0901, TK-0902, TK-0903, TK-0904, TK-0905 |

**Story.** As the platform lead, I want one Terraform root that builds the control-plane cluster and its Azure dependencies from a remote state, so that I can rebuild the platform the same way every time.

**Acceptance criteria.**
- Given an empty platform resource group, when I run `task platform:infra:apply`, then a private AKS cluster with OIDC issuer, workload identity and the Cilium dataplane exists, plus Key Vault, ACR, the three identities and their federated credentials.
- Given an applied platform, when I run `task platform:infra:plan`, then it reports no changes.
- Given two operators, when both run plan, then they read the same remote state with a lock.

#### TK-0901 — Create the Terraform remote state backend

| Field | Value |
|---|---|
| Parent | ST-09-01-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | ST-00-01-01, ST-00-02-01, ST-00-02-02, TK-0941, TK-0944 |
| Refs | D-a, K-25 |
| Files | `platform/bootstrap/tfstate.sh`, `platform/terraform/backend.tf`, `platform/terraform/versions.tf`, `platform/.gitignore`, `tests/e2e/lib/common.bash`, `tests/e2e/platform/tfstate.bats` |

**Goal.** Terraform state lives in an Azure Storage container with locking, created once by a script, so every later task uses the same state.

**Context.** Terraform cannot create its own backend, so a small `az` script makes it. The Azure subscription, tenant, region and resource group names come from `build-docs/install-facts.md` (TK-0002). The storage account must not allow public blob access. State is read with Azure AD auth, not access keys. **Who runs Layer 0 (D-ae):** a member of the Entra ID group `grp-opencp-main-onboard`, which holds the custom role `role-opencp-main-onboard` at the Management Group `mg-opencp-main-onboard`; everything here is built in the subscription `control-plane-pestack`. **Existing CLI (BL-015):** if your existing Terraform CLI repo already builds this, keep the RED check script, and make GREEN = run your CLI; only add what it lacks (in your CLI repo or `platform/terraform/`).

**Steps.**
1. Write `tests/e2e/lib/common.bash`: load `platform/.out/platform.env` if present, `require_cmd az terraform jq`, and a `fail_with` helper.
2. Write `platform/bootstrap/tfstate.sh` (idempotent): create resource group `rg-opencp-tfstate` (name from decisions), a storage account with blob versioning on and public blob access off, and container `tfstate`; tag everything `opencp=platform`.
3. Write `platform/terraform/versions.tf` (Terraform and `azurerm` provider minimum versions, `<pinned>` `# VERIFY`) and `backend.tf` (`backend "azurerm"` with `use_azuread_auth = true`; values passed by `-backend-config`).
4. Write `platform/.gitignore` with `.out/`, `.terraform/`, `*.tfplan`.
5. Pin the Terraform and `azurerm` versions in `docs/decisions.md`.

**TDD.**
- **RED** — Write: `tests/e2e/platform/tfstate.bats`. Cases: storage account exists; `allowBlobPublicAccess` is false; versioning on; container `tfstate` exists; `terraform -chdir=platform/terraform init -backend-config=...` succeeds. Run: `bats tests/e2e/platform/tfstate.bats` → must FAIL (no storage account, no `backend.tf`).
- **GREEN** — Implement: run `platform/bootstrap/tfstate.sh`, add the Terraform files. Run: `bats tests/e2e/platform/tfstate.bats` → must PASS.
- **REFACTOR** — Run `tfstate.sh` a second time; it changes nothing and the bats file stays green.

**Done when.**
- [ ] `tfstate.sh` is idempotent (second run makes no change).
- [ ] `terraform init` works against the remote backend with Azure AD auth.
- [ ] Versions are pinned in `docs/decisions.md`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `azurerm` backend flag `use_azuread_auth` on the pinned Terraform version; the `az storage account` flag names for versioning and public blob access.

#### TK-0902 — Write Terraform for the network and the private AKS cluster

| Field | Value |
|---|---|
| Parent | ST-09-01-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-0901 |
| Refs | D-a, D-i |
| Files | `platform/terraform/main.tf`, `platform/terraform/network.tf`, `platform/terraform/aks.tf`, `platform/terraform/variables.tf`, `platform/terraform/outputs.tf`, `platform/terraform/envs/dev.tfvars`, `tests/e2e/platform/aks.bats` |

**Goal.** A private AKS cluster with OIDC issuer, workload identity and the Azure CNI powered by Cilium dataplane is built by Terraform.

**Context.** PRD 3.4 says Cilium is chosen at cluster create, not installed by Argo CD. The cluster is private (no public API server), so later tasks reach it through TK-0906. Workload identity plus the OIDC issuer is what lets ESO and Crossplane log in to Azure with no stored passwords (PRD 11.3). Node size and count come from decisions; keep them small (cost). **Existing CLI (BL-015):** if your existing Terraform CLI repo already builds this, keep the RED check script, and make GREEN = run your CLI; only add what it lacks (in your CLI repo or `platform/terraform/`).

**Steps.**
1. `main.tf`: provider block, platform resource group, common `tags` local (`opencp=platform`).
2. `network.tf`: VNet and an AKS subnet (address ranges from `dev.tfvars`).
3. `aks.tf`: `azurerm_kubernetes_cluster` with `private_cluster_enabled = true`, `oidc_issuer_enabled = true`, `workload_identity_enabled = true`, a `network_profile` with `network_plugin = "azure"`, overlay mode and the Cilium dataplane (`# VERIFY` field names on the pinned `azurerm`), system-assigned or user-assigned control-plane identity, Azure RBAC or local accounts as decided.
4. `outputs.tf`: cluster name, resource group, OIDC issuer URL, kubelet identity object id, node resource group.
5. `envs/dev.tfvars`: region, sizes, names.

**TDD.**
- **RED** — Write: `tests/e2e/platform/aks.bats`. Cases: `terraform validate` passes; `az aks show` returns `apiServerAccessProfile.enablePrivateCluster == true`; `oidcIssuerProfile.enabled == true` and `issuerUrl` not empty; `securityProfile.workloadIdentity.enabled == true`; `networkProfile.networkDataplane == "cilium"`; tag `opencp=platform` present. Run: `bats tests/e2e/platform/aks.bats` → must FAIL (no cluster yet).
- **GREEN** — Implement: the Terraform files; `terraform plan -var-file=envs/dev.tfvars -out=dev.tfplan` then `terraform apply dev.tfplan`. Run: `bats tests/e2e/platform/aks.bats` → must PASS.
- **REFACTOR** — Move repeated names into locals; `terraform fmt -check` and `terraform validate` stay green; plan shows no changes.

**Done when.**
- [ ] The cluster is private, has the OIDC issuer and workload identity on, and uses the Cilium dataplane.
- [ ] `terraform output -raw oidc_issuer_url` prints a URL.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `azurerm` field names for the Cilium dataplane (`network_data_plane` vs older `ebpf_data_plane`) and overlay mode; the `az aks show` JSON path for the dataplane; the AKS Kubernetes version available in the region (pin in `docs/decisions.md`).

#### TK-0903 — Write Terraform for Key Vault and ACR

| Field | Value |
|---|---|
| Parent | ST-09-01-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0902 |
| Refs | D-l, D-m |
| Files | `platform/terraform/keyvault.tf`, `platform/terraform/acr.tf`, `platform/terraform/outputs.tf`, `tests/e2e/platform/kv-acr.bats` |

**Goal.** A Key Vault (RBAC mode) holds every platform secret, and an ACR holds the runner image; the cluster can pull from ACR without passwords.

**Context.** GitHub App keys live only in Key Vault (D-l, PRD 11.1). ESO reads them later (TK-0910). The runner tools image (ST-08-03-01) is pushed to this ACR. The ACR exists once for all openCP environments, with no environment in its name (D-af, D-ag): create it only in the dev apply (or a shared root), and later environments add only their kubelet `AcrPull` assignment. The Key Vault is per environment and its name ends with the environment. Both must be reachable from the private cluster and from the operator laptop (to set secrets and push images); choose public endpoint with network rules or private endpoints, and record the choice in `docs/decisions.md`. **Existing CLI (BL-015):** if your existing Terraform CLI repo already builds this, keep the RED check script, and make GREEN = run your CLI; only add what it lacks (in your CLI repo or `platform/terraform/`).

**Steps.**
1. `keyvault.tf`: Key Vault with RBAC authorization on, purge protection on, soft delete; give the operator group "Key Vault Secrets Officer" (`# VERIFY` role name).
2. `acr.tf`: ACR with admin user off; role assignment `AcrPull` for the AKS kubelet identity.
3. Network access as decided (network rules or private endpoint).
4. Outputs: `key_vault_name`, `key_vault_uri`, `acr_login_server`.

**TDD.**
- **RED** — Write: `tests/e2e/platform/kv-acr.bats`. Cases: `az keyvault show` has RBAC authorization true and purge protection true; operator can `az keyvault secret set` and delete a throwaway `opencp-e2e-probe` secret; `az acr show` has `adminUserEnabled == false`; `az role assignment list --scope <acr id> --role AcrPull` includes the kubelet identity. Run: `bats tests/e2e/platform/kv-acr.bats` → must FAIL (no vault, no registry).
- **GREEN** — Implement: the Terraform files; plan and apply. Run: `bats tests/e2e/platform/kv-acr.bats` → must PASS.
- **REFACTOR** — Keep role assignments in one place; `terraform validate` green; plan shows no changes.

**Done when.**
- [ ] Key Vault in RBAC mode and ACR with admin user off exist.
- [ ] Kubelet identity has `AcrPull` on the ACR.
- [ ] Network access choice recorded in `docs/decisions.md`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `azurerm` attribute name for RBAC authorization on the pinned provider (renamed between major versions); whether the private cluster reaches Key Vault and ACR over the chosen network path.

#### TK-0904 — Write Terraform for the identities and federated credentials

| Field | Value |
|---|---|
| Parent | ST-09-01-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0902, TK-0903, TK-0943 |
| Refs | D-i, D-m |
| Files | `platform/terraform/identities.tf`, `platform/terraform/variables.tf`, `platform/terraform/outputs.tf`, `tests/e2e/platform/identities.bats` |

**Goal.** The three user-assigned identities from PRD 11.3, named with the environment (`id-opencp-eso-<env>`, `id-opencp-infra-<env>`, `id-opencp-users-<env>`; demo `-dev`, D-ag), exist with the right scopes and are federated to the exact Kubernetes service accounts that will use them.

**Context.** Identities and subjects (PRD 11.3): **Existing CLI (BL-015):** if your existing Terraform CLI repo already builds this, keep the RED check script, and make GREEN = run your CLI; only add what it lacks (in your CLI repo or `platform/terraform/`).

| Identity | Federated subject | Role and scope |
|---|---|---|
| `id-opencp-eso-<env>` | `system:serviceaccount:external-secrets:external-secrets` | Key Vault Secrets User on the Key Vault |
| `id-opencp-infra-<env>` | `system:serviceaccount:crossplane-system:provider-azure` | Contributor on the platform resource group(s) |
| `id-opencp-users-<env>` | `system:serviceaccount:crossplane-system:provider-azure` | Contributor on the user sandbox scope (from decisions) |

Both Crossplane identities trust the same provider service account name, because one Azure provider family runs once (D-i). The name `provider-azure` is fixed later by a `DeploymentRuntimeConfig` (TK-0914); every Azure sub-provider pod must use it. Each ProviderConfig then picks its own `clientID`. The issuer is the AKS OIDC issuer URL from TK-0902. Audience is `api://AzureADTokenExchange`.

**Steps.**
1. `identities.tf`: three `azurerm_user_assigned_identity`, three or more `azurerm_federated_identity_credential` (one per identity and subject), role assignments as in the table.
2. Variable `user_scope_id` (the id of the team-order sandbox subscription, a separate subscription from `control-plane-pestack`; D-ae, Q-35).
3. Outputs: client ids and principal ids of all three identities, tenant id.
4. Write the subject list into `docs/decisions.md` so TK-0910 and TK-0914 use the same names.

**TDD.**
- **RED** — Write: `tests/e2e/platform/identities.bats`. Cases: each identity exists; `az identity federated-credential list` shows the exact subject and issuer from the table; `id-opencp-eso` has a role on the Key Vault only; `id-opencp-infra` has no role on `user_scope_id`; `id-opencp-users` has no role on the platform resource group. Run: `bats tests/e2e/platform/identities.bats` → must FAIL (identities missing).
- **GREEN** — Implement: `identities.tf`; plan and apply. Run: `bats tests/e2e/platform/identities.bats` → must PASS.
- **REFACTOR** — Drive identities from one map variable; plan shows no changes.

**Done when.**
- [ ] All three identities, their federated credentials and role assignments exist.
- [ ] Negative scope checks pass (no cross-scope roles).
- [ ] Subjects recorded in `docs/decisions.md`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** That Contributor is the least role that works for the Crossplane resources in M1 (resource groups, management locks); `azurerm_federated_identity_credential` argument names on the pinned provider; whether one Azure identity may have two federated credentials with the same subject and issuer (it should not need to: each identity has one); that the onboarding group (`grp-opencp-main-onboard`, D-ae) may create the role assignment for `id-opencp-users` on the sandbox subscription, which sits outside `mg-opencp-main-onboard` unless you place it there.

#### TK-0905 — Make `task platform:infra:plan` and `platform:infra:apply` repeatable

| Field | Value |
|---|---|
| Parent | ST-09-01-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 1.5h |
| Depends on | TK-0904 |
| Refs | D-a, K-25 |
| Files | `platform/Taskfile.yml`, `platform/terraform/outputs.tf`, `tests/e2e/platform/infra-repeatable.bats` |

**Goal.** Two Task targets wrap Terraform so that anyone can plan and apply the platform with one command, and the second apply changes nothing.

**Context.** CI logic lives in Task targets (K-25). `platform:infra:apply` also writes `platform/.out/platform.env` (KEY=value lines from `terraform output -json`) that later scripts and bats files read: resource group, cluster name, Key Vault name and URI, ACR login server, identity client ids, tenant id. **Environments (D-af):** one private AKS cluster per openCP environment; every per-environment name and the Terraform state key include the environment, so test and prod later are the same apply with `ENV=test` or `ENV=prod` (names: Q-40). The demo applies `ENV=dev` only. **Existing CLI (BL-015):** if your existing Terraform CLI repo already builds this, keep the RED check script, and make GREEN = run your CLI; only add what it lacks (in your CLI repo or `platform/terraform/`).

**Steps.**
1. `platform/Taskfile.yml`: `infra:init`, `infra:plan` (`terraform plan -detailed-exitcode -var-file=envs/${ENV:-dev}.tfvars -out=...`), `infra:apply` (applies the saved plan, then writes `platform/.out/platform.env`).
2. Make sure the root `Taskfile.yml` targets `platform:infra:plan` and `platform:infra:apply` reach these (ST-00-02-02).
3. Run apply twice.

**TDD.**
- **RED** — Write: `tests/e2e/platform/infra-repeatable.bats`. Cases: `task platform:infra:plan` exits 0 (Terraform `-detailed-exitcode` 0 = no changes) on an applied platform; `platform/.out/platform.env` exists and has `AKS_NAME`, `KV_NAME`, `ACR_LOGIN_SERVER`, `ESO_CLIENT_ID`, `INFRA_CLIENT_ID`, `USERS_CLIENT_ID`, `TENANT_ID`. Run: `bats tests/e2e/platform/infra-repeatable.bats` → must FAIL (targets are EP-00 stubs that exit 2).
- **GREEN** — Implement: the Taskfile targets and the env writer. Run: `task platform:infra:apply && bats tests/e2e/platform/infra-repeatable.bats` → must PASS.
- **REFACTOR** — Map Terraform exit code 2 (changes present) to a clear message; tests stay green.

**Done when.**
- [ ] `task platform:infra:apply` run twice in a row: the second plan shows no changes.
- [ ] `platform/.out/platform.env` is written and ignored by git.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Task's handling of a non-zero exit code `2` from `terraform plan -detailed-exitcode` (wrap it so "changes present" is not a crash).

### ST-09-01-02 — Operator access to the private cluster documented and scripted (`az aks command invoke` or jump host)

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | U |
| Tasks | TK-0906 |

**Story.** As the platform lead, I want one scripted way to run `kubectl` against the private cluster, so that every check script and seed step works without a public API server.

**Acceptance criteria.**
- Given the private cluster, when I run `platform/bootstrap/kc.sh get ns`, then I see the namespaces.
- Given a folder of manifests, when I run `kc.sh apply -f <dir>`, then they are applied through `az aks command invoke`.
- Given a jump host or VPN, when I set `OPENCP_ACCESS=direct`, then the same script uses plain `kubectl`.

#### TK-0906 — Script and document private cluster access with `az aks command invoke`

| Field | Value |
|---|---|
| Parent | ST-09-01-02 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0902 |
| Refs | D-a |
| Files | `platform/bootstrap/kc.sh`, `platform/bootstrap/README.md`, `tests/e2e/lib/common.bash`, `tests/e2e/platform/access.bats` |

**Goal.** A `kc` wrapper runs `kubectl` (and small scripts) against the private cluster, and the access method is written down.

**Context.** The cluster has no public API server. `az aks command invoke` runs a command in a short-lived pod inside the cluster and can upload files with `--file`. It is slow (tens of seconds per call), so `kc.sh --script <file>` runs many commands in one call; check scripts should batch. Chiru's POC used `az aks command invoke` for in-cluster steps (reference only, D-h). A jump host or VPN is the alternative: with `OPENCP_ACCESS=direct`, `kc.sh` uses plain `kubectl` with a kubeconfig from `az aks get-credentials`.

**Steps.**
1. `kc.sh`: read `platform/.out/platform.env`; mode `invoke` (default) runs `az aks command invoke -g "$RG" -n "$AKS_NAME" --command "kubectl $*"`, uploads `-f` paths with `--file`, parses the JSON result and exits with the remote exit code; mode `direct` runs `kubectl "$@"`; `--script <file>` uploads and runs a bash file.
2. Add a `kc` function to `tests/e2e/lib/common.bash` that calls `kc.sh`.
3. `platform/bootstrap/README.md`: both access methods, the timeouts, the upload size limit and how to batch.

**TDD.**
- **RED** — Write: `tests/e2e/platform/access.bats`. Cases: `kc get ns kube-system` exits 0; `kc apply -f` a test ConfigMap file into `default` then `kc get configmap opencp-e2e-access` exits 0, then delete; `kc get ns does-not-exist` exits non-zero (exit code is passed through); plain `kubectl get ns` with a public kubeconfig fails (proves the API server is private). Run: `bats tests/e2e/platform/access.bats` → must FAIL (no `kc.sh`).
- **GREEN** — Implement: `kc.sh` and the helper. Run: `bats tests/e2e/platform/access.bats` → must PASS.
- **REFACTOR** — One function for result parsing; tests stay green.

**Done when.**
- [ ] `kc.sh` works in `invoke` mode and passes the remote exit code through.
- [ ] `OPENCP_ACCESS=direct` path is documented.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `az aks command invoke` JSON fields for the exit code and logs (`-o json`), its upload size limit and timeout, and whether its pod image has `helm` (this epic does not depend on it: seed uses `helm template` on the laptop).

## FT-09-02 — Seed

Task installs Argo CD #1 once and points it at `runtime/`; from then on Argo CD #1 owns everything.

### ST-09-02-01 — `task platform:seed` installs Argo CD #1 and the root app-of-apps pointing at `runtime/`

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | U |
| Tasks | TK-0907, TK-0908 |

**Story.** As the platform lead, I want one command that installs Argo CD #1 and hands control to git, so that every later add-on comes from the openCP repo and not from my laptop.

**Acceptance criteria.**
- Given a fresh cluster, when I run `task platform:seed`, then Argo CD #1 runs in namespace `argocd` and can read the openCP repo.
- Given the seed, when Argo CD #1 syncs, then the root Application `opencp-root` over `runtime/apps/` is Synced and Healthy and the base namespaces exist.
- Given a second run of `task platform:seed`, then nothing changes.

#### TK-0907 — Write `task platform:seed` to install Argo CD #1

| Field | Value |
|---|---|
| Parent | ST-09-02-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-0905, TK-0906, TK-0801 |
| Refs | D-a, D-b, D-l, D-y, BL-003 |
| Files | `platform/bootstrap/seed.sh`, `platform/bootstrap/argocd/`, `plugins/argocd/install/values.yaml`, `platform/Taskfile.yml`, `tests/e2e/platform/seed.bats` |

**Goal.** `task platform:seed` installs Argo CD #1 (`opencp-components-manager-argocd`) into `argocd` with the same values Argo CD #1 will later use to manage itself.

**Context.** Argo CD cannot install itself (PRD 3.1). Seed renders the pinned Argo CD Helm chart on the laptop with `helm template` and `plugins/argocd/install/values.yaml`, then applies the result with `kc.sh apply --server-side`. Argo CD #1 owns the Argo CD CRDs (D-y). It needs a read credential for `bhhc-wc/opencp` before ESO exists: seed reads the `opencp-reader` App key (ST-08-01-01, D-ab) from Key Vault (`az keyvault secret show`) and creates the repo-creds Secret once; ESO takes it over in TK-0911. The values must set the default instance label for #1 so #2 (TK-0917) can use a different one.

**Steps.**
1. `plugins/argocd/install/values.yaml`: CRDs installed, instance label key for #1, the Application health customization needed for app-of-apps sync waves (`# VERIFY`), resource limits small.
2. `platform/bootstrap/argocd/`: the pinned chart name, repo and version (`<pinned>` `# VERIFY`) in a small `chart.env`.
3. `seed.sh`: create namespace `argocd`; `helm template` with the values; `kc.sh apply --server-side -f`; create the repo-creds Secret from the Key Vault key; wait for `argocd-server` and `argocd-application-controller` ready.
4. `platform/Taskfile.yml`: `seed` target calling `seed.sh` then applying the root app (TK-0908).
5. Pin the chart version in `docs/decisions.md`.

**TDD.**
- **RED** — Write: `tests/e2e/platform/seed.bats`. Cases: namespace `argocd` exists; deployments `argocd-server`, `argocd-repo-server`, statefulset `argocd-application-controller` ready; CRD `applications.argoproj.io` exists; a repo-creds Secret for the openCP repo exists with label `argocd.argoproj.io/secret-type`; Argo CD lists the openCP repo as reachable (`argocd repo list` via `kc exec` or the repo-server log). Run: `bats tests/e2e/platform/seed.bats` → must FAIL (nothing installed).
- **GREEN** — Implement: seed script, values and target. Run: `task platform:seed && bats tests/e2e/platform/seed.bats` → must PASS.
- **REFACTOR** — Run `task platform:seed` again; no object changes (server-side apply no-op); tests stay green.

**Done when.**
- [ ] Argo CD #1 runs in `argocd` and reads the openCP repo.
- [ ] Seed is idempotent.
- [ ] No secret value is written to git or to the terminal log.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Argo CD Helm chart version and value keys (CRD install, instance label key, `configs.cm`); the repo-creds Secret fields for a GitHub App (`githubAppID`, `githubAppInstallationID`, `githubAppPrivateKey`, PRD 11.1); the Lua health check for `argoproj.io/Application` needed for app-of-apps waves.

#### TK-0908 — Add the root app-of-apps over `runtime/` and the base namespaces

| Field | Value |
|---|---|
| Parent | ST-09-02-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0907 |
| Refs | D-b, D-i, D-w |
| Files | `runtime/root-app.yaml`, `runtime/projects/opencp-platform.yaml`, `runtime/apps/00-opencp-namespaces.yaml`, `runtime/base/namespaces/`, `platform/Taskfile.yml`, `tests/e2e/platform/root-app.bats` |

**Goal.** Argo CD #1 syncs a root Application `opencp-root` over `runtime/apps/`, and the first child creates the base namespaces.

**Context.** The root app is the only thing seed applies by hand. Each child Application in `runtime/apps/` carries `argocd.argoproj.io/sync-wave` (`-1`, `0`, `1`, `2`, ...). AppProject `opencp-platform` is Argo CD #1's project for add-ons. Base namespaces (PRD 3.3, 11.2): `opencp-infra`, `opencp-system`, `opencp-runners`, `argocd-targets`. `src-<source>` namespaces are not here: they come from the generated wiring (TK-0918).

**Steps.**
1. `runtime/root-app.yaml`: Application `opencp-root` in `argocd`, project `opencp-platform`, source the openCP repo `main`, path `runtime/apps`, automated sync with prune and self-heal.
2. `runtime/projects/opencp-platform.yaml`: AppProject limited to the openCP repo and chart registries used by add-ons, destination the in-cluster server.
3. `runtime/apps/00-opencp-namespaces.yaml` (sync-wave `-1`) pointing at `runtime/base/namespaces/`.
4. `platform/Taskfile.yml` `seed`: apply the project and root app after Argo CD is ready.

**TDD.**
- **RED** — Write: `tests/e2e/platform/root-app.bats`. Cases: Application `opencp-root` exists with `status.sync.status == Synced` and `status.health.status == Healthy`; Application `opencp-namespaces` Synced and Healthy; the four base namespaces exist with label `app.kubernetes.io/managed-by` set by Argo CD tracking. Run: `bats tests/e2e/platform/root-app.bats` → must FAIL (no root app).
- **GREEN** — Implement: the files and seed step. Run: `task platform:seed && bats tests/e2e/platform/root-app.bats` → must PASS.
- **REFACTOR** — Add a `runtime/README.md` line per wave; tests stay green.

**Done when.**
- [ ] `opencp-root` and `opencp-namespaces` are Synced and Healthy.
- [ ] Deleting a base namespace by hand is healed by Argo CD.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The tracking label or annotation Argo CD sets on managed objects on the pinned version (label vs annotation tracking).

## FT-09-03 — Argo CD #1 waves 0–2

Everything M1 needs on the cluster, installed by Argo CD #1 in waves 0, 1 and 2 (PRD 3.4).

### ST-09-03-01 — Wave 0: cert-manager, ESO + `ClusterSecretStore azure-kv` healthy; a test ExternalSecret syncs

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | U |
| Tasks | TK-0909, TK-0910, TK-0911 |

**Story.** As the platform lead, I want Argo CD #1 to manage itself, cert-manager and ESO, so that every later add-on can get certificates and secrets from Key Vault.

**Acceptance criteria.**
- Given wave 0, when Argo CD #1 syncs, then the `argocd`, `cert-manager` and `external-secrets` Applications are Synced and Healthy.
- Given `ClusterSecretStore azure-kv`, when I create an ExternalSecret for a dummy Key Vault secret, then a Kubernetes Secret with the same value appears.

#### TK-0909 — Install Argo CD #1 self-manage and cert-manager (wave 0)

| Field | Value |
|---|---|
| Parent | ST-09-03-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0908 |
| Refs | D-b, D-y |
| Files | `runtime/apps/10-argocd.yaml`, `runtime/apps/10-cert-manager.yaml`, `plugins/cert-manager/install/values.yaml`, `plugins/cert-manager/install/manifests/selfsigned-issuer.yaml`, `tests/e2e/platform/wave0-core.bats` |

**Goal.** Argo CD #1 manages its own install from `plugins/argocd/install/values.yaml`, and cert-manager is installed with a self-signed ClusterIssuer.

**Context.** The self-manage Application uses the same chart, version and values as seed (TK-0907), so adoption changes nothing. cert-manager is needed by later add-ons (for example linkerd in M2). File names use a two-digit prefix only for reading order; the real order is the sync-wave annotation (`0` here).

**Steps.**
1. `runtime/apps/10-argocd.yaml`: Application `argocd`, sync-wave `0`, Helm chart source (`<pinned>`) with values from `plugins/argocd/install/values.yaml` (multi-source `ref`, `# VERIFY`).
2. `runtime/apps/10-cert-manager.yaml`: Application `cert-manager`, sync-wave `0`, chart `<pinned>`, CRDs on, values from `plugins/cert-manager/install/values.yaml`, plus the manifests folder.
3. `selfsigned-issuer.yaml`: ClusterIssuer `opencp-selfsigned`.
4. Pin the cert-manager chart version in `docs/decisions.md`.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave0-core.bats`. Cases: Applications `argocd` and `cert-manager` Synced and Healthy; ClusterIssuer `opencp-selfsigned` Ready; a test `Certificate` in `opencp-infra` becomes Ready then is deleted. Run: `bats tests/e2e/platform/wave0-core.bats` → must FAIL (Applications missing).
- **GREEN** — Implement: the files; push; wait for sync. Run: `bats tests/e2e/platform/wave0-core.bats` → must PASS.
- **REFACTOR** — Remove values that equal chart defaults; tests stay green.

**Done when.**
- [ ] Argo CD #1 self-manage Application is Synced with no diff after adoption.
- [ ] cert-manager issues a test certificate.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Argo CD multi-source Application with a Helm chart plus a git `ref` for values on the pinned version; cert-manager chart value for CRD install.

#### TK-0910 — Install ESO with workload identity and `ClusterSecretStore azure-kv` (wave 0)

| Field | Value |
|---|---|
| Parent | ST-09-03-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0909, TK-0904 |
| Refs | D-m, K-21 |
| Files | `runtime/apps/10-external-secrets.yaml`, `plugins/external-secrets/install/values.yaml`, `plugins/external-secrets/install/manifests/cluster-secret-store.yaml`, `tests/e2e/platform/wave0-eso.bats` |

**Goal.** ESO runs as service account `external-secrets/external-secrets` with `id-opencp-eso`, and `ClusterSecretStore azure-kv` is Ready.

**Context.** ESO is the `secret-store` adapter (D-m). The service account needs annotation `azure.workload.identity/client-id: <ESO_CLIENT_ID>` and the pods need label `azure.workload.identity/use: "true"`. The federated subject from TK-0904 must match the service account name exactly. Store sketch (`# VERIFY` apiVersion and fields on the pinned ESO):

```yaml
apiVersion: external-secrets.io/v1        # VERIFY v1 vs v1beta1
kind: ClusterSecretStore
metadata: {name: azure-kv}
spec:
  provider:
    azurekv:
      authType: WorkloadIdentity
      vaultUrl: https://<kv-name>.vault.azure.net
      serviceAccountRef: {name: external-secrets, namespace: external-secrets}
```

The client id and vault URL differ per environment; keep them in the values file of this install only (not secrets).

**Steps.**
1. `values.yaml`: CRDs on, service account name `external-secrets`, the two workload identity metadata entries.
2. `cluster-secret-store.yaml` as above.
3. `runtime/apps/10-external-secrets.yaml`: Application, sync-wave `0`, chart `<pinned>` plus manifests; the store needs the CRDs, so use sync options that skip a dry run on missing CRDs (`# VERIFY`).
4. Pin the ESO chart version in `docs/decisions.md`.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave0-eso.bats`. Cases: Application `external-secrets` Synced and Healthy; service account `external-secrets/external-secrets` has the client-id annotation; `ClusterSecretStore azure-kv` has condition `Ready=True`. Run: `bats tests/e2e/platform/wave0-eso.bats` → must FAIL (ESO not installed).
- **GREEN** — Implement: the files; push; wait. Run: `bats tests/e2e/platform/wave0-eso.bats` → must PASS.
- **REFACTOR** — tidy values; tests stay green.

**Done when.**
- [ ] `ClusterSecretStore azure-kv` is Ready.
- [ ] No client secret or key is used anywhere (workload identity only).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** ESO API version and `azurekv` field names; Argo CD sync option `SkipDryRunOnMissingResource`.

#### TK-0911 — Prove a test ExternalSecret syncs and move the Argo CD repo credential to ESO

| Field | Value |
|---|---|
| Parent | ST-09-03-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0910 |
| Refs | D-m, D-l, K-21 |
| Files | `tests/e2e/platform/wave0-externalsecret.bats`, `tests/e2e/platform/fixtures/externalsecret-dummy.yaml`, `plugins/argocd/install/manifests/repo-creds-externalsecret.yaml`, `runtime/apps/10-argocd.yaml` |

**Goal.** A dummy Key Vault secret reaches a Kubernetes Secret through ESO, and the seed-time repo credential is now owned by an ExternalSecret.

**Context.** This is the wave 0 test in the story. The dummy secret is `opencp-e2e-dummy` in Key Vault (value set by the test, random per run). The repo credential that seed created by hand (TK-0907) is replaced by an ExternalSecret with the same target Secret name, so a key rotation in Key Vault reaches Argo CD with no manual step (PRD 11.1 rotation).

**Steps.**
1. Fixture `externalsecret-dummy.yaml`: ExternalSecret in `opencp-infra`, store `azure-kv` (kind ClusterSecretStore), remote key `opencp-e2e-dummy`, target Secret `opencp-e2e-dummy`, refresh interval short.
2. `repo-creds-externalsecret.yaml`: ExternalSecret in `argocd` with a template that adds label `argocd.argoproj.io/secret-type: repo-creds` and the fields from TK-0907; creation policy that adopts the existing Secret (`# VERIFY`).
3. Add the manifests path to `runtime/apps/10-argocd.yaml`.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave0-externalsecret.bats`. Cases: set `opencp-e2e-dummy` in Key Vault to a random value; apply the fixture; the Secret appears within 2 minutes and its value matches; change the Key Vault value and the Secret follows; the `argocd` repo-creds Secret is owned by an ExternalSecret (ownerReference) and Argo CD still reads the repo. Run: `bats tests/e2e/platform/wave0-externalsecret.bats` → must FAIL (repo-creds Secret has no ExternalSecret owner yet; fixture not applied).
- **GREEN** — Implement: the ExternalSecret manifests; push; wait. Run: `bats tests/e2e/platform/wave0-externalsecret.bats` → must PASS.
- **REFACTOR** — Teardown removes the dummy secret and the fixture; tests stay green.

**Done when.**
- [ ] The dummy secret syncs and follows a change.
- [ ] Argo CD #1's repo credential comes from Key Vault through ESO.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** ESO `creationPolicy` value that adopts an existing Secret (`Owner` vs `Merge`) and the `target.template.metadata.labels` field.

### ST-09-03-02 — Wave 1: Crossplane, provider-kubernetes, Azure provider family, function-go-templating, ProviderConfigs (infra/users) healthy

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | U |
| Tasks | TK-0912, TK-0913, TK-0914 |

**Story.** As the platform lead, I want one Crossplane with the Kubernetes and Azure providers and four ProviderConfigs, so that Blocks can build namespaces and Azure resources with separated duties.

**Acceptance criteria.**
- Given wave 1, when Argo CD #1 syncs, then Crossplane, `provider-kubernetes`, the Azure provider family (namespaced `azure.m.upbound.io`) and `function-go-templating` report Healthy.
- Given ProviderConfigs `pc-k8s-infra`, `pc-k8s-users`, `pc-azure-infra`, `pc-azure-users`, when a smoke object uses each, then it becomes Ready with the matching identity.

#### TK-0912 — Install Crossplane core (wave 1)

| Field | Value |
|---|---|
| Parent | ST-09-03-02 |
| Milestone | M1 |
| Lane | U |
| Estimate | 1.5h |
| Depends on | TK-0911 |
| Refs | D-i, K-27 |
| Files | `runtime/apps/20-crossplane.yaml`, `plugins/crossplane/install/values.yaml`, `tests/e2e/platform/wave1-crossplane.bats` |

**Goal.** One Crossplane runs in `crossplane-system`, installed by Argo CD #1.

**Context.** One Crossplane only (D-i). Namespaced managed resources (`azure.m.upbound.io`) need a Crossplane version that supports them; pin it in `docs/decisions.md` and keep it the same as the version used for `crossplane render` in lane A tests (ST-00-03-02 spike).

**Steps.**
1. `values.yaml`: small resources; no package pre-install (providers come in TK-0913/TK-0914).
2. `runtime/apps/20-crossplane.yaml`: Application `crossplane`, sync-wave `1`, chart `<pinned>`.
3. Pin the version in `docs/decisions.md`.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave1-crossplane.bats`. Cases: Application `crossplane` Synced and Healthy; deployment `crossplane` ready in `crossplane-system`; API group `pkg.crossplane.io` served; CRD `compositions.apiextensions.crossplane.io` exists; Crossplane version equals the pinned one. Run: `bats tests/e2e/platform/wave1-crossplane.bats` → must FAIL (not installed).
- **GREEN** — Implement: the files; push; wait. Run: `bats tests/e2e/platform/wave1-crossplane.bats` → must PASS.
- **REFACTOR** — none beyond tidy values; tests stay green.

**Done when.**
- [ ] Crossplane is Healthy at the pinned version.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The Crossplane version that serves namespaced managed resources and `azure.m.upbound.io` (PRD 6.2 note on KI-24); chart name and repo.

#### TK-0913 — Install provider-kubernetes, function-go-templating and `pc-k8s-infra` / `pc-k8s-users` (wave 1)

| Field | Value |
|---|---|
| Parent | ST-09-03-02 |
| Milestone | M1 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-0912 |
| Refs | D-i, D-v, K-27 |
| Files | `runtime/apps/21-provider-kubernetes.yaml`, `runtime/apps/21-function-go-templating.yaml`, `plugins/provider-kubernetes/install/manifests/provider.yaml`, `plugins/provider-kubernetes/install/manifests/runtime-config.yaml`, `plugins/provider-kubernetes/install/manifests/providerconfig-infra.yaml`, `plugins/provider-kubernetes/install/manifests/providerconfig-users.yaml`, `plugins/provider-kubernetes/install/manifests/rbac-infra.yaml`, `plugins/provider-kubernetes/install/manifests/rbac-users.yaml`, `plugins/function-go-templating/install/manifests/function.yaml`, `tests/e2e/platform/wave1-k8s.bats` |

**Goal.** provider-kubernetes and function-go-templating are Healthy, and two ProviderConfigs give infra and user duties different Kubernetes rights.

**Context.** One provider-kubernetes deployment has one service account, so the two ProviderConfigs cannot both use the injected identity and still differ. Plan (record in `docs/decisions.md`): `pc-k8s-infra` uses the provider's own service account (`InjectedIdentity`) with infra RBAC; `pc-k8s-users` uses a kubeconfig Secret for a separate service account `crossplane-system/opencp-users-k8s` whose ClusterRole allows only Namespace, ResourceQuota, LimitRange and RoleBinding (PRD 3.3). The negative tests are in TK-0919. Whether ProviderConfigs are namespaced or cluster-scoped on the pinned provider decides where they live (`# VERIFY`). Compositions use `function-go-templating` (D-v).

**Steps.**
1. `provider.yaml` (Provider, package `<pinned>`), `runtime-config.yaml` (DeploymentRuntimeConfig naming the service account).
2. `rbac-infra.yaml`: rights the infra duty needs (scope as small as M1 allows).
3. `rbac-users.yaml`: service account `opencp-users-k8s`, its token Secret, ClusterRole `opencp-users-k8s` (the four kinds; RoleBinding creation limited by `bind` on ClusterRoles `view`, `edit`, `admin`, `# VERIFY`), ClusterRoleBinding; a small Job or ESO template that builds the kubeconfig Secret from the token (`# VERIFY` simplest working way).
4. `providerconfig-infra.yaml`, `providerconfig-users.yaml`.
5. `function.yaml` (Function, package `<pinned>`).
6. Two Applications, sync-wave `1` (providers) with the ProviderConfigs applied after the provider CRDs exist (sync-wave inside the app, or `SkipDryRunOnMissingResource`).
7. Pin provider and function versions in `docs/decisions.md`.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave1-k8s.bats`. Cases: Provider `provider-kubernetes` `Healthy=True` and `Installed=True`; Function `function-go-templating` Healthy; both ProviderConfigs exist; a smoke `Object` using `pc-k8s-infra` creates ConfigMap `opencp-e2e-smoke` in `opencp-infra` and is Ready; a smoke `Object` using `pc-k8s-users` creates Namespace `opencp-e2e-ns` and is Ready; both are deleted at the end. Run: `bats tests/e2e/platform/wave1-k8s.bats` → must FAIL (providers not installed).
- **GREEN** — Implement: the manifests and Applications; push; wait. Run: `bats tests/e2e/platform/wave1-k8s.bats` → must PASS.
- **REFACTOR** — Keep RBAC files minimal; tests stay green.

**Done when.**
- [ ] provider-kubernetes and function-go-templating are Healthy at pinned versions.
- [ ] `pc-k8s-infra` and `pc-k8s-users` each build their smoke object.
- [ ] Credential approach for `pc-k8s-users` recorded in `docs/decisions.md`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** provider-kubernetes ProviderConfig `credentials.source` values (`InjectedIdentity`, `Secret`) and scope (namespaced vs `ClusterProviderConfig`) on the pinned version; `Object` apiVersion for namespaced use; RBAC `bind`/`escalate` needed to create RoleBindings to fixed ClusterRoles (PRD 3.3).

#### TK-0914 — Install the Azure provider family and `pc-azure-infra` / `pc-azure-users` with workload identity (wave 1)

| Field | Value |
|---|---|
| Parent | ST-09-03-02 |
| Milestone | M1 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-0912, TK-0904 |
| Refs | D-i, D-m, K-27 |
| Files | `runtime/apps/21-provider-azure.yaml`, `plugins/provider-family-azure/install/manifests/providers.yaml`, `plugins/provider-family-azure/install/manifests/runtime-config.yaml`, `plugins/provider-family-azure/install/manifests/providerconfig-infra.yaml`, `plugins/provider-family-azure/install/manifests/providerconfig-users.yaml`, `tests/e2e/platform/wave1-azure.bats`, `tests/e2e/platform/fixtures/azure-smoke-rg.yaml` |

**Goal.** The Upbound Azure provider family (namespaced `azure.m.upbound.io`) runs with service account `crossplane-system/provider-azure`, and two ProviderConfigs log in as `id-opencp-infra` and `id-opencp-users`.

**Context.** The family provider starts one pod per sub-provider; all of them must use the DeploymentRuntimeConfig that fixes the service account name to `provider-azure` and adds pod label `azure.workload.identity/use: "true"`, otherwise the federated subject from TK-0904 does not match (Chiru's POC hit this; reference only). Each ProviderConfig uses `credentials.source: OIDCTokenFile` with its own `clientID`, plus `tenantID` and `subscriptionID` (`# VERIFY` field names). M1 needs the package that serves `ResourceGroup` and the one that serves `ManagementLock` (PRD 6.2). M2 sub-providers (network, container service, Postgres) are added by the EP-10 live tasks (ST-10-03-02, ST-10-04-02) in this same folder. Put `pc-azure-infra` where only infra objects can reference it (for example a namespaced ProviderConfig in `opencp-infra`), and `pc-azure-users` where user objects in `src-*` can (decide after the VERIFY; record in `docs/decisions.md`).

**Steps.**
1. `runtime-config.yaml`: DeploymentRuntimeConfig `provider-azure` (service account name, pod label).
2. `providers.yaml`: the family provider and the M1 sub-providers, each with `runtimeConfigRef: provider-azure`, packages `<pinned>`.
3. `providerconfig-infra.yaml`, `providerconfig-users.yaml` with the client ids from `platform/.out/platform.env` (not secrets).
4. Application `provider-azure`, sync-wave `1`.
5. Fixture `azure-smoke-rg.yaml`: a namespaced `ResourceGroup` `rg-opencp-e2e-smoke` with tag `opencp-e2e: "true"`, using `pc-azure-users`, in a test namespace `opencp-e2e`.
6. Pin package versions in `docs/decisions.md`.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave1-azure.bats`. Cases: every Azure Provider `Healthy=True`; provider pods run as service account `provider-azure`; both ProviderConfigs exist; applying the smoke fixture makes the ResourceGroup `Ready=True` and `az group show -n rg-opencp-e2e-smoke` shows tag `opencp-e2e=true`; deleting the object removes the Azure group. Run: `bats tests/e2e/platform/wave1-azure.bats` → must FAIL (providers not installed).
- **GREEN** — Implement: the manifests and Application; push; wait. Run: `bats tests/e2e/platform/wave1-azure.bats` → must PASS.
- **REFACTOR** — Drive the client ids from one place; tests stay green.

**Done when.**
- [ ] Azure family providers Healthy, all pods on service account `provider-azure`.
- [ ] Smoke ResourceGroup created and deleted through `pc-azure-users`.
- [ ] ProviderConfig placement recorded in `docs/decisions.md`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Package names that serve `ResourceGroup` and `ManagementLock` in the namespaced group; `azure.m.upbound.io` ProviderConfig kinds (namespaced `ProviderConfig` vs `ClusterProviderConfig`) and `OIDCTokenFile` fields; `DeploymentRuntimeConfig` apiVersion and fields.

### ST-09-03-03 — Wave 2: `opencp-runners` App, ARC + the two runner scale sets (`opencp-pr`, `opencp-merge`) registered to GitHub; Argo CD #2 in `argocd-targets`; opencp wiring app syncing generated objects.

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | U |
| Tasks | TK-0915, TK-0916, TK-0917, TK-0918 |

**Story.** As the platform lead, I want self-hosted runners, a second Argo CD for user orders, and the generated wiring synced from `bhhc-wc/opencp`, so that Request PRs run gates in the cluster and merged orders reach Crossplane.

**Acceptance criteria.**
- Given wave 2, when Argo CD #1 syncs, then runner scale sets `opencp-pr` and `opencp-merge` are registered at org level, each in its own runner group limited to the allowed repos and its listed workflows (M1: one each), using the runner image from ACR.
- Given Argo CD #2 in `argocd-targets`, when it runs, then it does not touch Argo CD #1's objects and Argo CD #1 still owns the CRDs.
- Given `custom/_generated/argocd` in `bhhc-wc/opencp`, when the wiring Application syncs, then the generated AppProjects, ApplicationSet and `src-<source>` namespaces exist and Argo CD #2 creates one Application per `rendered/<source>/`.

#### TK-0915 — Create the two runner groups and the ARC controller secret

| Field | Value |
|---|---|
| Parent | ST-09-03-03 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0911, ST-08-01-01 |
| Refs | D-f, D-l, D-x, R8 |
| Files | `platform/bootstrap/github-runner-group.sh`, `platform/bootstrap/github-runner-repos.txt`, `plugins/actions-runner-controller/install/manifests/externalsecrets.yaml`, `tests/e2e/platform/wave2-runner-prereqs.bats` |

**Goal.** The `opencp-runners` App exists (D-ab), org runner groups `opencp-pr-<env>` and `opencp-merge-<env>` (demo: `-dev`, D-ag) exist, limited to `bhhc-wc/opencp` and registered overlay repos, each restricted to its listed workflows on `main` of `bhhc-wc/opencp` (D-x; M1: one each; TK-0823 and TK-0717 add refs to the PR group in M2), and the ARC controller credential is a Secret in `opencp-runners`.

**Context.** D-x: ESO syncs GitHub App keys into Secrets mounted read-only into runner pods; runners sit in a runner group limited to selected repos (PRD 11.4). This task owns only the ARC controller credential Secret `opencp-runners-app` (from the `opencp-runners` App: org Self-hosted runners read/write, created here through the git-governance repo as `opencp-runners-nonprod` (D-ag; org prefix if the name is taken), key in Key Vault) with keys `github_app_id`, `github_app_installation_id`, `github_app_private_key` (`# VERIFY` ARC key names). The App key Secrets the jobs use (`github-app-gates`, `github-app-reader`, `github-app-state-writer`) are owned by TK-0802. The runner group is an org setting, so only lane U changes it, by script with `gh api`.

**Steps.**
1. `github-runner-repos.txt`: one repo name per line (`opencp`, `opencp-requests-demo`, both in `bhhc-wc`; later every registered overlay repo). The state repo runs no workflows and is not listed (PRD 11.4).
2. `github-runner-group.sh` (idempotent): create or update runner groups `opencp-pr-${OPENCP_ENV}` and `opencp-merge-${OPENCP_ENV}` (demo `dev`, D-ag) with visibility `selected`, the repository list from the file, public repos disallowed, and "selected workflows" = `<org>/opencp/.github/workflows/opencp-request-pr.yml@refs/heads/main` (for `opencp-pr-${OPENCP_ENV}`) and `...opencp-request-merge.yml@refs/heads/main` (for `opencp-merge-${OPENCP_ENV}`).
3. `externalsecrets.yaml`: one ExternalSecret `opencp-runners-app` in `opencp-runners` from `azure-kv`.
4. Add the manifests path to the ARC Application (created in TK-0916) or a small Application now.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave2-runner-prereqs.bats`. Cases: `gh api orgs/<org>/actions/runner-groups` lists `opencp-pr-dev` and `opencp-merge-dev`, each with `visibility == "selected"`, `allows_public_repositories == false`, `restricted_to_workflows == true` and its list contains its M1 workflow ref; each repository list equals `github-runner-repos.txt`; Secret `opencp-runners-app` exists in `opencp-runners` and is owned by an ExternalSecret. Run: `bats tests/e2e/platform/wave2-runner-prereqs.bats` → must FAIL (no group, no secrets).
- **GREEN** — Implement: the script and ExternalSecrets; run the script; push. Run: `bats tests/e2e/platform/wave2-runner-prereqs.bats` → must PASS.
- **REFACTOR** — Script prints a diff before changing the repo list; tests stay green.

**Done when.**
- [ ] Runner groups `opencp-pr-dev` and `opencp-merge-dev` exist, limited to the listed repos and to their listed workflows (M1: one each).
- [ ] The ARC controller Secret comes from Key Vault through ESO.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Runner groups and the "selected workflows" restriction on your GitHub plan (BL-016); `gh api` fields for runner groups (`visibility`, `allows_public_repositories`, repository list endpoint); ARC secret key names for GitHub App auth.

#### TK-0916 — Install ARC and the `opencp-pr` and `opencp-merge` runner scale sets (wave 2)

| Field | Value |
|---|---|
| Parent | ST-09-03-03 |
| Milestone | M1 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-0915 |
| Refs | D-f, D-x, R8 |
| Files | `runtime/apps/30-arc-controller.yaml`, `runtime/apps/31-arc-runner-set.yaml`, `plugins/actions-runner-controller/install/controller-values.yaml`, `plugins/actions-runner-controller/install/runner-set-values.yaml`, `tests/e2e/platform/wave2-runners.bats` |

**Goal.** The ARC controller and two org-level runner scale sets, `opencp-pr-dev` (group `opencp-pr-dev`) and `opencp-merge-dev` (group `opencp-merge-dev`), run in the cluster and pick up jobs with `runs-on: opencp-pr-dev` and `runs-on: opencp-merge-dev`.

**Context.** PRD 13.3 freezes the runner labels `opencp-pr-<env>` and `opencp-merge-<env>` (demo: `opencp-pr-dev`, `opencp-merge-dev`); with ARC scale sets the scale set name is the `runs-on` label (`# VERIFY`). `githubConfigUrl` is the org URL (org level). Each scale set uses its own runner group (TK-0915). This task installs the scale set with the default upstream runner image and no key mounts; TK-0810 (EP-08) then switches the pod template to the openCP runner tools image from ACR and adds the read-only App key mounts (D-x). Doing it in this order avoids a dependency loop between the image and the scale set. Runners need egress to GitHub and to the API server; they need no Azure identity in M1. Smoke: the runner groups run only their one reusable workflow on `main` of `bhhc-wc/opencp` (D-x, PRD 11.4), so a free-form smoke workflow is refused by design; do not loosen the restriction. Prove pickup with the allowed workflow: once TK-0812 exists, a throwaway PR in `bhhc-wc/opencp-requests-demo` runs `opencp-request-pr.yml@main` on `opencp-pr-dev`; before that, check only that both scale sets are registered and their listener pods run.

**Steps.**
1. `controller-values.yaml` (controller chart `<pinned>`), Application `arc-controller`, sync-wave `2`, namespace `arc-systems` (or as decided).
2. `runner-set-values.yaml`: `githubConfigUrl`, `githubConfigSecret: opencp-runners-app`, two releases (`runnerGroup`/`runnerScaleSetName` `opencp-pr-dev` and `opencp-merge-dev`), `minRunners: 1`, small `maxRunners`, pod template image left at the chart default (TK-0810 changes it). Application `arc-runner-set`, sync-wave `2` (after the controller), namespace `opencp-runners`.
3. Pin both chart versions in `docs/decisions.md`.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave2-runners.bats`. Cases: Applications `arc-controller` and `arc-runner-set` Synced and Healthy; listener pod running; `gh api orgs/<org>/actions/runners` (or the scale set API) shows scale sets `opencp-pr-dev` and `opencp-merge-dev` online in their groups; when TK-0812 is done, a PR in `opencp-requests-demo` gets a job that ran on a pod in `opencp-runners`. Run: `bats tests/e2e/platform/wave2-runners.bats` → must FAIL (ARC not installed).
- **GREEN** — Implement: the values and Applications; push; wait. Run: `bats tests/e2e/platform/wave2-runners.bats` → must PASS.
- **REFACTOR** — Set resource requests; tests stay green.

**Done when.**
- [ ] A job of the allowed PR workflow with `runs-on: opencp-pr-dev` runs in the cluster (default image; TK-0810 swaps in the ACR image and the key mounts).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** ARC chart names, OCI location and value keys (`githubConfigUrl`, `githubConfigSecret`, `runnerGroup`, `runnerScaleSetName`, `template`); that the scale set name is the `runs-on` label; how a GitHub-hosted listener shows a scale set in the API.

#### TK-0917 — Install Argo CD #2 in `argocd-targets` (wave 2)

| Field | Value |
|---|---|
| Parent | ST-09-03-03 |
| Milestone | M1 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-0911 |
| Refs | D-c, D-y, K-14, K-21, BL-003 |
| Files | `runtime/apps/32-argocd-targets.yaml`, `plugins/argocd/install/values-targets.yaml`, `plugins/argocd/install/manifests-targets/`, `tests/e2e/platform/wave2-argocd-targets.bats` |

**Goal.** Argo CD #2 (`opencp-target-managed-clusters-argocd`) runs in `argocd-targets`, watches only its own namespace, uses its own instance label, does not install CRDs, and can read the state repo.

**Context.** D-y and BL-003: Argo CD #1 owns the Argo CD CRDs; #2 runs with a different `application.instanceLabelKey` and watches only `argocd-targets`, so the two never fight over objects. #2 applies only user orders (D-c): give its application controller a ClusterRole limited to the openCP API groups (`tenancy.opencp.dev`, `cloud.opencp.dev`, later `compute.opencp.dev`, `data.opencp.dev`) in `src-*` namespaces, plus read access it needs. Its state repo credential is `opencp-reader` (Contents read only, D-ab, PRD 11.1; installed on the state repo by TK-0801), from Key Vault through an ExternalSecret in `argocd-targets`. There are no webhooks (private cluster, D-f), so lower #2's reconcile interval (`timeout.reconciliation`, for example `30s`, `# VERIFY`) so a merged Request is applied within the demo's patience.

**Steps.**
1. `values-targets.yaml`: CRDs off, distinct instance label key, namespaced controller settings, small resources, no Dex in M1.
2. `manifests-targets/`: limited ClusterRole and binding for the #2 controller, repo-creds ExternalSecret for the state repo.
3. `runtime/apps/32-argocd-targets.yaml`: Application `argocd-targets`, sync-wave `2`, same chart `<pinned>` as #1 (one version for both), values from `values-targets.yaml`.
4. Record the instance label key and RBAC scope in `docs/decisions.md` (closes BL-003 if the spike had not).

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave2-argocd-targets.bats`. Cases: Application `argocd-targets` Synced and Healthy; #2 pods ready in `argocd-targets`; `argocd-cm` in `argocd-targets` has an instance label key different from #1; CRD `applications.argoproj.io` is still tracked by Argo CD #1; `kubectl auth can-i list applications.argoproj.io -n argocd --as=system:serviceaccount:argocd-targets:argocd-application-controller` is `no`; `can-i create deployments -n crossplane-system` as the same SA is `no`; a test Application in `argocd-targets`, using a test AppProject `smoke` that allows only ConfigMaps in `opencp-e2e` (the #2 controller gets a temporary Role for that namespace), syncing a ConfigMap from a test path in the state repo becomes Synced, then the Application, Role and project are deleted; `argocd-cm` in `argocd-targets` has the lowered reconcile interval. Run: `bats tests/e2e/platform/wave2-argocd-targets.bats` → must FAIL (not installed).
- **GREEN** — Implement: values, manifests and Application; push; wait. Run: `bats tests/e2e/platform/wave2-argocd-targets.bats` → must PASS.
- **REFACTOR** — Share common values between #1 and #2 where the chart allows; tests stay green.

**Done when.**
- [ ] Argo CD #2 runs in `argocd-targets`, watches only that namespace and has no rights on `argocd` or `crossplane-system`.
- [ ] Argo CD #1 still owns the CRDs; neither instance shows the other's objects as out of sync.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Argo CD chart keys for disabling CRDs, setting the instance label key and a namespace-scoped controller (`application.namespaces`, cluster role creation); the controller service account name in the chart; whether #2 needs a cluster secret for the in-cluster destination when namespace-scoped.

#### TK-0918 — Add the opencp wiring Application that syncs `custom/_generated/argocd` from `bhhc-wc/opencp` (wave 2)

| Field | Value |
|---|---|
| Parent | ST-09-03-03 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0917, ST-07-03-01 |
| Refs | D-c, D-u, D-w, K-11, K-14, R7 |
| Files | `runtime/apps/33-opencp-wiring.yaml`, `runtime/projects/opencp-wiring.yaml`, `plugins/argocd/install/manifests/opencp-company-repo-creds.yaml`, `tests/e2e/platform/wave2-wiring.bats` |

**Goal.** Argo CD #1 syncs the generated wiring (one AppProject per Source, the ApplicationSet, `src-<source>` namespaces) from `bhhc-wc/opencp` into `argocd-targets`, and Argo CD #2 then creates one Application per `rendered/<source>/`.

**Context.** The wiring is generated by lane B (ST-07-03-01) into `custom/_generated/argocd/` (`# VERIFY` exact path in `docs/interfaces.md`) inside `bhhc-wc/opencp` (D-u). Argo CD #1 applies it because it creates Namespaces (cluster-scoped) and Argo CD #2 objects; Argo CD #2 then runs the ApplicationSet. AppProject `opencp-wiring` (in #1) allows only kinds `AppProject`, `ApplicationSet`, `Namespace` and only destinations `argocd-targets` and `src-*`. The state repo needs at least one file under `rendered/<source>/` for an Application to appear; use the demo Source from `bhhc-wc/opencp`.

**Steps.**
1. `opencp-company-repo-creds.yaml`: ExternalSecret in `argocd` for `bhhc-wc/opencp` (read-only credential).
2. `runtime/projects/opencp-wiring.yaml`: the limited AppProject.
3. `runtime/apps/33-opencp-wiring.yaml`: Application `opencp-wiring`, sync-wave `2` (after `argocd-targets`), source `bhhc-wc/opencp` `main` path `custom/_generated/argocd`, destination namespace `argocd-targets`, automated sync with prune.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave2-wiring.bats`. Cases: Application `opencp-wiring` Synced and Healthy; for each Source in `bhhc-wc/opencp` `custom/sources/`, AppProject `src-<source>` (the name generated by TK-0706, same as the control namespace) exists in `argocd-targets` and Namespace `src-<source>` exists; the ApplicationSet exists in `argocd-targets`; after a placeholder file is in `rendered/<demo-source>/` of the state repo, Argo CD #2 shows Application `rendered-<demo-source>` (generated by TK-0707) Synced; the wiring project rejects a Deployment (sync of a test file with a Deployment fails with a project error). Run: `bats tests/e2e/platform/wave2-wiring.bats` → must FAIL (no wiring Application).
- **GREEN** — Implement: the three files; push; wait. Run: `bats tests/e2e/platform/wave2-wiring.bats` → must PASS.
- **REFACTOR** — none beyond tidy; tests stay green.

**Done when.**
- [ ] Generated AppProjects, ApplicationSet and `src-<source>` namespaces are live from `bhhc-wc/opencp`.
- [ ] Argo CD #2 creates an Application per `rendered/<source>/`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The generated wiring path and file names (from ST-07-03-01 and `docs/interfaces.md`); AppProject `namespaceResourceWhitelist` / `clusterResourceWhitelist` fields on the pinned Argo CD.

### ST-09-03-04 — Wave 2: opencp catalog app syncs the generated XRDs and the Block Compositions from the openCP repo, so no Block is applied by hand

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | U |
| Tasks | TK-0936, TK-0937 |

**Story.** As the openCP lead, I want the XRDs and Compositions installed by Argo CD #1 from git, so that the demo has no manual cluster step and a merged contract or Block change reaches the cluster on its own.

**Acceptance criteria.**
- Given a merged change to `_generated/xrd/` or a Block Composition in the openCP repo, when Argo CD #1 syncs, then the XRD or Composition in the cluster matches git.
- Given the catalog app is synced, when I list XRDs, then `teamspaces.tenancy.opencp.dev` and `resourcegroups.cloud.opencp.dev` are Established and each has its Composition `opencp-<block>` as default.

#### TK-0936 — Add the `opencp-catalog` Application (wave 2)

| Field | Value |
|---|---|
| Parent | ST-09-03-04 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0913, TK-0914, ST-04-02-02 |
| Refs | D-b, D-ad, K-05, K-27, K-28, R3, R6 |
| Files | `runtime/apps/35-opencp-catalog.yaml`, `tests/e2e/platform/wave2-catalog.bats` |

**Goal.** Argo CD #1 syncs `_generated/xrd/` and every `plugins/*/blocks/*/composition/` folder from the openCP repo into the cluster.

**Context.** PRD 3.4 wave 2. XRDs are generated and committed by lane B (ST-04-02-02); Compositions are authored by lane A (EP-10). One Application with a multi-path source (or an ApplicationSet with a git directory generator over `plugins/*/blocks/*/composition`) keeps it to one place. Crossplane and the functions are wave 1 (TK-0912, TK-0913), so the Application uses sync-wave `2`. `prune: true` is safe here because these are platform objects, not user state, but set `Prune=false` on XRDs so a mistaken delete cannot remove every XR (`# VERIFY` the sync option).

**Steps.**
1. Write `tests/e2e/platform/wave2-catalog.bats` first.
2. Write the Application (or ApplicationSet) with the two source paths and sync-wave `2`.
3. Commit; watch it sync.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave2-catalog.bats`. Cases: Application `opencp-catalog` Synced and Healthy; XRDs `teamspaces.tenancy.opencp.dev` and `resourcegroups.cloud.opencp.dev` exist and are `Established=True`; Compositions `opencp-k8s-namespace` and `opencp-azure-resource-group` exist (D-ad); each XRD's default Composition is its Block's. Run: `bats tests/e2e/platform/wave2-catalog.bats` → must FAIL (Application missing).
- **GREEN** — Implement: steps 2 and 3. Run: `bats tests/e2e/platform/wave2-catalog.bats` → must PASS.
- **REFACTOR** — Remove any XRD or Composition applied by hand in EP-10 lane U tasks, let Argo CD own them, and re-run the bats file.

**Done when.**
- [ ] XRDs and Compositions in the cluster come only from Argo CD #1.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Multi-source Application vs ApplicationSet on the pinned Argo CD version; the sync option that stops pruning of XRDs.

#### TK-0937 — Prove a merged Block change reaches the cluster with no hand step

| Field | Value |
|---|---|
| Parent | ST-09-03-04 |
| Milestone | M1 |
| Lane | U |
| Estimate | 1h |
| Depends on | TK-0936, ST-10-01-01 |
| Refs | D-b, K-27, R6 |
| Files | `tests/e2e/platform/catalog-roundtrip.sh` |

**Goal.** A small change to a Composition in git shows up in the cluster through Argo CD #1 alone.

**Context.** This is the proof behind "no manual cluster step" in ST-17-01-01. Use a harmless change (a label on the TeamSpace Composition) on a short-lived branch merged by PR.

**Steps.**
1. Write the script first: it reads the label on Composition `opencp-k8s-namespace` and expects a given value.
2. Merge a PR that adds the label; wait for Argo CD #1.
3. Revert the label by PR.

**TDD.**
- **RED** — Write: `tests/e2e/platform/catalog-roundtrip.sh`. Case: Composition `opencp-k8s-namespace` has label `opencp.dev/roundtrip=<value>`. Run: `EXPECT=<value> bash tests/e2e/platform/catalog-roundtrip.sh` → must FAIL (label not there).
- **GREEN** — Implement: merge the label PR and let Argo CD sync. Run the script → must PASS.
- **REFACTOR** — Revert by PR; the script with the old value passes again.

**Done when.**
- [ ] The label change arrived through Argo CD #1 within one sync.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

## FT-09-04 — Duty separation

The infra duty and the user duty share one Crossplane but are kept apart by namespaces, ProviderConfigs, identities, RBAC and AppProjects (D-i, PRD 3.3). Negative tests prove it.

### ST-09-04-01 — Namespaces, RBAC, identities and AppProjects per section 3.3; negative tests prove a user ProviderConfig cannot touch infra

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | U |
| Tasks | TK-0919, TK-0920, TK-0921 |

**Story.** As the platform lead, I want tests that try to cross from the user duty into the infra duty and fail, so that a bad user order can never touch the platform.

**Acceptance criteria.**
- Given `pc-k8s-users`, when an Object tries to create anything other than Namespace, ResourceQuota, LimitRange or a RoleBinding to `view`/`edit`/`admin`, then it is forbidden.
- Given a managed resource in `src-<source>`, when it references `pc-azure-infra`, then it does not become Ready.
- Given `id-opencp-users`, when its roles are listed, then it has none on the platform resource group.
- Given Argo CD #2, when an Application of a Source targets another namespace or kind, then the sync is denied by its AppProject.

#### TK-0919 — Tighten Kubernetes RBAC for the user duty and prove it with negative tests

| Field | Value |
|---|---|
| Parent | ST-09-04-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-0913 |
| Refs | D-i, K-21 |
| Files | `plugins/provider-kubernetes/install/manifests/rbac-users.yaml`, `plugins/provider-kubernetes/install/manifests/rbac-infra.yaml`, `tests/e2e/platform/duty-separation.bats`, `tests/e2e/platform/fixtures/duty/` |

**Goal.** The service account behind `pc-k8s-users` can create only the four allowed kinds, and RoleBindings only to the fixed ClusterRoles.

**Context.** PRD 3.3 RBAC rule. Test with `kubectl auth can-i --as=system:serviceaccount:crossplane-system:opencp-users-k8s` and with real `Object`s (an Object's failure shows up as `Synced=False` with a forbidden message).

**Steps.**
1. Write the negative and positive cases first (below).
2. Adjust `rbac-users.yaml` until only the allowed rights remain (no wildcard verbs or resources).
3. Make sure `rbac-infra.yaml` grants nothing to `opencp-users-k8s`.

**TDD.**
- **RED** — Write: `tests/e2e/platform/duty-separation.bats` (Kubernetes section) and fixtures. Cases: `can-i create namespaces` yes; `can-i create resourcequotas -n opencp-e2e-ns` yes; `can-i create deployments -n default` no; `can-i get secrets -n crossplane-system` no; `can-i create clusterrolebindings` no; an Object via `pc-k8s-users` that creates a RoleBinding to `cluster-admin` ends `Synced=False` (forbidden); an Object via `pc-k8s-users` that creates a ConfigMap in `kube-system` ends `Synced=False`; an Object that creates a RoleBinding to `edit` ends Ready. Run: `bats tests/e2e/platform/duty-separation.bats` → must FAIL on at least one negative case against the TK-0913 RBAC (or, if TK-0913 was already minimal, record that every case passed first time and add the `cluster-admin` RoleBinding case, which must fail before `bind` is limited by `resourceNames`).
- **GREEN** — Implement: the tightened RBAC; push; wait. Run: `bats tests/e2e/platform/duty-separation.bats` → must PASS.
- **REFACTOR** — Comment each rule with the PRD 3.3 line it serves; tests stay green.

**Done when.**
- [ ] Every Kubernetes negative case is denied; the positive cases succeed.
- [ ] No wildcard in `rbac-users.yaml`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether creating a RoleBinding to a ClusterRole needs `bind` with `resourceNames` or holding the same rights (PRD 3.3 VERIFY).

#### TK-0920 — Prove the Azure duties are separated (ProviderConfig and identity scope)

| Field | Value |
|---|---|
| Parent | ST-09-04-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0914 |
| Refs | D-i, K-21 |
| Files | `tests/e2e/platform/duty-separation.bats`, `tests/e2e/platform/fixtures/duty/`, `plugins/provider-family-azure/install/manifests/providerconfig-infra.yaml`, `plugins/provider-family-azure/install/manifests/providerconfig-users.yaml` |

**Goal.** A user-side managed resource cannot use `pc-azure-infra`, and the user identity cannot change the platform resource group.

**Context.** Two layers: Crossplane (which ProviderConfig a namespaced MR can reference) and Azure RBAC (what each identity may do). Both must hold.

**Steps.**
1. Add Azure cases to `duty-separation.bats` (below).
2. If an MR in `src-*` can reference `pc-azure-infra`, move or re-scope the infra ProviderConfig (TK-0914 decision) until it cannot.

**TDD.**
- **RED** — Write: Azure section of `tests/e2e/platform/duty-separation.bats`. Cases: a namespaced ResourceGroup in a test `src-e2e` namespace with `providerConfigRef` `pc-azure-infra` does not become Ready within 3 minutes and no Azure group appears; `az role assignment list --assignee <USERS_CLIENT_ID> --scope <platform rg id>` is empty; `az role assignment list --assignee <INFRA_CLIENT_ID> --scope <user scope>` is empty; with `pc-azure-users`, a ResourceGroup whose name targets the platform resource group's subscription scope outside `user_scope_id` fails with an authorization error. Run: `bats tests/e2e/platform/duty-separation.bats` → must FAIL (cases not yet passing, or the infra ProviderConfig is reachable from `src-e2e`).
- **GREEN** — Implement: ProviderConfig placement changes if needed. Run: `bats tests/e2e/platform/duty-separation.bats` → must PASS.
- **REFACTOR** — Teardown removes all `opencp-e2e` objects; tests stay green.

**Done when.**
- [ ] User MRs cannot use the infra ProviderConfig.
- [ ] Identity scopes have no overlap.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** How a namespaced MR resolves `providerConfigRef` (same namespace only, or cluster-scoped kinds too) on the pinned Crossplane and provider.

#### TK-0921 — Prove Argo CD duty separation (AppProjects and instances)

| Field | Value |
|---|---|
| Parent | ST-09-04-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0918 |
| Refs | D-c, D-y, K-11, K-21 |
| Files | `tests/e2e/platform/duty-separation.bats`, `tests/e2e/platform/fixtures/duty/` |

**Goal.** Negative tests prove that a Source's Application in Argo CD #2 cannot deploy outside its namespace or kinds, and that Argo CD #2 cannot change platform objects.

**Context.** The AppProject per Source is the runtime half of gate 3 (K-11, PRD 11.4); it is generated by lane B (ST-07-03-01). This task only tests it live; a failure here is a bug for lane B (raise in `backlogs.md`) or for the #2 RBAC (TK-0917).

**Steps.**
1. Push test files to a scratch path `rendered/<demo-source>/` on a test branch of the state repo, or apply test Applications directly in `argocd-targets` with the Source's project.
2. Add the cases below; clean up after.

**TDD.**
- **RED** — Write: Argo CD section of `tests/e2e/platform/duty-separation.bats`. Cases: an Application in project `src-<demo-source>` with destination namespace `crossplane-system` is refused (condition shows a project error); one that syncs a `Deployment` is refused; one that syncs a `TeamSpace` into `src-<demo-source>` is accepted; Argo CD #2 does not list Applications from `argocd`; Argo CD #1 does not list Applications from `argocd-targets`. Run: `bats tests/e2e/platform/duty-separation.bats` → must FAIL (cases not yet written against the live wiring, or a gap found).
- **GREEN** — Implement: fix RBAC in TK-0917 files or raise a lane B bug and re-run after the fix. Run: `bats tests/e2e/platform/duty-separation.bats` → must PASS.
- **REFACTOR** — Group cases by duty layer (Kubernetes, Azure, Argo CD); tests stay green.

**Done when.**
- [ ] All Argo CD negative cases are refused and the positive case syncs.
- [ ] The full `duty-separation.bats` passes in one run.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The Application condition type and message Argo CD shows for a project violation on the pinned version.

## FT-09-05 — Remaining add-ons

Every add-on in PRD 3.4 waves 3 and 4, installed by Argo CD #1 and proven Healthy (M2). Wave 3: prometheus, grafana, loki, tempo, mimir, otel collector, dolt. Wave 4: traefik, dex, paralus, keda, linkerd, longhorn, rustfs, falco, kubearmor, kubescape, external-dns, descheduler, tekton. Plus the Kyverno install and policy sync (PRD 3.4 lists kyverno in wave 4 (M2).

### ST-09-05-01 — Observability add-ons (prometheus, grafana, loki, tempo, mimir, otel) + dolt installed healthy

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | U |
| Tasks | TK-0922, TK-0923, TK-0924, TK-0925 |

**Story.** As the platform lead, I want the Grafana stack and Dolt running, so that signals (EP-12) and the Dolt inventory adapter (EP-11) have somewhere to go.

**Acceptance criteria.**
- Given wave 3, when Argo CD #1 syncs, then prometheus, mimir, loki, tempo, the OTel collector, grafana and dolt Applications are Synced and Healthy.
- Given Grafana, when I list its datasources, then Mimir, Loki and Tempo are there with fixed uids and each passes its health check.
- Given Dolt, when I connect from `opencp-system`, then database `opencp_inventory` exists.

#### TK-0922 — Install prometheus and mimir (wave 3)

| Field | Value |
|---|---|
| Parent | ST-09-05-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-0911 |
| Refs | K-20, R10 |
| Files | `runtime/apps/40-prometheus.yaml`, `runtime/apps/40-mimir.yaml`, `plugins/prometheus/install/values.yaml`, `plugins/mimir/install/values.yaml`, `tests/e2e/platform/wave3-metrics.bats` |

**Goal.** Prometheus (with kube-state-metrics) and Mimir (with ruler and alertmanager on) are installed and Healthy.

**Context.** Mimir is the long-term metric store and evaluates the per-plugin alert rules (EP-12). Storage for v1: decide between persistent volumes (monolithic or small mode) and Azure Blob; Azure Blob needs a new identity that PRD 11.3 does not list, so the default is persistent volumes; record the choice in `docs/decisions.md` (Blob is a backlog item if wanted). kube-state-metrics is the source of XR status metrics in EP-12 (TK-1202).

**Steps.**
1. `plugins/prometheus/install/values.yaml`: Prometheus stack chart `<pinned>` with kube-state-metrics on, Grafana off (installed separately in TK-0924), remote write to Mimir.
2. `plugins/mimir/install/values.yaml`: chart `<pinned>`, small footprint, ruler and alertmanager on, persistent volumes.
3. Two Applications, sync-wave `3`.
4. Pin versions in `docs/decisions.md`.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave3-metrics.bats`. Cases: Applications `prometheus` and `mimir` Synced and Healthy; kube-state-metrics pod ready; an in-cluster query to Mimir's Prometheus API for `up` returns at least one series (remote write works); Mimir ruler and alertmanager endpoints answer 200. Run: `bats tests/e2e/platform/wave3-metrics.bats` → must FAIL (not installed).
- **GREEN** — Implement: values and Applications; push; wait. Run: `bats tests/e2e/platform/wave3-metrics.bats` → must PASS.
- **REFACTOR** — Trim retention and resources to the control-plane size; tests stay green.

**Done when.**
- [ ] Prometheus and Mimir Healthy; `up` is queryable in Mimir.
- [ ] Storage choice recorded in `docs/decisions.md`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Chart names and versions; Mimir endpoints for the Prometheus API, ruler and alertmanager (paths and tenant header); Mimir small-footprint mode values.

#### TK-0923 — Install loki and tempo (wave 3)

| Field | Value |
|---|---|
| Parent | ST-09-05-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0922 |
| Refs | K-20, R10 |
| Files | `runtime/apps/40-loki.yaml`, `runtime/apps/40-tempo.yaml`, `plugins/loki/install/values.yaml`, `plugins/tempo/install/values.yaml`, `tests/e2e/platform/wave3-logs-traces.bats` |

**Goal.** Loki (logs and Kubernetes events) and Tempo (traces) are installed and Healthy, with OTLP ingest on.

**Context.** The OTel collector (TK-0924) sends logs to Loki and traces to Tempo over OTLP where supported. Same storage rule as TK-0922.

**Steps.**
1. Loki single-binary mode values `<pinned>`, OTLP ingest on (`# VERIFY`).
2. Tempo single-binary values `<pinned>`, OTLP gRPC and HTTP receivers on.
3. Two Applications, sync-wave `3`; pin versions.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave3-logs-traces.bats`. Cases: Applications `loki` and `tempo` Synced and Healthy; Loki `/ready` 200; Tempo `/ready` 200; a log line pushed in-cluster to Loki is found by a `query_range`; a trace sent with a test client (for example `telemetrygen`, `# VERIFY` image) is found by Tempo's search API. Run: `bats tests/e2e/platform/wave3-logs-traces.bats` → must FAIL (not installed).
- **GREEN** — Implement: values and Applications; push; wait. Run: `bats tests/e2e/platform/wave3-logs-traces.bats` → must PASS.
- **REFACTOR** — Shared retention values; tests stay green.

**Done when.**
- [ ] Loki and Tempo Healthy and accept test data.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Loki OTLP ingest support and path on the pinned version; Tempo search API path; a test trace generator image.

#### TK-0924 — Install the OTel collector and grafana with datasources (wave 3)

| Field | Value |
|---|---|
| Parent | ST-09-05-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-0922, TK-0923 |
| Refs | K-20, D-m, R10 |
| Files | `runtime/apps/41-otel-collector.yaml`, `runtime/apps/41-grafana.yaml`, `plugins/otel-collector/install/values.yaml`, `plugins/grafana/install/values.yaml`, `plugins/grafana/install/manifests/admin-externalsecret.yaml`, `tests/e2e/platform/wave3-grafana-otel.bats` |

**Goal.** The OTel collector runs with a base pipeline, and Grafana runs with Mimir, Loki and Tempo datasources (fixed uids `mimir`, `loki`, `tempo`) and its admin password from Key Vault.

**Context.** The collector is the `telemetry` adapter's carrier (PRD 4.4, 10.3). This task installs it with an OTLP receiver and exporters to Mimir, Loki and Tempo; EP-12 adds the event, XR status and trace pipelines. Fixed datasource uids let plugin dashboards (EP-12) refer to them. Grafana's admin password is a Key Vault secret `grafana-admin` synced by ESO (never in values). Grafana stays internal (private cluster); reach it with `kc` port-forward in direct mode or in-cluster curl.

**Steps.**
1. Collector values: chart `<pinned>`, deployment mode, one replica, OTLP receiver, exporters (`prometheusremotewrite` to Mimir, OTLP to Loki and Tempo, `# VERIFY`), Service `otel-collector` in namespace `observability`.
2. Grafana values: chart `<pinned>`, datasources provisioned with uids, dashboard sidecar on (label `grafana_dashboard`), admin from Secret.
3. `admin-externalsecret.yaml`.
4. Two Applications, sync-wave `3` (after the stores); pin versions.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave3-grafana-otel.bats`. Cases: Applications `otel-collector` and `grafana` Synced and Healthy; Grafana `/api/datasources/uid/mimir`, `/uid/loki`, `/uid/tempo` return 200 and each datasource health check passes; the admin Secret is owned by an ExternalSecret; the collector's own health endpoint returns 200. Run: `bats tests/e2e/platform/wave3-grafana-otel.bats` → must FAIL (not installed).
- **GREEN** — Implement: values, manifests and Applications; push; wait. Run: `bats tests/e2e/platform/wave3-grafana-otel.bats` → must PASS.
- **REFACTOR** — Remove default values; tests stay green.

**Done when.**
- [ ] Grafana has the three datasources with fixed uids, all healthy.
- [ ] Collector runs; admin password comes from Key Vault.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** OTel collector chart mode values and exporter names (contrib distribution needed for some exporters); Grafana datasource health API path; Grafana chart sidecar keys.

#### TK-0925 — Install dolt (wave 3)

| Field | Value |
|---|---|
| Parent | ST-09-05-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0911 |
| Refs | K-20, R9 |
| Files | `runtime/apps/42-dolt.yaml`, `plugins/dolt/install/manifests/`, `tests/e2e/platform/wave3-dolt.bats` |

**Goal.** A Dolt SQL server runs in `opencp-system` with database `opencp_inventory`, credentials from Key Vault, for the Dolt `inventory-store` adapter (ST-11-02-01, ST-11-02-02).

**Context.** PRD 10.2. Dolt runs `dolt sql-server` (MySQL protocol). One replica with a persistent volume. Root and adapter user passwords are Key Vault secrets synced by ESO. Only `opencp-system` may reach it (NetworkPolicy). The adapter code is lane B (`plugins/dolt/adapters/`); this task is only the install.

**Steps.**
1. `plugins/dolt/install/manifests/`: StatefulSet (image `<pinned>` `# VERIFY`), Service, PVC template, ExternalSecret for credentials, init Job or startup config that creates `opencp_inventory` and the adapter user, NetworkPolicy.
2. Application `dolt`, sync-wave `3`; pin the image version.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave3-dolt.bats`. Cases: Application `dolt` Synced and Healthy; from a pod in `opencp-system`, a MySQL client connects as the adapter user and `SHOW DATABASES` lists `opencp_inventory`; `SELECT dolt_version()` (or the documented version query) returns a value; a connection from a pod in `default` is refused by the NetworkPolicy. Run: `bats tests/e2e/platform/wave3-dolt.bats` → must FAIL (not installed).
- **GREEN** — Implement: manifests and Application; push; wait. Run: `bats tests/e2e/platform/wave3-dolt.bats` → must PASS.
- **REFACTOR** — tidy; tests stay green.

**Done when.**
- [ ] Dolt reachable from `opencp-system` only, database `opencp_inventory` exists.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Dolt server image name and version, its config for users and databases, the version SQL function, and whether Cilium enforces the NetworkPolicy as expected.

### ST-09-05-02 — Network/security add-ons (traefik, dex, paralus, linkerd, falco, kubearmor, kubescape, external-dns) installed healthy

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | U |
| Tasks | TK-0926, TK-0927, TK-0928, TK-0929 |

**Story.** As the platform lead, I want ingress, identity, cluster access, a service mesh and runtime security tools installed by Argo CD #1, so that the v1 platform is complete and secured.

**Acceptance criteria.**
- Given wave 4, when Argo CD #1 syncs, then traefik, external-dns, dex, paralus, linkerd, falco, kubearmor and kubescape Applications are Synced and Healthy.
- Given each add-on, when its check script runs, then one functional probe per add-on passes.

#### TK-0926 — Install traefik and external-dns (wave 4)

| Field | Value |
|---|---|
| Parent | ST-09-05-02 |
| Milestone | M2 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-0909, TK-0905 |
| Refs | D-b |
| Files | `runtime/apps/50-traefik.yaml`, `runtime/apps/50-external-dns.yaml`, `plugins/traefik/install/values.yaml`, `plugins/external-dns/install/values.yaml`, `platform/terraform/dns.tf`, `tests/e2e/platform/wave4-ingress.bats` |

**Goal.** Traefik serves internal ingress on an internal Azure load balancer, and external-dns writes records for it into an Azure DNS zone.

**Context.** The cluster is private, so the Traefik Service uses the internal load balancer annotation (`service.beta.kubernetes.io/azure-load-balancer-internal: "true"`, `# VERIFY`). external-dns needs an Azure DNS zone (private or public, decide) and an Azure identity with DNS Zone Contributor on it. PRD 11.3 lists it: `id-opencp-dns` (named `id-opencp-dns-<env>`, D-ag), federated to `external-dns/external-dns`, scoped to the DNS zone(s) it manages; add it in `dns.tf`.

**Steps.**
1. `dns.tf`: DNS zone, identity `id-opencp-dns-<env>`, federated credential to `external-dns/external-dns`, role on the zone.
2. Traefik values `<pinned>`: internal LB, IngressClass `traefik`.
3. external-dns values `<pinned>`: provider Azure (or Azure private DNS), workload identity, domain filter, `txtOwnerId`.
4. Two Applications, sync-wave `4`; pin versions.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave4-ingress.bats`. Cases: Applications Synced and Healthy; Traefik Service has an internal IP; a test Ingress `opencp-e2e-whoami` in `opencp-e2e` answers through Traefik from an in-cluster curl; external-dns creates the record for the test host in the zone (`az network dns record-set` or private DNS list); deleting the Ingress removes the record. Run: `bats tests/e2e/platform/wave4-ingress.bats` → must FAIL (not installed).
- **GREEN** — Implement: Terraform, values and Applications; apply; push; wait. Run: `bats tests/e2e/platform/wave4-ingress.bats` → must PASS.
- **REFACTOR** — tidy; tests stay green.

**Done when.**
- [ ] Internal ingress works through Traefik; external-dns manages the test record.
- [ ] `id-opencp-dns-<env>` has DNS Zone Contributor on the zone only (PRD 11.3).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Internal load balancer annotation; external-dns Azure provider workload identity settings; private vs public zone choice.

#### TK-0927 — Install dex and paralus (wave 4)

| Field | Value |
|---|---|
| Parent | ST-09-05-02 |
| Milestone | M2 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-0926, TK-0911 |
| Refs | D-b, D-l |
| Files | `runtime/apps/51-dex.yaml`, `runtime/apps/51-paralus.yaml`, `plugins/dex/install/values.yaml`, `plugins/dex/install/manifests/github-connector-externalsecret.yaml`, `plugins/paralus/install/values.yaml`, `tests/e2e/platform/wave4-identity.bats` |

**Goal.** Dex authenticates users against GitHub (teams as groups, the `identity` port adapter in PRD 4.4), and Paralus provides audited cluster access.

**Context.** Dex's GitHub connector needs a GitHub OAuth App (or GitHub App) client id and secret, kept in Key Vault and synced by ESO. Paralus needs a database and an ingress host (Traefik from TK-0926); use what its chart provides by default unless decided otherwise. Both stay internal.

**Steps.**
1. Create the GitHub OAuth client in the org (lane U), store its id and secret in Key Vault.
2. Dex values `<pinned>`: GitHub connector with org and team mapping, client secret from the ExternalSecret.
3. Paralus values `<pinned>`: ingress via Traefik, database as decided.
4. Two Applications, sync-wave `4`; pin versions.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave4-identity.bats`. Cases: Applications Synced and Healthy; Dex `/.well-known/openid-configuration` returns the issuer; the connector Secret is owned by an ExternalSecret; Paralus UI or API health endpoint answers 200 through Traefik. Run: `bats tests/e2e/platform/wave4-identity.bats` → must FAIL (not installed).
- **GREEN** — Implement: values, manifests and Applications; push; wait. Run: `bats tests/e2e/platform/wave4-identity.bats` → must PASS.
- **REFACTOR** — tidy; tests stay green.

**Done when.**
- [ ] Dex serves OIDC discovery with the GitHub connector configured.
- [ ] Paralus is Healthy and reachable internally.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Paralus chart, its database needs and health endpoint; Dex chart values for the GitHub connector.

#### TK-0928 — Install linkerd (wave 4)

| Field | Value |
|---|---|
| Parent | ST-09-05-02 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0909 |
| Refs | D-b |
| Files | `runtime/apps/52-linkerd-crds.yaml`, `runtime/apps/52-linkerd-control-plane.yaml`, `plugins/linkerd/install/values.yaml`, `plugins/linkerd/install/manifests/trust-anchor.yaml`, `tests/e2e/platform/wave4-linkerd.bats` |

**Goal.** Linkerd's control plane runs with its trust anchor and issuer certificates managed by cert-manager.

**Context.** Linkerd needs a trust anchor and an identity issuer; cert-manager (TK-0909) issues them so nothing is stored by hand. Linkerd on top of the Cilium dataplane: check compatibility notes (`# VERIFY`). Do not inject openCP namespaces in v1 unless decided.

**Steps.**
1. `trust-anchor.yaml`: cert-manager Issuer and Certificates for the trust anchor and issuer (`# VERIFY` the documented pattern).
2. Values `<pinned>` for the CRDs and control-plane charts.
3. Two Applications, sync-wave `4` (CRDs first); pin versions.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave4-linkerd.bats`. Cases: Applications Synced and Healthy; `linkerd check` (run in a pod with the CLI, or the equivalent control-plane health checks) passes; a meshed test pod pair in `opencp-e2e` shows mTLS (`linkerd viz` not required; use the proxy's identity log line or `linkerd diagnostics`, `# VERIFY`). Run: `bats tests/e2e/platform/wave4-linkerd.bats` → must FAIL (not installed).
- **GREEN** — Implement: manifests, values and Applications; push; wait. Run: `bats tests/e2e/platform/wave4-linkerd.bats` → must PASS.
- **REFACTOR** — tidy; tests stay green.

**Done when.**
- [ ] Linkerd control plane Healthy; certificates come from cert-manager.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Linkerd chart names and the cert-manager trust anchor pattern on the pinned version; Linkerd with AKS Cilium dataplane.

#### TK-0929 — Install falco, kubearmor and kubescape (wave 4)

| Field | Value |
|---|---|
| Parent | ST-09-05-02 |
| Milestone | M2 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-0908 |
| Refs | D-b |
| Files | `runtime/apps/53-falco.yaml`, `runtime/apps/53-kubearmor.yaml`, `runtime/apps/53-kubescape.yaml`, `plugins/falco/install/values.yaml`, `plugins/kubearmor/install/values.yaml`, `plugins/kubescape/install/values.yaml`, `tests/e2e/platform/wave4-security.bats` |

**Goal.** Runtime threat detection (Falco), runtime enforcement (KubeArmor, audit mode first) and posture scanning (Kubescape) are installed and produce output.

**Context.** Falco on AKS uses an eBPF driver; pick the driver that works on the AKS node image (`# VERIFY`). KubeArmor starts in audit mode so it cannot break openCP pods. Kubescape runs its in-cluster operator and produces a scan result. Their output goes to their own logs (Loki picks them up once EP-12 is done).

**Steps.**
1. Values for each chart `<pinned>`: Falco driver, KubeArmor default posture audit, Kubescape operator with a scheduled scan.
2. Three Applications, sync-wave `4`; pin versions.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave4-security.bats`. Cases: three Applications Synced and Healthy; Falco DaemonSet ready on every node and a test trigger (for example `cat /etc/shadow` in a test pod) produces a Falco alert line; KubeArmor DaemonSet ready and reports audit mode; Kubescape produces at least one scan result object or report. Run: `bats tests/e2e/platform/wave4-security.bats` → must FAIL (not installed).
- **GREEN** — Implement: values and Applications; push; wait. Run: `bats tests/e2e/platform/wave4-security.bats` → must PASS.
- **REFACTOR** — tidy; tests stay green.

**Done when.**
- [ ] Falco alerts on a test trigger; KubeArmor in audit mode; Kubescape scan result present.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Falco driver choice on AKS; KubeArmor support on the AKS node OS; Kubescape operator result object kind.

### ST-09-05-03 — Ops add-ons (keda, longhorn, rustfs, descheduler, tekton, kyverno policies sync) installed healthy; the `opencp-ops-<env>` runner group for scheduled jobs (TK-0940, D-x)

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | U |
| Tasks | TK-0930, TK-0931, TK-0932, TK-0933, TK-0940 |

**Story.** As the platform lead, I want autoscaling, storage, object storage, rebalancing, the Tekton engine and Kyverno with openCP's admission policies installed by Argo CD #1, so that the v1 platform has every planned add-on.

**Acceptance criteria.**
- Given wave 4, when Argo CD #1 syncs, then keda, longhorn, rustfs, descheduler, tekton and kyverno (plus the policy sync Application) are Synced and Healthy.
- Given each add-on, when its check script runs, then one functional probe per add-on passes.

#### TK-0930 — Install keda and descheduler (wave 4)

| Field | Value |
|---|---|
| Parent | ST-09-05-03 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0908 |
| Refs | D-b |
| Files | `runtime/apps/54-keda.yaml`, `runtime/apps/54-descheduler.yaml`, `plugins/keda/install/values.yaml`, `plugins/descheduler/install/values.yaml`, `tests/e2e/platform/wave4-ops-scale.bats` |

**Goal.** KEDA (event-driven autoscaling) and the descheduler (rebalancing) run.

**Context.** AKS offers a managed KEDA add-on; v1 installs KEDA through Argo CD #1 to keep one install path (D-b). Do not enable both. The descheduler runs as a CronJob with conservative policies.

**Steps.**
1. Values `<pinned>` for both; descheduler as CronJob with a conservative policy.
2. Two Applications, sync-wave `4`; pin versions.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave4-ops-scale.bats`. Cases: Applications Synced and Healthy; a test `ScaledObject` with a cron trigger scales a test Deployment in `opencp-e2e` from 0 to 1 inside its window; the descheduler CronJob exists and its last Job succeeded (trigger one Job by hand). Run: `bats tests/e2e/platform/wave4-ops-scale.bats` → must FAIL (not installed).
- **GREEN** — Implement: values and Applications; push; wait. Run: `bats tests/e2e/platform/wave4-ops-scale.bats` → must PASS.
- **REFACTOR** — tidy; tests stay green.

**Done when.**
- [ ] KEDA scales a test workload; descheduler Job succeeds.
- [ ] The AKS managed KEDA add-on is off (checked with `az aks show`).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** KEDA cron scaler fields; descheduler chart run mode values.

#### TK-0931 — Install longhorn and rustfs (wave 4)

| Field | Value |
|---|---|
| Parent | ST-09-05-03 |
| Milestone | M2 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-0908 |
| Refs | D-b |
| Files | `runtime/apps/55-longhorn.yaml`, `runtime/apps/56-rustfs.yaml`, `plugins/longhorn/install/values.yaml`, `plugins/rustfs/install/manifests/`, `tests/e2e/platform/wave4-storage.bats` |

**Goal.** Longhorn provides a replicated StorageClass and RustFS provides an S3-compatible object store in the cluster.

**Context.** Longhorn needs node prerequisites (for example `open-iscsi`) that the AKS node image may not have (`# VERIFY`; a DaemonSet installer is the usual fix). Longhorn must not become the default StorageClass (AKS `managed-csi` stays default). RustFS root credentials come from Key Vault through ESO. RustFS runs after Longhorn so it can use either class (decide).

**Steps.**
1. Longhorn values `<pinned>`: not default class, replica count fit for the node count, prerequisite handling.
2. RustFS manifests (image `<pinned>`): StatefulSet or chart, Service, ExternalSecret for root credentials.
3. Two Applications (Longhorn wave `4`, RustFS after it); pin versions.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave4-storage.bats`. Cases: Applications Synced and Healthy; StorageClass `longhorn` exists and is not default; a test PVC with `longhorn` binds and a pod writes and reads a file; an S3 client in-cluster creates a bucket in RustFS, puts and gets an object. Run: `bats tests/e2e/platform/wave4-storage.bats` → must FAIL (not installed).
- **GREEN** — Implement: values, manifests and Applications; push; wait. Run: `bats tests/e2e/platform/wave4-storage.bats` → must PASS.
- **REFACTOR** — tidy; tests stay green.

**Done when.**
- [ ] Longhorn PVC works and is not the default class; RustFS S3 round trip works.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Longhorn prerequisites on the AKS node image; RustFS image, chart availability and credential settings.

#### TK-0932 — Install tekton (wave 4)

| Field | Value |
|---|---|
| Parent | ST-09-05-03 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0908 |
| Refs | D-b, D-f, R8 |
| Files | `runtime/apps/57-tekton.yaml`, `plugins/tekton/install/manifests/`, `tests/e2e/platform/wave4-tekton.bats` |

**Goal.** Tekton Pipelines runs so that the `tekton` target of the workflow compiler (ST-08-06-01) can be run in the cluster.

**Context.** `pipeline-engine` adapter `tekton` is a compiled target in M2 (PRD 4.4). No inbound webhooks (D-f), so Tekton Triggers and an EventListener are not installed in v1. Install from the pinned release manifest or the operator (decide; record).

**Steps.**
1. `plugins/tekton/install/manifests/`: the pinned Tekton Pipelines release (vendored file or remote URL by version, `# VERIFY`).
2. Application `tekton`, sync-wave `4`; pin the version.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave4-tekton.bats`. Cases: Application Synced and Healthy; `tekton-pipelines-controller` and webhook ready; a test `TaskRun` in `opencp-e2e` that runs `echo ok` succeeds; no EventListener CRD is installed. Run: `bats tests/e2e/platform/wave4-tekton.bats` → must FAIL (not installed).
- **GREEN** — Implement: manifests and Application; push; wait. Run: `bats tests/e2e/platform/wave4-tekton.bats` → must PASS.
- **REFACTOR** — tidy; tests stay green.

**Done when.**
- [ ] A test TaskRun succeeds; Triggers are not installed.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Tekton Pipelines release version and install method; `TaskRun` apiVersion.

#### TK-0933 — Install kyverno and the openCP policy sync Application (wave 4)

| Field | Value |
|---|---|
| Parent | ST-09-05-03 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0908, ST-03-02-01 |
| Refs | K-24, D-b |
| Files | `runtime/apps/58-kyverno.yaml`, `runtime/apps/59-kyverno-policies.yaml`, `plugins/kyverno/install/values.yaml`, `tests/e2e/platform/wave4-kyverno.bats` |

**Goal.** Kyverno runs, and an Argo CD #1 Application syncs openCP's admission policies (written offline by lane A in ST-03-02-01) into the cluster.

**Context.** PRD 3.4 lists kyverno in wave 4 (M2).4), so it is installed here. The policy files live where ST-03-02-01 put them (`plugins/kyverno/policies/` per lane A ownership, `# VERIFY`). The behaviour test (hand-applied XR rejected, rendered XR accepted) is ST-03-02-02; this task only proves Kyverno and the sync work. Start policies in `Audit` if ST-03-02-02 is not done yet, so nothing is blocked early.

**Steps.**
1. Kyverno values `<pinned>`: exclude `kube-system`, `argocd`, `crossplane-system` from webhooks where needed (`# VERIFY` safe defaults).
2. `58-kyverno.yaml` (Kyverno), `59-kyverno-policies.yaml` (policy sync from the openCP repo path, after Kyverno); pin version.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave4-kyverno.bats`. Cases: both Applications Synced and Healthy; Kyverno admission controller ready; every policy from the ST-03-02-01 path exists as a `ClusterPolicy` with `Ready` status; a `PolicyReport` exists for at least one namespace. Run: `bats tests/e2e/platform/wave4-kyverno.bats` → must FAIL (not installed).
- **GREEN** — Implement: values and Applications; push; wait. Run: `bats tests/e2e/platform/wave4-kyverno.bats` → must PASS.
- **REFACTOR** — tidy; tests stay green.

**Done when.**
- [ ] Kyverno Healthy; openCP policies synced and Ready.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Kyverno chart version and webhook exclusion values; policy path from ST-03-02-01; `ClusterPolicy` ready condition name.

#### TK-0940 — Add the `opencp-ops-<env>` runner group and scale set for scheduled jobs

| Field | Value |
|---|---|
| Parent | ST-09-05-03 |
| Milestone | M2 |
| Lane | U |
| Estimate | 1.5h |
| Depends on | TK-0915, ST-09-03-03, TK-0825 |
| Refs | D-x, D-ab, D-ag, BL-023 |
| Files | `platform/bootstrap/github-runner-group.sh`, `plugins/actions-runner-controller/install/manifests/externalsecrets.yaml`, `plugins/actions-runner-controller/install/values-ops.yaml`, `tests/e2e/platform/runner-group-ops.bats` |

**Goal.** A third org runner group and ARC scale set, `opencp-ops-<env>`, runs only openCP's scheduled jobs (drift check, TK-0712; re-render after a release or `custom/` change, TK-0717; release fetch, TK-1508), so the `opencp-bot` key never sits on PR or merge runners (Q-39).

**Context.** D-x: each runner group allows only a list of workflows on `main` of `bhhc-wc/opencp`. This group is limited to the repo `bhhc-wc/opencp` and allows exactly the drift workflow, the re-render workflow (`opencp-rerender.yml`, TK-0717) and the release-fetch workflow. Its pods mount, read-only, the `opencp-state-writer`, `opencp-reader` and `opencp-bot` keys: the Secrets `github-app-state-writer` and `github-app-reader` in `opencp-runners` already exist and stay owned by TK-0802; this task adds only the ExternalSecret `github-app-bot` in `opencp-runners` (from Key Vault secrets `github-app-opencp-bot-key` and `github-app-opencp-bot-id`, same `app-id` / `private-key.pem` shape). Names carry the environment (D-ag). Same runner tools image as the other scale sets (ST-08-03-01).

**Steps.**
1. Write the RED check first.
2. Extend `github-runner-group.sh` to create `opencp-ops-${OPENCP_ENV}` (demo `dev`, D-ag) with its repo list and allowed-workflow list.
3. Add only the ExternalSecret `github-app-bot` to `externalsecrets.yaml`, and the scale set values `values-ops.yaml` (label `opencp-ops-${OPENCP_ENV}`, `minRunners: 0`) mounting the existing Secrets `github-app-state-writer` and `github-app-reader` plus the new `github-app-bot`, all read-only.

**TDD.**
- **RED** — Write: `tests/e2e/platform/runner-group-ops.bats`. Cases: the runner group exists with `restricted_to_workflows: true` and exactly the expected workflow refs on `main`; its repo list is only `bhhc-wc/opencp`; the scale set is registered with label `opencp-ops-dev`; its pods mount `github-app-state-writer`, `github-app-reader` and `github-app-bot` and no `github-app-gates`; `github-app-bot` in `opencp-runners` is owned by an ExternalSecret, while `github-app-state-writer` and `github-app-reader` are still owned by the TK-0802 ExternalSecrets (no second owner); the `opencp-pr-<env>` and `opencp-merge-<env>` pods do not mount the `opencp-bot` key. Run: `bats tests/e2e/platform/runner-group-ops.bats` → must FAIL (group missing).
- **GREEN** — Implement steps 2 and 3; sync. Run: `bats tests/e2e/platform/runner-group-ops.bats` → must PASS.
- **REFACTOR** — One function in `github-runner-group.sh` creates all three groups from a small table.

**Done when.**
- [ ] `opencp-ops-<env>` exists, restricted to the scheduled workflows on `main`, limited to `bhhc-wc/opencp`.
- [ ] Key mounts match the table in the RED cases (no bot key on PR or merge runners).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The runner-group API field names for the allowed-workflow list on GitHub Enterprise Cloud (`selected_workflows`, `restricted_to_workflows`) `# VERIFY`.

### ST-09-05-04 — CAPI, CAPZ and ASO installed with their own workload identities, ready for the AKS Block

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | U |
| Tasks | TK-0938, TK-0939 |

**Story.** As the openCP lead, I want Cluster API, CAPZ and ASO installed by Argo CD #1, so that the AKS Block (ST-10-03-01) has the controllers it composes.

**Acceptance criteria.**
- Given wave 3, when Argo CD #1 syncs, then the CAPI core, CAPZ and ASO controllers are Healthy.
- Given their identities, when ASO creates a test resource group in the sandbox, then it succeeds, and the same identity cannot touch the platform resource group.

#### TK-0938 — Add CAPI core, CAPZ and ASO identities in Terraform

| Field | Value |
|---|---|
| Parent | ST-09-05-04 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | ST-09-01-01 |
| Refs | D-a, D-i, K-27 |
| Files | `platform/terraform/identities-capz.tf`, `tests/e2e/platform/capz-identities.sh` |

**Goal.** User-assigned identities for CAPZ and ASO exist with federated credentials for their Kubernetes service accounts and the least role assignments the AKS Block needs.

**Context.** PRD 11.3 lists "(CAPZ/ASO identities) per Chiru's pattern, written fresh". The teammate's POC uses `id-platform-aso` and `id-platform-capz`; use that only as reference (D-h). Scope them to the user sandbox subscription, not the platform resource group (D-i).

**Steps.**
1. Write the check script first.
2. Add the identities, federated credentials (`# VERIFY` service account names on the pinned chart versions) and role assignments.
3. `task platform:infra:plan` then `apply`.

**TDD.**
- **RED** — Write: `tests/e2e/platform/capz-identities.sh`. Cases: `az identity show` for `id-opencp-capz-<env>` and `id-opencp-aso-<env>` (D-ag); each has a federated credential for the expected `system:serviceaccount:<ns>:<sa>`; role assignments exist on the sandbox scope and none on the platform resource group. Run → must FAIL.
- **GREEN** — Implement: steps 2 and 3. Run → must PASS.
- **REFACTOR** — `terraform plan` shows no changes.

**Done when.**
- [ ] Both identities exist with federated credentials and sandbox-only roles.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** CAPZ and ASO controller service account names and namespaces on the pinned versions; the minimum roles AKS creation needs.

#### TK-0939 — Install CAPI core, CAPZ and ASO through Argo CD #1 (wave 3)

| Field | Value |
|---|---|
| Parent | ST-09-05-04 |
| Milestone | M2 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-0938, ST-09-03-01 |
| Refs | D-b, D-i, K-27, R6 |
| Files | `runtime/apps/50-capi.yaml`, `runtime/apps/51-capz.yaml`, `runtime/apps/52-aso.yaml`, `plugins/capi-capz-aso/install/`, `plugins/capi-capz-aso/plugin.yaml`, `tests/e2e/platform/wave3-capz.bats` |

**Goal.** The three controllers run in the control-plane cluster, managed by Argo CD #1, using the identities from TK-0938.

**Context.** cert-manager is wave 0 (TK-0909), which CAPI needs. Install with the cluster-api operator or the upstream manifests (`# VERIFY` and pin in `docs/decisions.md`); ASO only with the CRD groups the AKS Block needs (`containerservice`, `resources`, `managedidentity`; `# VERIFY`), so the cluster does not get hundreds of CRDs.

**Steps.**
1. Write the bats file first.
2. Write the three Applications (sync-wave `3`) and their install values under `plugins/capi-capz-aso/install/`.
3. Commit; wait for sync; create one ASO `ResourceGroup` in the sandbox as a smoke test, then delete it.

**TDD.**
- **RED** — Write: `tests/e2e/platform/wave3-capz.bats`. Cases: the three Applications Synced and Healthy; controller deployments ready in their namespaces; only the allowed ASO CRD groups are installed; the smoke ASO `ResourceGroup` reaches Ready and is deleted afterwards. Run → must FAIL.
- **GREEN** — Implement: steps 2 and 3. Run → must PASS.
- **REFACTOR** — Pin all versions in `docs/decisions.md`; tests stay green.

**Done when.**
- [ ] CAPI, CAPZ and ASO are Healthy under Argo CD #1.
- [ ] The ASO smoke resource group was created and removed.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Install method and versions for CAPI/CAPZ/ASO; ASO `crdPattern` value for the needed groups.

## FT-09-06 — Cost and cleanup

Everything tests create in Azure is tagged and removable with one command, and a budget alert warns before the bill surprises anyone (PRD 13.2).

### ST-09-06-01 — Tagging, budget alert, `task e2e:cleanup`; cleanup runs clean

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | U |
| Tasks | TK-0934, TK-0935 |

**Story.** As the platform lead, I want every test resource tagged, a budget alert, and one cleanup command, so that live runs never leave cost behind.

**Acceptance criteria.**
- Given the platform, when I list its resources, then each has tag `opencp=platform`; test resources carry `opencp-e2e=true`.
- Given a budget, when spend crosses a threshold, then the operator group gets an email.
- Given tagged test resources, when I run `task e2e:cleanup`, then they are deleted, and nothing without the tag is touched.

#### TK-0934 — Add tag checks and a budget alert in Terraform

| Field | Value |
|---|---|
| Parent | ST-09-06-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0905 |
| Refs | D-a |
| Files | `platform/terraform/budget.tf`, `platform/terraform/variables.tf`, `platform/terraform/envs/dev.tfvars`, `tests/e2e/platform/cost.bats` |

**Goal.** A monthly budget with alert thresholds exists for the subscription or resource scope openCP uses, and every platform resource is tagged.

**Context.** Platform resources carry `opencp=platform` (from TK-0902 locals); test resources carry `opencp-e2e=true` (PRD 13.2) and are the only ones `task e2e:cleanup` may delete. The budget amount and alert emails come from `dev.tfvars` (decide amount in `docs/decisions.md`).

**Steps.**
1. `budget.tf`: a consumption budget (`# VERIFY` resource type for subscription vs resource group scope) with thresholds 50, 80 and 100 percent, email to the operator group.
2. Variables `budget_amount`, `budget_emails`.
3. Plan and apply.

**TDD.**
- **RED** — Write: `tests/e2e/platform/cost.bats`. Cases: `az consumption budget list` (or `az rest` on the budgets API) shows budget `opencp-budget` with three notifications; every resource in the platform resource group has tag `opencp=platform` (`az resource list --query`). Run: `bats tests/e2e/platform/cost.bats` → must FAIL (no budget).
- **GREEN** — Implement: `budget.tf`; plan and apply. Run: `bats tests/e2e/platform/cost.bats` → must PASS.
- **REFACTOR** — Plan shows no changes; tests stay green.

**Done when.**
- [ ] Budget with three thresholds exists; all platform resources tagged.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `azurerm` budget resource for the chosen scope and its notification block; `az consumption budget` CLI support for listing notifications.

#### TK-0935 — Write `task e2e:cleanup` and prove it runs clean

| Field | Value |
|---|---|
| Parent | ST-09-06-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-0934, TK-0906 |
| Refs | K-25 |
| Files | `tests/e2e/cleanup.sh`, `tests/e2e/Taskfile.yml`, `tests/e2e/platform/cleanup.bats` |

**Goal.** `task e2e:cleanup` removes every test object in the cluster and every Azure resource group tagged `opencp-e2e=true`, and nothing else.

**Context.** Order matters: delete test XRs and Crossplane objects first (namespaces `src-e2e`, `opencp-e2e` and anything labelled `opencp-e2e=true`), wait for Crossplane to delete the Azure side, then delete any tagged Azure resource group still left (`az group list --tag opencp-e2e=true`). Otherwise Crossplane may recreate what `az` deleted. It must refuse to touch anything tagged `opencp=platform`. `--dry-run` prints the plan only.

**Steps.**
1. `cleanup.sh`: `--dry-run` flag; cluster phase via `kc.sh --script`; Azure phase via `az group delete --yes --no-wait` then wait; final check lists nothing left; exit 1 if something is left.
2. `tests/e2e/Taskfile.yml`: `cleanup` target (reached as `task e2e:cleanup` from the root Taskfile).

**TDD.**
- **RED** — Write: `tests/e2e/platform/cleanup.bats`. Cases: create `rg-opencp-e2e-cleanup-a` with tag `opencp-e2e=true` and `rg-opencp-keep-b` without it; `--dry-run` lists only `-a`; a real run deletes `-a` and leaves `-b` and the platform resource group; a ConfigMap labelled `opencp-e2e=true` in `opencp-e2e` is gone; a second run exits 0 with "nothing to clean". Run: `bats tests/e2e/platform/cleanup.bats` → must FAIL (`task e2e:cleanup` is the EP-00 stub, exit 2).
- **GREEN** — Implement: `cleanup.sh` and the target. Run: `bats tests/e2e/platform/cleanup.bats` → must PASS.
- **REFACTOR** — Teardown removes `rg-opencp-keep-b`; tests stay green.

**Done when.**
- [ ] `task e2e:cleanup` deletes only tagged and labelled test objects.
- [ ] It runs clean on an empty subscription (exit 0).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `az group list --tag` filter syntax; how long Crossplane takes to delete a ResourceGroup (set the wait timeout).

## FT-09-07 — Reminder-Tasks (inputs only you can bring)

Things only the lead can do or bring, tracked as tasks so they are never lost. Each also has a Reminder-Task ID (RT-xx) in `build-docs/questions-and-answers.md` section 4. Claude reminds the lead at the start of status and planning turns until each is Done.

### ST-09-07-01 — The demo inputs only you can bring are in place: Terraform repo results mapped to Layer 0 (RT-01), read access to Chiru's imports (RT-02), the sandbox subscription name and region (RT-03), the onboarding Entra group and its role assignment (RT-04)

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | U |
| Tasks | TK-0941, TK-0942, TK-0943, TK-0944 |

**Story.** As the openCP lead, I want every input only I can give to be a tracked task, so that no lane is blocked by something forgotten.

**Acceptance criteria.**
- Given the Terraform repo results, when the map is written, then each Layer 0 piece says `repo` or `new`, and TK-0901..TK-0905 match it.
- Given read access, when Claude runs the access check, then `bhhc-wc/plt-git-cue-imports` is readable and nothing is written there.
- Given the sandbox values, when the check runs, then the subscription exists and the region is valid, and both are in `build-docs/install-facts.md`.
- Given the onboarding group, when the check runs, then `grp-opencp-main-onboard` exists and holds `role-opencp-main-onboard` at `mg-opencp-main-onboard`.

#### TK-0941 — Bring the Terraform repo results and map them to Layer 0 (RT-01)

| Field | Value |
|---|---|
| Parent | ST-09-07-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 1h |
| Depends on | ST-00-01-01 |
| Refs | D-a, BL-015 |
| Files | `build-docs/install-facts.md`, `docs/layer0-map.md`, `tests/e2e/platform/layer0-map.bats` |

**Goal.** Your separate Terraform repo's test results are in, and each Layer 0 piece is marked "your repo builds it" or "write new", so TK-0901..TK-0905 become check-only where your repo already does the job (Q-25).

**Context.** You said (Turn 30) you are testing your other Terraform repo separately and will bring the results. Layer 0 pieces (PRD 3.1, ST-09-01-01): remote state storage; network + private AKS (Cilium, OIDC issuer, workload identity); Key Vault + ACR; identities + federated credentials. Claude reads your repo read-only. `docs/layer0-map.md` is product docs: it says only `repo` or `new` per piece and names no company repo; the repo location goes to `build-docs/install-facts.md`.

**Steps.**
1. Write the RED check first.
2. You bring the results and the repo location (path or URL).
3. Claude reads the repo (read-only), fills the map, and updates TK-0901..TK-0905 (GREEN = "run your CLI" where it builds the piece).

**TDD.**
- **RED** — Write: `tests/e2e/platform/layer0-map.bats`. Cases: `docs/layer0-map.md` exists; it has exactly the four pieces; each value is `repo` or `new`; `build-docs/install-facts.md` has a `terraform-repo` row when any value is `repo`; `docs/layer0-map.md` contains no `bhhc`. Run: `bats tests/e2e/platform/layer0-map.bats` → must FAIL (map missing).
- **GREEN** — Implement: write the map and the fact row from your results. Run: `bats tests/e2e/platform/layer0-map.bats` → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] The map is written and TK-0901..TK-0905 match it.
- [ ] Q-25 is marked Answered and BL-015 is closed.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none.

#### TK-0942 — Give Claude read access to `bhhc-wc/plt-git-cue-imports` (RT-02)

| Field | Value |
|---|---|
| Parent | ST-09-07-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 0.5h |
| Depends on | ST-00-01-01 |
| Refs | BL-001, R15 |
| Files | `tests/e2e/platform/imports-access.sh`, `build-docs/install-facts.md` |

**Goal.** Claude can read Chiru's imports repo, so the vendored copy for the demo (TK-1401, Q-27) can be made. Planned date for the copy: 2026-12-09.

**Context.** `gh` on this machine is not logged in (checked 2026-12-05). Two ways: you run `! gh auth login` in the Claude prompt, or you clone the repo on this machine and record its path in `build-docs/install-facts.md` (row `cue-imports-path`). Access is read-only; nothing is ever written to that repo.

**Steps.**
1. Write the RED check first.
2. You log in, or clone and record the path.
3. Run GREEN.

**TDD.**
- **RED** — Write: `tests/e2e/platform/imports-access.sh`. Cases: `gh api repos/bhhc-wc/plt-git-cue-imports --jq .full_name` prints the repo name, or the path in `cue-imports-path` is a git clone whose `origin` points at that repo. Run: `bash tests/e2e/platform/imports-access.sh` → must FAIL (not logged in, no path).
- **GREEN** — Implement: log in or clone. Run: `bash tests/e2e/platform/imports-access.sh` → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] The access check passes.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none.

#### TK-0943 — Record the team-order sandbox subscription name and the demo region (RT-03)

| Field | Value |
|---|---|
| Parent | ST-09-07-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 0.5h |
| Depends on | TK-0002 |
| Refs | D-ae, BL-013 |
| Files | `build-docs/install-facts.md`, `tests/e2e/platform/sandbox-values.bats` |

**Goal.** The separate sandbox subscription for team orders (Q-35, option A) and the demo region are known and recorded, so `id-opencp-users` can be scoped (TK-0904) and `Target/azure-sandbox-dev` filled (Q-38).

**Context.** You get the subscription through procurement. The region: one region for the demo, the same as the control-plane cluster (recommended). Values go only to `build-docs/install-facts.md` and later to `custom/` of `bhhc-wc/opencp`, never to the public repo.

**Steps.**
1. Write the RED check first.
2. You give the subscription name and region; Claude writes the rows `azure-user-scope`, `regions-allowed`, `region-default`.
3. Run GREEN.

**TDD.**
- **RED** — Write: `tests/e2e/platform/sandbox-values.bats`. Cases: the three rows have values (not `# VERIFY`); `az account show --subscription <azure-user-scope>` succeeds; `<region-default>` is in `az account list-locations --query [].name`; the sandbox subscription is not `control-plane-pestack`. Run: `bats tests/e2e/platform/sandbox-values.bats` → must FAIL (rows open).
- **GREEN** — Implement: fill the rows. Run: `bats tests/e2e/platform/sandbox-values.bats` → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] Subscription and region recorded and checked.
- [ ] Q-38 marked Answered.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none.

#### TK-0944 — Create the onboarding Entra group and assign the role at the Management Group (RT-04)

| Field | Value |
|---|---|
| Parent | ST-09-07-01 |
| Milestone | M1 |
| Lane | U |
| Estimate | 0.5h |
| Depends on | ST-00-01-01 |
| Refs | D-ae |
| Files | `tests/e2e/platform/onboarding-group.sh` |

**Goal.** The people and service principals who run the onboarding steps (Layer 0) are members of the Entra ID security group `grp-opencp-main-onboard`, which holds the custom role `role-opencp-main-onboard` at the Management Group `mg-opencp-main-onboard` (Q-36).

**Context.** You created the Management Group, the custom role and the subscription `control-plane-pestack` by hand. Still to do: the Entra group, its members, and the role assignment at the Management Group scope; confirm `control-plane-pestack` sits inside that Management Group. The group also needs the right to give `id-opencp-users` its role on the sandbox subscription (TK-0904 VERIFY).

**Steps.**
1. Write the RED check first.
2. You create the group (by hand or through your Terraform repo), add members, assign the role.
3. Run GREEN.

**TDD.**
- **RED** — Write: `tests/e2e/platform/onboarding-group.sh`. Cases: `az ad group show -g grp-opencp-main-onboard` succeeds; `az role assignment list --assignee <group-object-id> --scope /providers/Microsoft.Management/managementGroups/mg-opencp-main-onboard` lists `role-opencp-main-onboard`; `az account management-group subscription show` confirms `control-plane-pestack` is in that Management Group; the group has at least one member. Run: `bash tests/e2e/platform/onboarding-group.sh` → must FAIL (group missing).
- **GREEN** — Implement: create, assign. Run: `bash tests/e2e/platform/onboarding-group.sh` → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] Group, members and role assignment exist; the subscription is in the Management Group.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The exact `az account management-group subscription show` arguments on the installed `az` version `# VERIFY`.

### ST-09-07-02 — The `block` approver team `bhhc-wc/opencp-platform-admins` exists with at least 2 members (RT-05)

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | U |
| Tasks | TK-0945 |

**Story.** As the openCP lead, I want a real approver team, so that `block` deletions (prod clusters) can be approved and the v1 end-to-end test can prove it.

**Acceptance criteria.**
- Given the team, when the check runs, then it exists in `bhhc-wc` with at least 2 members and `Actor/platform-admins` points at it.

#### TK-0945 — Create the GitHub team `bhhc-wc/opencp-platform-admins` (RT-05)

| Field | Value |
|---|---|
| Parent | ST-09-07-02 |
| Milestone | M2 |
| Lane | U |
| Estimate | 0.5h |
| Depends on | ST-08-01-01 |
| Refs | D-ai, K-19 |
| Files | `tests/e2e/platform/approver-team.sh`, `build-docs/install-facts.md` |

**Goal.** The GitHub team behind `Actor/platform-admins` exists with at least 2 members, so `block` approvals work (D-ai, Q-29).

**Context.** Created through the git-governance repo. The team name lives only in `custom/` of `bhhc-wc/opencp` (Actor `platform-admins`, `identity.group`) and in `build-docs/install-facts.md` (row `approver-team`). The v1 end-to-end test (TK-1716) approves a `block` deletion with a second member.

**Steps.**
1. Write the RED check first.
2. You create the team and add at least 2 members.
3. Run GREEN.

**TDD.**
- **RED** — Write: `tests/e2e/platform/approver-team.sh`. Cases: `gh api orgs/bhhc-wc/teams/opencp-platform-admins` succeeds; its members list has at least 2 entries. Run: `bash tests/e2e/platform/approver-team.sh` → must FAIL (team missing).
- **GREEN** — Implement: create the team. Run: `bash tests/e2e/platform/approver-team.sh` → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] Team exists with at least 2 members; the fact row is filled.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none.
