"""Check the public frontend boundary; no credentials or writes required."""

from __future__ import annotations

import json
import sys
from urllib.error import HTTPError
from urllib.request import urlopen


def check_frontend(base_url: str) -> None:
    def get(path: str) -> tuple[int, str, bytes]:
        try:
            with urlopen(base_url.rstrip("/") + path, timeout=10) as response:
                return response.status, response.headers.get_content_type(), response.read()
        except HTTPError as error:
            return error.code, error.headers.get_content_type(), error.read()

    status, _, body = get("/healthz")
    assert status == 200 and body.strip() == b"ok", "Static frontend health check failed"
    status, content_type, body = get("/questions")
    assert status == 200 and content_type == "text/html", "SPA route is unavailable"
    assert b'<div id="root"></div>' in body, "SPA fallback did not serve the application"
    status, content_type, body = get("/health")
    assert status == 200 and content_type == "application/json", "Backend health proxy failed"
    assert json.loads(body).get("status") == "ok", "Backend is not healthy"
    status, content_type, body = get("/api/v1/questions?page_size=1")
    assert status == 200 and content_type == "application/json", "API proxy did not return JSON"
    payload = json.loads(body)
    assert isinstance(payload.get("items"), list), "API proxy did not return a question list"
    assert isinstance(payload.get("total"), int), "API pagination is missing"
    status, _, _ = get("/metrics")
    assert status == 404, "Private metrics must not be exposed through the frontend"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/smoke_frontend.py http://127.0.0.1:8080")
    check_frontend(sys.argv[1])
    print("Frontend health, SPA fallback, API proxy and metrics isolation: PASS")
