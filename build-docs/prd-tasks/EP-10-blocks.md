# EP-10 — Blocks and Compositions

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Deliver the real Blocks that turn a final manifest into real things: TeamSpace (Kubernetes objects through provider-kubernetes) and ResourceGroup (Azure) for the demo, then AKS and Postgres for v1, with deletion modes in the Compositions. Lane A writes each plugin, Block and Composition offline and proves it with `crossplane render` golden tests and typed `cue vet` checks against the tool imports. Lane U then proves each Block live by applying the generated XRD and the Composition and hand-applying a rendered final manifest.
**Lanes.** A, U   **Milestones.** M1, M2   **Task range.** TK-1001..TK-1099
**Exit criteria (M1).**
- `plugins/kubernetes-tenancy/` and `plugins/azure-resource-group/` exist with `plugin.yaml`, `block.yaml`, a `function-go-templating` Composition and passing `crossplane render` golden tests.
- Every composed resource of both demo Blocks passes `cue vet` against the imported tool definitions (or the fallback copy).
- On the control-plane cluster, a hand-applied rendered `TeamSpace` builds Namespace, ResourceQuota, LimitRange and RoleBinding, and a hand-applied rendered `ResourceGroup` builds a tagged Azure resource group; deleting each XR removes the real thing.
**Exit criteria (M2).**
- `plugins/azure-aks/` and `plugins/azure-postgres/` exist with render goldens; a `K8sCluster` builds a private AKS cluster and a `Database` builds a reachable Postgres flexible server live.
- Every Composition honours `spec.resolved.deletion`; `orphan` is proven live on the dev Target.

```
 final manifest (XR in src-<source>)          Block (lane A)                         live proof (lane U)
 +-------------------------------+     +-----------------------------------+     +--------------------------+
 | TeamSpace / ResourceGroup /   |---->| composition.yaml                  |---->| kubectl apply XRD + Comp |
 | K8sCluster / Database         |     |  function-go-templating (D-v)     |     | kubectl apply golden XR  |
 | spec.resolved.{region,env,    |     | tests: crossplane render golden   |     | check script: real thing |
 |   block,deletion}             |     |        cue vet vs imports (7.2)   |     |   exists, delete removes |
 +-------------------------------+     +-----------------------------------+     +--------------------------+
```

## FT-10-01 — TeamSpace Block

The `kubernetes-tenancy` plugin with Block `k8s-namespace`: a Composition that creates a team Namespace, ResourceQuota, LimitRange and RoleBinding through provider-kubernetes `Object`s, proven offline by render goldens and live on the cluster.

### ST-10-01-01 — Plugin `kubernetes-tenancy`, Block `k8s-namespace`, Composition (provider-kubernetes Objects); `crossplane render` golden

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | A |
| Tasks | TK-1001, TK-1002, TK-1003 |

**Story.** As a platform engineer, I want a TeamSpace Block whose Composition is proven by golden render tests, so that a merged TeamSpace Request builds exactly the objects we expect.

**Acceptance criteria.**
- Given `plugins/kubernetes-tenancy/plugin.yaml` and `blocks/k8s-namespace/block.yaml`, when they are checked against the kernel `#Plugin` and `#Block` schemas, then they pass.
- Given the golden TeamSpace final manifest, when `crossplane render` runs the Composition offline, then the output matches the committed golden file byte for byte.
- Given `access: view` or `access: admin`, or custom quota values, when rendered, then the RoleBinding and ResourceQuota change accordingly and match their goldens.

#### TK-1001 — Write `plugin.yaml` and `block.yaml` for `kubernetes-tenancy`

| Field | Value |
|---|---|
| Parent | ST-10-01-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | ST-01-02-02, ST-01-02-03, ST-02-01-01, ST-00-03-01 |
| Refs | K-07, K-10, K-22, K-27, D-s, R6 |
| Files | `plugins/kubernetes-tenancy/plugin.yaml`, `plugins/kubernetes-tenancy/blocks/k8s-namespace/block.yaml`, `plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/manifest.bats` |

**Goal.** The `kubernetes-tenancy` plugin and its `k8s-namespace` Block exist as valid catalog objects that the render's Block choice (PRD 4.5) can pick.

**Context.** `plugin.yaml` is a `kind: Plugin` (PRD 7.3 is the model). `block.yaml` is a `kind: Block` with `implements: Capability/teamspace` (D-ad; matches `metadata.name` in `capabilities/tenancy/teamspace/capability.yaml` from ST-02-01-01), `supports: {targetType: [cluster]}`, `provisioner: crossplane`, `deletion: {default: delete}`, `source: ./composition/`. `mapping` is added later by TK-1023. `requiresCue` stays out until TK-1023. Build against the kernel schemas in `kernel/schema/` and the `cue vet` flags recorded by spike A (ST-00-03-01), not against lane B's `catalog:build`.

**Steps.**
1. Write `manifest.bats` (RED below).
2. Write `plugin.yaml`: `metadata: {name: kubernetes-tenancy, version: 0.1.0, owner: Actor/opencp-core}`, `spec.lifecycle: experimental`, `requiresKernel: ">=0.1 <1.0"`, `dependsOn` naming the Crossplane and provider-kubernetes install plugins (use the plugin names lane U uses under `plugins/*/install/`), `provides.blocks: [{name: k8s-namespace, implements: Capability/teamspace}]`, `permissions: {namespaces: ["src-*"], apiGroups: [tenancy.opencp.dev]}`.
3. Write `block.yaml` with the fields in Context.
4. Make sure `task test` picks up the bats file (discovery rules from ST-00-02-02).

**TDD.**
- **RED** — Write: `plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/manifest.bats`. Cases: (1) `plugin.yaml` vets as `#Plugin`; (2) `block.yaml` vets as `#Block`; (3) `block.yaml` `spec.implements` equals `Capability/` + the TeamSpace capability's `metadata.name`; (4) `spec.supports.targetType` contains `cluster`; (5) `spec.provisioner` is `crossplane`; (6) the plugin's `provides.blocks[].name` contains `k8s-namespace`. Run: `bats plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/manifest.bats` → must FAIL (files do not exist).
- **GREEN** — Implement: the two YAML files. Run: `bats plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/manifest.bats` → must PASS.
- **REFACTOR** — Sort keys the same way as the PRD examples; tests stay green.

**Done when.**
- [ ] Both files exist and vet against the kernel schemas.
- [ ] `task test` runs `manifest.bats` and it passes.
- [ ] `task lint:layers` passes.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `cue vet` flags for checking one YAML file against a definition (spike A answer in `docs/decisions.md`). Plugin names of the Crossplane and provider-kubernetes install plugins (ask lane U / EP-09).

#### TK-1002 — Compose Namespace, ResourceQuota and LimitRange with a render golden

| Field | Value |
|---|---|
| Parent | ST-10-01-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 3h |
| Depends on | TK-1001, ST-00-03-02, ST-00-04-02 |
| Refs | D-v, D-i, D-w, K-17, K-27, K-28, R6 |
| Files | `plugins/kubernetes-tenancy/blocks/k8s-namespace/composition/composition.yaml`, `plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/functions.yaml`, `plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/xr/`, `plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/golden/`, `plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/render.bats` |

**Goal.** A Composition for the `TeamSpace` XR that emits three provider-kubernetes `Object`s (Namespace, ResourceQuota, LimitRange), proven by an offline `crossplane render` golden.

**Context.** Compositions use `function-go-templating` in `mode: Pipeline` (D-v). The XR is the final manifest: `apiVersion: tenancy.opencp.dev/v1alpha1`, `kind: TeamSpace`, namespaced in `src-<source>` (D-w). Each composed resource is a provider-kubernetes `Object` whose `spec.forProvider.manifest` holds the real object, with `providerConfigRef` name `pc-k8s-users` (PRD 3.3). Names: Namespace = XR `metadata.name`; ResourceQuota `<name>-quota` (matches the Entity example in PRD 10.1); LimitRange `<name>-limits`. ResourceQuota `spec.hard`: `requests.cpu` and `limits.cpu` = `spec.quota.cpu`, `requests.memory` and `limits.memory` = `spec.quota.memory`, `pods` = `spec.quota.pods`. A quota on cpu/memory forces every pod to set requests, so the LimitRange gives container defaults; the default values are a Block choice (propose `defaultRequest` cpu `100m` / memory `128Mi`, `default` cpu `500m` / memory `512Mi`) and are written in a comment at the top of the template. Namespace labels: `spec.labels` (if any) plus `opencp.dev/teamspace: <name>`. The Composition `metadata.name` must equal the default Composition name the XRD generator writes (K-28, `docs/interfaces.md`). The `crossplane render` command form, and what it needs to run offline (Docker, a pre-pulled function image, or a Development runtime annotation), is the spike G answer from ST-00-03-02. The XR input is the golden TeamSpace final manifest from the ST-00-04-02 fixtures; the test reads it from there (one source), and `tests/xr/` holds only variants.

**Steps.**
1. Write `tests/functions.yaml` (a `Function` object for `function-go-templating`, pinned to the version lane U installs in ST-09-03-02).
2. Write `render.bats` and the expected golden `tests/golden/default.yaml` by hand from the rules in Context (RED).
3. Write `composition.yaml`: `compositeTypeRef` to `tenancy.opencp.dev/v1alpha1` `TeamSpace`, one pipeline step `compose-teamspace` with an inline template emitting the three `Object`s, each with the `gotemplating.fn.crossplane.io/composition-resource-name` annotation.
4. Normalise render output in the test (sort documents by kind and name, `yq -P 'sort_keys(..)'`) so the comparison is stable.

