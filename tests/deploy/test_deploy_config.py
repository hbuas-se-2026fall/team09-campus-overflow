"""F20 部署与监控配置静态一致性校验（零外部依赖，进 CI）。"""

from __future__ import annotations

import json
import re
from pathlib import Path

from app.platform.http.metrics import METRICS_REGISTRY

REPO_ROOT = Path(__file__).resolve().parents[2]
DEPLOY_DIR = REPO_ROOT / "deploy"


def _registered_campus_metric_series() -> set[str]:
    """从 F19 真实 CollectorRegistry 提取全部 Prometheus 合法暴露序列名。"""
    names: set[str] = set()
    for metric in METRICS_REGISTRY.collect():
        names.add(metric.name)
        if metric.type == "counter":
            names.add(f"{metric.name}_total")
            names.add(f"{metric.name}_created")
        elif metric.type == "histogram":
            names.add(f"{metric.name}_bucket")
            names.add(f"{metric.name}_count")
            names.add(f"{metric.name}_sum")
            names.add(f"{metric.name}_created")
        for sample in metric.samples:
            names.add(sample.name)
    return names


def test_dockerfile_backend_security_and_multistage() -> None:
    dockerfile = (DEPLOY_DIR / "Dockerfile.backend").read_text(encoding="utf-8")
    assert "AS builder" in dockerfile
    assert "AS runtime" in dockerfile
    assert "useradd" in dockerfile and "campus" in dockerfile
    assert "USER campus" in dockerfile
    assert "EXPOSE 8000" in dockerfile
    assert "HEALTHCHECK" in dockerfile and "/health" in dockerfile
    assert "APP_ENV=prod" in dockerfile
    reqs = (REPO_ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert "packaging" in reqs
    # 严禁在 Dockerfile 中硬编码密钥默认值
    forbidden_keys = (
        "JWT_SECRET=",
        "EMAIL_VERIFY_HMAC_SECRET=",
        "METRICS_ACCESS_TOKEN=",
        "POSTGRES_PASSWORD=",
    )
    for forbidden in forbidden_keys:
        assert forbidden not in dockerfile


def test_dockerignore_excludes_sensitive_and_non_backend_files() -> None:
    content = (DEPLOY_DIR / "Dockerfile.backend.dockerignore").read_text(encoding="utf-8")
    for entry in (".git", ".venv", ".env", "frontend", "tests", "docs", ".agents", "*.pem"):
        assert entry in content


def test_compose_prod_services_security_and_isolation() -> None:
    compose = (DEPLOY_DIR / "docker-compose.prod.yml").read_text(encoding="utf-8")
    for service in ("  db:", "  redis:", "  api:", "  worker:", "  prometheus:", "  grafana:"):
        assert service in compose
    assert "read_only: true" in compose
    assert "no-new-privileges:true" in compose
    assert "condition: service_healthy" in compose
    assert "campus_internal:" in compose
    assert "campus_edge:" in compose
    # 仅允许回环绑定监控端口，api 不向宿主机直接暴露端口
    assert "127.0.0.1:${PROMETHEUS_PORT:-19090}:9090" in compose
    assert "127.0.0.1:${GRAFANA_PORT:-13000}:3000" in compose
    # 禁止硬编码默认密码或 JWT/HMAC/Metrics 密钥
    assert "dev-secret-change-me" not in compose
    assert "dev-email-verify-secret-change-me" not in compose
    # 归属边界：后端不越权创建 deploy/nginx.conf
    assert not (DEPLOY_DIR / "nginx.conf").exists()


def test_env_prod_example_contains_required_placeholders() -> None:
    env_example = (DEPLOY_DIR / ".env.prod.example").read_text(encoding="utf-8")
    for key in (
        "APP_ENV=prod",
        "POSTGRES_USER=",
        "POSTGRES_PASSWORD=CHANGE_ME_",
        "JWT_SECRET=CHANGE_ME_",
        "EMAIL_VERIFY_HMAC_SECRET=CHANGE_ME_",
        "METRICS_ACCESS_TOKEN=CHANGE_ME_",
        "DB_POOL_SIZE=20",
        "DB_MAX_OVERFLOW=30",
        "GRAFANA_ADMIN_PASSWORD=CHANGE_ME_",
    ):
        assert key in env_example


def test_prometheus_and_alert_rules_match_f19_metrics() -> None:
    prom_cfg = (DEPLOY_DIR / "prometheus.yml").read_text(encoding="utf-8")
    assert "metrics_path: /metrics" in prom_cfg
    assert "credentials_file: /tmp/metrics_token" in prom_cfg
    assert "api:8000" in prom_cfg
    assert "/etc/prometheus/alert_rules.yml" in prom_cfg

    rules = (DEPLOY_DIR / "alert_rules.yml").read_text(encoding="utf-8")
    for alert_name in (
        "CampusBackendDown",
        "CampusHigh5xxErrorRate",
        "CampusHighLatencyP95",
        "CampusDbPoolNearExhaustion",
    ):
        assert f"alert: {alert_name}" in rules

    registered = _registered_campus_metric_series()
    referenced_rules = set(re.findall(r"campus_[a-z0-9_]+", rules))
    assert referenced_rules
    missing = referenced_rules - registered
    assert not missing, f"alert_rules.yml 引用了未注册指标: {missing}"


def test_grafana_dashboard_json_and_metrics_match_f19() -> None:
    ds_cfg = (DEPLOY_DIR / "grafana" / "provisioning" / "datasources" / "prometheus.yml").read_text(
        encoding="utf-8"
    )
    assert "uid: campus-prometheus" in ds_cfg
    assert "http://prometheus:9090" in ds_cfg

    dash_prov_path = (
        DEPLOY_DIR / "grafana" / "provisioning" / "dashboards" / "dashboards.yml"
    )
    dash_prov = dash_prov_path.read_text(encoding="utf-8")
    assert "/var/lib/grafana/dashboards" in dash_prov

    dash_path = DEPLOY_DIR / "grafana" / "dashboards" / "campus-backend-overview.json"
    dashboard = json.loads(dash_path.read_text(encoding="utf-8"))
    assert dashboard["uid"] == "campus-backend-overview"
    assert dashboard["title"] == "CampusOverflow Backend Overview"
    panels = dashboard["panels"]
    assert len(panels) >= 5

    registered = _registered_campus_metric_series()
    exprs = " ".join(
        target.get("expr", "")
        for panel in panels
        for target in panel.get("targets", [])
    )
    referenced_dash = set(re.findall(r"campus_[a-z0-9_]+", exprs))
    assert len(referenced_dash) >= 7
    missing = referenced_dash - registered
    assert not missing, f"Grafana 看板引用了未注册指标: {missing}"


def test_cd_workflow_and_ops_docs_exist_with_key_sections() -> None:
    cd_yml = (REPO_ROOT / ".github" / "workflows" / "cd.yml").read_text(encoding="utf-8")
    assert "build-and-smoke:" in cd_yml
    assert "publish-image:" in cd_yml
    assert "deploy:" in cd_yml
    assert "deploy/Dockerfile.backend" in cd_yml
    assert "deploy/docker-compose.prod.yml" in cd_yml
    assert "--entrypoint promtool" in cd_yml
    assert "check rules /etc/prometheus/alert_rules.yml" in cd_yml
    assert "promtool check config /tmp/prometheus.yml" in cd_yml

    ops_manual = (REPO_ROOT / "docs" / "ops-manual.md").read_text(encoding="utf-8")
    required_sections = (
        "生产部署拓扑与网络边界",
        "版本升级、备份与回滚",
        "故障应急处置 Runbook",
        "场景 4",
    )
    for section in required_sections:
        assert section in ops_manual

    tech_debt = (REPO_ROOT / "docs" / "sprint" / "tech-debt-report.md").read_text(encoding="utf-8")
    assert "TD-01" in tech_debt
    assert (REPO_ROOT / "sonar-project.properties").exists()
