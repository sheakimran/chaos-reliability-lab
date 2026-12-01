# Game day guide

## Purpose

Practise detecting, communicating and recovering from a bounded failure, and produce evidence that the SLO and the runbook are useful. The goal is not to make the cluster fail dramatically; it is to learn something specific and write it down.

## Roles

| Role | Responsibility |
|---|---|
| Facilitator | States the hypothesis, keeps time, calls abort |
| Operator | Applies and removes the chaos object |
| Observer | Watches dashboards, Prometheus, alerts and logs |
| Scribe | Records timestamps, commands, signals and decisions |

One person can hold multiple roles in a solo practice run, but write the timestamps as you go.

## Pre-flight

```bash
kubectl get nodes
kubectl get pods -n chaos-lab -o wide
kubectl get pods -n monitoring
kubectl get pods -n chaos-mesh
kubectl get servicemonitor -n chaos-lab
kubectl get prometheusrule -n chaos-lab

# Baseline traffic
k6 run loadtest/k6.js

# Baseline SLO values (Prometheus must be port-forwarded)
kubectl port-forward -n monitoring svc/kube-prometheus-stack-prometheus 9090:9090
python scripts/slo-check.py --window 5m
```

Do not start a fault if the baseline already breaches the guardrail. Fix the baseline first or record it as a known condition.

## SLO math for the debrief

- Availability objective: 99.5% over 30 days; budget = 0.5% = **216 minutes** of full outage.
- Latency objective: p95 <= 500ms; a guardrail breach is not automatically a 30-day SLO breach.
- A 2-minute full outage consumes `2 / 216 = 0.93%` of the availability budget.
- A 5% error ratio for 2 minutes has burn rate `0.05 / 0.005 = 10`; budget consumed is `10 * (2 / 43200) = 0.046%`.
- A 50% error ratio for 2 minutes has burn rate 100; budget consumed is `100 * (2 / 43200) = 0.46%`.

Use the actual duration and error ratio from Prometheus, not the nominal experiment duration.

## Experiment cards

### 1. Pod kill

**Command:** `./scripts/game-day.sh pod-kill`

**Hypothesis:** killing one of two checkout pods causes at most a brief blip; the Service routes to the remaining ready pod and the PDB prevents voluntary eviction from taking both.

**Watch:** `kubectl get pods -n chaos-lab -w`, restart count, checkout error ratio, p95, alert state.

**Abort:** both checkout pods are unavailable, error ratio stays above 20% for more than 2 minutes, or the PDB is violated.

**Recovery:** a replacement pod becomes Ready; error ratio returns below 5%; rollout is stable.

**Debrief:** did the readiness probe remove the pod quickly enough? Was there a retry storm? Did the alert fire before, with, or after user impact?

### 2. Payments pod failure

**Command:** `./scripts/game-day.sh pod-failure`

**Hypothesis:** with two payments replicas, failing one leaves the other to serve traffic; checkout success should stay high. If it does not, the Service or readiness configuration is wrong.

**Watch:** payments pod status, checkout 503 rate, payment charge rate.

**Abort:** checkout error ratio above 20% for more than 2 minutes.

**Recovery:** failed pod returns, endpoints repopulate, error ratio returns to baseline.

### 3. Network delay

**Command:** `./scripts/game-day.sh network-delay`

**Hypothesis:** adding 500ms to checkout -> payments raises p95 above the 500ms guardrail but may not cause 503s because the client timeout is 2s. This tests timeout headroom and whether the latency alert is useful.

**Watch:** `slo:checkout_p95:5m`, checkout duration histogram, 503 rate, `CheckoutP95High`.

**Abort:** error ratio above 20% for more than 2 minutes or p95 above 2s.

**Recovery:** latency returns near baseline within one scrape interval after the experiment is deleted.

### 4. Network partition

**Command:** `./scripts/game-day.sh network-partition`

**Hypothesis:** checkout cannot reach payments, so every checkout returns 503; the availability SLO burns at a high rate, and recovery is immediate when the partition is removed.

**Watch:** error ratio, 503 logs, `CheckoutHighErrorRate`, checkout pod logs.

**Abort:** error ratio above 50% for more than 2 minutes, or the experiment cannot be removed.

**Recovery:** error ratio returns below 5%; a checkout succeeds without a restart.

### 5. CPU stress

**Command:** `./scripts/game-day.sh stress-cpu`

**Hypothesis:** 80% CPU stress on one checkout pod raises its latency and may trigger throttling, but the second replica keeps the service within the error guardrail.

**Watch:** container CPU throttling, p95, restart count, node CPU.

**Abort:** both replicas are affected, p95 above 2s, or the error ratio above 20% for 2 minutes.

### 6. HTTP abort

**Command:** `./scripts/game-day.sh http-abort`

**Hypothesis:** aborting `/charge` produces 503s at checkout without crashing either service; removing the experiment restores success without a restart.

**Abort:** error ratio above 50% for more than 2 minutes.

### 7. DNS error

**Command:** `./scripts/game-day.sh dns-error`

**Hypothesis:** checkout cannot resolve `payments`, producing connection errors and 503s. Existing connections may mask the fault briefly.

**Watch:** checkout logs for name resolution errors, error ratio, recovery after DNS chaos is removed.

### 8. Recurring pod kill

**Command:** `./scripts/game-day.sh schedule-pod-kill`

**Hypothesis:** repeated kills keep at least one checkout replica ready but create a noisy restart pattern and repeated brief errors.

**Abort:** fewer than one ready checkout replica, PDB violation, or error ratio above 20% for 2 minutes.

**Important:** this is a `Schedule`; deleting the file stops future kills but may leave a history object. Check `kubectl get schedule -n chaos-lab`.

## Evidence template

```text
Experiment:
Date/time (UTC):
Operator:
Hypothesis:
Baseline error ratio / p95:
Injection start / end:
Peak error ratio / p95:
Alerts fired (time):
User impact:
Budget consumed (%):
Recovery time:
Did the hypothesis hold? why:
Surprise:
Action item (owner, due date):
```

## Abort and safety

Delete the chaos object immediately if any of these is true:

```bash
kubectl delete -f chaos/<experiment>.yaml --ignore-not-found
```

- The blast radius is wider than the hypothesis.
- Both replicas of a service are unavailable and the PDB is violated.
- The cluster API is slow or unresponsive.
- You cannot explain the current symptom.
- A real incident or another person's work is affected.

Never run two experiments at once in a learning session. Compound failures are a later exercise, with a written plan.

## Debrief

1. Did the alert fire before, with, or after user impact?
2. Did the runbook tell you what to do without guessing?
3. Did the system recover on its own, or did it need a manual action?
4. Was the fault visible in logs, traces or only in metrics?
5. What would have made the blast radius smaller?
6. What will you change before the next game day?

Record the answers in the repository or an incident note. An unrecorded game day is just an outage you caused on purpose.
