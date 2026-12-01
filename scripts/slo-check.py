#!/usr/bin/env python3
"""Evaluate the checkout SLOs from the Prometheus HTTP API."""

import argparse
import json
import math
import sys
import urllib.parse
import urllib.request


def query(prom_url: str, expression: str) -> float | None:
    url = f"{prom_url.rstrip('/')}/api/v1/query?" + urllib.parse.urlencode({"query": expression})
    with urllib.request.urlopen(url, timeout=15) as response:
        payload = json.load(response)
    if payload.get("status") != "success":
        raise RuntimeError(f"Prometheus query failed: {payload}")
    result = payload["data"]["result"]
    if not result:
        return None
    value = float(result[0]["value"][1])
    if math.isnan(value) or math.isinf(value):
        return None
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description="Check checkout error ratio and p95 against SLO thresholds")
    parser.add_argument("--prom-url", default="http://localhost:9090")
    parser.add_argument("--window", default="5m")
    parser.add_argument("--max-error-ratio", type=float, default=0.05)
    parser.add_argument("--max-p95", type=float, default=0.5, help="seconds")
    args = parser.parse_args()

    error_expr = (
        f'sum(rate(checkout_requests_total{{result="error"}}[{args.window}]))'
        f' / clamp_min(sum(rate(checkout_requests_total[{args.window}])), 0.001)'
    )
    p95_expr = (
        f'histogram_quantile(0.95, sum(rate(checkout_duration_seconds_bucket[{args.window}])) by (le))'
    )

    try:
        error_ratio = query(args.prom_url, error_expr)
        p95 = query(args.prom_url, p95_expr)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print(f"window: {args.window}")
    print(f"error ratio: {'no data' if error_ratio is None else f'{error_ratio:.4f}'} (max {args.max_error_ratio:.4f})")
    print(f"p95: {'no data' if p95 is None else f'{p95 * 1000:.1f} ms'} (max {args.max_p95 * 1000:.1f} ms)")

    if error_ratio is None or p95 is None:
        print("FAIL: no data; is the app receiving traffic and is Prometheus scraping it?", file=sys.stderr)
        return 1
    if error_ratio > args.max_error_ratio:
        print("FAIL: error budget threshold exceeded", file=sys.stderr)
        return 1
    if p95 > args.max_p95:
        print("FAIL: latency threshold exceeded", file=sys.stderr)
        return 1
    print("PASS: both SLO checks are within threshold")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
