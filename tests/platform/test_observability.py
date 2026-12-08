"""F19 可观测性、脱敏日志、/metrics 鉴权与 lifespan 单元测试（无外设依赖，进 CI）。"""

from __future__ import annotations

import io
import json
import logging
import uuid

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from loguru import logger as loguru_logger
from prometheus_client import CONTENT_TYPE_LATEST
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import create_async_engine

from app.config.settings import Settings, get_settings
from app.main import create_app
from app.platform.http import metrics as metrics_module
from app.platform.http.metrics import (
    DB_POOL_CHECKED_IN,
    DB_POOL_CHECKED_OUT,
    DB_POOL_OVERFLOW,
    DB_POOL_SIZE,
    METRICS_REGISTRY,
    ObservabilityMiddleware,
    collect_db_pool_metrics,
)
from app.platform.logging import configure_logging, sanitize_log_message
from app.shared import engine as engine_module
from app.shared import redis as redis_module
from app.shared.log_sanitizer import sanitize_value


def _clear_settings_cache() -> None:
    get_settings.cache_clear()


class TestLogSanitization:
    def test_sanitize_log_message_redacts_secrets_tokens_and_codes(self) -> None:
        raw = (
            "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig "
            "Bearer another_tok_123 "
            'password="MyPassword!1" password_hash=$2b$12$abcdef '
            "secret=super_secret_val token=tok_xyz "
            "smtp_password='mail-pass-99' metrics_access_token=prom-secret "
            "email=stu@edu.cn code=482910 邮箱验证码为：739201 status_code=200"
        )
        sanitized = sanitize_log_message(raw)

        for leaked in (
            "eyJhbGciOiJIUzI1NiJ9.payload.sig",
            "another_tok_123",
            "MyPassword!1",
            "$2b$12$abcdef",
            "super_secret_val",
            "tok_xyz",
            "mail-pass-99",
            "prom-secret",
            "482910",
            "739201",
        ):
            assert leaked not in sanitized, f"敏感值未脱敏: {leaked} -> {sanitized}"

        assert "status_code=200" in sanitized
        assert "stu@edu.cn" in sanitized
        assert sanitize_log_message(sanitized) == sanitized
        assert sanitize_log_message("") == ""
        assert (
            sanitize_log_message("GET /callback?token=abc&next=/home")
            == "GET /callback?token=[REDACTED]&next=/home"
        )

    def test_sanitize_redacts_password_management_fields(self) -> None:
        raw = (
            'current_password="OldPass123" new_password=NewPass456 '
            'reset_code=819204 "reset_code": "502918" 密码重置验证码为：617283'
        )
        sanitized = sanitize_log_message(raw)
        for leaked in ("OldPass123", "NewPass456", "819204", "502918", "617283"):
            assert leaked not in sanitized, f"敏感值未脱敏: {leaked} -> {sanitized}"
        assert sanitized.count("[REDACTED]") == 5

        structured = sanitize_value(
            {
                "current_password": "OldPass123",
                "new_password": "NewPass456",
                "reset_code": "819204",
                "email": "stu@edu.cn",
            }
        )
        assert structured == {
            "current_password": "[REDACTED]",
            "new_password": "[REDACTED]",
            "reset_code": "[REDACTED]",
            "email": "stu@edu.cn",
        }

    def test_sanitize_value_handles_nested_structures(self) -> None:
        data = {
            "password": "secret-password",
            "nested": {
                "metrics_access_token": "tok-1",
                "code": "654321",
                "note": "Authorization: Bearer abc.def.ghi",
            },
            "items": ["smtp_password=xyz", ("token=t1", 42)],
        }
        cleaned = sanitize_value(data)
        assert cleaned["password"] == "[REDACTED]"
        assert cleaned["nested"]["metrics_access_token"] == "[REDACTED]"
        assert cleaned["nested"]["code"] == "[REDACTED]"
        assert "abc.def.ghi" not in cleaned["nested"]["note"]
        assert "xyz" not in cleaned["items"][0]
        assert "t1" not in cleaned["items"][1][0]
        assert cleaned["items"][1][1] == 42