**TDD.**
- **RED** — Write: `plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/render.bats`, `tests/golden/default.yaml`, `tests/xr/custom-quota.yaml` + `tests/golden/custom-quota.yaml`. Cases: (1) golden fixture XR renders to `golden/default.yaml` (defaults `cpu "4"`, `memory 8Gi`, `pods 20`); (2) custom quota values flow into `spec.hard`; (3) every `Object` uses `providerConfigRef.name: pc-k8s-users`; (4) rendering twice gives identical bytes. Run: `bats plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/render.bats` → must FAIL (no `composition.yaml`).
- **GREEN** — Implement: `composition.yaml`. Run: `bats plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/render.bats` → must PASS.
- **REFACTOR** — Move repeated `Object` wrapper text into one `define` helper in the template; goldens unchanged.

**Done when.**
- [ ] `crossplane render` of the golden XR matches `golden/default.yaml` byte for byte after normalisation.
- [ ] Custom-quota variant matches its golden.
- [ ] The test runs with no cluster and no network beyond what the spike G answer allows (written in the test header).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `crossplane render` command form and offline needs (spike G). provider-kubernetes `Object` apiVersion for a namespaced XR on Crossplane v2 (`kubernetes.crossplane.io/v1alpha2` vs a namespaced `kubernetes.m.crossplane.io` group) # VERIFY. Whether `providerConfigRef` needs `kind: ProviderConfig` or `kind: ClusterProviderConfig` for `pc-k8s-users` (match what ST-09-03-02 created) # VERIFY. Default Composition name is `opencp-k8s-namespace` (D-ad); confirm the XRD generator (ST-04-02-02) writes the same.

#### TK-1003 — Compose the RoleBinding, readiness and status outputs

| Field | Value |
|---|---|
| Parent | ST-10-01-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2.5h |
| Depends on | TK-1002 |
| Refs | D-v, K-03, K-17, R6 |
| Files | `plugins/kubernetes-tenancy/blocks/k8s-namespace/composition/composition.yaml`, `plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/xr/`, `plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/observed/`, `plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/golden/`, `plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/render.bats` |

**Goal.** The Composition also binds the team's group to the ClusterRole named by `spec.access`, marks the XR Ready when all four Objects are Ready, and writes the outputs `namespace` and `quotaName` to the XR status.

**Context.** RoleBinding `<name>-team` in the team namespace: `roleRef` ClusterRole `spec.access` (`edit`, `view` or `admin`, the built-in ClusterRoles), subject `kind: Group` with the team group. The group is `spec.resolved.owner.group` (PRD 6.5): the render fills it from the `identity.group` of the Actor in `spec.team`. Readiness: use the `gotemplating.fn.crossplane.io/ready` annotation driven by the observed Object's `Ready` condition (same idea as a `ready` helper). Status: outputs are machine-written (K-03); emit the composite's status through function-go-templating's way of updating the XR.

**Steps.**
1. Add golden cases (RED).
2. Add the RoleBinding `Object`, the ready annotation on all four, and the XR status block.
3. Add `tests/observed/all-ready.yaml` (observed resources with `Ready=True`) so render can show the XR status and readiness.

**TDD.**
- **RED** — Write: new cases in `render.bats` with `tests/xr/access-view.yaml`, `tests/xr/access-admin.yaml`, `tests/xr/with-labels.yaml`, `tests/observed/all-ready.yaml` and matching goldens. Cases: (1) default renders a RoleBinding to ClusterRole `edit` for the team group; (2) `access: view` → `view`; (3) `access: admin` → `admin`; (4) `spec.labels` appear on the Namespace; (5) with observed all-ready input the XR status has `namespace: <name>` and `quotaName: <name>-quota`; (6) without observed input no composed resource is marked ready. Run: `bats plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/render.bats` → must FAIL (no RoleBinding, no status).
- **GREEN** — Implement: the template changes. Run: `bats plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/render.bats` → must PASS.
- **REFACTOR** — Keep one `ready` helper; goldens from TK-1002 change only by the added RoleBinding (review the diff).

