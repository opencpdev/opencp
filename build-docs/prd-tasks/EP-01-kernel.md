# EP-01 — Kernel model (envelope, 11 kinds, ports, bindings)

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Build the small, fixed, tool-free kernel in CUE: the envelope and typed references, the 11 kernel kinds of API group `catalog.opencp.dev/v1alpha1`, the 13 port definitions, and the `#Bindings` schema for `custom/bindings.yaml`. Every schema ships with valid and invalid YAML fixtures, each invalid fixture named for the rule it breaks. Everything later (contracts, catalog build, gates, render) builds on these definitions.
**Lanes.** A   **Milestones.** M1, M2   **Task range.** TK-0101..TK-0199
**Exit criteria (M1).**
- `#Name`, `#Ref`, `#RefPattern`, `#Metadata`, `#Envelope`, `#RequestSpec`, `#Resolved`, `#NoResolved` exist in `kernel/schema/` and pass their fixture tests.
- The 8 M1 kinds (`Actor`, `Target`, `Source`, `Capability`, `Block`, `Policy`, `Plugin`, `Entity`) exist, are closed (reject unknown fields), and pass their fixture tests.
- The PRD example objects (§4.4 `bindings.yaml`, §7.3 `Plugin`, §10.1 `Entity`) and every file in `tests/fixtures/custom/` pass unchanged.
- 13 ports in `kernel/ports/`, no tool named under `kernel/`; `#Bindings` (ports, provisioners, blockPreference, `state` in both modes) passes good and rejects bad bindings.
- `task test:kernel` and `task test` are green.
**Exit criteria (M2).**
- `Persona`, `Blueprint`, `Workflow` kinds exist with fixtures; a Workflow step can only call a frozen `task` target.
- The kind registry lists all 11 kinds and the "every kind is closed" meta test covers all 11.

```
 kernel/
 ├── schema/   (package schema, import "opencp.dev/core/kernel/schema")
 │   ├── refs.cue       #Name #Ref #RefPattern                       TK-0101
 │   ├── envelope.cue   #Metadata #Envelope                          TK-0102
 │   ├── request.cue    #RequestSpec #Resolved #NoResolved           TK-0103
 │   ├── actor.cue target.cue source.cue                             TK-0104, TK-0105
 │   ├── capability.cue block.cue policy.cue                         TK-0106, TK-0107
 │   ├── plugin.cue entity.cue                                       TK-0108, TK-0109
 │   ├── persona.cue blueprint.cue workflow.cue            (M2)      TK-0110, TK-0111
 │   └── kinds.cue      #KindMap, kernelKinds                        TK-0112
 └── ports/    (package ports)
     ├── ports.cue      #Port + the 13 ports                         TK-0114
     └── bindings.cue   #Bindings incl. state block                  TK-0115, TK-0116
```

## FT-01-01 — Envelope and references

The shared building blocks every object uses: DNS-label names, typed references `Kind/name`, reference patterns with `*`, the metadata block, the Kubernetes-style envelope, and the shared Request fields (`#RequestSpec`, `#Resolved`). It also ships the fixture test helper all later kernel and contract tests use.

### ST-01-01-01 — `#Name`, `#Ref`, `#RefPattern`, `#Metadata`, `#Envelope`, `#RequestSpec`, `#Resolved` validate good and reject bad fixtures

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | A |
| Tasks | TK-0101, TK-0102, TK-0103 |

**Story.** As a platform engineer writing catalog objects and Requests, I want one shared envelope and typed reference rules, so that every object has the same shape and a bad name or reference fails before merge.

**Acceptance criteria.**
- Given a name with an uppercase letter or more than 63 characters, when it is checked against `#Name`, then it fails.
- Given `Target/aks-cp-dev`, when checked against `#Ref`, then it passes; given `target/aks` or `Target/*-dev`, then it fails.
- Given an object with a `status` block or an unknown top-level field, when checked against `#Envelope`, then it fails.
- Given a Request that sets `spec.resolved`, when checked against `#NoResolved`, then it fails; the same Request without `resolved` passes.

#### TK-0101 — Write the fixture test helper and the name and reference types

| Field | Value |
|---|---|
| Parent | ST-01-01-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2h |
| Depends on | ST-00-02-02, ST-00-03-01, ST-00-04-01 |
| Refs | K-02, K-03, K-04, K-05, D-s, R1 |
| Files | `kernel/schema/refs.cue`, `tests/bats/kernel/helpers.bash`, `tests/bats/kernel/refs.bats` |

**Goal.** `#Name`, `#Ref` and `#RefPattern` exist in CUE package `schema`, and a reusable bats helper exists that every later kernel and contract test uses to check fixtures.

**Context.** The kernel lives in `kernel/schema/`, CUE package `schema`, inside module `opencp.dev/core@v0` (`cue.mod/module.cue`, made in ST-00-02-01). Other packages import it as `opencp.dev/core/kernel/schema` (`# VERIFY` import path form with the `@v0` module). PRD §4.2 rules:
- `#Name`: DNS label, lowercase letters, digits and `-`, starts and ends with a letter or digit, max 63 characters. Use `strings.MaxRunes(63)` from the CUE standard library (standard library imports are allowed under `kernel/`, tool modules are not, K-12).
- `#Ref`: typed reference `Kind/name`. Kind is PascalCase (`^[A-Z][A-Za-z0-9]*$`), name is a `#Name`. No `*`.
- `#RefPattern`: same as `#Ref`, but the name part may contain `*` (for example `Target/azure-dev-*`, `Target/*`). Used only where a schema says so (Source `allow.targets`, Policy `appliesTo.targets`).
The helper is shared by all kernel and contract tests. Every invalid fixture's first line is `# expect: <text>`; the helper checks the CUE error output contains that text, so a fixture fails "for the reason in its file name", not by accident. The vet flags (`-c` concrete, `-d` definition) come from the spike in ST-00-03-01; use what `docs/decisions.md` records.

**Steps.**
1. Write `tests/bats/kernel/helpers.bash` with these functions:
   - `cue_ok <pkgdir> <expr>` — `cue eval <pkgdir> -e '<expr>'` must exit 0.
   - `cue_fail <pkgdir> <expr> <expect>` — must exit non-zero and output must contain `<expect>`.
   - `vet_ok <def> <pkgdir> <file>` — `cue vet -c -d '<def>' <pkgdir> <file>` must exit 0.
   - `vet_fail <def> <pkgdir> <file>` — must exit non-zero and output must contain the `# expect:` text from line 1 of `<file>`; a missing `# expect:` line is itself a test failure.
   - `vet_dir <def> <pkgdir> <fixturedir>` — runs `vet_ok` on every `<fixturedir>/valid/*.yaml` and `vet_fail` on every `<fixturedir>/invalid/*.yaml`; fails if `valid/` or `invalid/` is empty.
2. Write `tests/bats/kernel/refs.bats` (RED cases below), run, see it fail.
3. Write `kernel/schema/refs.cue` with `package schema`, `#Name`, `#Ref`, `#RefPattern`.
4. Run again until green.

**TDD.**
- **RED** — Write: `tests/bats/kernel/refs.bats`. Cases (table-driven with `cue_ok` / `cue_fail` on `./kernel/schema`): `#Name` passes `payments-dev`, `a`, a 63-char name; fails `Payments` (uppercase), `-lead` (leading dash), `trail-` (trailing dash), `under_score`, empty string, a 64-char name. `#Ref` passes `Target/aks-cp-dev`, `Capability/resourcegroup`; fails `target/aks` (lowercase kind), `Target/` (empty name), `Target` (no slash), `Target/Aks` (bad name), `Target/a/b` (two slashes), `Target/*-dev` (pattern not allowed). `#RefPattern` passes `Target/azure-dev-*`, `Target/*`, `Target/aks-cp-dev`; fails `target/*`, `*/aks`, `Target/`. Plus one helper self-test: `vet_fail` on a temp fixture without a `# expect:` line fails. Run: `bats tests/bats/kernel/refs.bats` → must FAIL (`kernel/schema/refs.cue` does not exist, so `#Name` is a reference error).
- **GREEN** — Implement: `kernel/schema/refs.cue` with the three definitions using regex constraints and `strings.MaxRunes(63)`. Run: `bats tests/bats/kernel/refs.bats` then `task test:kernel` → must PASS.
- **REFACTOR** — Name the regexes once (hidden fields like `_nameRe`) and reuse them in `#Ref` and `#RefPattern`; tests stay green.

