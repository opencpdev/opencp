# EP-03 — Policies (global rules, runtime admission)

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Give openCP its context rules (K-06): checks that need more than the Request itself, such as the Target's `env` or region. Each Policy is a catalog object (`kind: Policy`) plus a rule file. PR-time rules use the CUE engine and the frozen `#Check` interface, and gate 5 (ST-05-03-01, lane B) runs them on the rendered manifest. In M2 a Kyverno admission policy adds a runtime guard so hand-applied openCP objects are rejected in the cluster.
**Lanes.** A, U   **Milestones.** M1, M2   **Task range.** TK-0301..TK-0399
**Exit criteria (M1).**
- `kernel/schema/check.cue` holds the frozen `#Check` definition, and a sample rule that breaks it fails `cue vet`.
- The six demo Policies (`rg-location-allowed`, `rg-mandatory-tags`, `teamspace-quota-ceiling`, `teamspace-no-admin-on-prod`, `teamspace-namespace-allowed`, `report-extensions`) each have `policy.yaml` + `rule.cue`, and each rule passes on every `pass-*.yaml` fixture and reports a violation on every `fail-*.yaml` fixture, run directly with `cue`.
- No Policy rule imports anything outside `opencp.dev/core` (K-12).
**Exit criteria (M2).**
- The four v1 Policies (`prod-clusters-must-be-ha`, `deletion-protection-prod`, `stateful-prod-orphans`, `report-passthrough`) behave on their fixtures.
- The Kyverno policy "openCP kinds must carry `opencp.dev/source`" passes `kyverno test` offline, is live on the control-plane cluster, rejects a hand-applied XR and accepts a rendered XR.

How a CUE Policy is laid out and tested (used by every M1 and M2 cue task):

```
 policies/<name>/policy.yaml      kind: Policy  (tier, appliesTo, rule.engine: cue, rule.ref: ./rule.cue)
 policies/<name>/rule.cue         embeds core #Check; computes violations from input.{manifest,target,source}
 tests/fixtures/policies/<name>/
     pass-<case>.yaml             top-level  input: {manifest, target, source}   -> violations == []
     fail-<case>.yaml             same shape                                 -> violations != []
     fail-<case>.expect           one line: a substring the violation text must contain

 tests/bats/policies/policies.bats  (from TK-0301)
     for each fixture:  cue export policies/<name>/rule.cue <fixture> -e violations --out json
```

## FT-03-01 — Global policies

The `#Check` interface in the kernel, the six demo Policies for M1, and the four v1 Policies for deletion, HA and passthrough in M2. All are tool-free CUE rules checked at PR time by gate 5.

### ST-03-01-01 — `#Check` interface + demo Policies: `rg-location-allowed`, `rg-mandatory-tags`, `teamspace-quota-ceiling`, `teamspace-no-admin-on-prod`, `teamspace-namespace-allowed` (enforced), `report-extensions` (optional)

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | A |
| Tasks | TK-0301, TK-0302, TK-0303, TK-0304, TK-0305, TK-0306, TK-0307, TK-0315 |

**Story.** As a platform engineer, I want org rules written once as Policies with a fixed rule interface, so that every Request is checked against the Target and Source it lands on before merge.

**Acceptance criteria.**
- Given a rule file that embeds `#Check`, when it is run with `cue` against a fixture `input: {manifest, target, source}`, then it prints a `violations` list of strings.
- Given each demo Policy, when it runs against its `pass-*` fixtures, then `violations` is empty; when it runs against its `fail-*` fixtures, then `violations` is not empty and names the problem.
- Given the five enforced Policies and `report-extensions`, when `task catalog:build` runs, then all six validate as `kind: Policy` with the right `tier`.
- Given any rule file under `policies/`, when the layer check runs, then it imports only `opencp.dev/core` packages.

#### TK-0301 — Add `#Check` to the kernel and the shared Policy test harness

| Field | Value |
|---|---|
| Parent | ST-03-01-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2h |
| Depends on | ST-00-04-01, ST-00-03-01, ST-00-02-02, ST-01-02-02 |
| Refs | K-06, K-12, K-24, R4, D-q |
| Files | `kernel/schema/check.cue`, `tests/fixtures/kernel/check/`, `tests/bats/policies/policies.bats` |

**Goal.** The frozen `#Check` definition exists in the core CUE module, and one bats file can test any CUE Policy against its pass and fail fixtures.

**Context.** PRD 13.3 freezes `#Check: { input: {manifest: _, target: _, source: _}, violations: [...string] }` (the field is `input`, because `in` is a CUE keyword). Gate 5 (ST-05-03-01, lane B) fails when an `enforced` or `default` Policy returns a non-empty `violations` (PRD 8.2). `input.manifest` is the rendered final manifest (with `spec.resolved` filled), `input.target` is the full `Target` object, `input.source` is the full `Source` object. Copy the text exactly from `docs/interfaces.md`. If an EP-01 task already added `#Check` to `kernel/schema/`, do not add a second copy: only add the fixtures and the harness. The harness drives every later task in this epic, so it must also catch a Policy that has no fixtures.

