# Chaos and Reliability Lab

![ci](https://github.com/sheakimran/chaos-reliability-lab/actions/workflows/ci.yml/badge.svg)

A two-service checkout system on a local kind cluster, instrumented for SLOs and deliberately broken with Chaos Mesh. The lab is built to practise the part of reliability engineering that dashboards alone cannot teach: forming a hypothesis, injecting a bounded fault, watching the user-facing signal, and writing down what actually happened.

## What this project proves

| Competency | Evidence |
|---|---|
| Kubernetes operations | kind 3-node cluster, hardened Deployments, PDB, topology spread, probes, ServiceMonitor |
| Chaos engineering | PodChaos, NetworkChaos, StressChaos, HTTPChaos, DNSChaos and a recurring PodChaos Schedule |
| Service-level thinking | Availability and latency recording rules, alerts, a Prometheus API SLO checker |
| Load testing | k6 checkout scenario with thresholds and a failures-expected mode |
| Debugging | Runbooks for each symptom, event and log commands, rollback and reset |
| Game-day facilitation | Hypothesis template, experiment table, abort criteria and evidence capture |
| Containerization | Non-root FastAPI image used for both services, health check, read-only root filesystem |
| CI | Unit tests, YAML parsing, kubeconform, actionlint, shellcheck, hadolint and an image build |

## Architecture

```mermaid
flowchart LR
  K6[k6 load] -->|NodePort 30080| Checkout[checkout x2]
  Checkout -->|HTTP /charge| Payments[payments x2]
  Checkout -->|/metrics| Prom[Prometheus]
  Payments -->|/metrics| Prom
  Prom --> Graf[Grafana]
  Prom --> AM[Alertmanager]
  Chaos[Chaos Mesh] -.->|pod, network, CPU, HTTP, DNS faults| Checkout
  Chaos -.-> Payments
```

Checkout calls payments synchronously. If payments is slow or unavailable, checkout returns 503 and the error/latency SLOs burn. That single dependency is enough to demonstrate blast radius, retries and timeouts without an unrealistic distributed system.

## Stack

| Component | Version | Role |
|---|---|---|
| kind | v0.25+ | Local Kubernetes cluster |
| Kubernetes | kind default | Workload orchestration |
| Chaos Mesh | Helm chart | Fault injection |
| kube-prometheus-stack | Helm chart | Prometheus, Alertmanager, Grafana |
| k6 | 0.54+ | Load generation |
| FastAPI | 0.115.5 | Checkout and payments services |
| Python | 3.12 | Runtime |

## Quick start

Prerequisites: Docker (Docker Desktop on Windows), kind, kubectl, helm, k6, Python 3.12 and GNU make. On Windows, run the Bash scripts from WSL2 or Git Bash.

```bash
make up          # cluster, image, monitoring, Chaos Mesh, workloads
make smoke
make loadtest    # in one terminal
make slo         # after traffic, with Prometheus port-forwarded
```

Port-forward Prometheus and Grafana:

```bash
kubectl port-forward -n monitoring svc/kube-prometheus-stack-prometheus 9090:9090
kubectl port-forward -n monitoring svc/kube-prometheus-stack-grafana 3000:80
```

Open http://localhost:3000 (admin / admin for the lab), then import or query the checkout metrics. Prometheus is at http://localhost:9090.

Run a game day:

```bash
./scripts/game-day.sh network-delay
# or: make chaos EXPERIMENT=network-delay
```

The script applies the experiment, waits, removes it, waits for a final scrape, runs the SLO check, and prints pods and recent events. It does not invent a result; record what you observe.

## SLOs and guardrails

| Signal | Objective / guardrail | Window |
|---|---|---|
| Availability | 99.5% of checkout requests succeed | 30 days (lab: 5m check) |
| Latency | p95 <= 500ms | 30 days (lab: 5m check) |
| Error guardrail | 5xx ratio <= 5% | 5m |
| Latency guardrail | p95 <= 500ms | 5m |

The 5% error guardrail is intentionally looser than the 0.5% availability budget: it is an alerting threshold for a drill, not the SLO itself. The game-day check tells you whether the user-facing signal breached the guardrail; the postmortem asks how much of the 30-day budget the experiment consumed.

## Experiments

| Experiment | Fault | What to watch |
|---|---|---|
| `pod-kill` | Kill one checkout pod | Restart count, brief 503s; the PDB only limits voluntary evictions |
| `pod-failure` | One payments pod unavailable for 2m | Whether the second replica absorbs traffic |
| `network-delay` | +500ms checkout -> payments | p95, timeout/503 rate |
| `network-partition` | Drop checkout <-> payments | Error ratio, recovery after delete |
| `stress-cpu` | 80% CPU on one checkout pod | Throttling, p95, restarts |
| `http-abort` | Abort `/charge` | 503 rate, checkout error budget |
| `dns-error` | DNS errors for `payments` | Resolution failures, 503s |
| `schedule-pod-kill` | Kill a checkout pod every 3m | Repeated disruption, alert noise |

Detailed hypotheses, abort criteria and evidence capture: [docs/game-day.md](docs/game-day.md).

## Repository layout

```text
app/                         FastAPI checkout + payments, tests, Dockerfile
kind/cluster.yaml            kind cluster with NodePort 30080
manifests/                   Namespace, Deployments, Services, PDB, ServiceMonitors, SLO rules
chaos/                       Chaos Mesh experiments and a Schedule
observability/               kube-prometheus-stack values
loadtest/k6.js               Checkout load scenario
scripts/install.sh           Cluster, Helm, image load and rollout
scripts/game-day.sh          Run one experiment and capture evidence
scripts/slo-check.py         Prometheus API SLO guardrail check
docs/                        Architecture, game day, runbooks
```

## Local validation

```bash
cd app
python -m pip install -r requirements-dev.txt
PYTHONPATH=. pytest -q tests

python -c "import glob,yaml; [list(yaml.safe_load_all(open(p, encoding='utf-8'))) for p in glob.glob('**/*.yaml', recursive=True)]"
kubeconform -strict -ignore-missing-schemas -summary manifests/
kubeconform -strict -ignore-missing-schemas -summary chaos/
hadolint app/Dockerfile
shellcheck scripts/*.sh
actionlint
```

## Validation performed

| Check | Result |
|---|---|
| Python tests (12) | pass |
| YAML parse (all docs) | pass |
| kubeconform manifests | 6 valid, 3 CRDs skipped, 0 invalid |
| kubeconform chaos | 8 CRDs skipped, 0 invalid |
| hadolint | pass |
| shellcheck / actionlint | pass |
| kind cluster, Chaos Mesh, live game day | not run in this workspace (no Docker/kind) |

Static checks are real; the live-cluster row is not claimed. The experiments are manifests and scripts, not recorded results.

## Limitations

- Single local cluster; no multi-zone failure, no real cloud networking, no managed control plane.
- Prometheus retention is 6h and the SLO check uses a 5m window; this is a drill, not a 30-day SLO review.
- Chaos Mesh provides Linux-level fault injection; kind runs Linux containers under Docker, so host-level failures are simulated, not real.
- The payments service is a stub. It does not model a real processor's retry, idempotency or settlement behavior.
- The app uses a 2s payment timeout; a 500ms delay does not necessarily produce errors, which is itself a useful finding about timeout headroom.
- Alertmanager has no real paging integration; the lab is about signal and response, not on-call delivery.

## Interview walkthrough

**Situation:** the team could show CPU graphs but could not answer whether a dependency failure would breach the user-facing SLO.
**Task:** build a repeatable way to inject bounded failures and measure the user impact.
**Action:** instrumented checkout and payments, defined availability and latency guardrails, automated a game-day runner, and wrote per-experiment hypotheses and abort criteria.
**Result:** each fault has a measurable expected signal and a documented recovery check; the team can rehearse failure without touching production.

## Teardown

```bash
make clean
```

This deletes the kind cluster. It does not delete any cloud resources, because none are created.

## License

MIT. See LICENSE.
