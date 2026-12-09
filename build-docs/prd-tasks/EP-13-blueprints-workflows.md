# EP-13 — Blueprints, Workflows, Personas

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Fill in the three M2 Menu kinds with real content. Six default Personas give each type of person a view of the Menu, and every Capability and Blueprint says who may see it (`visibleTo`). The first Blueprint, `TeamEnvironment`, wires one `TeamSpace` and one `ResourceGroup` together through the frozen `#Expand` interface (D-z). The two request pipelines become tool-neutral `Workflow` objects that the compiler (ST-08-06-01, lane B, not in this epic) turns into GitHub Actions and Tekton files.
**Lanes.** A   **Milestones.** M2   **Task range.** TK-1301..TK-1399
**Exit criteria (M1).** n/a
**Exit criteria (M2).**
- `defaults/personas/` holds exactly six Personas that validate as `kind: Persona`.
- Every `capability.yaml` and `blueprint.yaml` has a non-empty `visibleTo` whose entries resolve to existing Personas.
- `blueprints/team-environment/` expands a `TeamEnvironment` Request into a `TeamSpace` and a `ResourceGroup` Request that match committed golden files byte for byte, in the declared `order`, and each part is type-checked against its contract.
- `workflows/request-pr.yaml` and `workflows/request-merge.yaml` validate as `kind: Workflow`, and every step calls a frozen `task` target.

```
 TeamEnvironment Request (blueprints.opencp.dev/v1alpha1)
        |  #Expand (blueprints/team-environment/expand.cue)
        v
 out.teamspace     -> TeamSpace Request      (tenancy.opencp.dev/v1alpha1)   order[0]
 out.resourcegroup -> ResourceGroup Request  (cloud.opencp.dev/v1alpha1)     order[1]
        |
        v  render step 3..6 (ST-06-03-01, lane B): one final manifest per part
```

## FT-13-01 — Personas

Six default Personas and the `visibleTo` field set on every orderable item, so persona pages (ST-04-05-01) and agents can show each person only what they can order.

### ST-13-01-01 — Six default Personas; `visibleTo` set on every Capability and Blueprint

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | A |
| Tasks | TK-1301, TK-1302 |

**Story.** As an app developer, I want the Menu filtered to what my role can order, so that I do not wade through platform-only items.

**Acceptance criteria.**
- Given `defaults/personas/`, when `task catalog:build` runs, then exactly six Personas validate: `platform-engineer`, `sre`, `app-developer`, `secops`, `ml-engineer`, `leadership`.
- Given every `capability.yaml` and `blueprint.yaml`, when the coverage test runs, then each has a non-empty `visibleTo` and every entry names an existing Persona.
- Given a `visibleTo` entry naming an unknown Persona, when `task catalog:build` runs, then it fails naming the file and field.

#### TK-1301 — Add the six default Personas

| Field | Value |
|---|---|
| Parent | ST-13-01-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | ST-01-02-04, ST-04-01-01 |
| Refs | K-01, K-02, K-03, R1 |
| Files | `defaults/personas/platform-engineer.yaml`, `defaults/personas/sre.yaml`, `defaults/personas/app-developer.yaml`, `defaults/personas/secops.yaml`, `defaults/personas/ml-engineer.yaml`, `defaults/personas/leadership.yaml`, `tests/bats/kernel/personas.bats` |

**Goal.** Six Persona objects exist in `defaults/personas/` and pass the kernel schema.

**Context.** `Persona` is a kernel kind (`catalog.opencp.dev/v1alpha1`, PRD 4.3) with `spec.title` and `spec.description`; its schema comes from ST-01-02-04. Default Personas live in `defaults/personas/`; customers add their own in `custom/personas/`. Each file uses the envelope (K-03): `apiVersion`, `kind: Persona`, `metadata.name` (the file name without `.yaml`), `metadata.owner`, `spec`. Descriptions are one or two plain sentences on what that person orders and why.

**Steps.**
1. Write `tests/bats/kernel/personas.bats` first: the set of names in `defaults/personas/` equals the six names exactly; each file's `metadata.name` equals its file name; each file vets against `#Persona`; `task catalog:build` passes.
2. Write the six YAML files.

**TDD.**
- **RED** — Write: `tests/bats/kernel/personas.bats`. Cases: six names present; name equals file name; each vets against `#Persona`. Run: `bats tests/bats/kernel/personas.bats` → must FAIL (`defaults/personas/` is empty).
- **GREEN** — Implement: the six Persona files. Run: `bats tests/bats/kernel/personas.bats && task catalog:build` → must PASS.
- **REFACTOR** — Make descriptions the same length and tone; tests stay green.