class TestConfigureLogging:
    def test_configure_logging_is_idempotent_and_emits_sanitized_json(self) -> None:
        buf = io.StringIO()
        try:
            # 重复调用三次，必须幂等且不产生重复日志
            configure_logging(level="INFO", json_logs=True, sink=buf)
            configure_logging(level="INFO", json_logs=True, sink=buf)
            configure_logging(level="INFO", json_logs=True, sink=buf)

            stdlib_logger = logging.getLogger("app.test.observability")
            stdlib_logger.info(
                "登录检查 Authorization: Bearer secret-jwt-123 code=112233"
            )
            loguru_logger.bind(request_id="req-1", token="tok-secret").info(
                "结构体消息 password=raw-pwd"
            )

            lines = [line for line in buf.getvalue().splitlines() if line.strip()]
            assert len(lines) == 2

            first = json.loads(lines[0])
            assert first["level"] == "INFO"
            assert first["logger"] == "app.test.observability"
            assert "secret-jwt-123" not in first["message"]
            assert "112233" not in first["message"]

            second = json.loads(lines[1])
            assert "raw-pwd" not in second["message"]
            assert second["extra"]["request_id"] == "req-1"
            assert second["extra"]["token"] == "[REDACTED]"
        finally:
            configure_logging(level="INFO", json_logs=True)

    def test_configure_logging_plain_text_and_invalid_level_fallback(self) -> None:
        buf = io.StringIO()
        try:
            configure_logging(level="NOT_A_LEVEL", json_logs=False, sink=buf)
            loguru_logger.bind(request_id="req-2").info("plain secret=abc123")
            output = buf.getvalue()
            assert "abc123" not in output
            assert "request_id=req-2" in output
            assert "| INFO |" in output
        finally:
            configure_logging(level="INFO", json_logs=True)