**Done when.**
- [ ] `kernel/schema/refs.cue` defines `#Name`, `#Ref`, `#RefPattern` and imports only the CUE standard library.
- [ ] `tests/bats/kernel/helpers.bash` has `cue_ok`, `cue_fail`, `vet_ok`, `vet_fail`, `vet_dir`, and `vet_fail` rejects a fixture with no `# expect:` line.
- [ ] Every case in `refs.bats` behaves as listed; `task test:kernel` is green.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `cue vet` accepting a package directory plus a YAML data file in one call (fallback: pass `kernel/schema/*.cue` as files); `cue eval -e` exits non-zero on a conflict; import path form for module `opencp.dev/core@v0`; exact vet flags from ST-00-03-01.

#### TK-0102 — Write `#Metadata` and `#Envelope`

| Field | Value |
|---|---|
| Parent | ST-01-01-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | TK-0101 |
| Refs | K-03, K-04, K-02, R1 |
| Files | `kernel/schema/envelope.cue`, `tests/fixtures/kernel/envelope/valid/`, `tests/fixtures/kernel/envelope/invalid/`, `tests/bats/kernel/envelope.bats` |

**Goal.** `#Metadata` and `#Envelope` exist, are closed, and prove the embedding pattern every kind and contract will use.

**Context.** PRD §4.2. Every object has `apiVersion`, `kind`, `metadata` and `spec`. `status` is machine-written only (K-03), so `#Envelope` has **no** `status` field; only `Entity` adds one (TK-0109). `#Metadata`: `name: #Name` (required), `namespace?: #Name`, `owner?: #Ref` that must start with `Actor/`, `labels?: [string]: string`, `annotations?: [string]: string`. `apiVersion`: `group/version`, for example `catalog.opencp.dev/v1alpha1` (regex like `^[a-z0-9.-]+/v[0-9]+((alpha|beta)[0-9]+)?$`). `kind`: PascalCase. `spec`: an open struct here (`{...}`); each kind narrows it.
Important CUE fact: definitions are closed. Writing `#RequestSpec & {team: ...}` (PRD §6.1 now uses embedding) adds fields to a closed struct and fails with "field not allowed". The working pattern is embedding: `#Actor: { #Envelope, apiVersion: "catalog.opencp.dev/v1alpha1", kind: "Actor", spec: {...} }`. This task proves which form works on the pinned CUE version and writes the answer to `docs/decisions.md` (hand the line to lane S if lane A may not edit that file) so lanes A and B use one pattern.

**Steps.**
1. Write fixtures (kind `Example`, any `spec`), each invalid one with a `# expect:` first line.
2. Write `envelope.bats`: `vet_dir '#Envelope' ./kernel/schema tests/fixtures/kernel/envelope`, plus one `cue_ok` case that embeds `#Envelope` in a test expression, narrows `spec` and adds a field (`{#Envelope, kind: "Example", spec: {x: 1}}`), and one `cue_fail` case showing that the same object with an extra unknown top-level field fails.
3. Implement `envelope.cue`.

**TDD.**
- **RED** — Write: `tests/bats/kernel/envelope.bats` and fixtures. Valid: `minimal.yaml` (name only), `full-metadata.yaml` (namespace, `owner: Actor/opencp-core`, labels, annotations). Invalid: `missing-kind.yaml`, `kind-lowercase.yaml`, `api-version-without-version.yaml`, `missing-metadata-name.yaml`, `name-has-uppercase.yaml`, `name-over-63-chars.yaml`, `owner-not-actor-ref.yaml` (`owner: Target/x`), `owner-not-a-ref.yaml` (`owner: team-payments`), `label-value-not-string.yaml`, `sets-status.yaml`, `unknown-top-level-field.yaml`. Run: `bats tests/bats/kernel/envelope.bats` → must FAIL (`#Envelope` undefined).
- **GREEN** — Implement: `#Metadata` and `#Envelope` in `kernel/schema/envelope.cue`. Run: `bats tests/bats/kernel/envelope.bats` then `task test:kernel` → must PASS.
- **REFACTOR** — Add a one-line comment per field pointing at PRD §4.2; tests stay green.

**Done when.**
- [ ] `#Envelope` rejects `status` and unknown top-level fields; `#Metadata` rejects bad names and non-Actor owners.
- [ ] Every fixture behaves as its name says (checked by the `# expect:` text).
- [ ] The embedding-vs-`&` answer is written in `docs/decisions.md` (or handed to lane S as a one-line PR comment).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Closedness when embedding a definition and adding fields on the pinned CUE version; error text CUE prints for "field not allowed" (used in `# expect:` lines).

#### TK-0103 — Write `#RequestSpec`, `#Resolved` and `#NoResolved`

| Field | Value |
|---|---|
| Parent | ST-01-01-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-0102 |
| Refs | K-03, K-04, K-08, K-17, K-19, D-w, R1 |
| Files | `kernel/schema/request.cue`, `tests/fixtures/kernel/request/valid/`, `tests/fixtures/kernel/request/invalid/`, `tests/bats/kernel/request.bats`, `tests/bats/kernel/helpers.bash` |

**Goal.** The shared Request fields from PRD §6.5 exist, plus a small `#NoResolved` constraint that gate 1 and contract tests use to reject a Request that sets `spec.resolved` by hand.

**Context.** PRD §6.5:
- `#RequestSpec`: `target: #Ref` (must start with `Target/`), `extensions?: {...}` (open escape hatch, reported by Policy), `resolved?: #Resolved` (filled by the render).
- `#Resolved`: `cloud?: string`, `region?: string`, `env: string`, `targetType: "cloud-account" | "cluster" | "on-prem-site"`, `block: string` (plain Block name), `deletion: "delete" | "orphan" | "block"`, `owner: {actor: #Ref (Actor/), group: string}`.
- The rendered manifest has `resolved`, so `#RequestSpec` must allow it. A Request written by a person must not (gate 1). So add `#NoResolved: {spec: {resolved?: _|_, ...}, ...}` (open, so it can be unified with any contract). Gate 1 (lane B, ST-05-01-01) will vet a Request against both the contract and `#NoResolved`. If `docs/interfaces.md` already names this constraint differently, use that name.
- Contracts embed `#RequestSpec` inside their `spec` (embedding pattern from TK-0102).
Add one more helper to `tests/bats/kernel/helpers.bash`: `vet_request_dir <def> <pkgdir> <fixturedir>` — each `valid/*.yaml` must pass both `<def>` and `#NoResolved`; each `invalid/*.yaml` must fail at least one of them with its `# expect:` text. Contracts (EP-02) use it.

**Steps.**
1. Write fixtures: a test Request envelope with kind `Example` whose spec is exactly `#RequestSpec`. Use a test-only expression `{#Envelope, spec: #RequestSpec}` in the bats file (no test-only definitions in `kernel/`).
2. Write `request.bats`, run, see it fail.
3. Implement `request.cue`; extend the helper with `vet_request_dir`.

**TDD.**
- **RED** — Write: `tests/bats/kernel/request.bats` and fixtures. Valid: `minimal.yaml` (`target: Target/aks-cp-dev`), `with-extensions.yaml`, `rendered-with-resolved.yaml` (passes `#RequestSpec`, used to show render output is allowed). Invalid: `missing-target.yaml`, `target-not-target-ref.yaml` (`Actor/x`), `resolved-bad-deletion.yaml` (`deletion: purge`), `resolved-missing-env.yaml`, `resolved-missing-owner.yaml`, `resolved-bad-target-type.yaml`, `unknown-spec-field.yaml`. `#NoResolved` cases: `rendered-with-resolved.yaml` must FAIL `#NoResolved` with `# expect: resolved`; `minimal.yaml` must pass it. Plus a self-test of `vet_request_dir` on a temp dir. Run: `bats tests/bats/kernel/request.bats` → must FAIL (`#RequestSpec` undefined).
- **GREEN** — Implement: `kernel/schema/request.cue` with `#RequestSpec`, `#Resolved`, `#NoResolved`; `vet_request_dir` in the helper. Run: `bats tests/bats/kernel/request.bats` then `task test:kernel` → must PASS.
- **REFACTOR** — Share the `targetType` and `deletion` value lists as `#TargetType` and `#DeletionMode` (Target and Block reuse them later); tests stay green.