**Steps.**
1. Create `kernel/schema/check.cue` in the kernel schema package with `#Check` exactly as frozen.
2. Create `tests/fixtures/kernel/check/good-rule.cue` (embeds `#Check`, returns one violation when `input.manifest.spec.x == "bad"`) with `good-pass.yaml` and `good-fail.yaml` inputs.
3. Create `tests/fixtures/kernel/check/bad-rule-violations-not-strings.cue` (sets `violations: [1]`).
4. Write `tests/bats/policies/policies.bats`:
   - kernel cases: good rule passes/fails as expected; bad rule fails `cue vet`;
   - Policy cases: for every `policies/*/policy.yaml` with `rule.engine: cue`, require `tests/fixtures/policies/<name>/` with at least one `pass-*.yaml` and one `fail-*.yaml`; for every fixture directory, require `policies/<name>/rule.cue`;
   - for each `pass-*.yaml`: `cue export policies/<name>/rule.cue <fixture> -e violations --out json` prints `[]`;
   - for each `fail-*.yaml`: output is a non-empty list and contains the text in the matching `.expect` file.
5. Policies whose `rule.engine` is not `cue` (for example `kyverno`, TK-0312) are skipped by the harness.

**TDD.**
- **RED** — Write: `tests/bats/policies/policies.bats` and the `tests/fixtures/kernel/check/` files. Cases: `good-pass` → `[]`; `good-fail` → one violation; `bad-rule-violations-not-strings` → `cue vet` fails. Run: `bats tests/bats/policies/policies.bats` → must FAIL (`#Check` is not defined, so the good rule does not compile).
- **GREEN** — Implement: `kernel/schema/check.cue`. Run: `bats tests/bats/policies/policies.bats` → must PASS (no Policies exist yet, so only kernel cases run).
- **REFACTOR** — Move the shared bats helpers (`run_rule`, `assert_empty`, `assert_contains`) to the top of the file; tests stay green.

**Done when.**
- [ ] `kernel/schema/check.cue` matches the frozen text in `docs/interfaces.md` byte for byte (apart from package line and comments).
- [ ] `bats tests/bats/policies/policies.bats` passes and is picked up by `task test`.
- [ ] A Policy directory without fixtures, or fixtures without a rule, makes the harness fail (checked once by hand with a temp folder, then removed).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** (1) The frozen field is `input` (PRD 13.3; `in` is a CUE keyword). Prove a rule can refer to `input.manifest` and write the pattern in `docs/decisions.md`. (2) The exact import path of the kernel package from inside module `opencp.dev/core@v0` (for example `opencp.dev/core/kernel/schema`). (3) That `cue export <file.cue> <data.yaml> -e violations --out json` unifies the YAML at the root, as answered in ST-00-03-01. (4) Whether a rule can add hidden fields (`_allowed`) next to an embedded closed `#Check`.

#### TK-0302 — Write Policy `rg-location-allowed`

| Field | Value |
|---|---|
| Parent | ST-03-01-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | TK-0301, ST-02-02-01 |
| Refs | K-06, K-24, R4 |
| Files | `policies/rg-location-allowed/policy.yaml`, `policies/rg-location-allowed/rule.cue`, `tests/fixtures/policies/rg-location-allowed/` |

**Goal.** A `ResourceGroup` whose region is not in the allowed list fails gate 5.

**Context.** PRD 6.2 lists this as an `enforced` M1 Policy. The region comes from `input.manifest.spec.resolved.region` (filled by the render from the Target, PRD 6.5). If it is missing there, fall back to `input.target.spec.region`. If both are missing, report a violation (an unknown region is never allowed). The allowed list is a hidden field in the rule with a default; the live list comes from the lead (the Azure regions used for the demo Targets).

**Steps.**
1. Write the fixtures first: `pass-allowed-region.yaml`, `pass-region-from-target.yaml`, `fail-region-not-allowed.yaml` (+ `.expect`: `not in the allowed list`), `fail-region-missing.yaml` (+ `.expect`: `region is unknown`).
2. Write `policy.yaml`: `tier: enforced`, `appliesTo.kinds: [ResourceGroup]`, `rule: {engine: cue, ref: ./rule.cue}`.
3. Write `rule.cue`: embed `#Check`; `_allowed: [...string]` with the demo regions; one violation string naming the region and the list.

**TDD.**
- **RED** — Write: the four fixtures above. Run: `bats tests/bats/policies/policies.bats` → must FAIL (fixtures exist but `policies/rg-location-allowed/rule.cue` does not).
- **GREEN** — Implement: `policy.yaml` and `rule.cue`. Run: `bats tests/bats/policies/policies.bats` → must PASS.
- **REFACTOR** — Make the violation text match the gate result `reason` style in PRD 8.2 (`"<value> is not in <list>"`); tests stay green.

**Done when.**
- [ ] All four fixtures behave as named.
- [ ] `task catalog:build` validates `policies/rg-location-allowed/policy.yaml` as a Policy.
- [ ] `rule.cue` imports only the kernel package.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The demo Azure region list (RT-03 / Q-38; recorded in `build-docs/install-facts.md`, row `regions-allowed`). How `rule.ref` is resolved (relative to the `policy.yaml` file) per `docs/interfaces.md` and ST-05-03-01. The Policy `metadata.owner` Actor that resolves in the core catalog (ST-04-01-01 fails broken refs).

#### TK-0303 — Write Policy `rg-mandatory-tags`

| Field | Value |
|---|---|
| Parent | ST-03-01-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 1h |
| Depends on | TK-0301, ST-02-02-01 |
| Refs | K-06, K-24, R4 |
| Files | `policies/rg-mandatory-tags/policy.yaml`, `policies/rg-mandatory-tags/rule.cue`, `tests/fixtures/policies/rg-mandatory-tags/` |

**Goal.** A `ResourceGroup` that lacks a required tag, or has an empty one, fails gate 5.

