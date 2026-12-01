# Architecture

## Cluster topology

```text
kind-chaos-lab
├── control-plane  (API server, scheduler, controller-manager, etcd)
├── worker-1
└── worker-2

Host port 30080 ──> checkout Service NodePort 30080
```

Kind runs the nodes as Docker containers. The control plane exposes port 30080 to the host so k6 can reach the checkout Service without a port-forward.

## Namespaces

| Namespace | Contents | Why separate |
|---|---|---|
| `chaos-lab` | checkout, payments, Services, PDB, ServiceMonitors, SLO rules | Application blast radius |
| `monitoring` | kube-prometheus-stack (Prometheus, Alertmanager, Grafana, kube-state-metrics, node-exporter) | Observability |
| `chaos-mesh` | Chaos Mesh controller, dashboard, chaos-daemon | Privileged fault injection |

## Request flow

```text
k6
  │ POST /api/checkout {order_id, amount}
  ▼
checkout Service (NodePort 30080)
  │ load-balanced across 2 checkout pods
  ▼
checkout pod
  │ POST http://payments:8000/charge, timeout 2s
  ▼
payments Service (ClusterIP)
  │ load-balanced across 2 payments pods
  ▼
payments pod
  │ 200 {status: charged} or 500
  ▼
checkout returns 200 confirmed or 503 payment service unavailable
```

Every checkout records `checkout_requests_total{result}` and `checkout_duration_seconds`. Payments records `payment_charges_total{result}`.

## Fault injection points

| Chaos type | Where it acts | What the app sees |
|---|---|---|
| PodChaos pod-kill | Kubelet/container runtime | Process disappears; Service reroutes after readiness |
| PodChaos pod-failure | Pod sandbox | Pod stays unavailable for the duration |
| NetworkChaos delay | Pod network namespace / tc | HTTP call is slower; may exceed the 2s timeout |
| NetworkChaos partition | Pod network namespace | Connection timeout / no route |
| StressChaos CPU | Pod cgroup | CPU throttling, slower handlers |
| HTTPChaos abort | Pod HTTP proxy | `/charge` request aborted before the app handles it |
| DNSChaos error | Pod DNS resolution | `payments` does not resolve |

Chaos Mesh's chaos-daemon runs privileged on each node to manipulate namespaces, cgroups and network rules. That is why it lives in its own namespace and why the lab must never be pointed at a shared cluster.

## Observability

- ServiceMonitors select the checkout and payments Services and scrape `/metrics` every 15s.
- `slo-rules.yaml` records `slo:checkout_error_ratio:5m` and `slo:checkout_p95:5m`, and alerts on the 5% / 500ms guardrails.
- kube-state-metrics provides restart counts; node-exporter provides node CPU/memory.
- `scripts/slo-check.py` queries the Prometheus HTTP API directly, so the game-day result does not depend on a human reading a dashboard.

## Resource profile

Kind plus kube-prometheus-stack plus Chaos Mesh is heavy for a laptop. Expect roughly 4-6 GB of RAM and several GB of disk. Prometheus retention is deliberately 6h. If the machine is constrained, reduce Prometheus resources, disable Grafana, or run one worker instead of two (but then topology spread and PDB behavior are less realistic).

## Security posture

- The app runs as UID/GID 10001, non-root, read-only root filesystem, all capabilities dropped, RuntimeDefault seccomp.
- The namespace enforces the restricted Pod Security Standard.
- The app does not mount a service account token.
- Services are ClusterIP except checkout's NodePort for the local load generator.
- Chaos Mesh is privileged by design; restrict RBAC on chaos CRDs in any shared environment.

## Production mapping

| Lab | Production equivalent |
|---|---|
| kind | EKS/GKE/AKS with managed node groups |
| NodePort | Ingress or load balancer |
| kube-prometheus-stack | Managed Prometheus or HA Prometheus with long retention |
| Chaos Mesh | Chaos Mesh, AWS FIS, Gremlin or LitmusChaos, with change control |
| Local k6 | Distributed load generator or production traffic replay in a safe environment |
| 5m SLO check | 30-day SLO with multi-window burn-rate alerts |

## Deliberate non-goals

- No service mesh, retries or circuit breaker in the app; the lab exposes the raw failure behavior.
- No database; state is in-memory, so pod kill loses in-flight orders. That is realistic enough for a checkout demo.
- No multi-cluster or multi-region failover.
- No automatic remediation; the human practices detection, mitigation and rollback.