**Done when.**
- [ ] `#RequestSpec`, `#Resolved`, `#NoResolved`, `#TargetType`, `#DeletionMode` exist in `kernel/schema/request.cue`.
- [ ] A Request with `resolved` passes `#RequestSpec` but fails `#NoResolved`.
- [ ] `vet_request_dir` exists and is self-tested.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `resolved?: _|_` means "field must not be present" on the pinned CUE version (fallback: `resolved?: null & "never"` style conflict; record the choice in `docs/decisions.md`).

## FT-01-02 — Kinds

The 11 kernel kinds, each in its own file in `kernel/schema/`, each embedding `#Envelope`, each with `apiVersion: "catalog.opencp.dev/v1alpha1"` and a constant `kind`. The kernel names no tool (K-02): fields such as `provisioner` or `rule.engine` are plain names, checked against `bindings.yaml` by the catalog build, never an enum of tools.

### ST-01-02-01 — `Actor`, `Target`, `Source` schemas with fixtures (Source has `controlNamespace` and `allow` incl. `rawManifests`)

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | A |
| Tasks | TK-0104, TK-0105 |

**Story.** As a platform admin setting up `custom/`, I want schemas for Actors, Targets and Sources, so that who may ask, where things get built and which repo may ask for what are all checked before merge.

**Acceptance criteria.**
- Given an Actor of type `team` without `identity.group`, when validated, then it fails.
- Given a Target of type `cloud-account` without `cloud` or `region`, when validated, then it fails.
- Given a Source whose `controlNamespace` does not start with `src-`, when validated, then it fails; given a Source without `controlNamespace`, then it defaults to `src-<metadata.name>`.
- Given a Source with no `allow.rawManifests`, when validated, then it defaults to an empty list (no passthrough).

#### TK-0104 — Write the `Actor` and `Target` kinds

| Field | Value |
|---|---|
| Parent | ST-01-02-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-0103 |
| Refs | K-02, K-03, K-26, R1 |
| Files | `kernel/schema/actor.cue`, `kernel/schema/target.cue`, `tests/fixtures/kernel/actor/`, `tests/fixtures/kernel/target/`, `tests/bats/kernel/actor.bats`, `tests/bats/kernel/target.bats` |

**Goal.** `#Actor` and `#Target` exist, closed, with fixtures that prove each rule.

**Context.** PRD §4.3.
- `#Actor` (lives in `custom/actors/`): `spec.type: "human" | "team" | "agent"`, `spec.identity?: {group?: string}`. Rule: `type: team` needs `identity.group` (the TeamSpace RoleBinding binds this group, PRD §6.1). Agents are Actors too (K-26).
- `#Target` (lives in `custom/targets/`): `spec.type: #TargetType` (from TK-0103), `cloud?: string` (for example `azure`; a plain name, not an enum, K-02), `region?: string`, `env: string` (lowercase, `^[a-z0-9-]+$`), `credentialsRef?: string` (a reference name, never a secret value). Rule: `type: cloud-account` needs `cloud` and `region`. Demo Targets: `aks-cp-dev` (type `cluster`) and an Azure cloud-account Target.
- Both embed `#Envelope`; `apiVersion: "catalog.opencp.dev/v1alpha1"`, `kind` constant. Cross-field rules use CUE `if` blocks inside the definition so the error names the field (`spec.identity.group`, `spec.cloud`).

**Steps.**
1. Write fixtures and bats files (use `vet_dir '#Actor' ./kernel/schema tests/fixtures/kernel/actor`, same for `#Target`).
2. Run, see failure. Implement both files. Run again.

**TDD.**
- **RED** — Write: `tests/bats/kernel/actor.bats`, `tests/bats/kernel/target.bats` and fixtures. Actor valid: `team-payments.yaml` (type team, group `payments-engineers`), `human-lead.yaml`, `agent-request-author.yaml`. Actor invalid: `type-not-allowed.yaml` (`robot`), `team-without-group.yaml`, `wrong-api-version.yaml`, `unknown-field.yaml`, `sets-status.yaml`. Target valid: `aks-cp-dev.yaml` (type cluster, env dev), `azure-dev-scus.yaml` (cloud-account, `cloud: azure`, `region: southcentralus`, `credentialsRef`). Target invalid: `type-not-allowed.yaml`, `cloud-account-without-cloud.yaml`, `cloud-account-without-region.yaml`, `missing-env.yaml`, `env-has-uppercase.yaml`, `unknown-field.yaml`, `sets-status.yaml`. Run: `bats tests/bats/kernel/actor.bats tests/bats/kernel/target.bats` → must FAIL (`#Actor`, `#Target` undefined).
- **GREEN** — Implement: `kernel/schema/actor.cue`, `kernel/schema/target.cue`. Run: same command, then `task test:kernel` → must PASS.
- **REFACTOR** — Pull the constant `apiVersion` into one `_kernelAPIVersion` value used by all kinds; tests stay green.

**Done when.**
- [ ] Both kinds are closed and every fixture fails or passes for the reason in its name.
- [ ] No tool name (for example `azure` as an enum value) appears as a schema constraint; `azure` appears only in fixtures.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

#### TK-0105 — Write the `Source` kind with `controlNamespace` and `allow`

| Field | Value |
|---|---|
| Parent | ST-01-02-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-0103 |
| Refs | K-11, K-18, D-w, D-e, D-t, R1, BL-002 |
| Files | `kernel/schema/source.cue`, `tests/fixtures/kernel/source/`, `tests/bats/kernel/source.bats` |

**Goal.** `#Source` exists with `repo`, `branch`, `path`, `owner`, `controlNamespace` and the `allow` block, and its fixtures prove each rule.

**Context.** PRD §4.3 and D-w. A Source is an overlay repo openCP watches and what it may ask for (K-11). Gate 3 (EP-05) and the generated AppProject (EP-07) read it.
- `repo`: `https://` URL (GitHub only for now, D-e, but the schema does not name GitHub).
- `branch`: default `main`. `path`: default `requests/`.
- `owner`: required `Actor/` reference, the Actor that owns Requests from this repo (PRD §4.3); the render uses it for `spec.resolved.owner` when the contract has no `team` (§6.5).
- `controlNamespace`: the control-plane namespace where this Source's Requests (XRs) live, `src-<source>` (D-w). Default `"src-\(metadata.name)"`; when set, it must be a `#Name` that starts with `src-`.
- `allow.kinds`: non-empty list of PascalCase kind names (Capability or Blueprint kinds).
- `allow.targets`: list of `#RefPattern` that start with `Target/`.
- `allow.namespaces`: list of name patterns (`#Name` characters plus `*`); default `[controlNamespace]`.
- `allow.rawManifests`: list of `<group>/<version>/<Kind>` strings (core group = `v1/<Kind>`, e.g. `apps/v1/Deployment`, `v1/ConfigMap`) allowed as passthrough (K-18); default `[]` (passthrough off).

**Steps.**
1. Write fixtures and `source.bats` (`vet_dir '#Source' ...`), plus one `cue_ok` case that exports a Source without `controlNamespace` and checks the value is `src-<name>`.
2. Run, see failure. Implement. Run again.

