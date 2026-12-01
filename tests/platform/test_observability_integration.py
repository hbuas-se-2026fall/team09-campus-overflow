"""F19 可观测性、lifespan 与 Celery 死信真库/真 Redis 集成测试。"""

from __future__ import annotations

import json
import uuid

import pytest
import redis
from fastapi.testclient import TestClient

from app.config.settings import get_settings
from app.contexts.reputation.infrastructure import tasks as tasks_module
from app.main import create_app

pytestmark = pytest.mark.integration


def _clear_settings_cache() -> None:
    get_settings.cache_clear()


def test_real_metrics_scrape_and_lifespan_shutdown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """真实应用 lifespan 启动/关闭 + /metrics Bearer 鉴权 + RED 与连接池指标。"""
    token = f"f19-it-token-{uuid.uuid4().hex[:8]}"
    monkeypatch.setenv("METRICS_ACCESS_TOKEN", token)
    _clear_settings_cache()
    try:
        with TestClient(create_app()) as client:
            health = client.get("/health", headers={"X-Request-ID": "f19-it-req-1"})
            assert health.status_code == 200
            assert health.headers["x-request-id"] == "f19-it-req-1"

            unauth = client.get("/metrics")
            assert unauth.status_code == 401
            assert token not in unauth.text

            scrape = client.get("/metrics", headers={"Authorization": f"Bearer {token}"})
            assert scrape.status_code == 200
            text = scrape.text
            assert "campus_http_requests_total" in text
            assert 'route="/health"' in text
            assert "campus_http_request_duration_seconds" in text
            assert "campus_http_requests_in_progress" in text
            assert "campus_db_pool_size" in text
            assert "campus_db_pool_checked_in" in text
            assert "campus_db_pool_checked_out" in text
            assert "campus_db_pool_overflow" in text
            assert 'route="/metrics"' not in text
    finally:
        _clear_settings_cache()


def test_real_redis_dlq_write_trim_and_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """真实 Redis 写入 Celery 死信队列、脱敏、LTRIM 有界裁剪与测试后清理。"""
    test_dlq_key = f"campus:celery:dlq:it:{uuid.uuid4().hex[:8]}"
    monkeypatch.setenv("CELERY_DLQ_KEY", test_dlq_key)
    monkeypatch.setenv("CELERY_DLQ_MAX_ENTRIES", "3")
    _clear_settings_cache()

    settings = get_settings()
    dlq_redis_url = tasks_module._resolve_dlq_redis_url(settings)
    client = redis.Redis.from_url(dlq_redis_url, decode_responses=True)
    try:
        # 连续写入 4 条毒载荷，验证裁剪后严格保留最新 3 条
        for idx in range(4):
            result = tasks_module.apply_vote_delta.run(
                {
                    "vote_id": f"invalid-uuid-{idx}",
                    "secret": f"leak-me-not-{idx}",
                    "code": "918273",
                }
            )
            assert result is False

        assert client.llen(test_dlq_key) == 3
        raw_items = client.lrange(test_dlq_key, 0, -1)
        parsed = [json.loads(item) for item in raw_items]
        assert len(parsed) == 3
        for item in parsed:
            assert item["task_name"] == "reputation.apply_vote_delta"
            assert item["error_type"] == "ValueError"
            assert item["payload"]["secret"] == "[REDACTED]"
            assert item["payload"]["code"] == "[REDACTED]"
            assert "leak-me-not" not in json.dumps(item, ensure_ascii=False)
    finally:
        client.delete(test_dlq_key)
        client.close()
        _clear_settings_cache()
