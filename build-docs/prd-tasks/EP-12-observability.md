# EP-12 — Observability signals

> Part of `build-docs/PRD.md` §16. Status lives in `build-docs/tracker.md`, never here.

**Goal.** Carry runtime signals (state kind 4, PRD 9.4) out of the control-plane cluster into the Grafana stack through the OTel collector: Kubernetes events and XR status to Loki and Mimir, render and pipeline traces to Tempo. Every Capability plugin ships one dashboard and one alert in `plugins/<plugin>/observability/`, and each alert is proven to fire in a forced test. Nothing here is ever read to decide desired state (K-15).
**Lanes.** U, B   **Milestones.** M2   **Task range.** TK-1201..TK-1299
**Exit criteria (M1).** n/a
**Exit criteria (M2).**
- Kubernetes events and openCP XR status changes are queryable in Loki; XR readiness metrics are queryable in Mimir; a test trace sent from the runner namespace is found in Tempo.
- The `TeamSpace`, `ResourceGroup`, `K8sCluster` and `Database` plugins each have a dashboard and an alert rule in their plugin's `observability/` folder, loaded by Argo CD #1; each alert fires in a forced test and its `promtool` unit test passes offline.

```
 control-plane cluster                                    observability namespace
 ---------------------                                    -----------------------
 Kubernetes events  --+                                   +--> Loki   (logs, events, XR changes)
 openCP XRs (watch) --+--> OTel collector (deployment) ---+--> Mimir  (metrics, ruler, alertmanager)
 kube-state-metrics --+    receivers: k8sobjects,         +--> Tempo  (traces)
   (XR conditions)         prometheus, otlp                        |
 runners (OTLP)    ----+                                  Grafana (datasource uids: mimir, loki, tempo)
                                                           dashboards from plugins/*/observability/
```

**Conventions.**
- Lane U owns this epic. The plugin observability files (`plugins/kubernetes-tenancy/observability/`, `plugins/azure-resource-group/observability/`, `plugins/azure-aks/observability/`, `plugins/azure-postgres/observability/`) are written by lane U in this epic (PRD 7.1 lists `observability/` in the plugin folder; PRD 12.3 gives `plugins/*/observability/` to lane U).
- Live check scripts live in `tests/e2e/observability/` and use `tests/e2e/lib/common.bash` (`kc`, from ST-09-01-02). Grafana, Mimir, Loki and Tempo are internal, so checks query them from inside the cluster (`in_cluster_curl` helper added in TK-1201).
- Alert rules are Prometheus rule-group YAML, unit-tested offline with `promtool test rules`, and loaded into the Mimir ruler. Dashboards are Grafana JSON loaded by the Grafana sidecar from labelled ConfigMaps.
- Versions and exact receiver or exporter fields are never taken from this file as fact: they carry `# VERIFY` and are pinned in `docs/decisions.md` by the task that proves them.

## FT-12-01 — Pipeline

The OTel collector pipelines that carry events, XR status and traces into Loki, Mimir and Tempo.

### ST-12-01-01 — OTel collector ships Kubernetes events and XR status to Loki/Prometheus(Mimir); render/pipeline traces to Tempo

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | U |
| Tasks | TK-1201, TK-1202, TK-1203 |

**Story.** As the platform lead, I want Kubernetes events, the status of every openCP XR and the traces of pipeline runs in the Grafana stack, so that I can see what the platform is doing without reading pod logs.

**Acceptance criteria.**
- Given a Kubernetes event in any namespace, when I query Loki, then I find it within 2 minutes with its reason, namespace and involved object.
- Given an openCP XR whose `Ready` condition changes, when I query Mimir, then a readiness series for that XR shows the new value, and Loki has the change as a log line.
- Given a span sent over OTLP from a pod in `opencp-runners`, when I search Tempo, then I find the trace by `service.name`.

#### TK-1201 — Ship Kubernetes events and XR changes to Loki