**TDD.**
- **RED** — Write: `tests/bats/kernel/source.bats` and fixtures. Valid: `team-payments.yaml` (full, `controlNamespace: src-team-payments`, `allow.targets: [Target/aks-cp-dev, Target/azure-dev-*]`, `rawManifests: []`), `defaults-only.yaml` (no branch, path, controlNamespace, rawManifests). Default checks: `cue export` of `defaults-only.yaml` unified with `#Source` gives `branch: main`, `path: requests/`, `controlNamespace: src-<name>`, `namespaces: [src-<name>]`, `rawManifests: []`. Invalid: `control-namespace-not-src-prefixed.yaml`, `repo-not-https.yaml`, `missing-owner.yaml`, `owner-not-actor-ref.yaml`, `missing-allow.yaml`, `allow-kinds-empty.yaml`, `allow-kind-lowercase.yaml`, `allow-target-not-target-ref.yaml` (`Actor/x`), `allow-namespace-has-uppercase.yaml`, `raw-manifest-not-group-version-kind.yaml` (`Deployment`), `unknown-field.yaml`, `sets-status.yaml`. Run: `bats tests/bats/kernel/source.bats` → must FAIL (`#Source` undefined).
- **GREEN** — Implement: `kernel/schema/source.cue`. Run: same command, then `task test:kernel` → must PASS.
- **REFACTOR** — Reuse `#RefPattern` and a shared `#KindName` (PascalCase) value; tests stay green.

**Done when.**
- [ ] `#Source` has every field in PRD §4.3 and the defaults above.
- [ ] Every fixture behaves as named.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** A default that interpolates a sibling field (`"src-\(metadata.name)"`) resolves to a concrete value under `cue vet -c` and `cue export`.

### ST-01-02-02 — `Capability`, `Block`, `Policy` schemas with fixtures

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | A |
| Tasks | TK-0106, TK-0107 |

**Story.** As a plugin author, I want schemas for the Menu kinds Capability, Block and Policy, so that contracts, their tool implementations and the rules on them are checked before they reach the catalog.

**Acceptance criteria.**
- Given a Block whose `implements` is not a `Capability/` reference, when validated, then it fails.
- Given a Block with an empty `supports`, when validated, then it fails.
- Given a Policy with a `tier` outside `enforced | default | optional`, when validated, then it fails.
- Given a Capability with `lifecycle: beta`, when validated, then it fails.

#### TK-0106 — Write the `Capability` and `Block` kinds

| Field | Value |
|---|---|
| Parent | ST-01-02-02 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-0103 |
| Refs | K-02, K-07, K-10, K-19, K-27, K-28, R1 |
| Files | `kernel/schema/capability.cue`, `kernel/schema/block.cue`, `tests/fixtures/kernel/capability/`, `tests/fixtures/kernel/block/`, `tests/bats/kernel/capability.bats`, `tests/bats/kernel/block.bats` |

**Goal.** `#Capability` and `#Block` exist, closed, with fixtures.

**Context.** PRD §4.3, §4.5, §6.
- `#Capability` (in `capabilities/<domain>/<name>/capability.yaml`): `title: string & !=""`, `domain: #Name` (tenancy, cloud, compute, data, ...), `lifecycle: "experimental" | "stable" | "deprecated"`, `schema: =~"^#[A-Z][A-Za-z0-9]*$"` (name of the CUE definition, for example `#TeamSpace`), `outputs: [...string]` (identifiers, unique), `visibleTo?: [...#Ref]` each starting with `Persona/` (Personas arrive in M2; `visibleTo` is set on every Capability in ST-13-01-01).
- `#Block` (in `plugins/*/blocks/<block>/block.yaml`): `implements: #Ref` starting with `Capability/`, `supports: {cloud?: [...string], targetType?: [...#TargetType]}` with at least one key, `provisioner: #Name` (a name, not a tool enum; K-02), `requires?: [...#Ref]`, `deletion: {default: #DeletionMode}`, `source: string` (relative path to the Composition, for example `./composition/`), `mapping?: string` (optional so a Block can exist before the imports, BL-001).
- The six-line Block choice (§4.5) reads `implements`, `supports` and `provisioner`; keep those names exact.

**Steps.**
1. Write fixtures and bats files. 2. Run, see failure. 3. Implement. 4. Run again.

**TDD.**
- **RED** — Write: `tests/bats/kernel/capability.bats`, `tests/bats/kernel/block.bats` and fixtures. Capability valid: `teamspace.yaml` (outputs `[namespace, quotaName]`), `resourcegroup.yaml` (with `visibleTo: [Persona/platform-engineer]`). Capability invalid: `lifecycle-not-allowed.yaml` (`beta`), `schema-without-hash.yaml` (`TeamSpace`), `empty-title.yaml`, `duplicate-output.yaml`, `visible-to-not-persona-ref.yaml`, `unknown-field.yaml`, `sets-status.yaml`. Block valid: `k8s-namespace.yaml` (`supports.targetType: [cluster]`, `provisioner: crossplane`, `deletion.default: delete`, no `mapping`), `azure-resource-group.yaml` (`supports.cloud: [azure]`, with `mapping: ./mapping.cue`). Block invalid: `implements-not-capability-ref.yaml`, `supports-empty.yaml`, `supports-bad-target-type.yaml`, `deletion-default-not-allowed.yaml` (`purge`), `missing-source.yaml`, `provisioner-has-uppercase.yaml`, `unknown-field.yaml`, `sets-status.yaml`. Run: `bats tests/bats/kernel/capability.bats tests/bats/kernel/block.bats` → must FAIL (definitions undefined).
- **GREEN** — Implement: both files. Run: same command, then `task test:kernel` → must PASS.
- **REFACTOR** — Share a `#RefTo(kind)` style helper (or a regex per kind) for `Capability/`, `Persona/`, `Target/`, `Actor/` prefixed refs; tests stay green.

**Done when.**
- [ ] Both kinds closed; every fixture behaves as named.
- [ ] `provisioner` and `supports.cloud` are plain names, not tool enums.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `list.UniqueItems` (or an equivalent) is available on the pinned CUE version for the unique `outputs` rule.

#### TK-0107 — Write the `Policy` kind

| Field | Value |
|---|---|
| Parent | ST-01-02-02 |
| Milestone | M1 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | TK-0103 |
| Refs | K-06, K-19, K-24, K-02, R1 |
| Files | `kernel/schema/policy.cue`, `tests/fixtures/kernel/policy/`, `tests/bats/kernel/policy.bats` |

**Goal.** `#Policy` exists, closed, with fixtures; EP-03 Policies can be written against it.

**Context.** PRD §4.3, §5, §13.3. A Policy is a rule plus how strict it is.
- `tier: "enforced" | "default" | "optional"` (K-24).
- `appliesTo: {kinds: [...#KindName] (non-empty), targets?: [...#RefPattern] each starting with Target/}`.
- `rule: {engine: #Name, ref: string}`. `engine` names a `policy-engine` adapter (`cue` in M1, `kyverno` in M2) but the kernel does not list them (K-02); the catalog build checks it against `bindings.yaml`. `ref` is the rule file path (a `#Check` file for engine `cue`, §13.3).
- `effect?` (PRD §4.3, frozen in `docs/interfaces.md`): `{deletion: "orphan" | "block", approvers?: #Ref}`. `approvers` is a single `Actor/` reference (not a list) and is required when `deletion` is `block` (`if effect.deletion == "block" { effect: approvers: _ }`). `delete` is not allowed, because an effect only makes the Block default stricter, never looser. So `deletion-protection-prod` sets `block` with `approvers: Actor/platform-admins` and `stateful-prod-orphans` sets `orphan` (ST-03-01-02).

**Steps.**
1. Write fixtures and `policy.bats`. 2. Run, see failure. 3. Implement. 4. Run again.

**TDD.**
- **RED** — Write: `tests/bats/kernel/policy.bats` and fixtures. Valid: `rg-location-allowed.yaml` (enforced, kinds `[ResourceGroup]`, engine `cue`), `prod-clusters-must-be-ha.yaml` (targets `[Target/*-prod-*]`), `deletion-protection-prod.yaml` (`effect: {deletion: block, approvers: Actor/platform-admins}`). Invalid: `tier-not-allowed.yaml` (`strict`), `applies-to-without-kinds.yaml`, `applies-to-kinds-empty.yaml`, `target-pattern-not-target-ref.yaml`, `rule-without-ref.yaml`, `rule-without-engine.yaml`, `effect-deletion-not-allowed.yaml` (`purge`), `effect-block-without-approvers.yaml`, `effect-deletion-delete.yaml`, `effect-approvers-is-list.yaml`, `effect-approvers-not-actor-ref.yaml`, `unknown-field.yaml`, `sets-status.yaml`. Run: `bats tests/bats/kernel/policy.bats` → must FAIL (`#Policy` undefined).
- **GREEN** — Implement: `kernel/schema/policy.cue`. Run: same command, then `task test:kernel` → must PASS.
- **REFACTOR** — Reuse `#KindName`, `#RefPattern`, `#DeletionMode`; tests stay green.