**Done when.**
- [ ] Exactly six Persona files exist with the listed names.
- [ ] `task catalog:build` validates them and the catalog index lists six Personas.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The `cue vet` command form for checking a YAML file against one definition in the kernel package (answered in ST-00-03-01). The `metadata.owner` Actor that resolves in the core catalog.

#### TK-1302 — Set `visibleTo` on every Capability, with a coverage test

| Field | Value |
|---|---|
| Parent | ST-13-01-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-1301, ST-02-01-01, ST-02-02-01, ST-02-03-02, ST-02-04-01 |
| Refs | K-01, K-04, R1, R3 |
| Files | `tests/bats/contracts/visibility.bats`, `capabilities/tenancy/teamspace/capability.yaml`, `capabilities/cloud/resourcegroup/capability.yaml`, `capabilities/compute/k8scluster/capability.yaml`, `capabilities/data/database/capability.yaml` |

**Goal.** Every Capability says which Personas can see it, and a test fails if any Capability or Blueprint is missing `visibleTo` or names an unknown Persona.

**Context.** `visibleTo` is a Capability field (PRD 4.3). Entries are typed references `Persona/<name>` (K-04), so a broken one also fails `catalog:build`. The test globs `capabilities/**/capability.yaml` and `blueprints/**/blueprint.yaml`, so the Blueprint added in TK-1303 is covered automatically. Mapping (confirmed by the lead, Q-29, PRD D-ai):

| Item | Visible to |
|---|---|
| `TeamSpace` | platform-engineer, sre, app-developer, ml-engineer, secops, leadership |
| `ResourceGroup` | platform-engineer, sre, app-developer, ml-engineer, secops, leadership |
| `K8sCluster` | platform-engineer, sre, secops, leadership |
| `Database` | platform-engineer, sre, app-developer, ml-engineer, secops, leadership |
| `TeamEnvironment` (TK-1303) | platform-engineer, app-developer, ml-engineer, secops, leadership |

`secops` and `leadership` see every item, read-only. Personas are a view, not a fence: what a team may order is still decided by gate 3, gate 5 and PR approval.

**Steps.**
1. Write `tests/bats/contracts/visibility.bats`: for each matched file, `visibleTo` is a non-empty list; each entry matches `Persona/<name>` and `defaults/personas/<name>.yaml` (or `custom/personas/`) exists; then run `task catalog:build`.
2. Add `visibleTo` to the four `capability.yaml` files per the table.