| Field | Value |
|---|---|
| Parent | ST-12-01-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | ST-09-05-01 |
| Refs | K-15, K-20, R10 |
| Files | `plugins/otel-collector/install/values.yaml`, `plugins/otel-collector/install/manifests/rbac-k8sobjects.yaml`, `tests/e2e/lib/common.bash`, `tests/e2e/observability/events.bats` |

**Goal.** The collector watches Kubernetes events and openCP XRs and sends them to Loki as log records.

**Context.** The collector was installed in ST-09-05-01 with a base pipeline. This task adds a `k8sobjects` receiver (watch mode) for `events` and for the openCP API groups (`tenancy.opencp.dev`, `cloud.opencp.dev`, `compute.opencp.dev`, `data.opencp.dev`), exported to Loki over OTLP (or the exporter chosen in ST-09-05-01). Run it in one replica only, otherwise every event is shipped twice. The collector needs RBAC to `list`/`watch` those resources. The contrib distribution of the collector is needed for `k8sobjects` (`# VERIFY`).

**Steps.**
1. Add `in_cluster_curl <url> [curl args]` to `tests/e2e/lib/common.bash` (runs a short-lived curl pod through `kc`).
2. `rbac-k8sobjects.yaml`: ClusterRole with `list`/`watch` on `events` (core and `events.k8s.io`) and the four openCP groups; bind to the collector service account.
3. `values.yaml`: `k8sobjects` receiver with the objects above in `watch` mode; a `logs` pipeline to Loki; resource attributes that Loki indexes (namespace, kind, reason) as labels (`# VERIFY` label mapping).
4. Pin the collector image (contrib) in `docs/decisions.md` if it changed.

**TDD.**
- **RED** — Write: `tests/e2e/observability/events.bats`. Cases: create a uniquely named event source (a pod in `opencp-e2e` with a bad image so the kubelet emits a `Failed`/`BackOff` event); within 2 minutes a Loki `query_range` for that pod name returns at least one line; patch a test TeamSpace XR in `src-e2e` (applied from the ST-10-01-02 rendered fixture) and a Loki query for its name returns a line with the change. Run: `bats tests/e2e/observability/events.bats` → must FAIL (no `k8sobjects` receiver, Loki returns nothing).
- **GREEN** — Implement: RBAC and collector values; push; Argo CD #1 syncs. Run: `bats tests/e2e/observability/events.bats` → must PASS.
- **REFACTOR** — Drop noisy fields from the records (for example `managedFields`) with a processor; tests stay green.

**Done when.**
- [ ] Events and XR changes appear in Loki within 2 minutes.
- [ ] The collector runs one replica for `k8sobjects`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** `k8sobjects` receiver config fields (`objects`, `mode`, `group`) on the pinned collector; Loki OTLP label mapping for resource attributes; that `managedFields` can be dropped with the `transform` processor.

#### TK-1202 — Expose XR readiness as metrics and ship them to Mimir

| Field | Value |
|---|---|
| Parent | ST-12-01-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 3h |
| Depends on | ST-09-05-01, ST-10-01-02 |
| Refs | K-20, R10 |
| Files | `plugins/prometheus/install/values.yaml`, `plugins/prometheus/install/manifests/ksm-customresource-config.yaml`, `plugins/otel-collector/install/values.yaml`, `tests/e2e/observability/xr-metrics.bats` |

**Goal.** Every openCP XR has a readiness series and a creation-time series in Mimir, with labels `kind`, `namespace`, `name`, so dashboards and alerts can use them.

**Context.** kube-state-metrics (installed with the prometheus add-on in ST-09-05-01) can export metrics from custom resources with a custom-resource-state config: for each openCP group and kind, a gauge from `status.conditions[type=Ready]` and one from `metadata.creationTimestamp` (and the `Ready` `lastTransitionTime` for time-to-ready). kube-state-metrics needs `list`/`watch` RBAC on the openCP groups. The collector's `prometheus` receiver scrapes kube-state-metrics and the `prometheusremotewrite` exporter sends to Mimir, matching PRD 10.3 (collector to Prometheus/Mimir). kube-state-metrics adds its own metric name prefix (`# VERIFY`); write the final metric names into `docs/decisions.md` as the contract for TK-1205..TK-1208. Working names in this epic: `opencp_xr_ready` (1 ready, 0 not), `opencp_xr_created_timestamp_seconds`, `opencp_xr_ready_transition_timestamp_seconds`; if the prefix cannot be removed, use recording rules to these names.