**Done when.**
- [ ] `#Policy` closed; every fixture behaves as named.
- [ ] `rule.engine` is a plain name, no tool enum.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none (the `effect` shape is fixed by PRD §4.3).

### ST-01-02-03 — `Plugin`, `Entity` schemas with fixtures

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | A |
| Tasks | TK-0108, TK-0109 |

**Story.** As the catalog build and the status writer, I want schemas for the Plugin box and the Entity record, so that every plugin manifest and every inventory file has a checked shape.

**Acceptance criteria.**
- Given a Plugin whose `metadata.version` is not semver, when validated, then it fails.
- Given a Plugin without `spec.requiresCue`, when validated, then it passes (optional until EP-14).
- Given an Entity with `status.phase: done`, when validated, then it fails.
- Given an Entity with a `status` block, when validated, then it passes (Entity is the only kind with `status`).

#### TK-0108 — Write the `Plugin` kind

| Field | Value |
|---|---|
| Parent | ST-01-02-03 |
| Milestone | M1 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | TK-0103 |
| Refs | K-22, K-13, K-02, R1, BL-001 |
| Files | `kernel/schema/plugin.cue`, `tests/fixtures/kernel/plugin/`, `tests/bats/kernel/plugin.bats` |

**Goal.** `#Plugin` exists, closed, with fixtures; the PRD §7.3 example shape passes.

**Context.** PRD §4.3, §7.3. A Plugin is the shipping box for one tool (`plugins/<tool>/plugin.yaml`).
- `metadata` adds `version` (semver, `^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$`). Embed `#Metadata` in a struct that adds `version` (do not use `&` on the closed `#Metadata`, see TK-0102).
- `spec.lifecycle: "experimental" | "stable" | "deprecated"`, `requiresKernel: string` (a range, for example `">=0.1 <1.0"`), `dependsOn: [...#Name]` (default `[]`), `requiresCue?: [...{module: string, minVersion: =~"^v[0-9]+\.[0-9]+\.[0-9]+"}]` (optional until EP-14; module path is open because BL-001 is unanswered).
- `spec.provides: {install: bool, adapters: [...#Name] (port names it fills), blocks: [...{name: #Name, implements: Capability/ ref}], capabilities?: [...Capability/ ref]}`.
- `spec.permissions: {namespaces: [...name pattern with *], apiGroups: [...string]}`.

**Steps.**
1. Write fixtures and `plugin.bats`. 2. Run, see failure. 3. Implement. 4. Run again.

**TDD.**
- **RED** — Write: `tests/bats/kernel/plugin.bats` and fixtures. Valid: `azure-resource-group.yaml` (shape of PRD §7.3), `kubernetes-tenancy-no-requires-cue.yaml`, `github-adapter-only.yaml` (`provides.adapters: [git-platform]`, `blocks: []`, `install: false`). Invalid: `version-not-semver.yaml`, `missing-version.yaml`, `missing-provides.yaml`, `block-implements-not-capability.yaml`, `requires-cue-without-min-version.yaml`, `min-version-without-v.yaml`, `lifecycle-not-allowed.yaml`, `unknown-field.yaml`, `sets-status.yaml`. Run: `bats tests/bats/kernel/plugin.bats` → must FAIL (`#Plugin` undefined).
- **GREEN** — Implement: `kernel/schema/plugin.cue`. Run: same command, then `task test:kernel` → must PASS.
- **REFACTOR** — Share `#Lifecycle` with `#Capability`; tests stay green.

**Done when.**
- [ ] `#Plugin` closed; every fixture behaves as named; `requiresCue` is optional.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether `provides.adapters` should be checked against the 13 port names here (import of `kernel/ports` from `kernel/schema`) or by the catalog build; default in this task: plain `#Name`, record the choice.

#### TK-0109 — Write the `Entity` kind

| Field | Value |
|---|---|
| Parent | ST-01-02-03 |
| Milestone | M1 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | TK-0103 |
| Refs | K-03, K-15, K-20, R1, R9 |
| Files | `kernel/schema/entity.cue`, `tests/fixtures/kernel/entity/`, `tests/bats/kernel/entity.bats` |

**Goal.** `#Entity` exists with its machine-written `status`, matching the frozen Entity format (PRD §10.1, frozen item 7).

**Context.** PRD §4.3, §10.1. Written only by the status writer (EP-11). It is the one kind that embeds `#Envelope` and adds `status`.
- `metadata.namespace` and `metadata.owner` are required for Entity.
- `spec: {kind: #KindName, target: Target/ ref, request: {source: Source/ ref, path: string, commit: =~"^[0-9a-f]{40}$"} (full 40-character SHA, D-ac), deliveredBy: Block/ ref}`.
- `status: {phase: "provisioning" | "ready" | "failed" | "deleting" | "orphaned", outputs: {[string]: _}, lastChanged: RFC 3339 time string}`. Use `time.Time` from the CUE standard library if it validates RFC 3339, otherwise a regex.

**Steps.**
1. Write fixtures and `entity.bats`. 2. Run, see failure. 3. Implement. 4. Run again.

**TDD.**
- **RED** — Write: `tests/bats/kernel/entity.bats` and fixtures. Valid: `team-payments-dev-teamspace.yaml` (PRD §10.1 shape), `rg-orphaned.yaml` (phase `orphaned`). Invalid: `phase-not-allowed.yaml` (`done`), `delivered-by-not-block-ref.yaml`, `target-not-target-ref.yaml`, `commit-not-hex.yaml`, `commit-short-sha.yaml`, `missing-owner.yaml`, `missing-namespace.yaml`, `last-changed-not-rfc3339.yaml`, `unknown-field.yaml`, `unknown-status-field.yaml`. Run: `bats tests/bats/kernel/entity.bats` → must FAIL (`#Entity` undefined).
- **GREEN** — Implement: `kernel/schema/entity.cue`. Run: same command, then `task test:kernel` → must PASS.
- **REFACTOR** — Name `#Phase` so the status writer (lane B) can reference it; tests stay green.

**Done when.**
- [ ] `#Entity` matches PRD §10.1 field by field; every fixture behaves as named.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `time.Time` behaviour in `cue vet` on the pinned CUE version.

### ST-01-02-04 — `Persona`, `Blueprint`, `Workflow` schemas with fixtures (Workflow steps may only call a `task`)

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | A |
| Tasks | TK-0110, TK-0111 |

**Story.** As a platform engineer building golden paths, I want schemas for Personas, Blueprints and Workflows, so that menu views, bundles of Capabilities and tool-neutral step lists are checked like every other kind.

**Acceptance criteria.**
- Given a Blueprint part whose `dependsOn` names a part id that does not exist, when validated, then it fails.
- Given a Workflow step whose `run` is a shell command (for example `bash -c ...`), when validated, then it fails.
- Given a Workflow step that runs `request:validate`, when validated, then it passes.
- Given any of the three kinds with an unknown field, when validated, then it fails.

#### TK-0110 — Write the `Persona` and `Blueprint` kinds

| Field | Value |
|---|---|
| Parent | ST-01-02-04 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-0112 |
| Refs | K-02, K-03, D-s, D-z, R1, R5 |
| Files | `kernel/schema/persona.cue`, `kernel/schema/blueprint.cue`, `kernel/schema/kinds.cue`, `tests/fixtures/kernel/persona/`, `tests/fixtures/kernel/blueprint/`, `tests/bats/kernel/persona.bats`, `tests/bats/kernel/blueprint.bats` |

**Goal.** `#Persona` and `#Blueprint` exist, closed, registered in the kind registry, with fixtures.