**Context.** The `ResourceGroup` schema already requires `applicationname`, `businessowner` and `environment` and allows more tags (PRD 6.2: "Policy can require more"). This Policy holds the required tag list as a hidden field `_required` so an org can require extra tags without changing the contract. The default list is the three schema tags; checking them again here is intentional, so the Policy stays correct if the schema relaxes later.

**Steps.**
1. Fixtures first: `pass-all-tags.yaml`, `pass-extra-tags.yaml`, `fail-missing-businessowner.yaml` (+ `.expect`: `businessowner`), `fail-empty-environment.yaml` (+ `.expect`: `environment`).
2. `policy.yaml`: `tier: enforced`, `appliesTo.kinds: [ResourceGroup]`, engine `cue`.
3. `rule.cue`: one violation per missing or empty tag, sorted by tag name so output is stable.

**TDD.**
- **RED** — Write: the four fixtures. Run: `bats tests/bats/policies/policies.bats` → must FAIL (no `rule.cue` for `rg-mandatory-tags`).
- **GREEN** — Implement: `policy.yaml`, `rule.cue`. Run: `bats tests/bats/policies/policies.bats` → must PASS.
- **REFACTOR** — Use one list comprehension for missing and empty; tests stay green.

**Done when.**
- [ ] All four fixtures behave as named; violations come out in a stable order.
- [ ] `task catalog:build` validates the Policy.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether the lead wants extra required tags (for example a cost-centre tag) in the default list for the live install; if yes, they go in `bhhc-wc/opencp` `custom/policies/`, not here.

#### TK-0304 — Write Policy `teamspace-quota-ceiling`

| Field | Value |
|---|---|
| Parent | ST-03-01-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2.5h |
| Depends on | TK-0301, ST-02-01-01 |
| Refs | K-06, K-24, R4 |
| Files | `policies/teamspace-quota-ceiling/policy.yaml`, `policies/teamspace-quota-ceiling/rule.cue`, `tests/fixtures/policies/teamspace-quota-ceiling/` |

**Goal.** A `TeamSpace` asking for more CPU, memory or pods than the ceiling fails gate 5.

**Context.** `spec.quota.cpu` and `spec.quota.memory` are Kubernetes quantity strings (defaults `"4"` and `"8Gi"`), `spec.quota.pods` is an int (PRD 6.1). CUE has no quantity type, so the rule parses the forms openCP supports: CPU as whole cores (`"4"`) or millicores (`"500m"`); memory with `Mi` or `Gi` suffix. Any other form is a violation ("unsupported quantity format"), which is safe. Ceilings are hidden fields; ceilings (approved, Q-22): CPU `16`, memory `64Gi`, pods `200`.

**Steps.**
1. Fixtures first: `pass-defaults.yaml`, `pass-millicores.yaml` (`cpu: "1500m"`), `pass-at-ceiling.yaml`, `fail-cpu-over.yaml` (+ `.expect`: `cpu`), `fail-memory-over.yaml` (`"128Gi"`, + `.expect`: `memory`), `fail-pods-over.yaml` (+ `.expect`: `pods`), `fail-unsupported-unit.yaml` (`memory: "8G"`, + `.expect`: `unsupported quantity`).
2. `policy.yaml`: `tier: enforced`, `appliesTo.kinds: [TeamSpace]`.
3. `rule.cue`: helpers `#milliCPU` and `#mebibytes` using `strings` and `strconv` from the CUE standard library (standard library imports are allowed by the layer rule; tool modules are not).

**TDD.**
- **RED** — Write: the seven fixtures. Run: `bats tests/bats/policies/policies.bats` → must FAIL (no `rule.cue` for `teamspace-quota-ceiling`).
- **GREEN** — Implement: the parse helpers and the three comparisons. Run: `bats tests/bats/policies/policies.bats` → must PASS.
- **REFACTOR** — Keep the helpers in one place inside `rule.cue`; tests stay green.

**Done when.**
- [ ] All seven fixtures behave as named.
- [ ] The rule imports only the kernel package and CUE standard library packages.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The ceiling values for the live install (ask the lead). That `lint:layers` (ST-04-04-02) treats CUE standard library imports (`strings`, `strconv`) as allowed; if not, raise it in `backlogs.md` before merging.

#### TK-0305 — Write Policy `teamspace-no-admin-on-prod`

| Field | Value |
|---|---|
| Parent | ST-03-01-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 1h |
| Depends on | TK-0301, ST-02-01-01 |
| Refs | K-06, K-24, R4 |
| Files | `policies/teamspace-no-admin-on-prod/policy.yaml`, `policies/teamspace-no-admin-on-prod/rule.cue`, `tests/fixtures/policies/teamspace-no-admin-on-prod/` |

**Goal.** A `TeamSpace` with `access: admin` on a Target whose `env` is `prod` fails gate 5.

**Context.** PRD 6.1 says this must be a Policy, not a `rules.cue` rule, because it needs the Target. Read `env` from `input.manifest.spec.resolved.env` and fall back to `input.target.spec.env`.

**Steps.**
1. Fixtures first: `pass-admin-on-dev.yaml`, `pass-edit-on-prod.yaml`, `fail-admin-on-prod.yaml` (+ `.expect`: `admin access is not allowed on prod`).
2. `policy.yaml`: `tier: enforced`, `appliesTo.kinds: [TeamSpace]`.
3. `rule.cue`: one conditional violation.