**Steps.**
1. `ksm-customresource-config.yaml`: the custom-resource-state config for `TeamSpace`, `ResourceGroup`, `K8sCluster`, `Database` (M2 kinds may not exist yet; kube-state-metrics must tolerate missing CRDs, `# VERIFY`).
2. `plugins/prometheus/install/values.yaml`: mount the config, add RBAC for the openCP groups.
3. `plugins/otel-collector/install/values.yaml`: `prometheus` receiver job for kube-state-metrics; `metrics` pipeline to Mimir.
4. Record the final metric names in `docs/decisions.md`.

**TDD.**
- **RED** — Write: `tests/e2e/observability/xr-metrics.bats`. Cases: with the ST-10-01-02 test TeamSpace applied in `src-e2e`, an in-cluster Mimir query `opencp_xr_ready{kind="TeamSpace",namespace="src-e2e"}` returns one series with value 1; `opencp_xr_created_timestamp_seconds` for the same XR is non-zero; after applying a TeamSpace that cannot become ready (fixture `tests/e2e/observability/fixtures/teamspace-stuck.yaml`, invalid quota quantity) its series shows 0. Run: `bats tests/e2e/observability/xr-metrics.bats` → must FAIL (no such series).
- **GREEN** — Implement: config, RBAC and collector pipeline; push; wait. Run: `bats tests/e2e/observability/xr-metrics.bats` → must PASS.
- **REFACTOR** — Keep one config block per kind generated from a small list; tests stay green.

**Done when.**
- [ ] Readiness and creation-time series exist in Mimir for openCP XRs.
- [ ] Final metric names recorded in `docs/decisions.md`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** kube-state-metrics custom-resource-state config format, metric name prefix and behaviour when a CRD is missing; chart value to pass the config; `prometheusremotewrite` exporter tenant header for Mimir.

#### TK-1203 — Open an OTLP path for render and pipeline traces to Tempo

| Field | Value |
|---|---|
| Parent | ST-12-01-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | ST-09-05-01, ST-09-03-03 |
| Refs | K-20, D-f, R10 |
| Files | `plugins/otel-collector/install/values.yaml`, `plugins/otel-collector/install/manifests/networkpolicy.yaml`, `plugins/actions-runner-controller/install/runner-set-values.yaml`, `tests/e2e/observability/traces.bats` |

**Goal.** Runner pods (where `task request:render` and the gates run, D-f) and `opencp-system` can send OTLP traces to the collector, which forwards them to Tempo; the endpoint is set in the runner environment.

**Context.** The runner pod template gets `OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability:4318` and `OTEL_SERVICE_NAME=opencp-runner` (standard OTel environment variables), so any instrumented tool or an OTel CLI step in a workflow sends spans with no secret. Emitting spans inside `kernel/tools` (the render) is lane B code and is covered by ST-12-01-02 (TK-1209, lane B); this task proves the path end to end with a test span generator, so lane B only has to emit spans. A NetworkPolicy allows OTLP only from `opencp-runners` and `opencp-system`.

**Steps.**
1. Collector values: `traces` pipeline from the `otlp` receiver (gRPC 4317, HTTP 4318) to Tempo.
2. `networkpolicy.yaml`: ingress to the collector OTLP ports from the two namespaces only.
3. `runner-set-values.yaml`: add the two environment variables to the runner container.

**TDD.**
- **RED** — Write: `tests/e2e/observability/traces.bats`. Cases: a pod in `opencp-runners` runs a trace generator (for example `telemetrygen traces --otlp-insecure --service opencp-e2e-trace`, `# VERIFY` image and flags) against the collector; within 2 minutes Tempo's search API finds a trace with `service.name=opencp-e2e-trace`; the same generator from a pod in `default` cannot connect (NetworkPolicy); a runner pod has `OTEL_EXPORTER_OTLP_ENDPOINT` set. Run: `bats tests/e2e/observability/traces.bats` → must FAIL (no traces pipeline, no env var).
- **GREEN** — Implement: collector values, NetworkPolicy, runner values; push; wait. Run: `bats tests/e2e/observability/traces.bats` → must PASS.
- **REFACTOR** — tidy; tests stay green.