**Context.** PRD §4.3.
- `#Persona` (`defaults/personas/`, `custom/personas/`): `spec: {title: string & !="", description: string}`.
- `#Blueprint` (`blueprints/`): `spec: {title, kind: #KindName (the Request kind it creates, for example TeamEnvironment), apiVersion: group/version (D-s: group blueprints.opencp.dev), package: string (where its #Expand lives), parts: [...{id: #Name, capability: Capability/ ref, dependsOn?: [...string]}], visibleTo?: [...#Ref] (each Persona/)}` with at least one part.
- Rules: part ids unique; every `dependsOn` entry is an id of another part in the same Blueprint; a part cannot depend on itself. Longer cycles are left to the catalog build (lane B). Write these as CUE comprehensions inside the definition.
- `TeamEnvironment` (D-z) = one TeamSpace + one ResourceGroup; use it as the valid fixture.
- Add `Persona` and `Blueprint` to `#KindMap` and `kernelKinds` in `kernel/schema/kinds.cue` (made in TK-0112). The meta test from TK-0112 then requires `unknown-field.yaml` and `sets-status.yaml` fixtures for both.

**Steps.**
1. Write fixtures and bats files. 2. Add the two kinds to `kinds.cue` (meta test now fails too). 3. Implement. 4. Run all kernel tests.

**TDD.**
- **RED** — Write: `tests/bats/kernel/persona.bats`, `tests/bats/kernel/blueprint.bats` and fixtures. Persona valid: `platform-engineer.yaml`, `developer.yaml`. Persona invalid: `missing-title.yaml`, `unknown-field.yaml`, `sets-status.yaml`. Blueprint valid: `team-environment.yaml` (parts `space` → `Capability/teamspace`, `rg` → `Capability/resourcegroup`, `rg.dependsOn: [space]`). Blueprint invalid: `no-parts.yaml`, `duplicate-part-id.yaml`, `part-depends-on-unknown-part.yaml`, `part-depends-on-itself.yaml`, `part-capability-not-capability-ref.yaml`, `api-version-without-version.yaml`, `unknown-field.yaml`, `sets-status.yaml`. Run: `bats tests/bats/kernel/` → must FAIL (`#Persona`, `#Blueprint` undefined; meta test fails on the new registry entries).
- **GREEN** — Implement: `persona.cue`, `blueprint.cue`, registry entries. Run: `bats tests/bats/kernel/` then `task test:kernel` → must PASS.
- **REFACTOR** — Reuse `#KindName`, `#Name`; tests stay green.

**Done when.**
- [ ] Both kinds closed, registered, every fixture behaves as named.
- [ ] The TK-0112 meta test passes with 10 kinds registered.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** CUE comprehension for "every dependsOn is a known id" gives an error that names the field (for the `# expect:` line).

#### TK-0111 — Write the `Workflow` kind (steps call only a frozen `task` target)

| Field | Value |
|---|---|
| Parent | ST-01-02-04 |
| Milestone | M2 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-0112 |
| Refs | K-25, K-02, R1, R8 |
| Files | `kernel/schema/workflow.cue`, `kernel/schema/kinds.cue`, `tests/fixtures/kernel/workflow/`, `tests/bats/kernel/workflow.bats` |

**Goal.** `#Workflow` exists; a step can only name one frozen Taskfile target, which keeps Workflows tool-neutral (K-25). Input for the workflow compiler (ST-08-06-01) and the Workflow objects in ST-13-03-01.

**Context.** PRD §4.3, §13.4.
- `spec.inputs`: PRD gives no fields. Proposal: `inputs?: [#Name]: {description?: string, required: *false | bool, default?: string}`. Follow `docs/interfaces.md` if it defines them.
- `spec.steps: [...{id: #Name, run: #TaskTarget, args?: [string]: string, needs?: [...string]}]`, at least one step.
- `#TaskTarget`: a disjunction of the frozen target names in PRD §13.4 (33 names, incl. the five `git:*` targets) (`test`, `lint:layers`, `catalog:build`, ... `e2e:cleanup`). Copy the list exactly. A new target name means a kernel change on purpose.
- Rules: step ids unique; every `needs` entry is an id of an earlier or other step; no self-need. The closed step struct rejects fields like `uses`, `script`, `image`, `shell`.
- Add `Workflow` to `#KindMap` and `kernelKinds` (11 kinds total).

**Steps.**
1. Write fixtures and `workflow.bats`; add a case that compares `#TaskTarget` values to the §13.4 list written in the test. 2. Register the kind. 3. Implement. 4. Run all kernel tests.

**TDD.**
- **RED** — Write: `tests/bats/kernel/workflow.bats` and fixtures. Valid: `request-pr.yaml` (steps `validate` → `request:validate`, `dry-run` → `request:render` with `args: {DRY_RUN: "true"}`, `needs: [validate]`), `request-merge.yaml`. Invalid: `step-runs-shell-command.yaml` (`run: "bash -c 'cue vet'"`), `step-runs-unknown-target.yaml` (`run: deploy:prod`), `step-has-uses-field.yaml`, `step-needs-unknown-step.yaml`, `step-needs-itself.yaml`, `duplicate-step-id.yaml`, `no-steps.yaml`, `unknown-field.yaml`, `sets-status.yaml`. Also: `#TaskTarget` has exactly 33 values equal to the §13.4 list; registry lists 11 kinds. Run: `bats tests/bats/kernel/` → must FAIL (`#Workflow` undefined).
- **GREEN** — Implement: `kernel/schema/workflow.cue`, registry entry. Run: `bats tests/bats/kernel/` then `task test:kernel` → must PASS.
- **REFACTOR** — Keep the `#TaskTarget` list sorted alphabetically with a comment pointing at PRD §13.4; tests stay green.

**Done when.**
- [ ] `#Workflow` closed; every fixture behaves as named; `#TaskTarget` equals the frozen list.
- [ ] The kind registry has all 11 kinds and the meta test passes.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether Workflow step args are passed as Taskfile variables (`task request:render DRY_RUN=true`) or CLI args; confirm with the frozen task argument list in `docs/interfaces.md`.

### ST-01-02-05 — Every kind rejects unknown fields; every example object in this PRD passes unchanged

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | A |
| Tasks | TK-0112, TK-0113 |

**Story.** As a lane building on the kernel, I want proof that every kind is closed and that the documented examples are valid, so that the PRD, the fixtures and the schemas never drift apart.

**Acceptance criteria.**
- Given the kind registry, when the meta test runs, then every registered kind has an `unknown-field.yaml` fixture that fails, and every kind except Entity has a `sets-status.yaml` fixture that fails.
- Given the PRD example `bindings.yaml`, Plugin and Entity copied byte for byte, when validated, then they pass.
- Given every file in `tests/fixtures/custom/`, when validated against the kind named in its `kind` field, then it passes.

#### TK-0112 — Write the kind registry and the "every kind is closed" meta test

| Field | Value |
|---|---|
| Parent | ST-01-02-05 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-0104, TK-0105, TK-0106, TK-0107, TK-0108, TK-0109 |
| Refs | K-02, K-03, K-05, R1 |
| Files | `kernel/schema/kinds.cue`, `tests/bats/kernel/kinds.bats` |

**Goal.** One registry maps every kernel kind name to its definition, and a meta test proves every registered kind is closed and fully fixtured.

**Context.** The catalog build (lane B, ST-04-01-01) needs to pick a definition by an object's `kind`. Provide in `kernel/schema/kinds.cue`: `#KindMap: {Actor: #Actor, Target: #Target, Source: #Source, Capability: #Capability, Block: #Block, Policy: #Policy, Plugin: #Plugin, Entity: #Entity}` and `kernelKinds: [for k, _ in #KindMap {k}]` (sorted). In M1 the registry has 8 kinds; TK-0110 and TK-0111 add the other 3 in M2. Fixture folder name = lowercase kind (`tests/fixtures/kernel/<kind>/`).

