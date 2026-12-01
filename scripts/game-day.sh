#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

EXPERIMENT="${1:-network-delay}"
FILE="chaos/${EXPERIMENT}.yaml"
DURATION="${DURATION:-150}"
KEEP="${KEEP:-false}"

if [ ! -f "$FILE" ]; then
  echo "unknown experiment: $EXPERIMENT (expected a file in chaos/)" >&2
  exit 2
fi

echo "==> starting $EXPERIMENT for ${DURATION}s"
kubectl apply -f "$FILE"
kubectl get podchaos,networkchaos,stresschaos,httpchaos,dnschaos -n chaos-lab 2>/dev/null || true

sleep "$DURATION"

if [ "$KEEP" = "true" ]; then
  echo "==> keeping the experiment (KEEP=true): $FILE"
else
  echo "==> removing $EXPERIMENT"
  kubectl delete -f "$FILE" --ignore-not-found
fi

echo "==> waiting for a final scrape"
sleep 20

set +e
python scripts/slo-check.py --window 5m
STATUS=$?
set -e

if [ "$STATUS" -ne 0 ]; then
  echo "SLO check reported a breach. For a chaos drill this may be the expected result; record it, do not hide it." >&2
fi

echo "==> capture evidence"
kubectl get pods -n chaos-lab -o wide || true
kubectl get events -n chaos-lab --sort-by=.lastTimestamp | tail -n 20 || true

exit 0
