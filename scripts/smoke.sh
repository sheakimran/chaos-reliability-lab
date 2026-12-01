#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:30080}"

for _ in $(seq 1 60); do
  if curl -fsS "$BASE_URL/healthz" >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

echo "--- health ---"
curl -fsS "$BASE_URL/healthz" | python -m json.tool

echo "--- checkout ---"
curl -fsS -X POST "$BASE_URL/api/checkout" \
  -H 'Content-Type: application/json' \
  -d '{"order_id":"smoke-1","amount":19.99}' | python -m json.tool

echo "--- metrics ---"
curl -fsS "$BASE_URL/metrics" | grep -E '^(checkout_requests_total|checkout_duration_seconds)' | head -n 10

echo "--- pods ---"
kubectl get pods -n chaos-lab -o wide

echo "smoke test passed"
