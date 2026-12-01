# Chaos experiments

Apply exactly one experiment at a time unless you are deliberately testing a compound failure.

| File | Fault | Target | Expected symptom |
|---|---|---|---|
| `pod-kill.yaml` | Kill one checkout pod | checkout | A restart, a brief 503 or retry, PDB keeps one replica |
| `pod-failure.yaml` | Make one payments pod unavailable for 2m | payments | Checkout 503s if the other replica cannot absorb traffic |
| `network-delay.yaml` | Add 500ms to checkout -> payments | checkout | p95 latency rises; latency SLO burns |
| `network-partition.yaml` | Partition checkout from payments | checkout | Checkout 503s; availability SLO burns |
| `stress-cpu.yaml` | 80% CPU stress on one checkout pod | checkout | Latency rises, CPU throttling, possibly restarts |
| `http-abort.yaml` | Abort `/charge` requests | payments | 503 responses, error-rate alert |
| `dns-error.yaml` | Return DNS errors for `payments` | checkout | Checkout cannot resolve payments; 503 |
| `schedule-pod-kill.yaml` | Kill a checkout pod every 3m | checkout | Repeated restarts; sustained error budget burn |

## Apply and remove

```bash
kubectl apply -f chaos/network-delay.yaml
kubectl get networkchaos -n chaos-lab
kubectl describe networkchaos checkout-to-payments-delay -n chaos-lab
# wait for status to show Injected
kubectl delete -f chaos/network-delay.yaml
```

Duration-bounded experiments remove themselves. `pod-kill.yaml` is a one-shot object; delete it after the experiment.

## Safety

- Run only in the dedicated `chaos-lab` kind cluster. Never point this at a shared or production cluster.
- Start the load test and the SLO dashboard before injecting a fault; otherwise you have no evidence.
- Define an abort condition before you start. If the blast radius exceeds the hypothesis, delete the experiment immediately.
- Chaos Mesh itself runs privileged daemons. Keep it in its own namespace and restrict who can create chaos CRDs.
- Pod-kill is intentionally disruptive; do not run it while debugging an unrelated issue.