**TDD.**
- **RED** — Write: the three fixtures. Run: `bats tests/bats/policies/policies.bats` → must FAIL (no rule file).
- **GREEN** — Implement: `policy.yaml`, `rule.cue`. Run: `bats tests/bats/policies/policies.bats` → must PASS.
- **REFACTOR** — Share the "read env with fallback" pattern with TK-0302 only if it stays inside each rule file (no new shared package in this task); tests stay green.

**Done when.**
- [ ] All three fixtures behave as named.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-0306 — Write Policy `report-extensions`

| Field | Value |
|---|---|
| Parent | ST-03-01-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 1h |
| Depends on | TK-0301, ST-01-01-01 |
| Refs | K-06, K-24, R4 |
| Files | `policies/report-extensions/policy.yaml`, `policies/report-extensions/rule.cue`, `tests/fixtures/policies/report-extensions/` |

**Goal.** Any Request that uses the `spec.extensions` escape hatch is reported (not failed) at gate 5.

**Context.** `#RequestSpec.extensions?` is the escape hatch and is "reported by Policy" (PRD 6.5). Tier `optional` means gate 5 reports the violation in the PR comment but does not fail (ST-05-03-01). The violation names each top-level key under `extensions`, sorted.

**Steps.**
1. Fixtures first: `pass-no-extensions.yaml`, `pass-empty-extensions.yaml`, `fail-has-extensions.yaml` (+ `.expect`: `uses spec.extensions`).
2. `policy.yaml`: `tier: optional`, `appliesTo.kinds` = every Capability kind of M1 (`TeamSpace`, `ResourceGroup`), extended in M2 when new kinds land.
3. `rule.cue`: one violation listing the keys.

**TDD.**
- **RED** — Write: the three fixtures. Run: `bats tests/bats/policies/policies.bats` → must FAIL (no rule file).
- **GREEN** — Implement: `policy.yaml`, `rule.cue`. Run: `bats tests/bats/policies/policies.bats` → must PASS.
- **REFACTOR** — none expected; tests stay green.

**Done when.**
- [ ] All three fixtures behave as named.
- [ ] `policy.yaml` has `tier: optional`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether `#Policy.appliesTo.kinds` accepts a wildcard (`*`) so this Policy covers all kinds without edits; if not, M2 contract tasks must add their kind here (note it in `backlogs.md`).

#### TK-0307 — Check all demo Policies as catalog objects

| Field | Value |
|---|---|
| Parent | ST-03-01-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 1h |
| Depends on | TK-0302, TK-0303, TK-0304, TK-0305, TK-0306, TK-0315, ST-04-01-01 |
| Refs | K-06, K-12, K-24, R3, R4 |
| Files | `tests/bats/policies/policies-catalog.bats` |

**Goal.** One test proves the six demo Policies are valid catalog objects with the right tiers and no tool imports, so gate 5 and the catalog index can rely on them.

**Context.** `task catalog:build` (ST-04-01-01, lane B) validates every catalog YAML. This task adds a focused check for the Policy set: the six demo names are all present, each Policy listed in the test's tier table has that tier (five `enforced`, `report-extensions` `optional`; M2 tasks add their rows), every Policy's `rule.ref` points to an existing file, and no `import` in any `policies/**/*.cue` names a module outside `opencp.dev/core` or the CUE standard library. Policies not in the table are still checked for refs and imports, so M2 Policies do not break this test.

**Steps.**
1. Write `tests/bats/policies/policies-catalog.bats` with: required names present; tier table check (read with `yq`); `rule.ref` exists; import scan.
2. Run `task catalog:build` and `task lint:layers` as part of the test.

**TDD.**
- **RED** — Write: `tests/bats/policies/policies-catalog.bats`, with one temporary fixture Policy under a temp dir that imports `opencp.dev/imports/x` to prove the import scan fails. Run: `bats tests/bats/policies/policies-catalog.bats` against the temp copy → must FAIL (forbidden import found). Also run it before TK-0302..TK-0306 merge, if done early → must FAIL (names missing).
- **GREEN** — Implement: nothing new in `policies/` if earlier tasks are right; fix any tier or ref mistake found. Run: `bats tests/bats/policies/policies-catalog.bats` → must PASS.
- **REFACTOR** — Remove the temp fixture; tests stay green.

**Done when.**
- [ ] `bats tests/bats/policies/policies-catalog.bats` passes on `main`.
- [ ] `task catalog:build` and `task lint:layers` are green with the six Policies present.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The `yq` flavour pinned in `.tool-versions` (mikefarah `yq` v4 syntax assumed).

#### TK-0315 — Policy `teamspace-namespace-allowed` (enforced)

| Field | Value |
|---|---|
| Parent | ST-03-01-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | TK-0301 |
| Refs | K-06, K-11, K-24, D-w, R4 |
| Files | `policies/teamspace-namespace-allowed/policy.yaml`, `policies/teamspace-namespace-allowed/rule.cue`, `tests/fixtures/policies/teamspace-namespace-allowed/` |

**Goal.** No TeamSpace can create or take over a system namespace or another Source's namespace.

**Context.** PRD 6.1 "Namespace safety". The namespace a TeamSpace creates is its `metadata.name`. The rule needs the Source (the `<source>-` prefix), so it is a Policy (gate 5), not a `rules.cue` rule. Input per `#Check` (PRD 13.3): `input.manifest`, `input.source`. Reserved names: `default`, `kube-*`, `argocd*`, `crossplane-system`, `external-secrets`, `cert-manager`, `opencp-*`, `src-*`, `arc-*`.