**Done when.**
- [ ] Four `Object`s are composed and all goldens match.
- [ ] XR status shows `namespace` and `quotaName` when observed resources are Ready.
- [ ] The RoleBinding subject is `spec.resolved.owner.group`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** How `function-go-templating` writes XR status (emitting an object with the XR's apiVersion/kind) # VERIFY. `crossplane render` flag for observed resources # VERIFY (spike G). Whether `bind` rights are needed on the provider-kubernetes service account to create a RoleBinding to `admin` (PRD 3.3 VERIFY; lane U answers in ST-09-04-01).

### ST-10-01-02 — XRD + Composition live; a hand-applied rendered TeamSpace builds namespace, quota, limit range, rolebinding; delete removes them

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | U |
| Tasks | TK-1004, TK-1005 |

**Story.** As the openCP lead, I want to see the TeamSpace Block work on the real cluster before any automation, so that the live demo only has one new thing to fail at.

**Acceptance criteria.**
- Given the generated TeamSpace XRD and the Composition applied to the control plane, when a rendered TeamSpace is applied by hand in `src-<source>`, then the XR becomes Ready and the Namespace, ResourceQuota, LimitRange and RoleBinding exist.
- Given that XR, when it is deleted, then all four objects are gone.

#### TK-1004 — Prove the TeamSpace Block live with a check script

| Field | Value |
|---|---|
| Parent | ST-10-01-02 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1003, ST-04-02-02, ST-09-03-02, ST-09-04-01, ST-09-01-02 |
| Refs | D-i, D-w, K-17, K-27, K-28, R6 |
| Files | `tests/e2e/block-teamspace.sh` |

**Goal.** A check script that fails before the TeamSpace XRD and Composition are on the cluster, and passes after a hand-applied rendered TeamSpace builds all four objects.

**Context.** The XRD comes from `_generated/xrd/` (ST-04-02-02); the Composition from `plugins/kubernetes-tenancy/blocks/k8s-namespace/composition/composition.yaml`; the XR is the golden final manifest used in TK-1002. Use a test name such as `team-payments-e2e-block` and the namespace `src-<source>` of the sample Source. The cluster is private: run `kubectl` the way ST-09-01-02 documents (direct through a jump host, or `az aks command invoke`). Provider-kubernetes RBAC and `pc-k8s-users` come from ST-09-04-01. This is a hand apply on purpose; GitOps delivery of XRDs and Compositions is checked in EP-17.

**Steps.**
1. Write `tests/e2e/block-teamspace.sh` (`set -euo pipefail`; each check prints `PASS`/`FAIL <reason>`; exit 1 on the first failure).
2. Run it (RED).
3. `kubectl apply` the XRD; wait for `Established`. `kubectl apply` the Composition. `kubectl apply` the golden XR.
4. Run it again (GREEN).

**TDD.**
- **RED** — Write: `tests/e2e/block-teamspace.sh`. Cases: (1) XRD `teamspaces.tenancy.opencp.dev` is `Established`; (2) the default Composition exists; (3) XR `<name>` in `src-<source>` has `Ready=True` within 5 minutes; (4) Namespace `<name>` exists with label `opencp.dev/teamspace`; (5) ResourceQuota `<name>-quota` has the golden `spec.hard`; (6) LimitRange `<name>-limits` exists; (7) RoleBinding `<name>-team` binds the team group to ClusterRole `edit`; (8) XR status has `namespace` and `quotaName`. Run: `bash tests/e2e/block-teamspace.sh` → must FAIL (case 1: XRD not on the cluster).
- **GREEN** — Implement: apply XRD, Composition and the golden XR by hand. Run: `bash tests/e2e/block-teamspace.sh` → must PASS.
- **REFACTOR** — Pull the wait/poll helper into a function in the script; reused in TK-1005.

**Done when.**
- [ ] `bash tests/e2e/block-teamspace.sh` passes against the live cluster.
- [ ] Any fix needed in the Composition is raised to lane A as a PR (not edited by lane U).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The XRD plural name and condition names on the pinned Crossplane version # VERIFY. Whether a hand-applied XR needs labels the generated XRD/Composition selection expects (K-28) # VERIFY.

#### TK-1005 — Prove that deleting the TeamSpace XR removes everything

| Field | Value |
|---|---|
| Parent | ST-10-01-02 |
| Milestone | M1 |
| Lane | U |
| Estimate | 1.5h |
| Depends on | TK-1004 |
| Refs | K-19, R5, R6 |
| Files | `tests/e2e/block-teamspace-delete.sh` |

**Goal.** Deleting the TeamSpace XR (deletion mode `delete`, the M1 default) removes the four Objects and the real Namespace, ResourceQuota, LimitRange and RoleBinding.

**Context.** In M1 every final manifest has `spec.resolved.deletion: delete` (PRD 8.6). Namespace deletion can take time while finalizers run; poll up to 5 minutes. This is what Argo CD #2 pruning will trigger in EP-17.

**Steps.**
1. Write `tests/e2e/block-teamspace-delete.sh`.
2. Run it while the XR from TK-1004 still exists (RED).
3. `kubectl delete` the XR.
4. Run it again (GREEN).

**TDD.**
- **RED** — Write: `tests/e2e/block-teamspace-delete.sh`. Cases: (1) XR `<name>` is absent; (2) no `Object` with the XR's composition labels remains; (3) Namespace `<name>` is absent (poll 5 minutes); (4) the RoleBinding and quota went with it. Run: `bash tests/e2e/block-teamspace-delete.sh` → must FAIL (XR from TK-1004 still exists).
- **GREEN** — Implement: delete the XR. Run: `bash tests/e2e/block-teamspace-delete.sh` → must PASS.
- **REFACTOR** — Share the poll helper with `block-teamspace.sh` (source a small `tests/e2e/lib-block.sh` only if both scripts need it; keep it in `tests/e2e/`).

**Done when.**
- [ ] After delete, nothing from the XR remains on the cluster.
- [ ] Re-running `block-teamspace.sh` then `block-teamspace-delete.sh` passes twice in a row.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The label Crossplane v2 puts on composed resources to find them by XR # VERIFY.

## FT-10-02 — ResourceGroup Block

The `azure-resource-group` plugin with Block `azure-resource-group`: a Composition that creates an Upbound namespaced Azure resource group (and an optional delete lock), proven by render goldens and live in Azure.

### ST-10-02-01 — Plugin `azure-resource-group`, Block `azure-resource-group`, Composition (Upbound namespaced ResourceGroup, optional lock); render golden

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | A |
| Tasks | TK-1006, TK-1007, TK-1008 |

**Story.** As a platform engineer, I want a ResourceGroup Block whose Composition is proven by golden render tests, so that a merged ResourceGroup Request builds the right Azure resource group with the right name, region and tags.

**Acceptance criteria.**
- Given `plugin.yaml` and `block.yaml`, when checked against `#Plugin` and `#Block`, then they pass.
- Given the golden ResourceGroup final manifest, when rendered offline, then a ResourceGroup named `rg-<name>-<env>` in `spec.resolved.region` with `spec.tags` and `providerConfigRef` `pc-azure-users` is emitted and matches the golden.
- Given `lock: true`, when rendered, then a `ManagementLock` is also emitted; given `lock: false`, then none is.

#### TK-1006 — Write `plugin.yaml` and `block.yaml` for `azure-resource-group`

| Field | Value |
|---|---|
| Parent | ST-10-02-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | ST-01-02-02, ST-01-02-03, ST-02-02-01, ST-00-03-01 |
| Refs | K-07, K-10, K-22, K-27, D-s, R6 |
| Files | `plugins/azure-resource-group/plugin.yaml`, `plugins/azure-resource-group/blocks/azure-resource-group/block.yaml`, `plugins/azure-resource-group/blocks/azure-resource-group/tests/manifest.bats` |

**Goal.** The `azure-resource-group` plugin and its `azure-resource-group` Block exist as valid catalog objects.

**Context.** PRD 7.3 shows this exact `plugin.yaml` (keep `requiresCue` out until TK-1024). `block.yaml`: `implements: Capability/resourcegroup` (confirm against `capabilities/cloud/resourcegroup/capability.yaml`), `supports: {cloud: [azure]}`, `provisioner: crossplane`, `deletion: {default: delete}`, `source: ./composition/`.

**Steps.**
1. Write `manifest.bats` (RED).
2. Write `plugin.yaml` (PRD 7.3; `permissions: {namespaces: ["src-*"], apiGroups: [cloud.opencp.dev]}`; `dependsOn` the Crossplane and Azure provider install plugins).
3. Write `block.yaml`.

**TDD.**
- **RED** — Write: `plugins/azure-resource-group/blocks/azure-resource-group/tests/manifest.bats`. Cases: (1) `plugin.yaml` vets as `#Plugin`; (2) `block.yaml` vets as `#Block`; (3) `implements` matches the capability name; (4) `supports.cloud` contains `azure`; (5) `provisioner` is `crossplane`; (6) plugin `provides.blocks` lists `azure-resource-group`. Run: `bats plugins/azure-resource-group/blocks/azure-resource-group/tests/manifest.bats` → must FAIL (files missing).
- **GREEN** — Implement: both files. Run: `bats plugins/azure-resource-group/blocks/azure-resource-group/tests/manifest.bats` → must PASS.
- **REFACTOR** — Same key order as TK-1001.

**Done when.**
- [ ] Both files vet; `task test` runs the bats file green.
- [ ] `task lint:layers` passes.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Plugin name of the Azure provider family install plugin (EP-09).

#### TK-1007 — Compose the namespaced Azure ResourceGroup with a render golden

| Field | Value |
|---|---|
| Parent | ST-10-02-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2.5h |
| Depends on | TK-1006, ST-00-03-02, ST-00-04-02 |
| Refs | D-v, D-i, D-w, K-17, K-27, K-28, R6 |
| Files | `plugins/azure-resource-group/blocks/azure-resource-group/composition/composition.yaml`, `plugins/azure-resource-group/blocks/azure-resource-group/tests/functions.yaml`, `plugins/azure-resource-group/blocks/azure-resource-group/tests/xr/`, `plugins/azure-resource-group/blocks/azure-resource-group/tests/golden/`, `plugins/azure-resource-group/blocks/azure-resource-group/tests/render.bats` |

**Goal.** A Composition for the `ResourceGroup` XR (`cloud.opencp.dev/v1alpha1`) that emits one Upbound namespaced Azure `ResourceGroup`, proven by a render golden.

**Context.** The managed resource comes from the namespaced Upbound Azure family (`azure.m.upbound.io`, PRD 3.4 and 6.2). The teammate's POC known issue KI-24 shows how easy it is to mix up `azure.upbound.io` (cluster-scoped) and `azure.m.upbound.io` (namespaced): use only the `.m.` form, and prove the exact apiVersion/kind on the pinned provider (spike answer in ST-00-03-02, or `kubectl explain` on the cluster) before writing the golden. Azure name: `rg-<metadata.name>-<spec.resolved.env>` (set through the external-name annotation, not by changing the object name). `location` = `spec.resolved.region`. `tags` = `spec.tags` copied as-is (the e2e Requests add `opencp-e2e: "true"` there; PRD 13.2). `providerConfigRef` name `pc-azure-users`. Azure resource group names allow up to 90 characters, so a 63-character `#Name` plus `rg-` and `-<env>` fits; add a golden case for the longest name. Readiness from the observed `Ready` condition; XR status outputs `id` (observed `status.atProvider.id`), `name`, `location`.

**Steps.**
1. Write `tests/functions.yaml`, `render.bats` and goldens (RED).
2. Write `composition.yaml` with one pipeline step `compose-resource-group`.
3. Add `tests/observed/rg-ready.yaml` to check outputs.

**TDD.**
- **RED** — Write: `plugins/azure-resource-group/blocks/azure-resource-group/tests/render.bats` plus goldens. Cases: (1) golden fixture XR renders one ResourceGroup with external name `rg-<name>-<env>`, `location` = resolved region, all `spec.tags`; (2) extra tags (beyond the three required) pass through; (3) a 63-character name gives an external name of at most 90 characters; (4) `providerConfigRef.name` is `pc-azure-users`; (5) apiVersion group ends in `.azure.m.upbound.io` or equals `azure.m.upbound.io` (never `azure.upbound.io`); (6) with `tests/observed/rg-ready.yaml` the XR status has `id`, `name`, `location`; (7) render twice = same bytes. Run: `bats plugins/azure-resource-group/blocks/azure-resource-group/tests/render.bats` → must FAIL (no Composition).
- **GREEN** — Implement: `composition.yaml`. Run: `bats plugins/azure-resource-group/blocks/azure-resource-group/tests/render.bats` → must PASS.
- **REFACTOR** — Reuse the TeamSpace render test layout (same normalisation); goldens unchanged.

**Done when.**
- [ ] All render cases pass offline.
- [ ] The apiVersion/kind used is written in `docs/decisions.md` with the command that proved it (via a lane S/U note if lane A cannot run it).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Exact apiVersion/kind of the namespaced ResourceGroup on the pinned provider version (PRD 6.2 VERIFY; KI-24) # VERIFY. External-name annotation behaviour for the RG name on Upbound namespaced resources # VERIFY. `providerConfigRef` kind (`ProviderConfig` vs `ClusterProviderConfig`) for `pc-azure-users` # VERIFY.

#### TK-1008 — Add the optional ManagementLock and lock goldens

| Field | Value |
|---|---|
| Parent | ST-10-02-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-1007 |
| Refs | D-v, K-19, R6 |
| Files | `plugins/azure-resource-group/blocks/azure-resource-group/composition/composition.yaml`, `plugins/azure-resource-group/blocks/azure-resource-group/tests/xr/`, `plugins/azure-resource-group/blocks/azure-resource-group/tests/golden/`, `plugins/azure-resource-group/blocks/azure-resource-group/tests/render.bats` |

**Goal.** When `spec.lock: true`, the Composition also emits a `CanNotDelete` `ManagementLock` scoped to the resource group; when false, it emits none.

**Context.** The lock lives in the namespaced Azure authorization group (`authorization.azure.m.upbound.io`, again the `.m.` form per KI-24). Its scope is the resource group's Azure id, taken from the observed ResourceGroup (`status.atProvider.id`), so the lock is only emitted once that id is observed; a render without observed input must not emit the lock. Name `<name>-lock`, same `providerConfigRef`. A lock blocks deletion of the group, so delete ordering matters: the live behaviour is proven in TK-1010; if the RG delete fails while the lock exists, the fix (for example a Crossplane `Usage`) is a follow-up raised to the backlog, not guessed here.

**Steps.**
1. Add `tests/xr/lock-true.yaml`, `tests/observed/rg-ready.yaml` reuse, goldens (RED).
2. Add the conditional lock block to the template.

**TDD.**
- **RED** — Write: new cases in `render.bats`. Cases: (1) `lock: false` (default) → no ManagementLock; (2) `lock: true` without observed RG → no ManagementLock yet; (3) `lock: true` with observed RG id → one ManagementLock, `lockLevel` CanNotDelete, scope = observed id; (4) the lock uses the `.m.` API group. Run: `bats plugins/azure-resource-group/blocks/azure-resource-group/tests/render.bats` → must FAIL (no lock emitted).
- **GREEN** — Implement: the conditional lock. Run: `bats plugins/azure-resource-group/blocks/azure-resource-group/tests/render.bats` → must PASS.
- **REFACTOR** — Keep the scope lookup in one template variable; earlier goldens unchanged.

**Done when.**
- [ ] Lock goldens pass for all three cases.
- [ ] Earlier goldens are byte-identical.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** apiVersion/kind and field names of `ManagementLock` (`lockLevel`, `scope`) on the pinned provider # VERIFY. Whether delete with an active lock needs ordering (`Usage`) # VERIFY (answered live in TK-1010).

### ST-10-02-02 — Live: a hand-applied rendered ResourceGroup creates the Azure RG with tags; delete removes it

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | U |
| Tasks | TK-1009, TK-1010 |

**Story.** As the openCP lead, I want to see the ResourceGroup Block create and delete a real Azure resource group, so that the demo's second Request is already proven.

**Acceptance criteria.**
- Given the XRD and Composition applied, when a rendered ResourceGroup is applied by hand, then `az group show` finds `rg-<name>-<env>` in the resolved region with the requested tags.
- Given that XR, when deleted, then `az group exists` returns `false`.

#### TK-1009 — Prove the ResourceGroup Block creates a real Azure RG

| Field | Value |
|---|---|
| Parent | ST-10-02-02 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1008, ST-04-02-02, ST-09-03-02, ST-09-04-01, ST-09-06-01 |
| Refs | D-i, D-w, K-27, K-28, R6 |
| Files | `tests/e2e/block-resourcegroup.sh` |

**Goal.** A check script that fails before the ResourceGroup Block is live and passes after a hand-applied rendered ResourceGroup creates a tagged Azure resource group in the right region.

**Context.** Use a test name like `e2e-rg-block` and include tag `opencp-e2e: "true"` in the XR's `spec.tags` so `task e2e:cleanup` (ST-09-06-01) can remove leftovers. `pc-azure-users` uses identity `id-opencp-users` scoped to the user sandbox (PRD 3.3, 11.3). `az` must be logged in to the sandbox subscription.

**Steps.**
1. Write `tests/e2e/block-resourcegroup.sh`.
2. Run it (RED).
3. Apply the ResourceGroup XRD, the Composition and the rendered XR (lock false).
4. Run it again (GREEN).

**TDD.**
- **RED** — Write: `tests/e2e/block-resourcegroup.sh`. Cases: (1) XRD for `cloud.opencp.dev` ResourceGroup is `Established`; (2) XR Ready within 10 minutes; (3) `az group show -n rg-<name>-<env>` succeeds; (4) its `location` equals the XR's `spec.resolved.region`; (5) tags `applicationname`, `businessowner`, `environment`, `opencp-e2e` match; (6) XR status `id` equals the Azure id. Run: `bash tests/e2e/block-resourcegroup.sh` → must FAIL (case 1).
- **GREEN** — Implement: apply XRD, Composition, XR. Run: `bash tests/e2e/block-resourcegroup.sh` → must PASS.
- **REFACTOR** — Reuse the poll helper from TK-1005.

**Done when.**
- [ ] The script passes against the live cluster and sandbox subscription.
- [ ] Any Composition fix goes to lane A as a PR.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Time Azure needs to report the RG Ready through the provider (set the poll timeout from the real run) # VERIFY.

#### TK-1010 — Prove ResourceGroup delete, with and without a lock

| Field | Value |
|---|---|
| Parent | ST-10-02-02 |
| Milestone | M1 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1009 |
| Refs | K-19, R5, R6 |
| Files | `tests/e2e/block-resourcegroup-delete.sh` |

**Goal.** Deleting the ResourceGroup XR removes the Azure group; a group created with `lock: true` is also removed cleanly (or the needed fix is recorded).

**Context.** M1 deletion mode is `delete`. The lock case answers the TK-1008 VERIFY about delete ordering. Run the lock case with a second test name so the plain case stays simple.

**Steps.**
1. Write `tests/e2e/block-resourcegroup-delete.sh` taking the XR name as an argument.
2. Run it while the TK-1009 XR exists (RED); delete the XR; run again (GREEN).
3. Apply a `lock: true` variant; check `az lock list -g rg-<name>-<env>` shows the lock; delete the XR; run the script for it.
4. If the lock case fails, record the failure in `tracker.md`, raise a backlog item and hand it to lane A; ResourceGroup without lock must still pass.

**TDD.**
- **RED** — Write: `tests/e2e/block-resourcegroup-delete.sh`. Cases: (1) XR absent; (2) `az group exists -n rg-<name>-<env>` prints `false` (poll 15 minutes); (3) no ManagementLock managed resource left in `src-<source>`. Run: `bash tests/e2e/block-resourcegroup-delete.sh e2e-rg-block` → must FAIL (group still exists).
- **GREEN** — Implement: delete the XR (plain, then lock variant). Run: `bash tests/e2e/block-resourcegroup-delete.sh e2e-rg-block` and `... e2e-rg-lock` → must PASS.
- **REFACTOR** — Fold the lock check into the create script as an optional flag if it reads cleaner.

**Done when.**
- [ ] Plain delete passes.
- [ ] Lock delete passes, or the failure and its backlog ID are recorded and lane A has the follow-up.
- [ ] `task e2e:cleanup` finds no `opencp-e2e=true` leftovers.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether Crossplane deletes the lock before the group, or the group delete retries until the lock is gone # VERIFY.

## FT-10-03 — AKS Block

The `azure-aks` plugin with Block `azure-aks`: a Composition written fresh (using the teammate's POC shape only as reference) that builds a private AKS cluster from a `K8sCluster` final manifest.

### ST-10-03-01 — Plugin `azure-aks`, Block `azure-aks`, Composition written fresh (Chiru's shape as reference); render golden

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | A |
| Tasks | TK-1011, TK-1012, TK-1013, TK-1014 |

**Story.** As a platform engineer, I want an AKS Block that maps the tool-free `K8sCluster` contract onto Azure, so that teams can order a private cluster with only `version`, `size`, `ha` and `private`.

**Acceptance criteria.**
- Given the golden `K8sCluster` final manifest, when rendered, then network, identity, the AKS control plane and node pools are emitted and match the goldens.
- Given a 63-character name, when rendered, then every derived Azure name fits its Azure limit (no 13-character rule on the Request).
- Given the size table, when searched, then node counts and VM sizes are written in exactly one file.

#### TK-1011 — Write `plugin.yaml` and `block.yaml` for `azure-aks`

| Field | Value |
|---|---|
| Parent | ST-10-03-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | ST-02-03-01, ST-02-03-02 |
| Refs | K-07, K-10, K-22, K-27, R6 |
| Files | `plugins/azure-aks/plugin.yaml`, `plugins/azure-aks/blocks/azure-aks/block.yaml`, `plugins/azure-aks/blocks/azure-aks/tests/manifest.bats` |

**Goal.** The `azure-aks` plugin and `azure-aks` Block exist and vet.

**Context.** `block.yaml`: `implements: Capability/k8scluster`, `supports: {cloud: [azure]}`, `provisioner: crossplane`, `deletion: {default: delete}`, `source: ./composition/`. Bucket B values (Target or Block defaults) and bucket C (`extensions`) come from `docs/k8s-cluster-field-map.md` (ST-02-03-01). `dependsOn` lists Crossplane, the Azure provider family, provider-kubernetes, and the CAPI/CAPZ/ASO install (PRD 4.4 `capi-capz-aso` provisioner).

**Steps.**
1. Write `manifest.bats` (RED).
2. Write `plugin.yaml` and `block.yaml`.

**TDD.**
- **RED** — Write: `plugins/azure-aks/blocks/azure-aks/tests/manifest.bats`. Cases: plugin vets `#Plugin`; block vets `#Block`; `implements` matches the K8sCluster capability; `supports.cloud` has `azure`; `provides.blocks` lists `azure-aks`. Run: `bats plugins/azure-aks/blocks/azure-aks/tests/manifest.bats` → must FAIL (files missing).
- **GREEN** — Implement: both files. Run: `bats plugins/azure-aks/blocks/azure-aks/tests/manifest.bats` → must PASS.
- **REFACTOR** — Match the key order of the M1 plugins.

**Done when.**
- [ ] Both files vet and `task test` is green.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Name of the CAPI/CAPZ/ASO install plugin; PRD 3.4 installs CAPI + CAPZ + ASO in wave 3 (ST-09-05-04), so ask lane U for the plugin name.

#### TK-1012 — Compose resource group, network and identity for AKS

| Field | Value |
|---|---|
| Parent | ST-10-03-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 3h |
| Depends on | TK-1011, ST-00-03-02 |
| Refs | D-v, D-i, K-17, K-27, R6 |
| Files | `plugins/azure-aks/blocks/azure-aks/composition/composition.yaml`, `plugins/azure-aks/blocks/azure-aks/tests/functions.yaml`, `plugins/azure-aks/blocks/azure-aks/tests/xr/`, `plugins/azure-aks/blocks/azure-aks/tests/golden/`, `plugins/azure-aks/blocks/azure-aks/tests/render.bats` |

**Goal.** Stage 1 of the AKS Composition: the cluster's own resource group, VNet, node subnet and user-assigned identity, all from the namespaced Upbound Azure family with `pc-azure-users`.

**Context.** Written fresh. The POC (`chirus-poc/platform/crossplane/`) is a reference for shape only: one go-templating step, stages gated on observed values, ready helper. Do not copy its inputs. Inputs here: `spec.version`, `spec.size`, `spec.ha`, `spec.private`, `spec.resolved.region`, `spec.resolved.env`, `spec.resolved.deletion`, and Block/Target defaults from the field map. A `K8sCluster` lands in its own group `rg-<name>-<env>-aks`, created by this Block (PRD 6.5, Q-18, confirmed), so it never collides with a `ResourceGroup` Request of the same name. Names: VNet `<name>-vnet`, subnet `<name>-nodes`, identity `<name>-id`. Use only `.m.` API groups (KI-24). Address ranges are Block defaults (field map bucket B), never Request fields.

**Steps.**
1. Write the stage 1 goldens and `render.bats` (RED).
2. Write `composition.yaml` with step `compose-aks` and the stage 1 resources.

**TDD.**
- **RED** — Write: `plugins/azure-aks/blocks/azure-aks/tests/render.bats`, `tests/golden/stage1.yaml`. Cases: (1) golden XR emits ResourceGroup `rg-<name>-<env>-aks`, VirtualNetwork, Subnet, UserAssignedIdentity; (2) all use `location` = resolved region and `pc-azure-users`; (3) all API groups are `.m.` forms; (4) render twice = same bytes. Run: `bats plugins/azure-aks/blocks/azure-aks/tests/render.bats` → must FAIL (no Composition).
- **GREEN** — Implement: stage 1 template. Run: `bats plugins/azure-aks/blocks/azure-aks/tests/render.bats` → must PASS.
- **REFACTOR** — Name helpers in one `define`; goldens unchanged.

**Done when.**
- [ ] Stage 1 goldens pass offline.
- [ ] The resource group is `rg-<name>-<env>-aks` (PRD 6.5).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** apiVersion/kind of namespaced VirtualNetwork, Subnet, UserAssignedIdentity, ResourceGroup on the pinned provider # VERIFY.

#### TK-1013 — Compose the private AKS control plane, node pools and outputs

| Field | Value |
|---|---|
| Parent | ST-10-03-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 3h |
| Depends on | TK-1012 |
| Refs | D-v, K-17, K-27, R6 |
| Files | `plugins/azure-aks/blocks/azure-aks/composition/composition.yaml`, `plugins/azure-aks/blocks/azure-aks/tests/observed/`, `plugins/azure-aks/blocks/azure-aks/tests/golden/`, `plugins/azure-aks/blocks/azure-aks/tests/render.bats` |

**Goal.** Stage 2: the AKS cluster (ASO/CAPZ objects wrapped in provider-kubernetes `Object`s, per PRD 6.3) gated on the observed subnet id, a system pool and one user pool sized by the size table, and XR outputs `apiEndpoint` and `kubeconfigSecretRef`.

**Context.** The size table (`small`/`medium`/`large` → VM size, min and max node count) lives once, at the top of the template, as a dict; nothing else in the repo may repeat those numbers (the POC's KI-03 had bounds in four places). `ha: true` means zones 1,2,3 and the higher system-pool minimum; `ha` with `small` is already rejected by `rules.cue` (PRD 6.3), so the Composition does not re-check it. `private` maps to the API server private-cluster setting. Pool names are fixed (`system`, `user1`) because AKS pool names are short. The kubeconfig Secret is written by ASO/CAPZ; `kubeconfigSecretRef` is its name in the XR namespace. The control plane is only emitted once the subnet id is observed.

**Steps.**
1. Add `tests/observed/subnet-ready.yaml`, `tests/observed/cluster-ready.yaml` and goldens (RED).
2. Add the size table, the control-plane `Object`s, the pool `Object`s and the status block.

**TDD.**
- **RED** — Write: new cases in `render.bats`. Cases: (1) without observed subnet id, no control plane is emitted; (2) with it, the control plane `Object` is emitted with the requested `version` and private setting; (3) `small`/`medium`/`large` each give their VM size and counts (three goldens); (4) `ha: true` adds zones; (5) with `cluster-ready.yaml` the XR status has `apiEndpoint` and `kubeconfigSecretRef`. Run: `bats plugins/azure-aks/blocks/azure-aks/tests/render.bats` → must FAIL.
- **GREEN** — Implement: stage 2. Run: `bats plugins/azure-aks/blocks/azure-aks/tests/render.bats` → must PASS.
- **REFACTOR** — One `pool` helper for both pools; stage 1 goldens unchanged.

**Done when.**
- [ ] All stage 2 goldens pass.
- [ ] The size table appears in exactly one file.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** CAPZ/ASO kinds and apiVersions for the managed control plane and pools on the versions lane U installs # VERIFY. Where ASO/CAPZ writes the kubeconfig Secret and its name # VERIFY. Whether the wrapped ASO objects need the `serviceoperator.azure.com/reconcile-policy` annotation # VERIFY.

#### TK-1014 — Add name-limit and single-source size tests for AKS

| Field | Value |
|---|---|
| Parent | ST-10-03-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-1013 |
| Refs | K-05, K-06, R6 |
| Files | `plugins/azure-aks/blocks/azure-aks/composition/composition.yaml`, `plugins/azure-aks/blocks/azure-aks/tests/limits.bats`, `plugins/azure-aks/blocks/azure-aks/tests/xr/long-name.yaml`, `plugins/azure-aks/blocks/azure-aks/tests/golden/long-name.yaml` |

**Goal.** A 63-character `K8sCluster` name renders valid Azure names everywhere, and a test fails if the size numbers are copied anywhere else.

**Context.** The POC limited cluster names to 13 characters because derived names fed short Azure names, and its examples broke that rule (KI-02). Here the Request keeps `#Name` (63). Any derived name that would pass its Azure limit is shortened in the Composition as `<prefix of name>-<first 6 hex of sha256(name)>` so it stays unique and stable. The limits table used by the test (resource kind → max length and allowed characters) is test data, written with a source link per row.

**Steps.**
1. Write `limits.bats` and the long-name golden (RED).
2. Add a `shortName` helper to the template and use it where a limit could be exceeded.
3. Add the "one source" case: grep the size-table VM sizes and counts across `plugins/azure-aks/` and `capabilities/compute/`; exactly one file may match.

**TDD.**
- **RED** — Write: `plugins/azure-aks/blocks/azure-aks/tests/limits.bats`. Cases: (1) render `long-name.yaml` (63 chars); every emitted Azure name is within its limit; (2) two different long names that share a prefix give different short names; (3) same name renders the same short name twice; (4) size-table numbers appear in exactly one file. Run: `bats plugins/azure-aks/blocks/azure-aks/tests/limits.bats` → must FAIL (case 1: some derived name too long).
- **GREEN** — Implement: `shortName` helper. Run: `bats plugins/azure-aks/blocks/azure-aks/tests/limits.bats` → must PASS.
- **REFACTOR** — Use `shortName` for every derived name for consistency only if goldens stay readable; review golden diffs.

**Done when.**
- [ ] Long-name golden passes and all names are within limits.
- [ ] The single-source size check passes.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether `function-go-templating` exposes Sprig's `sha256sum` and `trunc` # VERIFY. Azure name limits per resource kind (cite Microsoft docs in the test data) # VERIFY.

### ST-10-03-02 — Live: a `K8sCluster` builds a private AKS cluster; delete removes it

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | U |
| Tasks | TK-1015, TK-1016 |

**Story.** As the openCP lead, I want a rendered `K8sCluster` to build a real private AKS cluster and to remove it on delete, so that v1 can offer clusters through the catalog.

**Acceptance criteria.**
- Given the XRD and Composition applied, when a rendered `K8sCluster` is applied by hand, then `az aks show` reports a private cluster in `Succeeded` state and the XR is Ready with outputs.
- Given that XR, when deleted, then the cluster and its resource group are gone.

#### TK-1015 — Prove a `K8sCluster` builds a private AKS cluster

| Field | Value |
|---|---|
| Parent | ST-10-03-02 |
| Milestone | M2 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-1014, ST-04-02-02, ST-09-03-02, ST-09-04-01, ST-09-06-01, ST-09-05-04 |
| Refs | D-i, K-27, R6 |
| Files | `tests/e2e/block-aks.sh` |

**Goal.** A check script that fails before the AKS Block is live and passes after a hand-applied rendered `K8sCluster` (size `small`, `ha: false`) builds a private AKS cluster.

**Context.** Cloud wait: AKS takes many minutes; start TK-1020 while it waits. CAPI/CAPZ/ASO must be installed and healthy with their identities (PRD 11.3 "CAPZ/ASO identities"); PRD 3.4 installs CAPI + CAPZ + ASO in wave 3 (ST-09-05-04), so that story must be Done first. Tag via the Block or the XR so `task e2e:cleanup` can find leftovers.

**Steps.**
1. Write `tests/e2e/block-aks.sh` (RED).
2. Apply the K8sCluster XRD, the Composition and the rendered XR.
3. Run again (GREEN).

**TDD.**
- **RED** — Write: `tests/e2e/block-aks.sh`. Cases: (1) XRD Established; (2) XR Ready within 40 minutes; (3) `az aks show` on the derived name returns `provisioningState` `Succeeded`; (4) private cluster setting is on; (5) Kubernetes version equals `spec.version`; (6) system and user pools exist with the size-table counts; (7) XR status `apiEndpoint` set and the `kubeconfigSecretRef` Secret exists in `src-<source>`. Run: `bash tests/e2e/block-aks.sh` → must FAIL (case 1).
- **GREEN** — Implement: apply XRD, Composition, XR. Run: `bash tests/e2e/block-aks.sh` → must PASS.
- **REFACTOR** — Reuse the poll helper; make the timeout an env var.

**Done when.**
- [ ] The script passes against the sandbox subscription.
- [ ] Composition fixes go to lane A as PRs.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `az aks show` field names for private cluster and pool counts # VERIFY.

#### TK-1016 — Prove deleting the `K8sCluster` removes the cluster

| Field | Value |
|---|---|
| Parent | ST-10-03-02 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1015 |
| Refs | K-19, R5, R6 |
| Files | `tests/e2e/block-aks-delete.sh` |

**Goal.** Deleting the `K8sCluster` XR (mode `delete`) removes the AKS cluster, network, identity and the `rg-<name>-<env>-aks` group.

**Context.** Wrapped ASO objects may have their own delete behaviour; this run shows whether `delete` really reaches Azure.

**Steps.**
1. Write `tests/e2e/block-aks-delete.sh`; run it while the cluster exists (RED).
2. Delete the XR; run again (GREEN).

**TDD.**
- **RED** — Write: `tests/e2e/block-aks-delete.sh`. Cases: (1) XR absent; (2) `az aks show` fails (not found) within 30 minutes; (3) `az group exists -n rg-<name>-<env>-aks` is `false`; (4) no wrapped ASO/CAPI objects left in `src-<source>`. Run: `bash tests/e2e/block-aks-delete.sh` → must FAIL (cluster exists).
- **GREEN** — Implement: delete the XR. Run: `bash tests/e2e/block-aks-delete.sh` → must PASS.
- **REFACTOR** — none beyond shared helpers.

**Done when.**
- [ ] Nothing of the cluster remains in Azure or in the namespace.
- [ ] `task e2e:cleanup` finds no leftovers.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** ASO delete behaviour of wrapped objects when the provider-kubernetes `Object` is deleted # VERIFY.

## FT-10-04 — Postgres Block

The `azure-postgres` plugin with Block `azure-postgres-flexible`: a Composition that builds an Azure Database for PostgreSQL flexible server and publishes `host`, `port` and a secret reference.

### ST-10-04-01 — Plugin `azure-postgres`, Block `azure-postgres-flexible`; render golden; outputs host/port/secretRef

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | A |
| Tasks | TK-1017, TK-1018, TK-1019 |

**Story.** As a platform engineer, I want a Postgres Block for the `Database` contract, so that teams can order a database without naming a tool, and adding it needs no kernel change.

**Acceptance criteria.**
- Given the golden `Database` final manifest, when rendered, then a flexible server sized by the Block's size table is emitted and matches the golden.
- Given observed ready resources, when rendered, then the XR status has `host`, `port` and `secretRef`, and no secret value appears in any composed resource.

#### TK-1017 — Write `plugin.yaml` and `block.yaml` for `azure-postgres`

| Field | Value |
|---|---|
| Parent | ST-10-04-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 1h |
| Depends on | ST-02-04-01 |
| Refs | K-07, K-10, K-22, K-27, R6 |
| Files | `plugins/azure-postgres/plugin.yaml`, `plugins/azure-postgres/blocks/azure-postgres-flexible/block.yaml`, `plugins/azure-postgres/blocks/azure-postgres-flexible/tests/manifest.bats` |

**Goal.** The `azure-postgres` plugin and `azure-postgres-flexible` Block exist and vet.

**Context.** `implements: Capability/database`, `supports: {cloud: [azure]}`, `provisioner: crossplane`, `deletion: {default: delete}` (Policy `stateful-prod-orphans` makes prod stricter, ST-03-01-02), `source: ./composition/`. Nothing under `kernel/` changes (PRD 6.4 proof rule).

**Steps.**
1. Write `manifest.bats` (RED).
2. Write both files.

**TDD.**
- **RED** — Write: `plugins/azure-postgres/blocks/azure-postgres-flexible/tests/manifest.bats`. Cases: plugin vets; block vets; `implements` matches the Database capability; `supports.cloud` has `azure`; `provides.blocks` lists `azure-postgres-flexible`; `git diff --name-only main -- kernel/` is empty. Run: `bats plugins/azure-postgres/blocks/azure-postgres-flexible/tests/manifest.bats` → must FAIL (files missing).
- **GREEN** — Implement: both files. Run: same command → must PASS.
- **REFACTOR** — Same key order as other plugins.

**Done when.**
- [ ] Both files vet and `task test` is green.
- [ ] No file under `kernel/` changed in the PR.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1018 — Compose the flexible server, its secret and outputs

| Field | Value |
|---|---|
| Parent | ST-10-04-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 3h |
| Depends on | TK-1017, ST-00-03-02 |
| Refs | D-v, D-m, K-17, K-27, R6 |
| Files | `plugins/azure-postgres/blocks/azure-postgres-flexible/composition/composition.yaml`, `plugins/azure-postgres/blocks/azure-postgres-flexible/tests/functions.yaml`, `plugins/azure-postgres/blocks/azure-postgres-flexible/tests/xr/`, `plugins/azure-postgres/blocks/azure-postgres-flexible/tests/observed/`, `plugins/azure-postgres/blocks/azure-postgres-flexible/tests/golden/`, `plugins/azure-postgres/blocks/azure-postgres-flexible/tests/render.bats` |

**Goal.** A Composition for `Database` (`data.opencp.dev/v1alpha1`) that emits the resource group, the flexible server and the Secret plumbing, with outputs `host`, `port`, `secretRef`.

**Context.** Use the namespaced Upbound Azure PostgreSQL group (`.m.` form, KI-24). The Block creates its own group `rg-<name>-<env>-pg` (PRD 6.5, Q-18, confirmed). `engine` is always `postgres`; `version` maps to the server version; `size` maps through a size table (SKU, storage) defined once in the template; `ha: true` turns on zone-redundant high availability. The admin password must never be a literal in the template or in git (PRD 11.2; the render's secret scan must stay green): the server reads it from a Secret reference, and the connection details (host, port, user, password) land in a Secret in the XR namespace whose name becomes `secretRef`. How that Secret is produced (provider connection secret, an ESO generator, or a composed Secret) depends on Crossplane v2 behaviour and must be proven first. Network: decide public-with-firewall vs private access with lane U and record it; the golden reflects the decision.

**Steps.**
1. Resolve the VERIFY items; write the decision into the task's PR description and ask lane S to copy it into `docs/decisions.md`.
2. Write goldens and `render.bats` (RED).
3. Write `composition.yaml` with step `compose-postgres`.

**TDD.**
- **RED** — Write: `plugins/azure-postgres/blocks/azure-postgres-flexible/tests/render.bats` and goldens. Cases: (1) golden XR emits RG `rg-<name>-<env>-pg` and the flexible server with resolved region, `version` "16", small SKU; (2) `medium`/`large` change the SKU; (3) `ha: true` enables HA; (4) the password is only a Secret reference (no literal); (5) with `tests/observed/server-ready.yaml` the XR status has `host`, `port`, `secretRef`; (6) render twice = same bytes. Run: `bats plugins/azure-postgres/blocks/azure-postgres-flexible/tests/render.bats` → must FAIL (no Composition).
- **GREEN** — Implement: `composition.yaml`. Run: same command → must PASS.
- **REFACTOR** — One size-table dict; goldens unchanged.

**Done when.**
- [ ] All goldens pass offline.
- [ ] The secret and network decisions are written down.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** apiVersion/kind of the namespaced FlexibleServer and its field names (version, SKU, storage, HA, password secret ref) # VERIFY. How Crossplane v2 namespaced managed resources publish connection details (`writeConnectionSecretToRef` or another mechanism) # VERIFY. Whether an ESO password generator is installed and allowed # VERIFY.

#### TK-1019 — Add secret-safety and size-table single-source tests for Postgres

| Field | Value |
|---|---|
| Parent | ST-10-04-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | TK-1018 |
| Refs | K-05, K-16, R6 |
| Files | `plugins/azure-postgres/blocks/azure-postgres-flexible/tests/safety.bats` |

**Goal.** Tests prove that no rendered resource contains a secret-looking value, and that the size table is written in exactly one file.

**Context.** The render's secret scan (ST-07-02-01) runs on final manifests, not on composed resources; this test guards the Composition side. Use a simple pattern set (password-like keys with literal values, base64 blobs over a length) and keep the patterns in the test file.

**Steps.**
1. Write `safety.bats` with a known-bad fixture string to prove the scan is not vacuous (RED on that fixture).
2. Run it on all render outputs.

**TDD.**
- **RED** — Write: `plugins/azure-postgres/blocks/azure-postgres-flexible/tests/safety.bats`. Cases: (1) a fixture document with `password: hunter2` is flagged; (2) every golden render output is clean; (3) SKU/storage numbers appear in exactly one file under `plugins/azure-postgres/` and `capabilities/data/`. Run: `bats plugins/azure-postgres/blocks/azure-postgres-flexible/tests/safety.bats` → must FAIL (scan helper not written yet, case 1).
- **GREEN** — Implement: the scan helper inside the bats file. Run: same command → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] The scan flags the bad fixture and passes on all goldens.
- [ ] Single-source check passes.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

### ST-10-04-02 — Live: a `Database` creates a reachable server; secret reference resolves

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | U |
| Tasks | TK-1020 |

**Story.** As the openCP lead, I want a rendered `Database` to create a real Postgres server that a pod can reach with the referenced secret, so that v1's data capability is real.

**Acceptance criteria.**
- Given the XRD and Composition applied, when a rendered `Database` is applied by hand, then the server is Ready, a pod using the referenced Secret connects, and deleting the XR removes it.

#### TK-1020 — Prove a `Database` builds a reachable Postgres server

| Field | Value |
|---|---|
| Parent | ST-10-04-02 |
| Milestone | M2 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-1019, ST-04-02-02, ST-09-03-02, ST-09-04-01, ST-09-06-01 |
| Refs | D-i, D-m, R6 |
| Files | `tests/e2e/block-database.sh` |

**Goal.** A check script that fails before the Postgres Block is live and passes after a hand-applied rendered `Database` creates a server reachable with the referenced Secret; then the XR is deleted and cleanup is checked.

**Context.** Cloud wait (server creation takes a while). Reachability is tested from inside the cluster with a short-lived pod in `src-<source>` that mounts the `secretRef` Secret and runs `pg_isready` (and a `select 1` with `psql`). The network decision from TK-1018 decides whether this works from the control-plane cluster.

**Steps.**
1. Write `tests/e2e/block-database.sh` (RED).
2. Apply XRD, Composition and the rendered XR; run again (GREEN).
3. Delete the XR; check the server and its group are gone.

**TDD.**
- **RED** — Write: `tests/e2e/block-database.sh`. Cases: (1) XRD Established; (2) XR Ready within 30 minutes; (3) `az postgres flexible-server show` returns state `Ready`; (4) XR status `host`/`port` match Azure; (5) Secret `secretRef` exists with the expected keys; (6) a pod using it runs `pg_isready` successfully; (7) after delete, the server and `rg-<name>-<env>-pg` are gone. Run: `bash tests/e2e/block-database.sh` → must FAIL (case 1).
- **GREEN** — Implement: apply, then delete. Run: `bash tests/e2e/block-database.sh` → must PASS.
- **REFACTOR** — Make the probe pod image an env var.

**Done when.**
- [ ] The script passes end to end, including delete.
- [ ] `task e2e:cleanup` finds no leftovers.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `az postgres flexible-server show` state field name # VERIFY. A small image with `pg_isready`/`psql` reachable from the private cluster (ACR mirror if needed) # VERIFY.

## FT-10-05 — Deletion in Compositions

Every Composition honours `spec.resolved.deletion`, so `orphan` keeps the real thing when the XR goes away.

### ST-10-05-01 — `orphan` → managementPolicies without Delete; proven live on dev

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | A, U |
| Tasks | TK-1021, TK-1022 |

**Story.** As a platform engineer, I want `orphan` to keep the real resource when its Request is removed, so that stateful things on prod are never lost by accident.

**Acceptance criteria.**
- Given `spec.resolved.deletion: orphan`, when any of the four Compositions renders, then every composed managed resource has management policies without `Delete`.
- Given `delete` or `block`, when rendered, then management policies allow full control (block is enforced before merge, not in the Composition).
- Given a live `orphan` XR on the dev Target, when deleted, then the Azure resource still exists.

#### TK-1021 — Map `spec.resolved.deletion` to managementPolicies in all four Compositions

| Field | Value |
|---|---|
| Parent | ST-10-05-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 3h |
| Depends on | TK-1003, TK-1008, TK-1014, TK-1019 |
| Refs | K-19, D-v, R5, R6 |
| Files | `plugins/kubernetes-tenancy/blocks/k8s-namespace/composition/composition.yaml`, `plugins/azure-resource-group/blocks/azure-resource-group/composition/composition.yaml`, `plugins/azure-aks/blocks/azure-aks/composition/composition.yaml`, `plugins/azure-postgres/blocks/azure-postgres-flexible/composition/composition.yaml`, `plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/`, `plugins/azure-resource-group/blocks/azure-resource-group/tests/`, `plugins/azure-aks/blocks/azure-aks/tests/`, `plugins/azure-postgres/blocks/azure-postgres-flexible/tests/` |

**Goal.** Each Composition sets `spec.managementPolicies` on every composed managed resource from `spec.resolved.deletion`.

**Context.** PRD 8.6: `orphan` maps to Crossplane `managementPolicies` without `Delete`. Proposed mapping (prove before use): `delete` and `block` → `["*"]`; `orphan` → `["Observe", "Create", "Update", "LateInitialize"]`. For provider-kubernetes `Object`s, the `Object` itself is the managed resource; leaving out `Delete` keeps the wrapped object (Namespace, or an ASO object). For wrapped ASO objects, ASO's own delete behaviour also matters (a detach annotation) so the Azure resource is kept even if the ASO object is later removed. Use one `deletionPolicies` helper per template so the rule is the same in all four.

**Steps.**
1. In each Block's `tests/` folder add `xr/orphan.yaml`, `xr/block.yaml`, `golden/orphan.yaml` and `deletion.bats` (RED).
2. Add the helper and apply it to every composed resource.
3. Confirm `delete` goldens are unchanged except for the explicit `["*"]` (review diff).

**TDD.**
- **RED** — Write: `plugins/*/blocks/*/tests/deletion.bats` (one per Block). Cases: (1) `orphan` render: every managed resource's `managementPolicies` lacks `Delete`; (2) `delete` render: `["*"]`; (3) `block` render: same as `delete`; (4) wrapped ASO objects in AKS carry the detach setting under `orphan`. Run: `bats plugins/*/blocks/*/tests/deletion.bats` → must FAIL (no management policies set).
- **GREEN** — Implement: the helper in each template. Run: same command, then `task test` → must PASS.
- **REFACTOR** — Keep helper text identical across templates (a test can diff the helper blocks); goldens change only by the added field.

**Done when.**
- [ ] All four Blocks pass their deletion tests.
- [ ] All other goldens are reviewed and still pass.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** How a Composition sets `managementPolicies` on composed resources and that the pinned provider versions honour it (PRD 8.6) # VERIFY. Exact policy names accepted (`Observe`, `Create`, `Update`, `LateInitialize`, `Delete`, `*`) # VERIFY. ASO detach annotation name and value # VERIFY.

#### TK-1022 — Prove `orphan` live on the dev Target

| Field | Value |
|---|---|
| Parent | ST-10-05-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2.5h |
| Depends on | TK-1021, TK-1010, TK-1020 |
| Refs | K-19, R5, R6 |
| Files | `tests/e2e/block-orphan.sh` |

**Goal.** A ResourceGroup and a Database rendered with `orphan` stay in Azure after their XRs are deleted; the same kinds rendered with `delete` are gone.

**Context.** ResourceGroup is the cheap proof; Database is the real stateful case (PRD 8.6 default for stateful kinds on prod). After the check, remove the orphaned Azure resources with `task e2e:cleanup` (they keep the `opencp-e2e=true` tag).

**Steps.**
1. Write `tests/e2e/block-orphan.sh` (RED).
2. Apply updated Compositions; apply `orphan` and `delete` variants of each; delete all four XRs.
3. Run again (GREEN); run `task e2e:cleanup`.

**TDD.**
- **RED** — Write: `tests/e2e/block-orphan.sh`. Cases: (1) after delete, `orphan` RG still exists (`az group exists` true); (2) `orphan` Postgres server still exists; (3) `delete` RG and server are gone; (4) no managed resources left in `src-<source>` for any of the four XRs. Run: `bash tests/e2e/block-orphan.sh` → must FAIL (orphan XRs not yet applied; case 1).
- **GREEN** — Implement: apply, delete, wait. Run: `bash tests/e2e/block-orphan.sh` → must PASS.
- **REFACTOR** — none.

**Done when.**
- [ ] Orphan kept, delete removed, for both kinds.
- [ ] `task e2e:cleanup` then removes the orphans and finds nothing left.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none beyond TK-1021.

## FT-10-06 — Typed mappings

Each demo Block gets a `mapping.cue` and a test that type-checks every composed resource against the imported tool definitions, so an upstream rename becomes a red test (PRD 7.2).

### ST-10-06-01 — `mapping.cue` + test: every composed resource of the demo Blocks passes `cue vet` against Chiru's imports (or the fallback copy)

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | A |
| Tasks | TK-1023, TK-1024 |

**Story.** As a platform engineer, I want every resource a demo Block composes to be type-checked against the real tool schemas, so that a renamed or wrong field fails in CI, not in the cluster.

**Acceptance criteria.**
- Given the TeamSpace and ResourceGroup render outputs, when each composed resource (and each manifest wrapped inside an `Object`) is vetted against its imported definition, then all pass.
- Given a composed resource whose kind has no mapped definition, when the test runs, then it fails (nothing escapes the check).
- Given a deliberately wrong field, when the test runs, then it fails.

#### TK-1023 — Write the TeamSpace `mapping.cue` and the composed-resource vet test

| Field | Value |
|---|---|
| Parent | ST-10-06-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2.5h |
| Depends on | TK-1003, ST-14-01-01 |
| Refs | K-12, K-13, R15, BL-001 |
| Files | `plugins/kubernetes-tenancy/blocks/k8s-namespace/mapping.cue`, `plugins/kubernetes-tenancy/blocks/k8s-namespace/block.yaml`, `plugins/kubernetes-tenancy/plugin.yaml`, `plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/vet-composed.sh`, `plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/vet.bats`, `plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/bad/` |

**Goal.** `mapping.cue` maps the TeamSpace contract to the imported tool types, and a test vets every composed resource of every TeamSpace golden render against those imports.

**Context.** The imports (Kubernetes core and RBAC, provider-kubernetes `Object`) are vendored in `third_party/cue-imports/` by ST-14-01-01 (Q-27; source commit in `SOURCE.md`); use the module paths written there. Blocks are the one place tool imports are allowed (K-12), so `task lint:layers` must stay green. `mapping.cue` holds (1) a `#Map` from the contract `#TeamSpace` to each tool object (PRD 7.2 / the v5 6.10 pattern), and (2) a table `apiVersion/kind → import definition` that the vet script uses. `vet-composed.sh` runs `crossplane render`, splits the output into documents, skips the XR status document, vets each `Object` against the provider-kubernetes definition and its `spec.forProvider.manifest` against the matching Kubernetes definition, and fails on any kind missing from the table. Add `mapping: ./mapping.cue` to `block.yaml` and `requiresCue` to `plugin.yaml` using the module paths from ST-14-01-01.

**Steps.**
1. Write `vet.bats` and a bad fixture `tests/bad/quota-wrong-field.yaml` (RED).
2. Write `mapping.cue` and `vet-composed.sh`.
3. Update `block.yaml` and `plugin.yaml`; rerun `manifest.bats`.

**TDD.**
- **RED** — Write: `plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/vet.bats`. Cases: (1) every golden XR's composed resources vet clean; (2) every wrapped manifest (Namespace, ResourceQuota, LimitRange, RoleBinding) vets clean; (3) `tests/bad/quota-wrong-field.yaml` (a ResourceQuota with `spec.hrd`) fails; (4) an unknown kind in render output fails with "no mapping for <apiVersion>/<kind>"; (5) `#Map` evaluates for the golden XR (`cue eval`). Run: `bats plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/vet.bats` → must FAIL (no `mapping.cue`, no script).
- **GREEN** — Implement: `mapping.cue`, `vet-composed.sh`, manifest updates. Run: `bats plugins/kubernetes-tenancy/blocks/k8s-namespace/tests/vet.bats` and `task lint:layers` → must PASS.
- **REFACTOR** — Keep the kind table sorted; make the script take the Block folder as an argument so TK-1024 can call it the same way.

**Done when.**
- [ ] All composed and wrapped resources vet clean; the bad fixture and unknown kind fail.
- [ ] `block.yaml` has `mapping`, `plugin.yaml` has `requiresCue`, both still vet.
- [ ] `task lint:layers` passes.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Import module paths, versions and whether provider-kubernetes `Object` is included (BL-001, ST-14-01-01) # VERIFY. `cue vet` invocation for checking a YAML document against a definition from an imported package # VERIFY (spike A).

#### TK-1024 — Write the ResourceGroup `mapping.cue` and vet test

| Field | Value |
|---|---|
| Parent | ST-10-06-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-1008, TK-1023, ST-14-01-01 |
| Refs | K-12, K-13, R15, BL-001 |
| Files | `plugins/azure-resource-group/blocks/azure-resource-group/mapping.cue`, `plugins/azure-resource-group/blocks/azure-resource-group/block.yaml`, `plugins/azure-resource-group/plugin.yaml`, `plugins/azure-resource-group/blocks/azure-resource-group/tests/vet-composed.sh`, `plugins/azure-resource-group/blocks/azure-resource-group/tests/vet.bats`, `plugins/azure-resource-group/blocks/azure-resource-group/tests/bad/` |

**Goal.** Every ResourceGroup and ManagementLock the RG Block composes vets against the imported Upbound Azure definitions.

**Context.** Same pattern as TK-1023. The import must be the namespaced `azure.m.upbound.io` family; if the imports only carry `azure.upbound.io`, stop and raise it (KI-24 risk) instead of vetting against the wrong group. Copy `vet-composed.sh` from TK-1023 (lane A owns no shared test folder; note the duplicate in the PR).

**Steps.**
1. Write `vet.bats` and `tests/bad/rg-wrong-field.yaml` (RED).
2. Write `mapping.cue`, copy the vet script, update `block.yaml` and `plugin.yaml`.

**TDD.**
- **RED** — Write: `plugins/azure-resource-group/blocks/azure-resource-group/tests/vet.bats`. Cases: (1) default golden composed ResourceGroup vets clean; (2) lock-true golden (ResourceGroup + ManagementLock) vets clean; (3) bad fixture (`spec.forProvider.locaton`) fails; (4) a document with group `azure.upbound.io` fails with "no mapping". Run: `bats plugins/azure-resource-group/blocks/azure-resource-group/tests/vet.bats` → must FAIL (no mapping).
- **GREEN** — Implement: `mapping.cue`, script, manifest updates. Run: same command and `task lint:layers` → must PASS.
- **REFACTOR** — Keep the script byte-identical to TK-1023's copy (add a test that diffs them, or raise a backlog item for a shared location).

**Done when.**
- [ ] All RG Block composed resources vet clean; bad fixture and wrong group fail.
- [ ] `block.yaml` and `plugin.yaml` updated and still vet.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** That the imports include namespaced `ResourceGroup` and `ManagementLock` from `azure.m.upbound.io` (BL-001) # VERIFY.

## FT-10-07 — Workload-cluster add-ons (D-d)

Add-ons on workload clusters are ordered through the catalog (D-d) and applied by Argo CD #2 (D-c).

### ST-10-07-01 — `ClusterAddons` contract (`compute.opencp.dev`) and Block: a Request lists add-ons for a `K8sCluster`; the Block creates Argo CD #2 Applications targeting that cluster

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | A |
| Tasks | TK-1025, TK-1026 |

**Story.** As a platform engineer, I want to order add-ons for a cluster with one Request, so that workload clusters get their add-ons through the same gates and GitOps path as everything else.

**Acceptance criteria.**
- Given a `ClusterAddons` Request naming a `K8sCluster` and a list of add-ons from an allowed set, when it passes the gates and is rendered, then the Block composes one Argo CD Application per add-on in `argocd-targets`, targeting that cluster.
- Given an add-on not in the allowed set, when validated, then gate 1 fails.

#### TK-1025 — Write the `ClusterAddons` contract

| Field | Value |
|---|---|
| Parent | ST-10-07-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2h |
| Depends on | ST-02-03-02 |
| Refs | D-c, D-d, K-07, K-08, R2 |
| Files | `capabilities/compute/clusteraddons/schema.cue`, `capabilities/compute/clusteraddons/rules.cue`, `capabilities/compute/clusteraddons/capability.yaml`, `tests/fixtures/requests/clusteraddons/` |

**Goal.** A tool-free contract for ordering add-ons on a cluster.

**Context.** Same pattern as the other contracts (PRD 6, embedded `#RequestSpec`). Fields: `cluster: #Ref` (a `K8sCluster` by name), `addons: [...{name: "cert-manager" | "external-dns" | "keda" | "traefik" | "kyverno" | ..., version?: string, values?: {...}}]`. The allowed names are the add-ons openCP ships install packages for; tool details stay in the Block. Rule: no duplicate add-on names.

**Steps.**
1. Write fixtures first. 2. Write schema, rules and `capability.yaml` (`name: clusteraddons`, D-ad).

**TDD.**
- **RED** — Write: fixtures `valid-two-addons.yaml`, `invalid-unknown-addon.yaml`, `invalid-rules/duplicate-addon.yaml`, `invalid-missing-cluster.yaml`. Run: `task test:contracts` → must FAIL (package missing).
- **GREEN** — Implement step 2. Run: `task test:contracts` → must PASS.
- **REFACTOR** — Keep the add-on name list in one place.

**Done when.**
- [ ] Fixtures behave as named; no file under `kernel/` changed.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-1026 — Write the `argocd-cluster-addons` Block (Argo CD Applications per add-on)

| Field | Value |
|---|---|
| Parent | ST-10-07-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 3h |
| Depends on | TK-1025 |
| Refs | D-c, D-d, D-v, K-27, R6 |
| Files | `plugins/argocd-addons/plugin.yaml`, `plugins/argocd-addons/blocks/argocd-cluster-addons/block.yaml`, `plugins/argocd-addons/blocks/argocd-cluster-addons/composition/`, `plugins/argocd-addons/blocks/argocd-cluster-addons/tests/` |

**Goal.** A Composition that turns a `ClusterAddons` XR into Argo CD `Application` objects in `argocd-targets`, one per add-on, with destination = the registered cluster.

**Context.** The Applications are composed through provider-kubernetes `Object`s (as in the TeamSpace Block). Destination name = the cluster's Argo CD cluster Secret name from ST-10-07-02 (`opencp-cluster-<name>`). Chart/manifest sources for each add-on reuse the install packages in `plugins/<tool>/install/` (read-only reference; lane U owns them). Block name `argocd-cluster-addons`, Composition name `opencp-argocd-cluster-addons`, `implements: Capability/clusteraddons` (D-ad).

**Steps.**
1. Write the `crossplane render` golden test first. 2. Write plugin, Block and Composition.

**TDD.**
- **RED** — Write: `tests/render.bats` with an XR of two add-ons and its golden (two `Object`s wrapping `Application`s with the right destination and project). Run → must FAIL.
- **GREEN** — Implement step 2. Run → must PASS.
- **REFACTOR** — Template one Application shape for all add-ons.

**Done when.**
- [ ] Golden render matches; `cue vet` against the Argo CD import passes (ST-10-06-01 pattern).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Argo CD Application fields for a named destination cluster.

### ST-10-07-02 — New AKS clusters are registered with Argo CD #2 (cluster Secret from the Block's connection secret via ESO or Crossplane), including reaching the private API server

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | U |
| Tasks | TK-1027 |

**Story.** As the openCP lead, I want every cluster built by the AKS Block to appear in Argo CD #2 automatically, so that add-on Requests can target it.

**Acceptance criteria.**
- Given a `K8sCluster` that became Ready, when the registration runs, then Argo CD #2 lists the cluster as connected.
- Given the cluster is private, when Argo CD #2 connects, then it reaches the API server over private networking.

#### TK-1027 — Register AKS clusters with Argo CD #2 and prove an add-on lands

| Field | Value |
|---|---|
| Parent | ST-10-07-02 |
| Milestone | M2 |
| Lane | U |
| Estimate | 3h |
| Depends on | ST-10-03-02, TK-1026 |
| Refs | D-c, D-d, K-21, R6 |
| Files | `plugins/argocd-addons/install/cluster-registration.yaml`, `tests/e2e/platform/cluster-registration.sh` |

**Goal.** An Argo CD cluster Secret `opencp-cluster-<name>` in `argocd-targets` is created from the AKS Block's connection secret, and an add-on Request installs an add-on on that cluster.

**Context.** The AKS Block publishes a kubeconfig connection secret (ST-10-03-01). A Secret labelled `argocd.argoproj.io/secret-type: cluster` registers it with Argo CD #2. Options: compose it inside the AKS Block, or copy it with an ESO `PushSecret`/template (`# VERIFY`). The control-plane cluster must reach the workload cluster's private API (VNet peering or private endpoint, `# VERIFY`); prefer workload identity over a static admin kubeconfig.

**Steps.**
1. Write the check script first. 2. Implement the registration. 3. Merge a `ClusterAddons` Request for `cert-manager` on that cluster through the normal PR flow.

**TDD.**
- **RED** — Write: `tests/e2e/platform/cluster-registration.sh`. Cases: Secret `opencp-cluster-<name>` exists in `argocd-targets` with the cluster label; `argocd cluster list` (via #2) shows it `Successful`; after the add-on Request merges, the cert-manager deployment is ready on the workload cluster. Run → must FAIL.
- **GREEN** — Implement steps 2 and 3. Run → must PASS.
- **REFACTOR** — Remove any hand-made cluster Secret; only the automatic path remains.

**Done when.**
- [ ] The cluster registers automatically and an add-on lands through a Request.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** How the AKS Block's kubeconfig reaches Argo CD #2 safely; private API reachability from the control-plane cluster.