**Done when.**
- [ ] A test trace from `opencp-runners` is found in Tempo; other namespaces are blocked.
- [ ] Runner pods carry the OTLP environment variables.
- [ ] The OTLP path is ready for the spans added by TK-1209.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Trace generator image and flags; Tempo search API query by service name; Cilium enforcement of the NetworkPolicy on OTLP ports.

### ST-12-01-02 — The render, gates and state commit emit OTel spans (OTLP, off when no endpoint is set) so their traces reach Tempo

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | B |
| Tasks | TK-1209 |

**Story.** As a platform engineer, I want each render and gate run traced, so that I can see where time goes and which step failed.

**Acceptance criteria.**
- Given `OTEL_EXPORTER_OTLP_ENDPOINT` is set, when `task request:render` runs, then one trace with a span per render step (read, resolve, expand, pick, fill, write) and per gate is exported.
- Given no endpoint, when it runs, then no network call is made and output bytes are unchanged.

#### TK-1209 — Add OTel spans to `request:validate`, `request:render` and `state:commit`

| Field | Value |
|---|---|
| Parent | ST-12-01-02 |
| Milestone | M2 |
| Lane | B |
| Estimate | 2.5h |
| Depends on | ST-05-04-01, ST-06-01-01, ST-07-01-01 |
| Refs | K-20, K-16, R10 |
| Files | `kernel/tools/telemetry.py`, `kernel/tools/request.py`, `kernel/tools/state.py`, `kernel/tools/tests/test_telemetry.py` |

**Goal.** Optional tracing in the Python tools, with zero effect when it is off.

**Context.** PRD 10.3 sends pipeline and render traces to Tempo. The render must stay deterministic and offline (K-16), so tracing is off unless `OTEL_EXPORTER_OTLP_ENDPOINT` is set, never writes into outputs, and failures to export are ignored. Use the OpenTelemetry Python SDK only if it is in the runner image; otherwise a no-op shim (`# VERIFY` the dependency choice with ST-08-03-01).

**Steps.**
1. Write the tests first.
2. `telemetry.py`: `span(name, **attrs)` context manager; no-op without the endpoint.
3. Wrap each render step, each gate and the commit.

**TDD.**
- **RED** — Write: `kernel/tools/tests/test_telemetry.py`. Cases: with an in-memory exporter, rendering the golden TeamSpace Request yields spans named `render.read`, `render.resolve`, `render.expand`, `render.pick`, `render.fill`, `render.write` under one root; with no endpoint, no exporter is created and the golden output is byte-identical. Run: `task test:tools` → must FAIL (module missing).
- **GREEN** — Implement: steps 2 and 3. Run: `task test:tools` → must PASS.
- **REFACTOR** — Keep span names in one constant list; goldens unchanged.

**Done when.**
- [ ] Spans appear with an exporter; nothing changes without one.
- [ ] Golden render outputs are unchanged.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** Whether the OpenTelemetry SDK is in the runner image (ST-08-03-01).

## FT-12-02 — Dashboards and alerts

One dashboard and one alert per Capability plugin, stored in the plugin, loaded by Argo CD #1, and proven by a forced test.

### ST-12-02-01 — One dashboard + one alert per Capability plugin; alert fires in a forced test

| Field | Value |
|---|---|
| Milestone | M2 |
| Lane | U |
| Tasks | TK-1204, TK-1205, TK-1206, TK-1207, TK-1208 |

**Story.** As the platform lead, I want each Capability plugin to carry its own dashboard and alert, so that adding a Capability brings its monitoring with it and a stuck order pages someone.