**Steps.**
1. Write the fixtures first.
2. Write the Policy YAML (`tier: enforced`, `appliesTo.kinds: [TeamSpace]`, `rule.engine: cue`).
3. Write the CUE rule embedding `#Check`: violation when the name lacks the `<input.source.metadata.name>-` prefix, or matches a reserved pattern.

**TDD.**
- **RED** — Write: fixtures `pass-prefixed.yaml` (`team-payments-dev` from Source `team-payments`), `fail-no-prefix.yaml` (`payments-dev`), `fail-other-source.yaml` (`team-orders-dev`), `fail-reserved-kube.yaml` (`kube-system`), `fail-reserved-src.yaml` (`src-team-payments`). Run: `task test:policies` → must FAIL (rule file missing).
- **GREEN** — Implement: steps 2 and 3. Run: `task test:policies` → must PASS (pass fixture has no violations; each fail fixture has exactly one, named for its case).
- **REFACTOR** — Keep the reserved list in one CUE list with a comment pointing to PRD 6.1.

**Done when.**
- [ ] All five fixtures behave as named.
- [ ] The Policy imports no tool module (`task lint:layers` green).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

### ST-03-01-02 — v1 Policies: `prod-clusters-must-be-ha`, `deletion-protection-prod` (block), `stateful-prod-orphans` (orphan), `report-passthrough`

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | A |
| Tasks | TK-0308, TK-0309, TK-0310, TK-0311 |

**Story.** As a platform engineer, I want prod safety rules for HA, deletion and passthrough, so that a prod cluster is always HA, prod deletions are protected, and raw manifests are always visible.

**Acceptance criteria.**
- Given a `K8sCluster` on a prod Target with `ha: false`, when gate 5 runs, then `prod-clusters-must-be-ha` fails it.
- Given a `K8sCluster` on prod whose `spec.resolved.deletion` is not `block`, when gate 5 runs, then `deletion-protection-prod` fails it; and its `effect` tells the render to set `block`.
- Given a `Database` on prod whose `spec.resolved.deletion` is `delete`, when gate 5 runs, then `stateful-prod-orphans` fails it; its `effect` tells the render to set `orphan`.
- Given a passthrough manifest, when gate 5 runs, then `report-passthrough` reports it without failing.

#### TK-0308 — Write Policy `prod-clusters-must-be-ha`

| Field | Value |
|---|---|
| Parent | ST-03-01-02 |
| Milestone | M2 |
| Lane | A |
| Estimate | 1h |
| Depends on | TK-0301, ST-02-03-02 |
| Refs | K-06, K-24, R4 |
| Files | `policies/prod-clusters-must-be-ha/policy.yaml`, `policies/prod-clusters-must-be-ha/rule.cue`, `tests/fixtures/policies/prod-clusters-must-be-ha/` |

**Goal.** A `K8sCluster` on a prod Target without `ha: true` fails gate 5.

**Context.** The `K8sCluster` contract has `ha: *false | bool` and a rule that `ha` needs `size` medium or large (PRD 6.3). Whether prod needs HA depends on the Target, so it is a Policy. `env` comes from `spec.resolved.env`, fallback `input.target.spec.env`.

**Steps.**
1. Fixtures first: `pass-ha-on-prod.yaml`, `pass-no-ha-on-dev.yaml`, `fail-no-ha-on-prod.yaml` (+ `.expect`: `prod clusters must be HA`).
2. `policy.yaml`: `tier: enforced`, `appliesTo.kinds: [K8sCluster]`.
3. `rule.cue`.

**TDD.**
- **RED** — Write: the three fixtures. Run: `bats tests/bats/policies/policies.bats` → must FAIL (no rule file).
- **GREEN** — Implement: `policy.yaml`, `rule.cue`. Run: `bats tests/bats/policies/policies.bats` → must PASS.
- **REFACTOR** — none expected; tests stay green.

**Done when.**
- [ ] All three fixtures behave as named.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-0309 — Write Policy `deletion-protection-prod` (mode `block`)

| Field | Value |
|---|---|
| Parent | ST-03-01-02 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-0301, ST-02-03-02, ST-01-02-02 |
| Refs | K-06, K-19, K-24, R4, R5 |
| Files | `policies/deletion-protection-prod/policy.yaml`, `policies/deletion-protection-prod/rule.cue`, `tests/fixtures/policies/deletion-protection-prod/` |

**Goal.** Prod clusters get deletion mode `block`, and gate 5 fails any prod `K8sCluster` manifest whose resolved mode is weaker.