class TestMetricsSecurityMatrix:
    def test_metrics_token_missing_returns_401(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("METRICS_ACCESS_TOKEN", "prom-secret-token")
        _clear_settings_cache()
        try:
            client = TestClient(create_app())
            resp = client.get("/metrics")
            assert resp.status_code == 401
            assert resp.headers.get("www-authenticate") == "Bearer"
            assert "prom-secret-token" not in resp.text
        finally:
            _clear_settings_cache()

    def test_metrics_token_wrong_returns_401(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("METRICS_ACCESS_TOKEN", "prom-secret-token")
        _clear_settings_cache()
        try:
            client = TestClient(create_app())
            resp = client.get("/metrics", headers={"Authorization": "Bearer wrong-token"})
            assert resp.status_code == 401
            assert resp.headers.get("www-authenticate") == "Bearer"
            assert "prom-secret-token" not in resp.text
            assert "wrong-token" not in resp.text
        finally:
            _clear_settings_cache()

    def test_metrics_token_valid_returns_200(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("METRICS_ACCESS_TOKEN", "prom-secret-token")
        _clear_settings_cache()
        try:
            client = TestClient(create_app())
            resp = client.get("/metrics", headers={"Authorization": "Bearer prom-secret-token"})
            assert resp.status_code == 200
            assert resp.headers["content-type"] == CONTENT_TYPE_LATEST
            assert "version=1.0.0" in resp.headers["content-type"]
            assert "campus_db_pool_size" in resp.text
        finally:
            _clear_settings_cache()

    async def test_metrics_non_ascii_bearer_header_returns_401(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """非 ASCII latin-1 Bearer 请求头必须返回 401，绝不因 hmac.compare_digest 抛 500。"""
        monkeypatch.setenv("METRICS_ACCESS_TOKEN", "prom-secret-token")
        _clear_settings_cache()
        try:
            app = create_app()
            status_code: int | None = None
            response_headers: dict[bytes, bytes] = {}
            body_chunks: list[bytes] = []

            scope = {
                "type": "http",
                "asgi": {"version": "3.0"},
                "http_version": "1.1",
                "method": "GET",
                "scheme": "http",
                "path": "/metrics",
                "raw_path": b"/metrics",
                "query_string": b"",
                "headers": [(b"authorization", b"Bearer \xe9\xe9\xe9")],
                "client": ("127.0.0.1", 54321),
                "server": ("127.0.0.1", 8000),
            }

            async def receive() -> dict[str, object]:
                return {"type": "http.request", "body": b"", "more_body": False}

            async def send(message: dict[str, object]) -> None:
                nonlocal status_code
                if message["type"] == "http.response.start":
                    raw_status = message["status"]
                    assert isinstance(raw_status, int)
                    status_code = raw_status
                    raw_headers = message["headers"]
                    assert isinstance(raw_headers, list)
                    for k, v in raw_headers:
                        response_headers[k.lower()] = v
                elif message["type"] == "http.response.body":
                    chunk = message.get("body", b"")
                    assert isinstance(chunk, bytes)
                    body_chunks.append(chunk)

            await app(scope, receive, send)
            assert status_code == 401
            assert response_headers.get(b"www-authenticate") == b"Bearer"
            assert b"prom-secret-token" not in b"".join(body_chunks)
        finally:
            _clear_settings_cache()

    def test_metrics_prod_without_token_returns_403(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("APP_ENV", "prod")
        monkeypatch.setenv("EMAIL_VERIFY_HMAC_SECRET", "prod-only-non-default-hmac-secret")
        monkeypatch.setenv("METRICS_ACCESS_TOKEN", "")
        _clear_settings_cache()
        try:
            client = TestClient(create_app())
            resp = client.get("/metrics")
            assert resp.status_code == 403
            assert resp.json()["detail"] == "生产环境未配置指标访问令牌，禁止访问 /metrics"
        finally:
            _clear_settings_cache()

    def test_metrics_dev_loopback_allowed_and_external_ip_denied(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("APP_ENV", "dev")
        monkeypatch.setenv("METRICS_ACCESS_TOKEN", "")
        _clear_settings_cache()
        try:
            app = create_app()
            # testclient 默认回环放行
            loopback_client = TestClient(app)
            ok = loopback_client.get("/metrics")
            assert ok.status_code == 200

            # 外部 IP 拒绝 403
            external_client = TestClient(app, client=("203.0.113.10", 54321))
            denied = external_client.get("/metrics")
            assert denied.status_code == 403
        finally:
            _clear_settings_cache()


class TestObservabilityMiddlewareAndPoolMetrics:
    async def test_request_id_route_template_cardinality_and_metrics_exclusion(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("APP_ENV", "test")
        monkeypatch.setenv("METRICS_ACCESS_TOKEN", "")
        _clear_settings_cache()

        mini_app = FastAPI()
        mini_app.add_middleware(ObservabilityMiddleware)
        mini_app.include_router(metrics_module.metrics_router)

        @mini_app.get("/api/v1/demo/{item_id}")
        async def get_demo(item_id: uuid.UUID) -> dict[str, str]:
            return {"id": str(item_id)}

        uid1 = str(uuid.uuid4())
        uid2 = str(uuid.uuid4())

        before_demo = METRICS_REGISTRY.get_sample_value(
            "campus_http_requests_total",
            {"method": "GET", "route": "/api/v1/demo/{item_id}", "status_code": "200"},
        ) or 0.0
        before_unmatched = METRICS_REGISTRY.get_sample_value(
            "campus_http_requests_total",
            {"method": "GET", "route": "unmatched", "status_code": "404"},
        ) or 0.0

        transport = httpx.ASGITransport(app=mini_app, client=("127.0.0.1", 12345))
        try:
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                r1 = await client.get(
                    f"/api/v1/demo/{uid1}",
                    headers={"X-Request-ID": "trace-abc-001"},
                )
                assert r1.status_code == 200
                assert r1.headers["x-request-id"] == "trace-abc-001"

                # 无效或缺失 X-Request-ID 自动生成合法值
                r2 = await client.get(
                    f"/api/v1/demo/{uid2}",
                    headers={"X-Request-ID": "bad id with spaces"},
                )
                assert r2.status_code == 200
                assert r2.headers["x-request-id"] != "bad id with spaces"
                assert len(r2.headers["x-request-id"]) == 32

                r404 = await client.get(f"/api/v1/does-not-exist/{uid1}")
                assert r404.status_code == 404
                assert "x-request-id" in r404.headers

                scrape = await client.get("/metrics")
                assert scrape.status_code == 200
                body = scrape.text

            after_demo = METRICS_REGISTRY.get_sample_value(
                "campus_http_requests_total",
                {"method": "GET", "route": "/api/v1/demo/{item_id}", "status_code": "200"},
            ) or 0.0
            after_unmatched = METRICS_REGISTRY.get_sample_value(
                "campus_http_requests_total",
                {"method": "GET", "route": "unmatched", "status_code": "404"},
            ) or 0.0

            assert after_demo - before_demo == 2.0
            assert after_unmatched - before_unmatched == 1.0
            # 高基数防爆：原始 UUID 绝不出现在 Prometheus 标签中
            assert uid1 not in body
            assert uid2 not in body
            # /metrics 抓取本身不记入 RED 业务指标
            assert 'route="/metrics"' not in body
        finally:
            _clear_settings_cache()

    def test_collect_db_pool_metrics_nullpool_and_queuepool(self) -> None:
        null_engine = create_async_engine(
            "postgresql+asyncpg://u:p@localhost:5432/db",
            poolclass=pool.NullPool,
        )
        collect_db_pool_metrics(null_engine)
        assert DB_POOL_SIZE._value.get() == 0.0
        assert DB_POOL_CHECKED_IN._value.get() == 0.0
        assert DB_POOL_CHECKED_OUT._value.get() == 0.0
        assert DB_POOL_OVERFLOW._value.get() == 0.0

        queue_engine = create_async_engine(
            "postgresql+asyncpg://u:p@localhost:5432/db",
            poolclass=pool.AsyncAdaptedQueuePool,
            pool_size=5,
            max_overflow=10,
        )
        collect_db_pool_metrics(queue_engine)
        assert DB_POOL_SIZE._value.get() == 5.0
        assert DB_POOL_CHECKED_IN._value.get() == 0.0
        assert DB_POOL_CHECKED_OUT._value.get() == 0.0
        assert DB_POOL_OVERFLOW._value.get() == 0.0


class TestLifespanAndResourceCleanup:
    def test_lifespan_invokes_logging_and_shutdown_hooks(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        events: list[str] = []

        def fake_configure_logging(*, level: str = "INFO", json_logs: bool = True) -> None:
            events.append(f"log:{level}:{json_logs}")

        async def fake_close_redis() -> None:
            events.append("close_redis")

        async def fake_dispose_engine() -> None:
            events.append("dispose_engine")

        monkeypatch.setattr("app.main.configure_logging", fake_configure_logging)
        monkeypatch.setattr("app.main.close_redis", fake_close_redis)
        monkeypatch.setattr("app.main.dispose_engine", fake_dispose_engine)

        with TestClient(create_app()) as client:
            resp = client.get("/health")
            assert resp.status_code == 200
            assert resp.json() == {"status": "ok"}
            assert "x-request-id" in resp.headers

        assert events == ["log:INFO:True", "close_redis", "dispose_engine"]

    async def test_close_redis_and_dispose_engine_helpers(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        closed: list[str] = []

        class FakeRedisClient:
            async def aclose(self) -> None:
                closed.append("redis")

        monkeypatch.setattr(redis_module, "_redis", FakeRedisClient())
        await redis_module.close_redis()
        assert closed == ["redis"]
        assert redis_module._redis is None
        # 二次调用幂等
        await redis_module.close_redis()
        assert closed == ["redis"]

        class FakeEngine:
            async def dispose(self) -> None:
                closed.append("engine")

        monkeypatch.setattr(engine_module, "engine", FakeEngine())
        await engine_module.dispose_engine()
        assert closed == ["redis", "engine"]

    def test_settings_f19_defaults(self) -> None:
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.metrics_access_token == ""
        assert s.log_level == "INFO"
        assert s.log_json is True
        assert s.celery_dlq_key == "campus:celery:dlq"
        assert s.celery_dlq_max_entries == 1000
