# EP-02 — Capability contracts

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Write the four tool-free Capability contracts: `TeamSpace` and `ResourceGroup` for the demo (M1), `K8sCluster` and `Database` for v1 (M2). Each lives in `capabilities/<domain>/<name>/` with `schema.cue` (shape, exported to OpenAPI and XRD), `rules.cue` (cross-field rules, CI only) and `capability.yaml` (a kernel `Capability` object), and each ships valid and invalid Request fixtures named for the rule they break. `Database` is the proof that the kernel is right: adding it changes no file under `kernel/`.
**Lanes.** A, U   **Milestones.** M1, M2   **Task range.** TK-0201..TK-0299
**Exit criteria (M1).**
- `TeamSpace` (`tenancy.opencp.dev/v1alpha1`) and `ResourceGroup` (`cloud.opencp.dev/v1alpha1`) contracts exist with schema, rules and `capability.yaml`.
- Every valid Request fixture passes; every invalid fixture fails for the reason in its name; rule fixtures pass shape-only and fail with `rules.cue`.
- Each contract imports only the kernel and the CUE standard library; `task test:contracts` and `task test` are green.
**Exit criteria (M2).**
- `docs/k8s-cluster-field-map.md` puts every `XAKSCluster` field in bucket A, B or C and is signed off by the lead.
- `K8sCluster` (`compute.opencp.dev/v1alpha1`) and `Database` (`data.opencp.dev/v1alpha1`) contracts exist with fixtures.
- The `Database` PR changes no file under `kernel/` (proof check green).

```
 capabilities/<domain>/<name>/          tests/fixtures/requests/<name>/
 ├── schema.cue    shape  -> gate 1     ├── valid/           pass schema + rules + #NoResolved
 ├── rules.cue     cross-field -> gate 2├── invalid/         fail shape (or #NoResolved)
 └── capability.yaml  kind: Capability  └── invalid-rules/   pass schema.cue alone, fail with rules.cue
```

## FT-02-01 — TeamSpace

