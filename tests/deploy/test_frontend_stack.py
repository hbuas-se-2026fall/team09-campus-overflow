"""Resolve the real Compose model without starting containers or using real credentials."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def stack() -> dict:
    docker = shutil.which("docker")
    if not docker:
        pytest.skip("Docker CLI required to resolve the production Compose model")
    env = {
        **os.environ,
        "POSTGRES_USER": "compose-test",
        "POSTGRES_PASSWORD": "compose-test-not-a-real-credential",
        "POSTGRES_DB": "compose-test",
        "JWT_SECRET": "compose-test-jwt-not-a-real-credential",
        "EMAIL_VERIFY_HMAC_SECRET": "compose-test-hmac-not-a-real-credential",
        "METRICS_ACCESS_TOKEN": "compose-test-metrics-not-a-real-credential",
        "GRAFANA_ADMIN_USER": "compose-test",
        "GRAFANA_ADMIN_PASSWORD": "compose-test-not-a-real-credential",
        "FRONTEND_PORT": "18080",
    }
    result = subprocess.run(
        [docker, "compose", "-f", "deploy/docker-compose.prod.yml", "config", "--format", "json"],
        cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=45,
        check=True,
    )
    return json.loads(result.stdout)


def test_frontend_routes_to_api_on_edge_network_only(stack: dict) -> None:
    services = stack["services"]
    frontend = services["frontend"]
    assert frontend["environment"]["API_UPSTREAM"] == "http://api:8000"
    assert set(frontend["networks"]) == {"campus_edge"}
    assert frontend["depends_on"]["api"]["condition"] == "service_healthy"
    assert frontend["ports"][0]["published"] == "18080"
    assert frontend["ports"][0]["target"] == 80
    for service in ("api", "worker", "db", "redis", "migrate"):
        assert not services[service].get("ports")


def test_database_migration_completes_before_application_services(stack: dict) -> None:
    services = stack["services"]
    migration = services["migrate"]
    assert migration["command"] == ["alembic", "upgrade", "head"]
    assert migration["image"] == services["api"]["image"] == services["worker"]["image"]
    assert (
        migration["environment"]["DATABASE_URL"]
        == services["api"]["environment"]["DATABASE_URL"]
    )
    assert migration["depends_on"]["db"]["condition"] == "service_healthy"
    assert migration["healthcheck"]["disable"] is True
    for service in ("api", "worker"):
        assert (
            services[service]["depends_on"]["migrate"]["condition"]
            == "service_completed_successfully"
        )