**Acceptance criteria.**
- Given `plugins/<plugin>/observability/` for `kubernetes-tenancy`, `azure-resource-group`, `azure-aks` and `azure-postgres`, when Argo CD #1 syncs, then each dashboard is in Grafana and each alert rule group is in the Mimir ruler.
- Given each alert's `promtool` unit test, when it runs offline, then it passes.
- Given an XR of that kind forced to stay not ready, when the alert's `for` time passes, then the alert is firing in Mimir's alertmanager.

#### TK-1204 — Load plugin dashboards and alert rules with an Argo CD #1 ApplicationSet

| Field | Value |
|---|---|
| Parent | ST-12-02-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1202 |
| Refs | K-20, K-22, D-b, R10 |
| Files | `runtime/apps/60-plugin-observability.yaml`, `runtime/components/plugin-observability/`, `tests/e2e/lib/alerts.bash`, `tests/e2e/observability/delivery.bats`, `tests/e2e/observability/fixtures/sample-plugin/` |

**Goal.** Any `plugins/<plugin>/observability/` folder with a `kustomization.yaml` is synced by Argo CD #1: its dashboard reaches Grafana and its rule group reaches the Mimir ruler, with no per-plugin change outside the plugin folder.

**Context.** A plugin only adds (PRD 7.1), so delivery must be automatic. Design (record in `docs/decisions.md`): an ApplicationSet in `argocd` with a git directory generator over `plugins/*/observability`, one Application per plugin, destination namespace `observability`, kustomize `namePrefix` set to the plugin name so ConfigMap names never clash. Each plugin folder has a `kustomization.yaml` with a `configMapGenerator` for `dashboard.json` (label `grafana_dashboard: "1"`) and `alert-rules.yaml`, and includes the shared Component `runtime/components/plugin-observability/`, which adds an Argo CD PostSync Job that runs `mimirtool rules load` (or `sync`) for that plugin's rule file into Mimir under rule namespace = plugin name. `tests/e2e/lib/alerts.bash` gives `wait_alert_firing <alertname> <timeout>` (in-cluster query of Mimir alertmanager `/api/v2/alerts`, `# VERIFY` path) and `grafana_dashboard_exists <uid>`.

**Steps.**
1. `runtime/components/plugin-observability/`: Component with the PostSync Job (image `mimirtool` `<pinned>`), its ServiceAccount, and the volume that mounts the plugin's rules ConfigMap.
2. `runtime/apps/60-plugin-observability.yaml`: the ApplicationSet (sync-wave after Grafana and Mimir).
3. `tests/e2e/lib/alerts.bash`: the two helpers.
4. Fixture `sample-plugin/`: a tiny observability folder (dashboard uid `opencp-e2e-sample`, rule `OpencpE2eAlwaysFiring` with `expr: vector(1)`, `for: 0m`) used only by the test, applied as an Application pointing at the fixture path.

**TDD.**
- **RED** — Write: `tests/e2e/observability/delivery.bats`. Cases: the ApplicationSet exists; an Application for the sample fixture is Synced; Grafana has dashboard uid `opencp-e2e-sample`; the Mimir ruler lists rule namespace `sample-plugin` with group `opencp-e2e-sample`; `wait_alert_firing OpencpE2eAlwaysFiring 180` succeeds; after removing the fixture Application, the dashboard and rule group are gone. Run: `bats tests/e2e/observability/delivery.bats` → must FAIL (no ApplicationSet, no Component).
- **GREEN** — Implement: Component, ApplicationSet and helpers; push; wait. Run: `bats tests/e2e/observability/delivery.bats` → must PASS.
- **REFACTOR** — Add a PreDelete or PostDelete hook so removed plugins also remove their rule namespace, if not already; tests stay green.

**Done when.**
- [ ] A new `plugins/<plugin>/observability/` folder is picked up with no change outside it.
- [ ] Dashboards reach Grafana and rules reach the Mimir ruler; removal cleans both.
- [ ] Delivery design recorded in `docs/decisions.md`.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** ApplicationSet git directory generator path parameters (plugin name from the path) and kustomize `namePrefix` in the template; kustomize Component references from a plugin folder to `runtime/components/`; `mimirtool rules load`/`sync` flags and Mimir tenant header; Mimir alertmanager API path.