The demo's first contract: a team's own space on a cluster (namespace, quota, access for the team's group), PRD §6.1.

### ST-02-01-01 — `TeamSpace` contract (schema, rules, capability.yaml) with valid/invalid Requests

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | A |
| Tasks | TK-0201, TK-0202 |

**Story.** As a team lead, I want to order a TeamSpace with a small YAML file, so that my team gets a namespace with a quota and the right access without naming any tool.

**Acceptance criteria.**
- Given a TeamSpace Request with only `target` and `team`, when validated, then it passes and the defaults `cpu "4"`, `memory "8Gi"`, `pods 20`, `access edit` apply.
- Given `quota.pods: 501`, when validated, then it fails gate 1 (shape).
- Given `quota.cpu: "four"`, when validated, then it fails gate 1. Given `access: admin` without a non-empty `opencp.dev/admin-reason` label, when validated with `schema.cue` alone it passes, and with `rules.cue` it fails (gate 2).
- Given a TeamSpace Request that sets `spec.resolved`, when validated, then it fails.
- Given `capabilities/tenancy/teamspace/capability.yaml`, when validated against the kernel `#Capability`, then it passes with outputs `namespace`, `quotaName`.

#### TK-0201 — Write the `TeamSpace` schema and shape fixtures

| Field | Value |
|---|---|
| Parent | ST-02-01-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2h |
| Depends on | ST-01-01-01 |
| Refs | D-s, D-w, D-g, K-05, K-06, K-07, K-08, K-12, R2, BL-002 |
| Files | `capabilities/tenancy/teamspace/schema.cue`, `tests/fixtures/requests/teamspace/valid/`, `tests/fixtures/requests/teamspace/invalid/`, `tests/bats/contracts/helpers.bash`, `tests/bats/contracts/teamspace.bats` |

**Goal.** `#TeamSpace` exists in `capabilities/tenancy/teamspace/schema.cue` exactly as PRD §6.1, and shape fixtures prove every field rule.

**Context.** PRD §6.1, §6.5. Package `teamspace`, imports `opencp.dev/core/kernel/schema` only (layer rule K-12; CUE standard library is fine).
- `apiVersion: "tenancy.opencp.dev/v1alpha1"`, `kind: "TeamSpace"` (D-s, confirmed).
- `metadata: {name: #Name, namespace: string}`; namespace is the Source's control namespace `src-<source>` (D-w).
- `spec` = kernel `#RequestSpec` plus `team: #Ref` (must start with `Actor/`), `quota: {cpu: *"4" | =~"^[0-9]+m?$", memory: *"8Gi" | =~"^[0-9]+(Mi|Gi)$", pods: *20 | int & >=1 & <=500}` (the quantity formats are shape rules in `schema.cue`, gate 1, PRD §6.1), `access: *"edit" | "view" | "admin"`, `labels?: [string]: string`.
- PRD §6.1 embeds `#RequestSpec`. Because definitions are closed, use the embedding form decided in TK-0102 (`spec: { schema.#RequestSpec, team: ..., ... }`), and embed `schema.#Envelope` at the top. Follow `docs/decisions.md`.
- `admin` on a prod Target is a Policy (`teamspace-no-admin-on-prod`, EP-03), not part of this contract.
Shared helpers: `tests/bats/kernel/helpers.bash` (from ST-01-01-01) gives `vet_request_dir <def> <pkgdir> <fixturedir>`, which checks `valid/` against the contract and `#NoResolved`, and `invalid/` fails one of them with the `# expect:` text on line 1. Add `tests/bats/contracts/helpers.bash` that sources it and adds:
- `assert_imports_only_kernel <pkgdir>` — every import in the package's `.cue` files is `opencp.dev/core/kernel/...` or a CUE standard library package (no dot in the first path element).
- `vet_rules_dir <def> <pkgdir> <fixturedir>` — each `invalid-rules/*.yaml` must PASS `cue vet -c -d '<def>' <pkgdir>/schema.cue <file>` (shape only) and FAIL the whole package with its `# expect:` text. Used from TK-0202 on.

**Steps.**
1. Write `tests/bats/contracts/helpers.bash` and `teamspace.bats`, and the fixtures (all with `apiVersion: tenancy.opencp.dev/v1alpha1`, `metadata.namespace: src-team-payments`).
2. Run, see failure. 3. Write `schema.cue`. 4. Run again.

**TDD.**
- **RED** — Write: `tests/bats/contracts/teamspace.bats`, the helper, fixtures. Valid: `minimal.yaml` (`target: Target/aks-cp-dev`, `team: Actor/team-payments`), `full.yaml` (all quota fields, `access: view`, labels). Default check: `cue export` of `minimal.yaml` with `#TeamSpace` shows `cpu: "4"`, `memory: 8Gi`, `pods: 20`, `access: edit`. Invalid: `missing-target.yaml`, `missing-team.yaml`, `team-not-actor-ref.yaml` (`Target/x`), `access-not-allowed.yaml` (`owner`), `quota-pods-zero.yaml`, `quota-pods-over-500.yaml`, `quota-cpu-as-number.yaml` (`cpu: 4`), `quota-cpu-not-a-quantity.yaml` (`"four"`), `quota-cpu-decimal.yaml` (`"0.5"`), `quota-memory-bad-suffix.yaml` (`"8GB"`), `quota-memory-negative.yaml` (`"-1Gi"`), `wrong-api-version.yaml` (`catalog.opencp.dev/v1alpha1`), `name-has-uppercase.yaml`, `missing-namespace.yaml`, `unknown-field.yaml`, `sets-resolved.yaml`, `sets-status.yaml`. Import case: `assert_imports_only_kernel capabilities/tenancy/teamspace`. Run: `bats tests/bats/contracts/teamspace.bats` → must FAIL (`#TeamSpace` undefined).
- **GREEN** — Implement: `capabilities/tenancy/teamspace/schema.cue`. Run: `bats tests/bats/contracts/teamspace.bats` then `task test:contracts` → must PASS.
- **REFACTOR** — Comment each field with its PRD §6.1 meaning; tests stay green.

**Done when.**
- [ ] `#TeamSpace` matches PRD §6.1 field by field (defaults included).
- [ ] Every fixture behaves as named; the package imports only the kernel and the standard library.
- [ ] `task lint:layers` passes if ST-04-04-02 is merged (otherwise the bats import check stands in).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `cue vet` of a single `schema.cue` that imports the kernel works from the repo root (needed by `vet_rules_dir`); `task test:contracts` exists (ST-00-02-02), otherwise use `bats tests/bats/contracts/`.

#### TK-0202 — Write the `TeamSpace` rules and `capability.yaml`

| Field | Value |
|---|---|
| Parent | ST-02-01-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-0201, ST-01-02-02 |
| Refs | K-05, K-06, K-07, R2 |
| Files | `capabilities/tenancy/teamspace/rules.cue`, `capabilities/tenancy/teamspace/capability.yaml`, `tests/fixtures/requests/teamspace/invalid-rules/`, `tests/bats/contracts/teamspace.bats` |

**Goal.** The admin-reason rule lives in `rules.cue` (gate 2, not exported), and the Capability catalog entry exists and validates against the kernel.

**Context.** PRD §6.1, §5. `rules.cue` (same package `teamspace`, not exported to OpenAPI/XRD, K-06) holds the one cross-field rule: `if spec.access == "admin" { spec.labels: "opencp.dev/admin-reason": string & != "" }` (admin access needs a written reason). The quantity formats are in `schema.cue` (TK-0201). "No admin on prod" needs the Target, so it is the Policy `teamspace-no-admin-on-prod` (EP-03), not a rule.
`capability.yaml` is a kernel `Capability`: `metadata.name: teamspace`, `owner: Actor/opencp-core`, `spec.title: Team space`, `domain: tenancy`, `lifecycle: experimental`, `schema: "#TeamSpace"`, `outputs: [namespace, quotaName]`. `visibleTo` is added in M2 (ST-13-01-01). The Block is `plugins/kubernetes-tenancy/blocks/k8s-namespace/` (EP-10), not this task.

**Steps.**
1. Add `invalid-rules/` fixtures and cases. 2. Run, see failure. 3. Write `rules.cue` and `capability.yaml`. 4. Run again.

**TDD.**
- **RED** — Write: new cases in `tests/bats/contracts/teamspace.bats`; fixtures in `invalid-rules/`: `admin-without-reason.yaml` (`access: admin`, no labels), `admin-empty-reason.yaml` (`opencp.dev/admin-reason: ""`); a valid fixture `valid/admin-with-reason.yaml`. Cases: `vet_rules_dir '#TeamSpace' capabilities/tenancy/teamspace tests/fixtures/requests/teamspace`; `valid/` still passes the whole package; `capability.yaml` passes `cue vet -c -d '#Capability' ./kernel/schema capabilities/tenancy/teamspace/capability.yaml`; its `schema` value names a definition that exists in the package (`cue eval capabilities/tenancy/teamspace -e '#TeamSpace'` succeeds); outputs equal `[namespace, quotaName]`. Run: `bats tests/bats/contracts/teamspace.bats` → must FAIL (rule fixtures pass the package because `rules.cue` does not exist; `capability.yaml` missing).
- **GREEN** — Implement: `rules.cue`, `capability.yaml`. Run: `bats tests/bats/contracts/teamspace.bats` then `task test:contracts` → must PASS.
- **REFACTOR** — Comment the rule with its PRD §6.1 meaning; tests stay green.

**Done when.**
- [ ] Rule fixtures pass `schema.cue` alone and fail the package (proves the rule is in `rules.cue`).
- [ ] `capability.yaml` validates against `#Capability`; `schema` and `outputs` are right.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The `cue vet` error text for a missing `opencp.dev/admin-reason` label (for the `# expect:` lines).

## FT-02-02 — ResourceGroup

The demo's second contract: a named container for cloud resources (an Azure resource group on Azure), PRD §6.2.

### ST-02-02-01 — `ResourceGroup` contract with valid/invalid Requests

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | A |
| Tasks | TK-0203, TK-0204 |

**Story.** As an application team, I want to order a resource group with a purpose and mandatory tags, so that cloud resources have a tagged, owned home without me naming Azure.

**Acceptance criteria.**
- Given a ResourceGroup Request with `purpose`, the three mandatory tags and `target`, when validated, then it passes and `lock` defaults to `false`.
- Given extra tags beyond the three mandatory ones, when validated, then it passes.
- Given a missing or empty `businessowner` tag, when validated, then it fails.
- Given `purpose: "AB"`, when validated, then it fails.
- Given `lock: true` with a purpose starting `tmp-`, when validated with `schema.cue` alone it passes, and with `rules.cue` it fails (gate 2).
- Given `capabilities/cloud/resourcegroup/capability.yaml`, when validated against `#Capability`, then it passes with outputs `id`, `name`, `location`.

#### TK-0203 — Write the `ResourceGroup` schema and shape fixtures

| Field | Value |
|---|---|
| Parent | ST-02-02-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2h |
| Depends on | ST-01-01-01, TK-0201 |
| Refs | D-s, D-w, D-g, K-05, K-06, K-07, K-08, K-12, R2, BL-002 |
| Files | `capabilities/cloud/resourcegroup/schema.cue`, `tests/fixtures/requests/resourcegroup/valid/`, `tests/fixtures/requests/resourcegroup/invalid/`, `tests/bats/contracts/resourcegroup.bats` |

**Goal.** `#ResourceGroup` exists in `capabilities/cloud/resourcegroup/schema.cue` exactly as PRD §6.2, with shape fixtures.

**Context.** PRD §6.2, §6.5. Package `resourcegroup` (`# VERIFY` CUE package names cannot contain `-`), imports only the kernel.
- `apiVersion: "cloud.opencp.dev/v1alpha1"`, `kind: "ResourceGroup"`, `metadata: {name: #Name, namespace: string}` (namespace = `src-<source>`, D-w).
- `spec` = kernel `#RequestSpec` (embedded, see TK-0102) plus `purpose: string & =~"^[a-z0-9-]{3,40}$"`, `tags: {applicationname: string & !="", businessowner: string & !="", environment: string & !="", ...}` (more tags allowed; Policy `rg-mandatory-tags` can require more), `lock: *false | bool`.
- No cloud is named. The Azure name `rg-<name>-<env>` and `location` come from the Block and Target (EP-10), not here.
Use the helpers from TK-0201 (`vet_request_dir`, `assert_imports_only_kernel`).

**Steps.**
1. Write `resourcegroup.bats` and fixtures (`metadata.namespace: src-team-payments`, `target: Target/azure-dev-scus`). 2. Run, see failure. 3. Write `schema.cue`. 4. Run again.

**TDD.**
- **RED** — Write: `tests/bats/contracts/resourcegroup.bats` and fixtures. Valid: `minimal.yaml` (purpose `payments-data`, three tags), `extra-tags-and-lock.yaml` (adds `productowner`, `costcenter`, `lock: true`). Default check: export of `minimal.yaml` shows `lock: false`. Invalid: `purpose-too-short.yaml` (`ab`), `purpose-too-long.yaml` (41 chars), `purpose-has-uppercase.yaml`, `tags-missing-businessowner.yaml`, `tags-empty-environment.yaml`, `tags-missing.yaml`, `tag-value-not-string.yaml`, `lock-not-bool.yaml` (`"yes"`), `missing-target.yaml`, `wrong-kind.yaml` (`Resourcegroup`), `unknown-field.yaml`, `sets-resolved.yaml`, `sets-status.yaml`. Import case: `assert_imports_only_kernel capabilities/cloud/resourcegroup`. Run: `bats tests/bats/contracts/resourcegroup.bats` → must FAIL (`#ResourceGroup` undefined).
- **GREEN** — Implement: `capabilities/cloud/resourcegroup/schema.cue`. Run: `bats tests/bats/contracts/resourcegroup.bats` then `task test:contracts` → must PASS.
- **REFACTOR** — Comment fields with their PRD §6.2 meaning; tests stay green.

**Done when.**
- [ ] `#ResourceGroup` matches PRD §6.2 field by field; extra tags are accepted.
- [ ] Every fixture behaves as named; only kernel and standard library imports.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `tag-value-not-string.yaml`: whether the open `...` in `tags` still constrains extra values to strings; if not, add `[string]: string` and record it.

#### TK-0204 — Write the `ResourceGroup` rules file and `capability.yaml`

| Field | Value |
|---|---|
| Parent | ST-02-02-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | TK-0203, TK-0202, ST-01-02-02 |
| Refs | K-05, K-06, K-07, R2 |
| Files | `capabilities/cloud/resourcegroup/rules.cue`, `capabilities/cloud/resourcegroup/capability.yaml`, `tests/fixtures/requests/resourcegroup/invalid-rules/`, `tests/bats/contracts/resourcegroup.bats` |

**Goal.** The contract has its three files: `rules.cue` (the tmp-lock rule), and `capability.yaml` validated against the kernel.

**Context.** PRD §6 says every contract has `schema.cue`, `rules.cue`, `capability.yaml`. PRD §6.2 has one cross-field rule: `if spec.lock { spec.purpose: !~"^tmp-" }` (a temporary group cannot be delete-locked); it goes in `rules.cue` (`package resourcegroup`). Allowed region and mandatory tags are Policies (`rg-location-allowed`, `rg-mandatory-tags`, EP-03) because they need the Target or org context; add a comment saying where those rules live. `capability.yaml`: `metadata.name: resourcegroup` (matches `Capability/resourcegroup` in the PRD §7.3 Plugin example), `owner: Actor/opencp-core`, `spec.title: Resource group`, `domain: cloud`, `lifecycle: experimental`, `schema: "#ResourceGroup"`, `outputs: [id, name, location]`.
Add a contract-shape test that every folder under `capabilities/*/*/` has exactly `schema.cue`, `rules.cue`, `capability.yaml` (plus optional README), so TeamSpace and later contracts are covered too.

**Steps.**
1. Add cases. 2. Run, see failure. 3. Write both files. 4. Run again.

**TDD.**
- **RED** — Write: new cases in `tests/bats/contracts/resourcegroup.bats`: `invalid-rules/lock-on-tmp-purpose.yaml` (`purpose: tmp-scratch`, `lock: true`) checked with `vet_rules_dir '#ResourceGroup' capabilities/cloud/resourcegroup tests/fixtures/requests/resourcegroup`; `capability.yaml` passes `#Capability`; `schema` names `#ResourceGroup`, which exists in the package; outputs equal `[id, name, location]`; `metadata.name` is `resourcegroup`; a generic case loops over `capabilities/*/*/` and requires the three files. Run: `bats tests/bats/contracts/resourcegroup.bats` → must FAIL (`rules.cue` and `capability.yaml` missing).
- **GREEN** — Implement: `rules.cue`, `capability.yaml`. Run: `bats tests/bats/contracts/resourcegroup.bats` then `task test:contracts` → must PASS.
- **REFACTOR** — Move the "three files per contract" case to `tests/bats/contracts/helpers.bash` or a `layout.bats` so it runs once; tests stay green.

**Done when.**
- [ ] The ResourceGroup contract has its three files and `capability.yaml` validates; the tmp-lock rule fixture passes `schema.cue` alone and fails the package.
- [ ] The "three files per contract" check passes for TeamSpace and ResourceGroup.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

## FT-02-03 — K8sCluster

The v1 cluster contract. First a field map that sorts every field of Chiru's `XAKSCluster` XRD into a bucket (reference only, D-h), then the contract built from bucket A.

### ST-02-03-01 — Field map from Chiru's XRD (reference only) in `docs/k8s-cluster-field-map.md`

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | A, U |
| Tasks | TK-0205, TK-0206 |

**Story.** As the openCP lead, I want every field of the existing `XAKSCluster` prototype sorted into contract, Target/Block default, or `extensions`, so that the `K8sCluster` contract is tool-free yet nothing the prototype needed is lost.

**Acceptance criteria.**
- Given the `XAKSCluster` field list, when the field map is checked, then every field has exactly one row with bucket A, B or C and a destination.
- Given the fields the prototype fixed in the Composition (region, Kubernetes version, private API, pod and service ranges), when the map is checked, then each has a row too.
- Given the lead's review, when the sign-off check runs, then no row is still `proposed` and a sign-off line exists.

#### TK-0205 — Draft the K8sCluster field map from Chiru's XRD notes

| Field | Value |
|---|---|
| Parent | ST-02-03-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2h |
| Depends on | - |
| Refs | D-h, K-07, K-12, R2 |
| Files | `docs/k8s-cluster-field-map.md`, `tests/fixtures/requests/k8scluster/xakscluster-fields.txt`, `tests/bats/contracts/k8s-cluster-field-map.bats` |

**Goal.** A draft field map with every `XAKSCluster` field in a proposed bucket, and a test that fails if any field is missing or badly bucketed.

**Context.** PRD §6.3. Source of the field list: read only `/home/cpaladugu/opencp-dev-repos/chirus-poc/platform/crossplane/explain.md` ("xrd.yaml in detail" and "AKS settings fixed by the platform"). Reference only (D-h): do not copy files, do not edit that repo, do not import from it. Buckets:

| Bucket | Test | Destination |
|---|---|---|
| A | Every cloud needs it (EKS, GKE, on-prem too) | A field in `#K8sCluster` |
| B | Cloud-specific, the user should not choose it | Target fact or Block default/size table |
| C | Cloud-specific, some users must set it | `spec.extensions.<name>` |

The XRD fields (19) to list in `xakscluster-fields.txt`, one per line: `metadata.name`, `spec.profile`, `spec.auditLogging`, `spec.supportTier`, `spec.workloadIdentity.namespace`, `spec.workloadIdentity.serviceAccount`, `spec.nodePools[].name`, `spec.nodePools[].sizeClass`, `spec.nodePools[].count`, `spec.generation`, `spec.network.vnetCidr`, `spec.network.nodeSubnetCidr`, `spec.tags.applicationname`, `spec.tags.businessowner`, `spec.tags.productowner`, `spec.tags.portfolio`, `spec.tags.businessclassification`, `spec.tags.environment`, `spec.tags.expirationdate`. Platform-fixed settings (not in the XRD) to list in a second section: `region`, `kubernetes-version`, `private-api`, `pod-cidr`, `service-cidr`, `vm-sku-map`, `zones`, `aks-sku-tier`.
Starting proposals (the lead decides in TK-0206): `sizeClass` → A (`size`); `profile` → split: `ha` (A) and Target `env` (B); `network.*` → B (Target facts, allocated by the Network team); `count`, `vm-sku-map`, `pod-cidr`, `service-cidr`, `generation` → B (Block size table / defaults); `auditLogging`, `supportTier`, `workloadIdentity.*`, extra node pools → C; `kubernetes-version` → A (`version`); `private-api` → A (`private`); `region` → B (Target `region`); `zones` → B (derived from `ha`); tags → B or Policy (decide). `metadata.name` 13-char limit → B (a Block naming limit, maybe a Policy).
Table columns: `Field | Prototype rule | Bucket | Destination | Status | Note`; Status is `proposed` in this task.

**Steps.**
1. Write the field list file and the bats test. 2. Run, see failure. 3. Write the map. 4. Run again.

**TDD.**
- **RED** — Write: `tests/bats/contracts/k8s-cluster-field-map.bats` and `xakscluster-fields.txt`. Cases: every line of the field list (19 XRD fields + 8 platform-fixed) appears exactly once in the first column of the map; every Bucket cell is `A`, `B` or `C`; every A row's Destination is `spec.<field>`; every B row's Destination starts with `Target.` or `Block.`; every C row's Destination starts with `spec.extensions.`; every Status is `proposed` or `confirmed`; the map contains no file copied from Chiru's repo (no `apiVersion: apiextensions.crossplane.io` line). Run: `bats tests/bats/contracts/k8s-cluster-field-map.bats` → must FAIL (`docs/k8s-cluster-field-map.md` does not exist).
- **GREEN** — Implement: `docs/k8s-cluster-field-map.md` with both tables and a short "Open questions for the lead" list. Run: `bats tests/bats/contracts/k8s-cluster-field-map.bats` → must PASS.
- **REFACTOR** — Sort rows by bucket then field; tests stay green.

**Done when.**
- [ ] All 27 fields have one row with a bucket and a destination, status `proposed`.
- [ ] Nothing was copied from or changed in `chirus-poc`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The field list is taken from `explain.md`, a summary of `xrd.yaml`; the lead confirms in TK-0206 that no XRD field is missing from the summary.

#### TK-0206 — Review and sign off the field map buckets

| Field | Value |
|---|---|
| Parent | ST-02-03-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 1h |
| Depends on | TK-0205 |
| Refs | D-h, K-07, R2 |
| Files | `docs/k8s-cluster-field-map.md`, `tests/e2e/k8s-field-map-signoff.sh` |

**Goal.** The lead confirms or changes every bucket, answers the open questions, and signs the map off, so lane A can write the contract.

**Context.** Lane U is the human lead, who owns the prototype knowledge (PRD §6.3, "A, you"). Compare the draft against your own knowledge of `XAKSCluster` (you may open the real `xrd.yaml` yourself; Claude lanes read only `explain.md`). Decide in particular: which tags are contract fields, Target facts or Policy rules; whether `auditLogging` is `extensions` or a prod Policy; whether multiple node pools are C or a later contract field. Each row's Status becomes `confirmed`. Add a line `Signed off: <name> <YYYY-MM-DD>` at the end.

**Steps.**
1. Write the check script first. 2. Run it, see it fail. 3. Review the map, edit buckets and statuses, answer open questions, add the sign-off line. 4. Run the script and the lane A test.

**TDD.**
- **RED** — Write: `tests/e2e/k8s-field-map-signoff.sh` (bash, `set -euo pipefail`): fails if any table row has Status `proposed`, if the "Open questions" list has an unanswered item (no `Answer:`), or if no `Signed off: ` line with a date exists. Run: `bash tests/e2e/k8s-field-map-signoff.sh` → must FAIL (draft rows are `proposed`, no sign-off line).
- **GREEN** — Implement: the reviewed map. Run: `bash tests/e2e/k8s-field-map-signoff.sh` and `bats tests/bats/contracts/k8s-cluster-field-map.bats` → both must PASS.
- **REFACTOR** — Remove notes that only explained the draft; both checks stay green.

**Done when.**
- [ ] Every row is `confirmed`; open questions answered; sign-off line present.
- [ ] Lane A's field-map test still passes.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** No XRD field is missing from the summary in `explain.md` (lead checks against the real `xrd.yaml`).

### ST-02-03-02 — `K8sCluster` contract with valid/invalid Requests

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | A |
| Tasks | TK-0207, TK-0208 |

**Story.** As a platform engineer, I want to order a Kubernetes cluster with a short, cloud-neutral Request, so that the same file works whatever Block builds it.

**Acceptance criteria.**
- Given the short Request (target, version, size small), when validated, then it passes with `ha: false`, `private: true` defaults.
- Given `ha: true` with `size: small`, or `ha: true` with no size, when validated with `rules.cue`, then it fails.
- Given every bucket-A row of the signed-off field map, when compared with `#K8sCluster.spec`, then each names a field that exists, and every contract field (except `target`, `extensions`, `resolved`) has a bucket-A row.

#### TK-0207 — Write the `K8sCluster` schema, rules and fixtures

| Field | Value |
|---|---|
| Parent | ST-02-03-02 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2.5h |
| Depends on | TK-0206, TK-0202, ST-01-01-01 |
| Refs | D-s, D-w, K-05, K-06, K-07, K-08, K-12, R2 |
| Files | `capabilities/compute/k8scluster/schema.cue`, `capabilities/compute/k8scluster/rules.cue`, `tests/fixtures/requests/k8scluster/valid/`, `tests/fixtures/requests/k8scluster/invalid/`, `tests/fixtures/requests/k8scluster/invalid-rules/`, `tests/bats/contracts/k8scluster.bats` |

**Goal.** `#K8sCluster` matches PRD §6.3 and the bucket-A rows of the signed-off field map; the HA rule lives in `rules.cue`.

**Context.** PRD §6.3. Package `k8scluster`. PRD shows only `spec`; write the full definition like TeamSpace: embed `schema.#Envelope`, `apiVersion: "compute.opencp.dev/v1alpha1"`, `kind: "K8sCluster"`, `metadata: {name: #Name, namespace: string}` (D-w), `spec` = embedded `#RequestSpec` plus `version: string`, `size: *"small" | "medium" | "large"`, `ha: *false | bool`, `private: *true | bool`. `extensions?` already comes from `#RequestSpec`; do not redeclare it. If the signed-off field map moved a field into bucket A that the PRD does not list, stop and tell the user (PRD and reality disagree, §0.2 rule 7) before adding it.
`rules.cue`: `if spec.ha { spec: size: "medium" | "large" }`. Note the CUE effect: with `ha: true` and no `size`, the default `small` is removed and `size` becomes the non-concrete `"medium" | "large"`, so `cue vet -c` fails as incomplete. That is the wanted result (the user must pick a size); test it with its own fixture.

**Steps.**
1. Write fixtures and `k8scluster.bats`. 2. Run, see failure. 3. Write `schema.cue` and `rules.cue`. 4. Run again.

**TDD.**
- **RED** — Write: `tests/bats/contracts/k8scluster.bats` and fixtures (`metadata.namespace: src-team-payments`, `target: Target/azure-dev-scus`). Valid: `payments-dev.yaml` (target, `version: "1.33"`, `size: small`), `ha-medium.yaml`, `with-extensions.yaml` (`extensions: {supportTier: premium}`). Default check: export of `payments-dev.yaml` shows `ha: false`, `private: true`. Invalid (shape): `bad-size.yaml` (`xlarge`), `missing-version.yaml`, `version-as-number.yaml` (`1.33` unquoted), `ha-not-bool.yaml`, `missing-target.yaml`, `unknown-field.yaml` (`nodeCount: 3`), `sets-resolved.yaml`, `sets-status.yaml`. Invalid-rules: `ha-on-small.yaml`, `ha-without-size.yaml`. Cases: `vet_request_dir`, `vet_rules_dir`, `assert_imports_only_kernel capabilities/compute/k8scluster`. Run: `bats tests/bats/contracts/k8scluster.bats` → must FAIL (`#K8sCluster` undefined).
- **GREEN** — Implement: `schema.cue`, `rules.cue`. Run: `bats tests/bats/contracts/k8scluster.bats` then `task test:contracts` → must PASS.
- **REFACTOR** — Comment each field with its field-map row; tests stay green.

**Done when.**
- [ ] `#K8sCluster` matches PRD §6.3; HA rule only in `rules.cue` (rule fixtures pass `schema.cue` alone).
- [ ] Every fixture behaves as named; only kernel and standard library imports.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `cue vet -c` error text for the incomplete `size` in `ha-without-size.yaml` (for its `# expect:` line); whether `version` should be constrained (for example `^[0-9]+\.[0-9]+$`) — not in the PRD, so leave it a plain string unless the field map says otherwise.

#### TK-0208 — Write the `K8sCluster` `capability.yaml` and the field-map cross-check

| Field | Value |
|---|---|
| Parent | ST-02-03-02 |
| Milestone | M2 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | TK-0207, TK-0205, ST-01-02-02 |
| Refs | K-05, K-07, R2 |
| Files | `capabilities/compute/k8scluster/capability.yaml`, `tests/bats/contracts/k8scluster.bats` |

**Goal.** The catalog entry exists, and a test keeps the contract and the field map in step.

**Context.** `capability.yaml`: `metadata.name: k8scluster`, `owner: Actor/opencp-core`, `spec.title: Kubernetes cluster`, `domain: compute`, `lifecycle: experimental`, `schema: "#K8sCluster"`, `outputs: [apiEndpoint, kubeconfigSecretRef]` (PRD §6.3). Cross-check: read the bucket-A Destination column of `docs/k8s-cluster-field-map.md` (`spec.<field>`) and the field names of `#K8sCluster.spec` (for example `cue export capabilities/compute/k8scluster -e '#K8sCluster.spec' --out json` on a filled example, or list fields with `cue def`); the two sets must be equal, ignoring `target`, `extensions`, `resolved`.

**Steps.**
1. Add cases. 2. Run, see failure. 3. Write `capability.yaml`. 4. Run again.

**TDD.**
- **RED** — Write: new cases in `tests/bats/contracts/k8scluster.bats`: `capability.yaml` passes `#Capability`; `schema` names `#K8sCluster`, which exists; outputs equal `[apiEndpoint, kubeconfigSecretRef]`; bucket-A destinations equal the contract's spec fields; the "three files per contract" check passes for `k8scluster`. Run: `bats tests/bats/contracts/k8scluster.bats` → must FAIL (`capability.yaml` missing; the layout check fails).
- **GREEN** — Implement: `capability.yaml`. Run: `bats tests/bats/contracts/k8scluster.bats` then `task test:contracts` → must PASS.
- **REFACTOR** — Put the field-list extraction in `tests/bats/contracts/helpers.bash`; tests stay green.

**Done when.**
- [ ] `capability.yaml` validates; outputs match PRD §6.3.
- [ ] The cross-check proves contract fields equal bucket-A rows.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The most reliable CUE command to list a definition's field names on the pinned version.

## FT-02-04 — Database

The v1 database contract, PRD §6.4, and the proof that a new Capability needs no kernel change.

### ST-02-04-01 — `Database` contract; no file under `kernel/` changed

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | A |
| Tasks | TK-0209, TK-0210 |

**Story.** As an application team, I want to order a Postgres database with a short Request, and as the kernel owner I want to prove a new Capability needs no kernel change, so that the kernel stays small and fixed.

**Acceptance criteria.**
- Given a Database Request with only `target` and `engine: postgres`, when validated, then it passes with `version "16"`, `size small`, `ha false`.
- Given `engine: mysql` or `version: 16` (a number), when validated, then it fails.
- Given the Database PR, when `git diff --exit-code <merge-base> -- kernel/` runs, then it exits 0.

#### TK-0209 — Write the `Database` schema and fixtures

| Field | Value |
|---|---|
| Parent | ST-02-04-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-0204, ST-01-01-01, ST-01-02-05 |
| Refs | D-s, D-w, K-02, K-05, K-06, K-07, K-08, K-12, R2 |
| Files | `capabilities/data/database/schema.cue`, `capabilities/data/database/rules.cue`, `tests/fixtures/requests/database/valid/`, `tests/fixtures/requests/database/invalid/`, `tests/bats/contracts/database.bats` |

**Goal.** `#Database` matches PRD §6.4 with fixtures, without touching `kernel/`.

**Context.** PRD §6.4. Package `database`. Full definition like the other contracts: embed `schema.#Envelope`, `apiVersion: "data.opencp.dev/v1alpha1"`, `kind: "Database"`, `metadata: {name: #Name, namespace: string}`, `spec` = embedded `#RequestSpec` plus `engine: "postgres"`, `version: *"16" | string`, `size: *"small" | "medium" | "large"`, `ha: *false | bool`. PRD §6.4 lists no cross-field rule, so `rules.cue` is the package line plus a comment (HA on prod is a Policy, EP-03). Proof rule: if anything seems to need a kernel change, stop and tell the user; do not edit `kernel/` in this task.

**Steps.**
1. Write fixtures and `database.bats`. 2. Run, see failure. 3. Write `schema.cue`, `rules.cue`. 4. Run again, plus the kernel diff check.

**TDD.**
- **RED** — Write: `tests/bats/contracts/database.bats` and fixtures (`metadata.namespace: src-team-payments`, `target: Target/azure-dev-scus`). Valid: `minimal.yaml` (target, `engine: postgres`), `ha-large.yaml` (`size: large`, `ha: true`, `version: "15"`). Default check: export of `minimal.yaml` shows `version: "16"`, `size: small`, `ha: false`. Invalid: `engine-not-postgres.yaml` (`mysql`), `missing-engine.yaml`, `version-as-number.yaml` (`16`), `bad-size.yaml`, `ha-not-bool.yaml`, `missing-target.yaml`, `unknown-field.yaml` (`storageGb: 32`), `sets-resolved.yaml`, `sets-status.yaml`. Cases: `vet_request_dir`, `assert_imports_only_kernel capabilities/data/database`. Run: `bats tests/bats/contracts/database.bats` → must FAIL (`#Database` undefined).
- **GREEN** — Implement: `schema.cue`, `rules.cue`. Run: `bats tests/bats/contracts/database.bats`, `task test:contracts`, and `git diff --exit-code "$(git merge-base origin/main HEAD)" -- kernel/` → all must PASS (exit 0).
- **REFACTOR** — Comment each field with PRD §6.4; tests stay green.

**Done when.**
- [ ] `#Database` matches PRD §6.4; every fixture behaves as named.
- [ ] `git diff --exit-code "$(git merge-base origin/main HEAD)" -- kernel/` exits 0 on this branch.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether `engine` should later allow more values (out of scope for v1: only `postgres`).

#### TK-0210 — Write the `Database` `capability.yaml` and the "no kernel change" proof check

| Field | Value |
|---|---|
| Parent | ST-02-04-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 1h |
| Depends on | TK-0209, ST-01-02-02 |
| Refs | K-02, K-05, K-07, R2 |
| Files | `capabilities/data/database/capability.yaml`, `tests/bats/contracts/database.bats`, `tests/bats/contracts/no-kernel-change.bats` |

**Goal.** The catalog entry exists, and a reusable proof check shows the Database work changed no file under `kernel/`.

**Context.** `capability.yaml`: `metadata.name: database`, `owner: Actor/opencp-core`, `spec.title: Database`, `domain: data`, `lifecycle: experimental`, `schema: "#Database"`, `outputs: [host, port, secretRef]` (PRD §6.4). The proof (PRD §6.4, "adding Database must need no change under `kernel/`") is a bats file that runs `git diff --exit-code "$(git merge-base "${BASE_REF:-origin/main}" HEAD)" -- kernel/` and asserts exit 0. It is a guard that is meaningful on the Database PR branch (run it in the PR and paste the output into the PR and `tracker.md`). It is not part of `task test` (it would block every future kernel PR); run it explicitly.

**Steps.**
1. Add capability cases and write `no-kernel-change.bats`. 2. Run, see the capability cases fail. 3. Write `capability.yaml`. 4. Run all; run the proof check.

**TDD.**
- **RED** — Write: new cases in `tests/bats/contracts/database.bats`: `capability.yaml` passes `#Capability`; `schema` names `#Database`, which exists; outputs equal `[host, port, secretRef]`; the "three files per contract" check passes for `database`. Write `tests/bats/contracts/no-kernel-change.bats` (one case, as above; plus a self-test that sets `BASE_REF` to a commit before `kernel/` existed and expects failure). Run: `bats tests/bats/contracts/database.bats` → must FAIL (`capability.yaml` missing).
- **GREEN** — Implement: `capability.yaml`. Run: `bats tests/bats/contracts/database.bats`, `task test:contracts`, then `bats tests/bats/contracts/no-kernel-change.bats` → all must PASS.
- **REFACTOR** — Exclude `no-kernel-change.bats` from the default `task test:contracts` glob if needed, and say so in the file header; tests stay green.

**Done when.**
- [ ] `capability.yaml` validates; outputs match PRD §6.4.
- [ ] `bats tests/bats/contracts/no-kernel-change.bats` passes on the Database PR branch; output pasted in the PR.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Runners and CI have `origin/main` fetched with enough history for `git merge-base` (shallow clones need `fetch-depth: 0`).