**Context.** Deletion modes are ordered by strictness: `delete` < `orphan` < `block` (PRD 8.6, K-19: the Block's default, made stricter by Policy). The render (ST-06-05-02, lane B) reads the Policy's `effect` and raises `spec.resolved.deletion`; this rule is the check that the result is right. `block` means a deletion PR fails unless the named Actor group approved (`get-approvals`, ST-06-05-02). PRD 8.6 says `block` is for prod clusters, and `orphan` for stateful kinds on prod, so this Policy covers `K8sCluster` only; `Database` is covered by TK-0310 (the older draft listed both kinds here, which would clash).

**Steps.**
1. Fixtures first: `pass-block-on-prod.yaml`, `pass-delete-on-dev.yaml`, `fail-delete-on-prod.yaml` (+ `.expect`: `must be block`), `fail-orphan-on-prod.yaml` (+ `.expect`: `must be block`).
2. `policy.yaml`: `tier: enforced`, `appliesTo: {kinds: [K8sCluster], targets: [Target/*-prod-*]}`, `effect: {deletion: block, approvers: Actor/platform-admins}` (one Actor of type team, PRD 4.3) in the shape `#Policy.effect` defines.
3. `rule.cue`: when `env == "prod"`, violation unless `spec.resolved.deletion == "block"`.

**TDD.**
- **RED** — Write: the four fixtures. Run: `bats tests/bats/policies/policies.bats` → must FAIL (no rule file).
- **GREEN** — Implement: `policy.yaml` and `rule.cue`. Run: `bats tests/bats/policies/policies.bats && task catalog:build` → must PASS.
- **REFACTOR** — none expected; tests stay green.

**Done when.**
- [ ] All four fixtures behave as named.
- [ ] `policy.yaml` validates as a Policy with an `effect` (`task catalog:build`).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none for the shape (`effect: {deletion, approvers}`, PRD 4.3, schema in TK-0107). The approver group is decided (D-ai): `Actor/platform-admins` → GitHub team `<org>/opencp-platform-admins` (ours: `bhhc-wc/opencp-platform-admins`, TK-0945).

#### TK-0310 — Write Policy `stateful-prod-orphans` (mode `orphan`)

| Field | Value |
|---|---|
| Parent | ST-03-01-02 |
| Milestone | M2 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | TK-0301, TK-0309, ST-02-04-01 |
| Refs | K-06, K-19, K-24, R4, R5 |
| Files | `policies/stateful-prod-orphans/policy.yaml`, `policies/stateful-prod-orphans/rule.cue`, `tests/fixtures/policies/stateful-prod-orphans/`, `tests/bats/policies/policies-catalog.bats` |

**Goal.** A `Database` on prod gets at least deletion mode `orphan`, and gate 5 fails a prod `Database` manifest whose resolved mode is `delete`.

**Context.** Tier `default` (PRD 8.6): a violation fails gate 5 like `enforced`; a customer may change its values in `custom/overrides/`, not ignore it (PRD 8.2, K-24). `orphan` keeps the real thing and marks its Entity `orphaned`. `block` is stricter, so it also passes. This task also adds a check to `tests/bats/policies/policies-catalog.bats` that `deletion-protection-prod` and `stateful-prod-orphans` share no kind, so their effects cannot clash.

**Steps.**
1. Fixtures first: `pass-orphan-on-prod.yaml`, `pass-block-on-prod.yaml`, `pass-delete-on-dev.yaml`, `fail-delete-on-prod.yaml` (+ `.expect`: `at least orphan`).
2. `policy.yaml`: `tier: default`, `appliesTo: {kinds: [Database], targets: [Target/*-prod-*]}`, `effect: {deletion: orphan}`.
3. `rule.cue`.
4. Add the "no shared kind" case to `tests/bats/policies/policies-catalog.bats`.

**TDD.**
- **RED** — Write: the four fixtures and the no-shared-kind bats case. Run: `bats tests/bats/policies/policies.bats tests/bats/policies/policies-catalog.bats` → must FAIL (fixtures exist but no `rule.cue` for `stateful-prod-orphans`).
- **GREEN** — Implement: `policy.yaml`, `rule.cue`, and add rows for `stateful-prod-orphans` (`default`) and `deletion-protection-prod` (`enforced`) to the catalog test's tier table. Run: `bats tests/bats/policies/policies.bats tests/bats/policies/policies-catalog.bats` → must PASS.
- **REFACTOR** — none expected; tests stay green.

**Done when.**
- [ ] All four fixtures behave as named.
- [ ] The no-shared-kind case passes.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none (gate 5 treats `tier: default` like `enforced`, PRD 8.2).

#### TK-0311 — Write Policy `report-passthrough`

| Field | Value |
|---|---|
| Parent | ST-03-01-02 |
| Milestone | M2 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | TK-0301, ST-01-02-01 |
| Refs | K-06, K-18, K-24, R4, R5 |
| Files | `policies/report-passthrough/policy.yaml`, `policies/report-passthrough/rule.cue`, `tests/fixtures/policies/report-passthrough/` |

**Goal.** Every passthrough (raw) manifest is reported in the PR comment at gate 5, without failing.

**Context.** Passthrough (PRD 8.5, K-18) copies a raw manifest whose kind is in the Source's `allow.rawManifests` to `rendered/` unchanged with annotations; it still passes gates 3 and 5. PRD 8.3 marks passthrough files with the annotation `opencp.dev/passthrough: "true"`; the rule reports any manifest carrying it. Tier `optional`. `appliesTo.kinds` must cover raw kinds, so it uses the same list mechanism as `report-extensions` (wildcard if allowed).

**Steps.**
1. Fixtures first: `pass-capability-kind.yaml` (a `TeamSpace`, no passthrough annotation), `fail-raw-configmap.yaml` (a `v1` `ConfigMap` with `opencp.dev/passthrough: "true"`; + `.expect`: `passthrough`), `fail-raw-grouped-kind.yaml` (an `apps/v1` `Deployment` with `opencp.dev/passthrough: "true"`; + `.expect`: `passthrough`).
2. `policy.yaml`: `tier: optional`.
3. `rule.cue`: report when `input.manifest.metadata.annotations."opencp.dev/passthrough" == "true"`, naming the manifest's `apiVersion` and `kind`.

**TDD.**
- **RED** — Write: the three fixtures. Run: `bats tests/bats/policies/policies.bats` → must FAIL (no rule file).
- **GREEN** — Implement: `policy.yaml`, `rule.cue`. Run: `bats tests/bats/policies/policies.bats` → must PASS.
- **REFACTOR** — Tidy the violation text; tests stay green.

**Done when.**
- [ ] All three fixtures behave as named.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether `appliesTo.kinds` accepts `*` (same question as TK-0306).

## FT-03-02 — Runtime admission

A Kyverno ClusterPolicy that rejects any object of an openCP kind that does not carry `opencp.dev/source`, so only rendered objects (applied by Argo CD #2) can exist. Authored and tested offline by lane A, applied live by lane U.

### ST-03-02-01 — Kyverno policy "openCP kinds must carry `opencp.dev/source`", tested offline with the Kyverno CLI

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | A |
| Tasks | TK-0312, TK-0313 |

**Story.** As a platform engineer, I want a runtime rule that rejects hand-applied openCP objects, so that everything in the cluster came through the gates and the render.

**Acceptance criteria.**
- Given the ClusterPolicy and a rendered TeamSpace manifest (with `opencp.dev/source`), when `kyverno test` runs offline, then the result is `pass`.
- Given a hand-written TeamSpace without the annotation, when `kyverno test` runs, then the result is `fail`.
- Given every Capability in `capabilities/`, when the coverage test runs, then its API group and kind are matched by the ClusterPolicy.

#### TK-0312 — Author the Kyverno ClusterPolicy and its offline CLI test

| Field | Value |
|---|---|
| Parent | ST-03-02-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2h |
| Depends on | ST-01-02-02, ST-02-01-01, ST-02-02-01, ST-02-03-02, ST-02-04-01 |
| Refs | K-06, K-14, K-24, D-c, R4 |
| Files | `policies/opencp-source-required/policy.yaml`, `policies/opencp-source-required/kyverno/cluster-policy.yaml`, `policies/opencp-source-required/kyverno-test/kyverno-test.yaml`, `policies/opencp-source-required/kyverno-test/resources/` |

**Goal.** A Kyverno ClusterPolicy that denies CREATE and UPDATE of `TeamSpace`, `ResourceGroup`, `K8sCluster` and `Database` objects without a non-empty `opencp.dev/source` annotation, proven offline.

**Context.** PRD 11.4: "an object of an openCP kind must carry `opencp.dev/source`; hand-applied objects are rejected." Every final manifest carries that annotation (PRD 8.3). Kinds to match, by API group (D-s): `tenancy.opencp.dev` `TeamSpace`, `cloud.opencp.dev` `ResourceGroup`, `compute.opencp.dev` `K8sCluster`, `data.opencp.dev` `Database`, version `v1alpha1`. Blueprint kinds never reach the cluster (the render expands them, K-17). Keep the ClusterPolicy alone in `kyverno/` so Argo CD #1 can sync that folder without picking up the CLI test file (a `Test` object is not a cluster resource). The catalog `Policy` object has `rule: {engine: kyverno, ref: ./kyverno/cluster-policy.yaml}` and `tier: enforced`; gate 5 and the TK-0301 harness skip non-`cue` engines. Known limit: anyone can add the annotation by hand; this is a guard against mistakes, not a security boundary. A stronger rule (only the Argo CD #2 controller service account may create these kinds) is a backlog idea.

**Steps.**
1. Write the test resources first: `resources/rendered-teamspace.yaml` (from the golden rendered TeamSpace, with `opencp.dev/source: team-payments`), `resources/hand-teamspace.yaml` (same, no annotation), `resources/empty-annotation-resourcegroup.yaml` (annotation present but empty).
2. Write `kyverno-test.yaml` with expected results: rendered → `pass`, hand → `fail`, empty → `fail`.
3. Write `kyverno/cluster-policy.yaml`: one rule, `match.any.resources.kinds` for the four kinds, operations `CREATE`, `UPDATE`, `validate.pattern.metadata.annotations."opencp.dev/source": "?*"`, `background: false`, failure action Enforce, and a message that says the object must come from a Request PR.
4. Write `policy.yaml` (catalog object).

**TDD.**
- **RED** — Write: `kyverno-test.yaml` and the three resources. Cases: rendered pass, hand fail, empty fail. Run: `kyverno test policies/opencp-source-required/kyverno-test/` → must FAIL (the ClusterPolicy file it names does not exist).
- **GREEN** — Implement: `kyverno/cluster-policy.yaml` and `policy.yaml`. Run: `kyverno test policies/opencp-source-required/kyverno-test/ && task catalog:build` → must PASS.
- **REFACTOR** — Tidy the message text; tests stay green.

**Done when.**
- [ ] `kyverno test` reports the three expected results, offline.
- [ ] `policies/opencp-source-required/kyverno/` holds only the ClusterPolicy.
- [ ] `task catalog:build` validates `policy.yaml` with `engine: kyverno`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** The Kyverno version installed in wave 4 (PRD 3.4) and its CLI; the `kyverno-test.yaml` schema (`apiVersion: cli.kyverno.io/v1alpha1`, `kind: Test` assumed); the kind match format `group/version/Kind`; whether the failure action is `spec.validationFailureAction: Enforce` or the per-rule `failureAction` on that version. The Kyverno CLI is not in the runner image list (ST-08-03-01) or known to be in `.tool-versions`; raise it in `backlogs.md` so `task test` can run this in CI.

#### TK-0313 — Add a coverage test: every Capability kind is matched

| Field | Value |
|---|---|
| Parent | ST-03-02-01 |
| Milestone | M2 |
| Lane | A |
| Estimate | 1h |
| Depends on | TK-0312 |
| Refs | K-06, K-02, R4 |
| Files | `tests/bats/policies/kyverno-coverage.bats`, `policies/opencp-source-required/kyverno/cluster-policy.yaml` |

**Goal.** Adding a new Capability without adding it to the admission rule makes `task test` fail.

**Context.** The ClusterPolicy lists kinds by hand. The PRD's proof rule for `Database` is "no change under `kernel/`"; a new Capability still must be guarded at runtime. The test reads each `capabilities/*/*/schema.cue` (or `capability.yaml`) for `apiVersion` and `kind`, and checks each `group/version/Kind` appears in the ClusterPolicy match list. It also runs the Kyverno CLI test so the bats suite covers both.

**Steps.**
1. Write `tests/bats/policies/kyverno-coverage.bats`: build the expected list from `capabilities/`, read the actual list with `yq`, compare; then run `kyverno test`.
2. Prove it fails by temporarily removing `Database` from the ClusterPolicy.
3. Restore it.

**TDD.**
- **RED** — Write: `tests/bats/policies/kyverno-coverage.bats`. Run: `bats tests/bats/policies/kyverno-coverage.bats` with `data.opencp.dev/v1alpha1/Database` removed from the ClusterPolicy → must FAIL (missing kind named in the output).
- **GREEN** — Implement: restore the full kind list. Run: `bats tests/bats/policies/kyverno-coverage.bats` → must PASS.
- **REFACTOR** — Print the missing kinds one per line; tests stay green.

**Done when.**
- [ ] The test fails with the missing kind's name when one is removed, and passes with all four.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Where each Capability's `apiVersion`/`kind` is most easily read (`capability.yaml` field vs `schema.cue` constant) per ST-01-02-02 and EP-02.

### ST-03-02-02 — Kyverno policy applied; hand-applied XR rejected, rendered XR accepted

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | U |
| Tasks | TK-0314 |

**Story.** As the openCP lead, I want the admission rule live on the control-plane cluster, so that a hand-applied openCP object is rejected and rendered ones keep flowing.

**Acceptance criteria.**
- Given the ClusterPolicy synced by Argo CD #1, when I `kubectl apply` a TeamSpace without `opencp.dev/source`, then the API server rejects it with the policy message.
- Given a rendered TeamSpace manifest, when it is applied (server dry-run), then it is accepted.
- Given the Argo CD #2 Applications from M1, when the policy is on, then they stay Synced and Healthy.

#### TK-0314 — Apply the admission policy live and prove reject/accept

| Field | Value |
|---|---|
| Parent | ST-03-02-02 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2.5h |
| Depends on | TK-0312, TK-0313, ST-09-05-03, ST-10-01-02, ST-17-01-01 |
| Refs | K-14, K-21, D-b, D-c, D-i, R4 |
| Files | `tests/e2e/kyverno-admission.sh`, `tests/e2e/fixtures/kyverno/`, `plugins/kyverno/install/` |

**Goal.** The ClusterPolicy from TK-0312 runs in the control-plane cluster, rejects a hand-applied XR, and accepts a rendered XR, with no harm to running Argo CD #2 Applications.

**Context.** Kyverno itself is installed in wave 4 (PRD 3.4); ST-09-05-03 sets up "kyverno policies sync" from the repo. Argo CD #1 must sync only `policies/opencp-source-required/kyverno/` (not the `kyverno-test/` folder). Use server-side dry-run for the accept case so no real object is made; use a real apply for the reject case (nothing is created because it is rejected). The cluster is private: run the script through the operator access path from ST-09-01-02.

**Steps.**
1. Write `tests/e2e/kyverno-admission.sh` first. Checks: (a) the ClusterPolicy `opencp-require-source-annotation` (or the name chosen in TK-0312) exists and is ready; (b) `kubectl apply -f tests/e2e/fixtures/kyverno/hand-teamspace.yaml` exits non-zero and the error contains the policy message; (c) `kubectl apply --dry-run=server -f tests/e2e/fixtures/kyverno/rendered-teamspace.yaml` exits 0; (d) every Argo CD #2 Application in `argocd-targets` is `Synced` and `Healthy`.
2. Copy the two fixtures from `policies/opencp-source-required/kyverno-test/resources/` into `tests/e2e/fixtures/kyverno/`, with namespace `src-team-payments`.
3. Run the script: it must fail at (a).
4. If ST-09-05-03 did not already include the folder, add the path to the Argo CD #1 Application under `plugins/kyverno/install/`; sync.
5. Run the script again.

**TDD.**
- **RED** — Write: `tests/e2e/kyverno-admission.sh`. Cases (a)–(d) above. Run: `bash tests/e2e/kyverno-admission.sh` → must FAIL at (a) (policy not present) or (b) (hand-applied object accepted).
- **GREEN** — Implement: sync the ClusterPolicy through Argo CD #1. Run: `bash tests/e2e/kyverno-admission.sh` → must PASS all four checks.
- **REFACTOR** — Add the script to `task e2e:full` input list for ST-17-04-01 (note only; EP-17 owns the target); tests stay green.

**Done when.**
- [ ] The ClusterPolicy is synced by Argo CD #1 and ready.
- [ ] A hand-applied TeamSpace is rejected with the policy message; no object was created.
- [ ] A rendered TeamSpace passes server dry-run.
- [ ] M1 Argo CD #2 Applications are still Synced and Healthy.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** That server-side dry-run requests go through Kyverno's validating webhook on the installed version. The Kyverno policy readiness field used in check (a). Whether Crossplane's own updates to XRs (finalizers, status) are affected (they should pass, since the annotation is already present).