#### TK-1205 — Add the TeamSpace dashboard and stuck-provisioning alert (`kubernetes-tenancy`)

| Field | Value |
|---|---|
| Parent | ST-12-02-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 3h |
| Depends on | TK-1204, ST-10-01-02 |
| Refs | K-20, K-22, R10 |
| Files | `plugins/kubernetes-tenancy/observability/dashboard.json`, `plugins/kubernetes-tenancy/observability/alert-rules.yaml`, `plugins/kubernetes-tenancy/observability/alert-rules.test.yaml`, `plugins/kubernetes-tenancy/observability/kustomization.yaml`, `tests/e2e/observability/dashboards.bats`, `tests/e2e/observability/alert-teamspace.bats`, `tests/e2e/observability/fixtures/teamspace-stuck.yaml` |

**Goal.** The `kubernetes-tenancy` plugin ships dashboard `opencp-teamspace` and alert `OpencpTeamSpaceStuckProvisioning`, and the alert fires for a TeamSpace that never becomes ready.

**Context.** Dashboard panels (datasource uids `mimir` and `loki` from ST-09-05-01): TeamSpaces by phase (ready vs not, from `opencp_xr_ready{kind="TeamSpace"}`), time to ready (transition time minus creation time), recent events for TeamSpaces and their namespaces (Loki). Alert: `opencp_xr_ready{kind="TeamSpace"} == 0` for 10 minutes (the threshold is a decision; record it). The forced test applies `teamspace-stuck.yaml` (a rendered-shape TeamSpace in `src-e2e` with label `opencp-e2e=true` and the `opencp.dev/source` annotation, with an invalid quota quantity so the ResourceQuota cannot be created), then waits for the alert. `dashboards.bats` holds the offline JSON checks for all four plugins; this task creates it with the TeamSpace case. This is the first plugin, so it also sets the pattern the next three tasks copy.

**Steps.**
1. `alert-rules.yaml`: group `opencp-teamspace`, rule `OpencpTeamSpaceStuckProvisioning`, labels `severity: warning`, `plugin: kubernetes-tenancy`, annotations with namespace and name.
2. `alert-rules.test.yaml`: `promtool` unit test (below).
3. `dashboard.json`: uid `opencp-teamspace`, three panels as above, no hard-coded datasource names (uids only).
4. `kustomization.yaml`: generators plus the shared Component (TK-1204).

**TDD.**
- **RED** — Write: `alert-rules.test.yaml` (series `opencp_xr_ready{kind="TeamSpace",namespace="src-x",name="t1"}` at `0` for 15 minutes → alert firing at 11m; a series that becomes `1` at 5m → no alert); `tests/e2e/observability/dashboards.bats` case for `opencp-teamspace` (uid, title, three panels, every panel datasource uid in `{mimir, loki}`, valid JSON); `alert-teamspace.bats` (apply the stuck fixture, `wait_alert_firing OpencpTeamSpaceStuckProvisioning 900`, then delete and wait for resolve). Run: `promtool test rules plugins/kubernetes-tenancy/observability/alert-rules.test.yaml && bats tests/e2e/observability/dashboards.bats` → must FAIL (rule and dashboard files do not exist).
- **GREEN** — Implement: the four plugin files; push; wait for sync. Run: `promtool test rules plugins/kubernetes-tenancy/observability/alert-rules.test.yaml && bats tests/e2e/observability/dashboards.bats tests/e2e/observability/alert-teamspace.bats` → must PASS.
- **REFACTOR** — Move shared panel JSON shapes into a short note in the plugin `observability/` folder for the next three tasks to copy; tests stay green.

**Done when.**
- [ ] `promtool check rules` and `promtool test rules` pass offline.
- [ ] Dashboard `opencp-teamspace` is in Grafana and shows the ST-10-01-02 TeamSpace.
- [ ] The alert fires for the stuck TeamSpace and resolves after it is deleted.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** That an invalid quota quantity reaches the cluster (the generated XRD may reject it first; if so, use another cause such as a RoleBinding to a missing ClusterRole); final metric names from TK-1202.