**Steps.**
1. Write `kinds.bats`: read `kernelKinds` with `cue export ./kernel/schema -e kernelKinds --out json | jq -r '.[]'`; for each kind check `valid/` has at least one file, `invalid/unknown-field.yaml` exists and fails, `invalid/sets-status.yaml` exists and fails (skip for Entity), and every file under the kind's folder is vetted against `#KindMap.<Kind>`. Also check every definition in the map has `apiVersion: "catalog.opencp.dev/v1alpha1"` and `kind == key`.
2. Run, see failure. 3. Implement `kinds.cue`. 4. Fix any missing fixture the meta test finds.

**TDD.**
- **RED** — Write: `tests/bats/kernel/kinds.bats`. Cases: registry exports exactly the 8 M1 kind names; per kind: has valid fixtures, has failing `unknown-field.yaml`, has failing `sets-status.yaml` (not Entity), `apiVersion` constant equals `catalog.opencp.dev/v1alpha1`, `kind` equals the map key. Run: `bats tests/bats/kernel/kinds.bats` → must FAIL (`kernelKinds` undefined).
- **GREEN** — Implement: `kernel/schema/kinds.cue`; add any fixture the meta test reports missing (in the owning kind's fixture folder). Run: `bats tests/bats/kernel/kinds.bats` then `task test:kernel` → must PASS.
- **REFACTOR** — Remove per-kind `vet_dir` duplication only if the meta test now covers it fully; tests stay green.

**Done when.**
- [ ] `#KindMap` and `kernelKinds` exist with the 8 M1 kinds.
- [ ] The meta test passes and would fail if a new kind were registered without fixtures.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `cue export -e` on a list comprehension over a definition's fields works on the pinned CUE version (fallback: write `kernelKinds` as a literal list and test it equals the map keys).

#### TK-0113 — Prove the PRD examples and the sample custom folder pass unchanged

| Field | Value |
|---|---|
| Parent | ST-01-02-05 |
| Milestone | M1 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | TK-0112, TK-0116, ST-00-04-02 |
| Refs | K-03, K-09, K-22, K-20, R1 |
| Files | `tests/fixtures/kernel/prd-examples/bindings-live.yaml`, `tests/fixtures/kernel/prd-examples/plugin-azure-resource-group.yaml`, `tests/fixtures/kernel/prd-examples/entity-team-payments-dev.yaml`, `tests/bats/kernel/prd-examples.bats` |

**Goal.** Every YAML example in the PRD and every file in the sample custom folder validates against the kernel without edits.

**Context.** The PRD YAML examples are: §4.4 `custom/bindings.yaml` (check with `#Bindings` from `kernel/ports/`), §7.3 Plugin manifest, §10.1 Entity. Copy them byte for byte from `build-docs/PRD.md`, including their comment lines (placeholders like `<chiru-module-path>` stay as they are; the schemas must accept them). `tests/fixtures/custom/` is the frozen sample custom folder from ST-00-04-02 that lanes build against; each file is vetted against `#KindMap.<kind>` (or `#Bindings` for `bindings.yaml`). If a PRD example fails, do not change the PRD: stop and tell the user (PRD §0.2 rule 7), and record the gap in `backlogs.md`.

**Steps.**
1. Copy the three examples. 2. Write `prd-examples.bats` with one case per example and one case that loops over `tests/fixtures/custom/**/*.yaml`. 3. Run. 4. Fix schemas (not examples) until green, or stop and report.

**TDD.**
- **RED** — Write: `tests/bats/kernel/prd-examples.bats` and the three copies. Cases: each example passes its definition; a byte-compare case checks each copy still matches the text block in `build-docs/PRD.md` (extract the fenced block by its first comment line); every file in `tests/fixtures/custom/` passes its kind. Run: `bats tests/bats/kernel/prd-examples.bats` → must FAIL (written before the copies exist, so the byte-compare cases fail with "file not found"; any schema gaps show up as vet failures).
- **GREEN** — Implement: add the copies; fix schema gaps in `kernel/` if any. Run: `bats tests/bats/kernel/prd-examples.bats` then `task test:kernel` → must PASS.
- **REFACTOR** — Make the PRD block extractor a helper function in `tests/bats/kernel/helpers.bash`; tests stay green.

**Done when.**
- [ ] The three PRD examples pass unchanged and match the PRD text.
- [ ] Every file in `tests/fixtures/custom/` passes.
- [ ] Any PRD/schema disagreement is reported to the user and logged in `backlogs.md`, not hidden.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

## FT-01-03 — Ports and bindings

The 13 ports (job slots) with their adapter cardinality, and the `#Bindings` schema for `custom/bindings.yaml`: which adapter fills each port, which provisioners are on, Block preference, and the state target in both modes (D-k). Ports name no tool (K-02); adapters are listed only by plugins (`provides.adapters`) and by `bindings.yaml`.

### ST-01-03-01 — 13 port definitions with job and adapter cardinality

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | A |
| Tasks | TK-0114 |

**Story.** As a platform engineer choosing tools, I want each job slot defined once with how many adapters may fill it, so that `bindings.yaml` can be checked and a new tool plugs in without a kernel change.

**Acceptance criteria.**
- Given `kernel/ports/`, when exported, then it lists exactly the 13 ports of PRD §4.4 with a job and a cardinality.
- Given the text of `kernel/ports/`, when searched for v1 adapter names, then none is found.

#### TK-0114 — Write the 13 port definitions

| Field | Value |
|---|---|
| Parent | ST-01-03-01 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-0101 |
| Refs | K-02, K-09, D-e, D-m, R1 |
| Files | `kernel/ports/ports.cue`, `tests/bats/kernel/ports.bats` |

**Goal.** `kernel/ports/ports.cue` (package `ports`) defines `#Port` and the 13 ports with job and cardinality, naming no tool.

**Context.** PRD §4.4. Define `#Port: {name: #Name, job: string & !="", active: {min: int & >=0, max?: int & >=1, perEnvironment: *false | bool}, definedOnly: *false | bool}` and `ports: [N=string]: #Port & {name: N}`. Values from the "How many active" column:

| Port | active | definedOnly |
|---|---|---|
| `git-platform` | min 1, max 1 | false |
| `pipeline-engine` | min 1, max 1, perEnvironment | false |
| `gitops-actuator` | min 1, max 1 | false |
| `composition-engine` | min 1, max 1 | false |
| `policy-engine` | min 1 (several) | false |
| `inventory-store` | min 1, max 2 (one or both) | false |
| `telemetry` | min 1, max 1 | false |
| `identity` | min 1, max 1 | false |
| `secret-store` | min 1, max 1, perEnvironment | false |
| `workflow-engine` | min 0, max 1 | true (no v1 adapter) |
| `event-bus` | min 0, max 1 | true (no v1 adapter) |
| `agent-runtime` | min 0 (several) | false |
| `provisioner` | min 1 (several) | false |

Ports that are M2 in practice (`telemetry`, `identity`) still need `min 1` only when bound; `#Bindings` (TK-0115) does not force every port to be bound. The v1 adapter names (`github`, `github-actions`, `tekton`, `argocd`, `crossplane`, `cue`, `kyverno`, `git-files`, `dolt`, `grafana-stack`, `dex`, `external-secrets`, `capi-capz-aso`) must not appear under `kernel/`; they appear only in fixtures and plugin manifests. `kernel/ports` may import `kernel/schema` for `#Name`.

**Steps.**
1. Write `ports.bats`. 2. Run, see failure. 3. Implement. 4. Run again.

**TDD.**
- **RED** — Write: `tests/bats/kernel/ports.bats`. Cases: `cue export ./kernel/ports -e ports --out json` has exactly 13 keys equal to the PRD list; each port's `job` is non-empty; each port's `active` equals the table above (written in the test); `workflow-engine` and `event-bus` have `definedOnly: true`, all others false; a word-boundary grep for each v1 adapter name (except `cue`, which collides with the file extension, checked only outside comments and `import` lines) over `kernel/` finds nothing; `#Port` rejects an unknown field. Run: `bats tests/bats/kernel/ports.bats` → must FAIL (`kernel/ports` package missing).
- **GREEN** — Implement: `kernel/ports/ports.cue`. Run: `bats tests/bats/kernel/ports.bats` then `task test:kernel` → must PASS.
- **REFACTOR** — Use the PRD's "Job" text for `job`; keep ports in PRD order; tests stay green.

**Done when.**
- [ ] 13 ports with job and cardinality exactly as above.
- [ ] No v1 adapter name under `kernel/` (test proves it).
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none

### ST-01-03-02 — `#Bindings` schema incl. the `state` block for both modes; bad bindings fail

| Field | Value |
|---|---|
| Milestone | M1 |
| Lane | A |
| Tasks | TK-0115, TK-0116 |

**Story.** As a platform admin, I want `custom/bindings.yaml` checked against the ports, so that a typo, an unknown port, too many adapters, or a broken state target setting fails before it reaches the render.

**Acceptance criteria.**
- Given a binding for a port that does not exist, when validated, then it fails.
- Given two adapters on `git-platform` (a one-adapter port), when validated, then it fails.
- Given `state.mode: in-repo` without `path`, when validated, then it fails; given `state.mode: separate-repo` without `repo`, then it fails.
- Given the PRD §4.4 example, when validated, then it passes.

#### TK-0115 — Write `#Bindings` for ports, provisioners and Block preference

| Field | Value |
|---|---|
| Parent | ST-01-03-02 |
| Milestone | M1 |
| Lane | A |
| Estimate | 2h |
| Depends on | TK-0114 |
| Refs | K-09, K-10, K-02, R1 |
| Files | `kernel/ports/bindings.cue`, `tests/fixtures/kernel/bindings/valid/`, `tests/fixtures/kernel/bindings/invalid/`, `tests/bats/kernel/bindings.bats` |

**Goal.** `#Bindings` checks the `ports`, `provisioners` and `blockPreference` parts of `bindings.yaml` against the port cardinalities.

**Context.** PRD §4.4, §4.5. Shape of the file (see the PRD example):
- `ports`: closed map; keys are port names from `ports` (TK-0114) except `provisioner`, which is bound through `provisioners.enabled` instead (proposal, to avoid two places for one fact; a fixture proves `ports.provisioner` is rejected). Build it with a comprehension over `ports`, so an unknown key fails.
- Value per port: a map with required key `default`. Single-adapter ports (`max: 1`) take a string adapter name; multi-adapter ports take a non-empty list of unique names with at most `max` items (`policy-engine: {default: [cue]}`, `inventory-store: {default: [git-files]}`). Only ports with `perEnvironment: true` may have extra environment keys (`{default: github-actions, prod: tekton}`).
- `provisioners: {enabled: [...#Name]}` non-empty, unique.
- `blockPreference: [capabilityName=#Name]: [...#Name]` (Block names in order); default `{}`.
- `state`: required; its rules are TK-0116. In this task use a minimal valid `state` block in every fixture and accept any struct with `mode`.
Adapter names are plain `#Name` values; the catalog build checks that a plugin provides them.

**Steps.**
1. Write fixtures and `bindings.bats` (`vet_dir '#Bindings' ./kernel/ports tests/fixtures/kernel/bindings`). 2. Run, see failure. 3. Implement. 4. Run again.

**TDD.**
- **RED** — Write: `tests/bats/kernel/bindings.bats` and fixtures. Valid: `m1-live.yaml` (the M1 ports as in PRD §4.4), `m2-all-adapters.yaml` (adds `pipeline-engine: {default: github-actions, ci-tekton: tekton}`, `policy-engine: {default: [cue, kyverno]}`, `inventory-store: {default: [git-files, dolt]}`, `telemetry: {default: grafana-stack}`, `identity: {default: dex}`, `provisioners.enabled: [crossplane, capi-capz-aso]`, `blockPreference: {k8scluster: [azure-aks]}`). Invalid: `unknown-port.yaml` (`ports.message-queue`), `two-adapters-on-one-adapter-port.yaml` (`git-platform: {default: [github, gitea]}`), `three-inventory-stores.yaml`, `duplicate-policy-engine.yaml` (`[cue, cue]`), `env-key-on-single-port.yaml` (`gitops-actuator: {default: argocd, prod: argocd}`), `port-without-default.yaml`, `provisioner-bound-under-ports.yaml`, `provisioners-empty.yaml`, `missing-state.yaml`, `unknown-top-level-field.yaml`. Run: `bats tests/bats/kernel/bindings.bats` → must FAIL (`#Bindings` undefined).
- **GREEN** — Implement: `kernel/ports/bindings.cue`. Run: `bats tests/bats/kernel/bindings.bats` then `task test:kernel` → must PASS.
- **REFACTOR** — Derive the binding value shape from `#Port.active` in one helper definition instead of per-port code; tests stay green.

**Done when.**
- [ ] `#Bindings` enforces every cardinality from TK-0114 by comprehension, not by hand-written per-port rules.
- [ ] Every fixture behaves as named.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `list.MaxItems` / `list.UniqueItems` availability on the pinned CUE version; comprehension producing optional fields in a closed struct gives "field not allowed" for unknown keys.

#### TK-0116 — Write the `state` block of `#Bindings` for both modes

| Field | Value |
|---|---|
| Parent | ST-01-03-02 |
| Milestone | M1 |
| Lane | A |
| Estimate | 1.5h |
| Depends on | TK-0115 |
| Refs | D-k, K-14, K-21, D-e, D-u, R7 |
| Files | `kernel/ports/bindings.cue`, `tests/fixtures/kernel/bindings/valid/`, `tests/fixtures/kernel/bindings/invalid/`, `tests/bats/kernel/bindings.bats` |

**Goal.** `#Bindings.state` accepts the separate-repo mode (M1) and the in-repo `custom/state/` mode (M2) and rejects broken settings. The render takes the state root from here (D-k).

**Context.** PRD §4.4, §9.3, D-k. Both modes ship in v1, so the schema accepts both now; the in-repo mode is only used from M2 (ST-07-05-01).
- `mode: "separate-repo" | "in-repo"`.
- `separate-repo`: `gitPlatform: #Name` (required), `repo: =~"^https://"` (required; the PRD example uses `https://github.com/bhhc-wc/opencp-state-dev`, which must pass), `branch: *"main" | string`; `path` not allowed.
- `in-repo`: `path` required and must be `custom/state/` (allow with or without the trailing slash); `repo` not allowed (the repo is the one holding `custom/`, `bhhc-wc/opencp`, D-u); `gitPlatform: #Name` required; `branch: *"main" | string`.
- Cross-field: `state.gitPlatform` must equal `ports["git-platform"].default` (the writer uses the bound git-platform adapter).
Use `if mode == ...` blocks (not a disjunction of two structs) so errors name the field.

**Steps.**
1. Add fixtures and cases to `bindings.bats`. 2. Run, see failure. 3. Implement. 4. Run again.

**TDD.**
- **RED** — Write: new fixtures in `tests/fixtures/kernel/bindings/`. Valid: `state-separate-repo.yaml`, `state-in-repo.yaml` (`path: custom/state/`), `state-in-repo-no-trailing-slash.yaml`, `state-branch-default.yaml` (no branch; export shows `main`). Invalid: `state-in-repo-without-path.yaml`, `state-in-repo-path-outside-custom.yaml` (`path: state/`), `state-in-repo-with-repo.yaml`, `state-separate-repo-without-repo.yaml`, `state-separate-repo-with-path.yaml`, `state-repo-not-https.yaml`, `state-mode-not-allowed.yaml` (`mode: s3`), `state-git-platform-not-bound.yaml` (`gitPlatform: gitlab` while `git-platform: {default: github}`). Run: `bats tests/bats/kernel/bindings.bats` → must FAIL (state rules not written yet: the invalid state fixtures pass).
- **GREEN** — Implement: the `state` rules in `kernel/ports/bindings.cue`. Run: `bats tests/bats/kernel/bindings.bats` then `task test:kernel` → must PASS.
- **REFACTOR** — Name `#StateTarget` so lane B's render (`--state-root`) and `state:commit` can reference it; tests stay green.

**Done when.**
- [ ] Both modes accepted; every invalid state fixture fails for the reason in its name.
- [ ] `#StateTarget` is a named definition.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** none
