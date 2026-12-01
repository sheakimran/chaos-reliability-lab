# Runbooks

## CheckoutHighErrorRate

Alert: checkout 5xx ratio above 5% for 2 minutes.

```bash
kubectl get pods -n chaos-lab -o wide
kubectl logs -n chaos-lab -l app.kubernetes.io/name=checkout --tail=100
kubectl get events -n chaos-lab --sort-by=.lastTimestamp | tail -n 20
kubectl get networkchaos,podchaos,httpchaos,dnschaos -n chaos-lab
```

1. Check whether a chaos experiment is active and expected. If not, delete it.
2. Test payments directly from a temporary debug pod:

```bash
kubectl run curl --rm -it --image=curlimages/curl -n chaos-lab --restart=Never -- \
  curl -sS -X POST http://payments:8000/charge -H 'Content-Type: application/json' -d '{"order_id":"debug","amount":1}'
```

3. Check endpoints: `kubectl get endpoints -n chaos-lab`.
4. If payments is healthy and checkout is failing, inspect the checkout timeout and logs.
5. If the cause is a chaos experiment, remove it and confirm recovery before closing the incident.

## CheckoutP95High

Alert: p95 above 500ms for 2 minutes.

```bash
kubectl top pods -n chaos-lab
kubectl get stresschaos,networkchaos -n chaos-lab
kubectl logs -n chaos-lab -l app.kubernetes.io/name=checkout --tail=100
```

Check whether the slowdown is self-inflicted (experiment) or a real resource limit. Compare p50 and p95: a p50 shift suggests broad CPU pressure; a p95-only shift suggests a tail dependency or timeout. Remove the experiment if it is not the intended one.

## CheckoutPodRestarting

```bash
kubectl describe pod -n chaos-lab -l app.kubernetes.io/name=checkout
kubectl get podchaos,schedule -n chaos-lab
kubectl logs -n chaos-lab -l app.kubernetes.io/name=checkout --previous --tail=100
```

A restart during a pod-kill drill is expected. A restart outside a drill is not. Check OOMKilled, liveness failures, image pull errors and node pressure.

## No data in Prometheus

```bash
kubectl get servicemonitor -n chaos-lab
kubectl get endpoints -n chaos-lab
kubectl port-forward -n monitoring svc/kube-prometheus-stack-prometheus 9090:9090
```

Open `/targets` and `/service-discovery`. Common causes: the ServiceMonitor label does not match the Prometheus selector, the port name is wrong, the app is not ready, or the Service has no endpoints. The values file sets `serviceMonitorSelectorNilUsesHelmValues: false`, so all ServiceMonitors are selected.

## Chaos experiment will not delete

```bash
kubectl get podchaos,networkchaos,stresschaos,httpchaos,dnschaos,schedule -n chaos-lab
kubectl describe podchaos checkout-pod-kill -n chaos-lab
kubectl get pods -n chaos-mesh
kubectl logs -n chaos-mesh -l app.kubernetes.io/component=controller-manager --tail=100
```

Check finalizers and the chaos-daemon. If the controller is down, restore it before forcing deletion; a forced delete can leave tc rules or stress processes behind. The safest reset is to delete and recreate the kind cluster.

## Load test shows errors but the dashboard does not

1. Confirm the load generator targets `http://localhost:30080`.
2. Confirm the Prometheus scrape interval and the SLO window include the test.
3. Query `sum(rate(checkout_requests_total[5m]))` directly.
4. Check the app is the only source of those metrics; a stale pod may still be scraped.

## Roll back a bad app change

```bash
kubectl rollout history deployment/checkout -n chaos-lab
kubectl rollout undo deployment/checkout -n chaos-lab
kubectl rollout status deployment/checkout -n chaos-lab
```

For a lab, rebuilding the image and reloading it into kind is usually faster:

```bash
docker build -t ghcr.io/sheakimran/chaos-reliability-lab:1.0.0 ./app
kind load docker-image ghcr.io/sheakimran/chaos-reliability-lab:1.0.0 --name chaos-lab
kubectl rollout restart deployment/checkout deployment/payments -n chaos-lab
```

## Reset the lab

```bash
make clean
make up
```

This deletes the cluster and all local evidence. Export the SLO output and any screenshots before resetting.

## Incident note template

```text
Start/end (UTC):
Impact:
Detection:
SLO/budget consumed:
Timeline:
Root cause:
Mitigation:
Recovery evidence:
Action items (owner, due date):
```