#### TK-1206 — Add the ResourceGroup dashboard and stuck-provisioning alert (`azure-resource-group`)

| Field | Value |
|---|---|
| Parent | ST-12-02-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1204, ST-10-02-02 |
| Refs | K-20, K-22, R10 |
| Files | `plugins/azure-resource-group/observability/dashboard.json`, `plugins/azure-resource-group/observability/alert-rules.yaml`, `plugins/azure-resource-group/observability/alert-rules.test.yaml`, `plugins/azure-resource-group/observability/kustomization.yaml`, `tests/e2e/observability/dashboards.bats`, `tests/e2e/observability/alert-resourcegroup.bats`, `tests/e2e/observability/fixtures/resourcegroup-stuck.yaml` |

**Goal.** The `azure-resource-group` plugin ships dashboard `opencp-resourcegroup` and alert `OpencpResourceGroupStuckProvisioning`, proven by a forced test.

**Context.** Same pattern as TK-1205. Panels: ResourceGroups by phase, time to ready, recent events for ResourceGroup XRs and their composed managed resources (Loki). Alert: `opencp_xr_ready{kind="ResourceGroup"} == 0` for 10 minutes. Forced cause: a rendered-shape ResourceGroup in `src-e2e` whose resolved region is not a real Azure region, so the Azure API refuses it; tagged `opencp-e2e: "true"` so `task e2e:cleanup` can remove leftovers.

**Steps.**
1. `alert-rules.yaml`, `alert-rules.test.yaml`, `dashboard.json` (uid `opencp-resourcegroup`), `kustomization.yaml`.
2. Add the `opencp-resourcegroup` case to `dashboards.bats`.

**TDD.**
- **RED** — Write: `alert-rules.test.yaml` (stuck series fires at 11m; recovered series does not), the `dashboards.bats` case, `alert-resourcegroup.bats` (apply the stuck fixture, `wait_alert_firing OpencpResourceGroupStuckProvisioning 900`, delete, resolve). Run: `promtool test rules plugins/azure-resource-group/observability/alert-rules.test.yaml` → must FAIL (rule file missing).
- **GREEN** — Implement: the plugin files; push; wait. Run: `promtool test rules plugins/azure-resource-group/observability/alert-rules.test.yaml && bats tests/e2e/observability/dashboards.bats tests/e2e/observability/alert-resourcegroup.bats` → must PASS.
- **REFACTOR** — tidy; tests stay green.

**Done when.**
- [ ] `promtool` tests pass offline; dashboard in Grafana shows the ST-10-02-02 ResourceGroup.
- [ ] The alert fires for the stuck ResourceGroup and resolves after deletion; no Azure group is left.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** That the invalid region reaches the managed resource (not rejected earlier by the XRD); Crossplane condition reported for an Azure API refusal.

#### TK-1207 — Add the K8sCluster dashboard and stuck-provisioning alert (`azure-aks`)

| Field | Value |
|---|---|
| Parent | ST-12-02-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1204, ST-10-03-02 |
| Refs | K-20, K-22, R10 |
| Files | `plugins/azure-aks/observability/dashboard.json`, `plugins/azure-aks/observability/alert-rules.yaml`, `plugins/azure-aks/observability/alert-rules.test.yaml`, `plugins/azure-aks/observability/kustomization.yaml`, `tests/e2e/observability/dashboards.bats`, `tests/e2e/observability/alert-k8scluster.bats`, `tests/e2e/observability/fixtures/k8scluster-stuck.yaml` |

**Goal.** The `azure-aks` plugin ships dashboard `opencp-k8scluster` (clusters by phase, time to ready, recent events) and alert `OpencpK8sClusterStuckProvisioning`, proven by a forced test.

**Context.** This is the archive's D10 dashboard, now one of four. AKS creation takes longer than the other kinds, so the alert's `for` is longer (for example 30 minutes; record the value). Forced cause: a rendered-shape `K8sCluster` in `src-e2e` with a Kubernetes `version` that AKS does not offer, so creation fails fast; tagged for cleanup. The forced test waits up to `for` plus 5 minutes.