**TDD.**
- **RED** — Write: `tests/bats/contracts/visibility.bats`. Cases: missing `visibleTo`; empty list; unknown Persona (temp copy of one capability with `Persona/nobody`). Run: `bats tests/bats/contracts/visibility.bats` → must FAIL (no Capability has `visibleTo` yet).
- **GREEN** — Implement: `visibleTo` on the four Capabilities. Run: `bats tests/bats/contracts/visibility.bats && task catalog:build && task catalog:check` → must PASS (regenerate `_generated/` through lane B's `task catalog:build` if the index changes).
- **REFACTOR** — Sort `visibleTo` entries by name in every file; tests stay green.

**Done when.**
- [ ] All four Capabilities have `visibleTo` per the confirmed table.
- [ ] The test fails on a missing, empty or unknown `visibleTo`, and passes on `main`.
- [ ] `task catalog:check` is green (generated index updated in the same PR).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The exact type of `visibleTo` in the `#Capability` schema (list of `#Ref` to `Persona/<name>` assumed) from ST-01-02-02. The Capability folder names (`teamspace`, `resourcegroup`, `k8scluster`, `database`) as created in EP-02.

## FT-13-02 — Blueprint

The first Blueprint, `TeamEnvironment`: one Request that gives a team a `TeamSpace` on a cluster and a `ResourceGroup` in Azure (D-z), expanded by the frozen `#Expand` interface and checked against both contracts.

### ST-13-02-01 — `TeamEnvironment` Blueprint (`#Expand` → TeamSpace + ResourceGroup) with golden expansion

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | A |
| Tasks | TK-1303, TK-1304, TK-1305 |

**Story.** As an app developer, I want to order a whole team environment with one small Request, so that I get my namespace and my resource group together without writing two files.

**Acceptance criteria.**
- Given a valid `TeamEnvironment` Request, when `#Expand` is evaluated, then `out` holds exactly `teamspace` (a `TeamSpace` Request) and `resourcegroup` (a `ResourceGroup` Request), equal to the golden files byte for byte, and `order` is `["teamspace", "resourcegroup"]`.
- Given an invalid `TeamEnvironment` Request (unknown field, bad `purpose`, missing tag, sets `resolved`), when it is validated, then it fails.
- Given a wrong field name inside `expand.cue`, when the package is evaluated, then CUE fails because the part does not match its contract.
- Given the Blueprint package, when `task lint:layers` runs, then it imports only `opencp.dev/core` packages (kernel and capabilities).

#### TK-1303 — Write the `TeamEnvironment` input schema and `blueprint.yaml`

| Field | Value |
|---|---|
| Parent | ST-13-02-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-1301, TK-1302, ST-01-02-04, ST-02-01-01, ST-02-02-01 |
| Refs | D-s, D-w, D-z, K-06, K-08, K-12, R5, BL-002 |
| Files | `blueprints/team-environment/blueprint.yaml`, `blueprints/team-environment/schema.cue`, `tests/fixtures/blueprints/team-environment/valid/`, `tests/fixtures/blueprints/team-environment/invalid/`, `tests/bats/contracts/blueprint-team-environment.bats` |

**Goal.** A `TeamEnvironment` Request has a CUE schema that accepts good input and rejects bad input, and the Blueprint is a valid catalog object.

**Context.** A Request's `kind` is the Blueprint kind, no wrapper (K-08). API group `blueprints.opencp.dev/v1alpha1` (D-s). The input embeds the kernel `#Envelope` and `#RequestSpec` like a contract does (PRD 6.5), so `spec.target` is required and `spec.resolved` is forbidden from a person. Proposed input `spec` (it only carries what the two parts need):

```cue
#TeamEnvironment: {
	apiVersion: "blueprints.opencp.dev/v1alpha1"
	kind:       "TeamEnvironment"
	metadata: #Metadata                           // the Source's control namespace (D-w)
	spec: {
		#RequestSpec                              // embedded (definitions are closed, PRD 6.1)
		team:        #Ref                          // Actor/<team>
		cloudTarget: *target | #Ref               // Target for the ResourceGroup; defaults to spec.target
		access:      *"edit" | "view" | "admin"
		quota?: {cpu?: string, memory?: string, pods?: int}
		purpose:     string & =~"^[a-z0-9-]{3,40}$"
		tags: {applicationname: string & !="", businessowner: string & !="", environment: string & !="", ...}
		lock:        *false | bool
	}
}
```

`spec.target` is the cluster Target for the `TeamSpace`. A `ResourceGroup` needs an Azure Target; if the cluster Target has `cloud: azure` and a region, it can serve both, so `cloudTarget` defaults to `target`. `blueprint.yaml` (kind `Blueprint`, PRD 4.3): `title`, `kind: TeamEnvironment`, `apiVersion`, `package`, `parts: [{id: teamspace, capability: Capability/teamspace}, {id: resourcegroup, capability: Capability/resourcegroup}]` (no `dependsOn`: the two parts are independent), and `visibleTo` from the TK-1302 table.

**Steps.**
1. Fixtures first. Valid: `team-payments-env.yaml` (minimal), `team-payments-env-cloud-target.yaml` (sets `cloudTarget`). Invalid, each named for the rule it breaks: `unknown-field.yaml`, `bad-purpose.yaml`, `missing-businessowner.yaml`, `sets-resolved.yaml`, `missing-target.yaml`.
2. Write `tests/bats/contracts/blueprint-team-environment.bats` (schema cases only in this task).
3. Write `schema.cue` importing only kernel schema packages.
4. Write `blueprint.yaml`.

**TDD.**
- **RED** — Write: the fixtures and the bats file. Cases: each valid fixture vets against `#TeamEnvironment`; each invalid fixture fails. Run: `bats tests/bats/contracts/blueprint-team-environment.bats` → must FAIL (`#TeamEnvironment` is not defined).
- **GREEN** — Implement: `schema.cue`, `blueprint.yaml`. Run: `bats tests/bats/contracts/blueprint-team-environment.bats tests/bats/contracts/visibility.bats && task catalog:build` → must PASS.
- **REFACTOR** — Reuse the contracts' `quota` and `tags` definitions by import instead of copying, if their packages expose them; tests stay green.

**Done when.**
- [ ] All valid fixtures pass and all invalid fixtures fail, each for its named reason.
- [ ] `blueprint.yaml` validates as `kind: Blueprint` and has `visibleTo`.
- [ ] `tests/bats/contracts/visibility.bats` passes with the Blueprint included.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** (1) The meaning and format of `Blueprint.spec.package` (CUE import path of this folder assumed, for example `opencp.dev/core/blueprints/team-environment`). (2) The Capability is `Capability/teamspace` (D-ad); confirm EP-02 used that name. (3) The demo ResourceGroup Target is `Target/azure-sandbox-dev` (D-ae), separate from the cluster Target, so a demo `TeamEnvironment` Request sets `cloudTarget` explicitly. (4) That `*target | #Ref` can refer to the sibling field `target` that comes from the embedded `#RequestSpec`.

#### TK-1304 — Implement `#Expand` for `TeamEnvironment` with golden expansion

| Field | Value |
|---|---|
| Parent | ST-13-02-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 3h |
| Depends on | TK-1303 |
| Refs | D-z, K-08, K-16, K-17, R5 |
| Files | `blueprints/team-environment/expand.cue`, `tests/golden/blueprints/team-environment/`, `tests/bats/contracts/blueprint-team-environment.bats` |

**Goal.** `expand.cue` turns a `TeamEnvironment` Request into one `TeamSpace` and one `ResourceGroup` Request that match golden files, in a fixed order.

**Context.** `#Expand` is frozen (PRD 13.3): `input: _`, `out: [ID=string]: _`, `order: [...string]`. `input` is the `TeamEnvironment` Request; each `out` value must unify with the contract definition (`#TeamSpace`, `#ResourceGroup`), so a wrong field name is a compile error. The render (ST-06-03-01) runs this at step 3 and fills each part at step 5; parts link by reference, never by value (PRD 8.3). Mapping:

| Part field | From |
|---|---|
| both `metadata.name` | `input.metadata.name` |
| both `metadata.namespace` | `input.metadata.namespace` |
| `teamspace.spec.target` | `input.spec.target` |
| `teamspace.spec.team`, `.access`, `.quota` | same-named input fields (quota only if set; contract defaults apply) |
| `resourcegroup.spec.target` | `input.spec.cloudTarget` |
| `resourcegroup.spec.purpose`, `.tags`, `.lock` | same-named input fields |

Neither part sets `resolved`; that is the render's job. Golden files are sorted-key YAML from `cue export`. If `#Expand` is not yet in `kernel/schema/` (it is frozen in `docs/interfaces.md`; an EP-01 task may add it), add `kernel/schema/expand.cue` with the frozen text in this task and say so in the PR.

**Steps.**
1. Write the golden files first by hand from the mapping: `tests/golden/blueprints/team-environment/team-payments-env.out.yaml`, `team-payments-env.order.json`, and the same pair for `team-payments-env-cloud-target`.
2. Add expansion cases to `tests/bats/contracts/blueprint-team-environment.bats`: for each valid fixture, `cue export` of `out` and of `order` equals its golden byte for byte; export twice gives the same bytes; `order` covers exactly the keys of `out` and matches the `parts` ids in `blueprint.yaml`.
3. Write `expand.cue`: import the two contract packages and the kernel; embed `#Expand`; `input: #TeamEnvironment` (`in` is a CUE keyword, so the frozen field is `input`, PRD 13.3); build `out.teamspace` and `out.resourcegroup`; `order: ["teamspace", "resourcegroup"]`.

**TDD.**
- **RED** — Write: the golden files and expansion cases. Run: `bats tests/bats/contracts/blueprint-team-environment.bats` → must FAIL (`expand.cue` does not exist, so `out` is not defined).
- **GREEN** — Implement: `expand.cue`. Run: `bats tests/bats/contracts/blueprint-team-environment.bats` → must PASS.
- **REFACTOR** — Remove any repeated field copying with a small `let`; goldens unchanged; tests stay green.

**Done when.**
- [ ] Both valid inputs expand to their goldens byte for byte, twice in a row.
- [ ] `order` equals `["teamspace", "resourcegroup"]` and matches the `parts` ids.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The exact `cue export` command that feeds a YAML input into `input` and exports `out` (for example a fixture with a top-level `input:` key, or `-l`), as answered in ST-00-03-01. Import paths of the contract packages inside module `opencp.dev/core@v0`.

#### TK-1305 — Add type-safety and layer tests for the Blueprint

| Field | Value |
|---|---|
| Parent | ST-13-02-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | TK-1304, ST-04-04-02 |
| Refs | K-05, K-12, R5 |
| Files | `tests/fixtures/blueprints/team-environment/broken-expand/`, `tests/bats/contracts/blueprint-team-environment.bats` |

**Goal.** Tests prove that a mistake in `expand.cue` cannot produce a part that breaks its contract, and that the Blueprint imports no tool.

**Context.** Archive plan A7: "a wrong field name in `expand.cue` fails to compile". The broken copies live under `tests/fixtures/` so they are never part of the real catalog. The layer rule (K-12) allows `blueprints/` to import only `opencp.dev/core` (kernel and capabilities).

**Steps.**
1. Create `broken-expand/wrong-field/expand.cue` (copy of the real one with `spec.quota.cpus` instead of `cpu`) and `broken-expand/wrong-type/expand.cue` (sets `resourcegroup.spec.lock: "yes"`), each with a copy of `schema.cue`.
2. Add cases: evaluating each broken package fails with a CUE error naming the field; `task lint:layers` passes on `blueprints/`; a temp copy that imports `opencp.dev/imports/x` fails `task lint:layers`.

**TDD.**
- **RED** — Write: the bats cases first. Cases: `wrong-field` evaluation fails and the error names `cpus`; `wrong-type` evaluation fails and the error names `lock`; temp tool import fails `task lint:layers`. Run: `bats tests/bats/contracts/blueprint-team-environment.bats` → must FAIL (the `broken-expand/` fixture folders do not exist yet).
- **GREEN** — Implement: the two broken fixture packages. Run: `bats tests/bats/contracts/blueprint-team-environment.bats && task lint:layers` → must PASS (CUE rejects both for the named field; the real Blueprint stays green).
- **REFACTOR** — Name each broken fixture for the mistake it holds; tests stay green.

**Done when.**
- [ ] Both broken packages fail evaluation, naming the bad field.
- [ ] `task lint:layers` is green and fails on a tool import in a temp copy.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** That `lint:layers` (ST-04-04-02) skips `tests/fixtures/` so the broken copies do not fail it.

## FT-13-03 — Workflows

The two request pipelines written as tool-neutral `Workflow` objects. Each step calls one frozen `task` target. These files are the input to the workflow compiler (ST-08-06-01, lane B); the compiler is not built here.

### ST-13-03-01 — `request-pr` and `request-merge` as Workflow objects (input to the compiler in ST-08-06-01)

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | A |
| Tasks | TK-1306, TK-1307 |

**Story.** As a platform engineer, I want the PR and merge pipelines described once without naming a CI tool, so that the same steps can be compiled for GitHub Actions or Tekton.

**Acceptance criteria.**
- Given `workflows/request-pr.yaml` and `workflows/request-merge.yaml`, when `task catalog:build` runs, then both validate as `kind: Workflow`.
- Given any Workflow step, when the lint test runs, then its `run` is a frozen `task` target name, step ids are unique, and every `needs` names an earlier step.
- Given the M1 reusable workflows (ST-08-04-01, ST-08-05-01), when compared with the Workflow objects, then the steps and their order are the same.

#### TK-1306 — Write the `request-pr` Workflow and the Workflow lint test

| Field | Value |
|---|---|
| Parent | ST-13-03-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2h |
| Depends on | ST-01-02-04, ST-08-04-01, ST-00-02-02 |
| Refs | K-25, D-f, D-t, R8 |
| Files | `workflows/request-pr.yaml`, `tests/bats/kernel/workflows.bats` |

**Goal.** The PR-time pipeline exists as a `Workflow` object whose steps match the M1 reusable workflow `opencp-request-pr`, and a lint test guards every Workflow.

**Context.** `Workflow` (PRD 4.3): `inputs`, `steps[{id, run, args, needs}]`; a step may only call a `task` (ST-01-02-04). CI logic lives in Taskfile targets (K-25). The M1 reusable workflow (PRD 8.1 lines 2–5) runs `task request:validate` (gates 1–3), then `task request:render --dry-run` (gate 4 + 5), then posts a check run and PR comment through the github adapter. `inputs` mirror the frozen reusable-workflow inputs (PRD 13.3 item 9) and the `CUSTOM` / `STATE_ROOT` task parameters (PRD 13.4). Read `.github/workflows/opencp-request-pr.yml` and copy its step order exactly. The report steps call `git:set-status` and `git:comment-pr` (PRD 13.4; each calls the bound `git-platform` adapter). If any other step there does not call a `task` target, do not invent a target: stop and raise it in `backlogs.md`.

**Steps.**
1. Write `tests/bats/kernel/workflows.bats` first: each `workflows/*.yaml` vets against `#Workflow`; each `steps[].run` is in the frozen target list (from `task --list-all` output); ids unique; each `needs` entry is an earlier id; the step `run` sequence of `request-pr.yaml` equals the `task` calls found in `.github/workflows/opencp-request-pr.yml`, in order.
2. Write `workflows/request-pr.yaml`: steps `validate` (`run: request:validate`), `render-dry-run` (`run: request:render`, `args: [--dry-run]`, `needs: [validate]`), then `report-status` (`run: git:set-status`, `needs: [render-dry-run]`) and `comment` (`run: git:comment-pr`, `needs: [render-dry-run]`).

**TDD.**
- **RED** — Write: `tests/bats/kernel/workflows.bats`. Cases: schema vet; task-only `run`; unique ids; `needs` order; same step sequence as the reusable workflow; plus a temp Workflow with `run: "curl http://x"` that must be rejected. Run: `bats tests/bats/kernel/workflows.bats` → must FAIL (`workflows/request-pr.yaml` does not exist).
- **GREEN** — Implement: `workflows/request-pr.yaml`. Run: `bats tests/bats/kernel/workflows.bats && task catalog:build` → must PASS.
- **REFACTOR** — Give each step a one-line `description` only if `#Workflow` allows it; tests stay green.

**Done when.**
- [ ] `workflows/request-pr.yaml` validates and its steps match `opencp-request-pr` in order.
- [ ] A step whose `run` is not a frozen task target fails the lint test.
- [ ] Any non-`task` step found in the reusable workflow is recorded in `backlogs.md`, not worked around.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The exact `#Workflow` field names and how `args` and `inputs` are typed (ST-01-02-04). The reusable workflow input names (frozen item 9 in `docs/interfaces.md`). That `task --list-all` prints names in a parseable form (`--json` flag on the pinned Task version).

#### TK-1307 — Write the `request-merge` Workflow

| Field | Value |
|---|---|
| Parent | ST-13-03-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | TK-1306, ST-08-05-01 |
| Refs | K-16, K-21, K-25, D-x, D-aa, R7, R8 |
| Files | `workflows/request-merge.yaml`, `tests/bats/kernel/workflows.bats` |

**Goal.** The merge-time pipeline exists as a `Workflow` object whose steps match the M1 reusable workflow `opencp-request-merge`.

**Context.** PRD 8.1 lines 7–8 and D-t: on push to `main`, `task request:validate` (re-check gates 1–3), then `task request:render` (gate 5 + render), then `task state:commit` with the `opencp-state-writer` token, one run at a time (concurrency group `opencp-state`, PRD 8.3). Serial running is an engine setting the compiler must emit; if `#Workflow` has a field for it (for example a concurrency key), set it; if not, note it in `backlogs.md` for ST-08-06-01. The token is not a Workflow concern: the compiled file gets it from the runner's mounted secret (D-x).

**Steps.**
1. Add a case to `tests/bats/kernel/workflows.bats`: the step sequence of `request-merge.yaml` equals the `task` calls in `.github/workflows/opencp-request-merge.yml`, in order.
2. Write `workflows/request-merge.yaml`: steps `validate` (`run: request:validate`), `render` (`run: request:render`, `needs: [validate]`), `commit` (`run: state:commit`, `needs: [render]`); inputs mirror the reusable workflow.

**TDD.**
- **RED** — Write: the new bats case. Run: `bats tests/bats/kernel/workflows.bats` → must FAIL (`workflows/request-merge.yaml` does not exist).
- **GREEN** — Implement: `workflows/request-merge.yaml`. Run: `bats tests/bats/kernel/workflows.bats && task catalog:build` → must PASS.
- **REFACTOR** — Keep input names identical between the two Workflows where they mean the same thing; tests stay green.

**Done when.**
- [ ] `workflows/request-merge.yaml` validates and its steps match `opencp-request-merge` in order.
- [ ] The "run one at a time" need is either set in the Workflow or recorded in `backlogs.md` for the compiler.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether `#Workflow` (ST-01-02-04) has a field for serial runs / concurrency.
