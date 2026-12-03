from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from scripts.smoke_frontend import check_frontend


@pytest.fixture
def site():
    responses = {
        "/healthz": (200, "text/plain", b"ok"),
        "/questions": (200, "text/html", b'<div id="root"></div>'),
        "/health": (200, "application/json", b'{"status":"ok"}'),
        "/api/v1/questions?page_size=1": (200, "application/json", b'{"items":[],"total":0}'),
        "/metrics": (404, "text/html", b"not found"),
    }

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            status, content_type, body = responses.get(self.path, (404, "text/plain", b"missing"))
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", responses
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_full_stack_frontend_http_smoke(site):
    base_url, _ = site
    check_frontend(base_url)


def test_smoke_rejects_spa_fallback_instead_of_backend_api(site):
    base_url, responses = site
    responses["/api/v1/questions?page_size=1"] = (200, "text/html", b'<div id="root"></div>')
    with pytest.raises(AssertionError, match="API"):
        check_frontend(base_url)


def test_smoke_rejects_public_metrics_exposure(site):
    base_url, responses = site
    responses["/metrics"] = (200, "text/plain", b"campus_http_requests_total 1")
    with pytest.raises(AssertionError, match="metrics"):
        check_frontend(base_url)