**Steps.**
1. `alert-rules.yaml`, `alert-rules.test.yaml`, `dashboard.json` (uid `opencp-k8scluster`), `kustomization.yaml`.
2. Add the `opencp-k8scluster` case to `dashboards.bats`.

**TDD.**
- **RED** — Write: `alert-rules.test.yaml` (stuck series fires after `for`; recovered series does not), the `dashboards.bats` case, `alert-k8scluster.bats` (apply the stuck fixture, `wait_alert_firing OpencpK8sClusterStuckProvisioning <for+5m>`, delete, resolve). Run: `promtool test rules plugins/azure-aks/observability/alert-rules.test.yaml` → must FAIL (rule file missing).
- **GREEN** — Implement: the plugin files; push; wait. Run: `promtool test rules plugins/azure-aks/observability/alert-rules.test.yaml && bats tests/e2e/observability/dashboards.bats tests/e2e/observability/alert-k8scluster.bats` → must PASS.
- **REFACTOR** — tidy; tests stay green.

**Done when.**
- [ ] `promtool` tests pass offline; dashboard shows the ST-10-03-02 cluster.
- [ ] The alert fires for the stuck cluster and resolves after deletion; nothing left in Azure.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** That an unsupported version fails at the Azure API and not in the XRD schema; the `for` value that fits real AKS create times.

#### TK-1208 — Add the Database dashboard and stuck-provisioning alert (`azure-postgres`)

| Field | Value |
|---|---|
| Parent | ST-12-02-01 |
| Milestone | M2 |
| Lane | U |
| Estimate | 2h |
| Depends on | TK-1204, ST-10-04-02 |
| Refs | K-20, K-22, R10 |
| Files | `plugins/azure-postgres/observability/dashboard.json`, `plugins/azure-postgres/observability/alert-rules.yaml`, `plugins/azure-postgres/observability/alert-rules.test.yaml`, `plugins/azure-postgres/observability/kustomization.yaml`, `tests/e2e/observability/dashboards.bats`, `tests/e2e/observability/alert-database.bats`, `tests/e2e/observability/fixtures/database-stuck.yaml` |

**Goal.** The `azure-postgres` plugin ships dashboard `opencp-database` (databases by phase, time to ready, recent events) and alert `OpencpDatabaseStuckProvisioning`, proven by a forced test.

**Context.** Same pattern. Postgres flexible server creation is slower than a resource group, so the `for` is longer (for example 20 minutes; record it). Forced cause: a rendered-shape `Database` in `src-e2e` with a `version` the service does not offer; tagged for cleanup.

**Steps.**
1. `alert-rules.yaml`, `alert-rules.test.yaml`, `dashboard.json` (uid `opencp-database`), `kustomization.yaml`.
2. Add the `opencp-database` case to `dashboards.bats`.

**TDD.**
- **RED** — Write: `alert-rules.test.yaml` (stuck series fires after `for`; recovered series does not), the `dashboards.bats` case, `alert-database.bats` (apply the stuck fixture, `wait_alert_firing OpencpDatabaseStuckProvisioning <for+5m>`, delete, resolve). Run: `promtool test rules plugins/azure-postgres/observability/alert-rules.test.yaml` → must FAIL (rule file missing).
- **GREEN** — Implement: the plugin files; push; wait. Run: `promtool test rules plugins/azure-postgres/observability/alert-rules.test.yaml && bats tests/e2e/observability/dashboards.bats tests/e2e/observability/alert-database.bats` → must PASS.
- **REFACTOR** — Run all four `promtool` tests and `dashboards.bats` together in one `task` call if ST-00-02-02 defines a test target for `tests/e2e/observability/`; tests stay green.

**Done when.**
- [ ] `promtool` tests pass offline; dashboard shows the ST-10-04-02 database.
- [ ] The alert fires for the stuck database and resolves after deletion; nothing left in Azure.
- [ ] RED and GREEN evidence recorded in `tracker.md`.

**VERIFY.** That an unsupported version fails at the Azure API and not in the XRD schema (`Database.spec.version` is a free string in PRD 6.4); the `for` value that fits real create times.
