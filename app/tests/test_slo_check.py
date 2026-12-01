import importlib.util
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "slo-check.py"
SPEC = importlib.util.spec_from_file_location("slo_check", SCRIPT)
assert SPEC and SPEC.loader
SLO = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SLO)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        query = parse_qs(urlparse(self.path).query).get("query", [""])[0]
        value = self.server.p95 if "histogram_quantile" in query else self.server.error_ratio
        payload = {
            "status": "success",
            "data": {"resultType": "vector", "result": [{"metric": {}, "value": [0, str(value)]}]},
        }
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        return


@pytest.fixture
def prometheus():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.error_ratio = 0.02
    server.p95 = 0.2
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", server
    finally:
        server.shutdown()
        thread.join(timeout=2)


def test_query_returns_value(prometheus) -> None:
    url, _ = prometheus
    assert SLO.query(url, "sum(rate(checkout_requests_total[5m]))") == pytest.approx(0.02)


def test_main_passes_within_threshold(prometheus, monkeypatch) -> None:
    url, _ = prometheus
    monkeypatch.setattr(sys, "argv", ["slo-check.py", "--prom-url", url])
    assert SLO.main() == 0


def test_main_fails_over_threshold(prometheus, monkeypatch) -> None:
    url, server = prometheus
    server.error_ratio = 0.2
    monkeypatch.setattr(sys, "argv", ["slo-check.py", "--prom-url", url])
    assert SLO.main() == 1
