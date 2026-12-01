"""F19 Celery 毒载荷死信防噪与 Worker 引擎清理单元测试（纯内存桩，进 CI）。"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from redis.exceptions import RedisError

from app.config.settings import get_settings
from app.contexts.reputation.infrastructure import tasks as tasks_module
from app.contexts.reputation.infrastructure.celery_app import celery_app
from app.shared.errors import DomainValidationError


class FakeSyncRedisPipeline:
    def __init__(self, store: dict[str, list[str]], fail: bool = False) -> None:
        self._store = store
        self._fail = fail
        self._ops: list[tuple[str, tuple[Any, ...]]] = []

    def lpush(self, key: str, value: str) -> FakeSyncRedisPipeline:
        self._ops.append(("lpush", (key, value)))
        return self

    def ltrim(self, key: str, start: int, end: int) -> FakeSyncRedisPipeline:
        self._ops.append(("ltrim", (key, start, end)))
        return self

    def execute(self) -> list[Any]:
        if self._fail:
            raise RedisError("redis unreachable")
        results: list[Any] = []
        for op, args in self._ops:
            if op == "lpush":
                key, value = args
                self._store.setdefault(key, []).insert(0, value)
                results.append(len(self._store[key]))
            elif op == "ltrim":
                key, start, end = args
                items = self._store.get(key, [])
                self._store[key] = items[start : end + 1]
                results.append(True)
        return results


class FakeSyncRedis:
    def __init__(self, *, fail: bool = False) -> None:
        self.store: dict[str, list[str]] = {}
        self.fail = fail
        self.closed = False

    def pipeline(self) -> FakeSyncRedisPipeline:
        return FakeSyncRedisPipeline(self.store, fail=self.fail)

    def close(self) -> None:
        self.closed = True


def _clear_settings_cache() -> None:
    get_settings.cache_clear()


def test_celery_app_preserves_acks_late_and_reject_on_lost() -> None:
    assert celery_app.conf.task_acks_late is True
    assert celery_app.conf.task_reject_on_worker_lost is True


def test_record_dead_letter_sanitizes_and_trims_bounded_list(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CELERY_DLQ_KEY", "campus:celery:dlq:unit")
    monkeypatch.setenv("CELERY_DLQ_MAX_ENTRIES", "3")
    _clear_settings_cache()
    fake = FakeSyncRedis()
    try:
        for idx in range(5):
            ok = tasks_module.record_dead_letter(
                task_name="reputation.apply_vote_delta",
                task_id=f"task-{idx}",
                error_type="ValueError",
                error_message=f"bad payload Authorization: Bearer jwt-secret-{idx}",
                payload={
                    "idx": idx,
                    "password": f"raw-pwd-{idx}",
                    "code": "123456",
                },
                redis_client=fake,
            )
            assert ok is True

        entries = fake.store["campus:celery:dlq:unit"]
        assert len(entries) == 3

        parsed = [json.loads(raw) for raw in entries]
        assert [item["task_id"] for item in parsed] == ["task-4", "task-3", "task-2"]
        for item in parsed:
            assert "jwt-secret" not in item["error_message"]
            assert item["payload"]["password"] == "[REDACTED]"
            assert item["payload"]["code"] == "[REDACTED]"
    finally:
        _clear_settings_cache()


def test_record_dead_letter_degrades_gracefully_on_redis_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = FakeSyncRedis(fail=True)
    monkeypatch.setattr(tasks_module, "_build_dlq_redis_client", lambda _s: fake)

    ok = tasks_module.record_dead_letter(
        task_name="reputation.apply_vote_delta",
        task_id="task-fail",
        error_type="KeyError",
        error_message="missing vote_id",
        payload={"broken": True},
    )
    assert ok is False
    assert fake.closed is True


def test_record_dead_letter_skips_when_max_entries_non_positive(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CELERY_DLQ_MAX_ENTRIES", "0")
    _clear_settings_cache()
    fake = FakeSyncRedis()
    try:
        ok = tasks_module.record_dead_letter(
            task_name="reputation.apply_vote_delta",
            task_id="task-0",
            error_type="ValueError",
            error_message="bad",
            payload={},
            redis_client=fake,
        )
        assert ok is False
        assert fake.store == {}
    finally:
        _clear_settings_cache()


@pytest.mark.parametrize(
    "poison_payload,expected_error_type",
    [
        ({"missing": "required_keys"}, "KeyError"),
        (
            {
                "vote_id": "not-a-uuid",
                "user_id": str(uuid4()),
                "target_type": "question",
                "target_id": str(uuid4()),
                "direction": "up",
                "target_author_id": str(uuid4()),
                "occurred_at": "2026-12-01T00:00:00+00:00",
            },
            "ValueError",
        ),
        (None, "TypeError"),
    ],
)
def test_apply_vote_delta_poison_payload_records_dlq_and_returns_false(
    monkeypatch: pytest.MonkeyPatch,
    poison_payload: Any,
    expected_error_type: str,
) -> None:
    recorded_dlq: list[dict[str, Any]] = []

    def fake_record_dead_letter(**kwargs: Any) -> bool:
        recorded_dlq.append(kwargs)
        return True

    monkeypatch.setattr(tasks_module, "record_dead_letter", fake_record_dead_letter)

    result = tasks_module.apply_vote_delta.run(poison_payload)
    assert result is False
    assert len(recorded_dlq) == 1
    assert recorded_dlq[0]["task_name"] == "reputation.apply_vote_delta"
    assert recorded_dlq[0]["error_type"] == expected_error_type


def test_apply_accept_bonus_domain_validation_error_goes_to_dlq(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recorded_dlq: list[dict[str, Any]] = []

    async def fake_apply_accept(_data: dict[str, Any]) -> bool:
        raise DomainValidationError("无效采纳事件载荷 token=secret-abc")

    def fake_record_dead_letter(**kwargs: Any) -> bool:
        recorded_dlq.append(kwargs)
        return True

    monkeypatch.setattr(tasks_module, "_apply_accept", fake_apply_accept)
    monkeypatch.setattr(tasks_module, "record_dead_letter", fake_record_dead_letter)

    result = tasks_module.apply_accept_bonus.run({"event_id": str(uuid4())})
    assert result is False
    assert len(recorded_dlq) == 1
    assert recorded_dlq[0]["task_name"] == "reputation.apply_accept_bonus"
    assert recorded_dlq[0]["error_type"] == "DomainValidationError"
    assert "secret-abc" not in recorded_dlq[0]["error_message"]


def test_task_failure_signal_records_dlq_only_for_reputation_tasks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recorded_dlq: list[dict[str, Any]] = []

    def fake_record_dead_letter(**kwargs: Any) -> bool:
        recorded_dlq.append(kwargs)
        return True

    monkeypatch.setattr(tasks_module, "record_dead_letter", fake_record_dead_letter)

    tasks_module._on_reputation_task_failure(
        sender=SimpleNamespace(name="other.unrelated_task"),
        task_id="t-ignore",
        exception=RuntimeError("boom"),
        args=({"a": 1},),
    )
    assert recorded_dlq == []

    tasks_module._on_reputation_task_failure(
        sender=SimpleNamespace(name="reputation.apply_vote_delta"),
        task_id="t-exhausted",
        exception=TimeoutError("db connect timeout"),
        args=({"vote_id": "v-1"},),
    )
    assert len(recorded_dlq) == 1
    assert recorded_dlq[0]["task_id"] == "t-exhausted"
    assert recorded_dlq[0]["error_type"] == "TimeoutError"


def test_worker_shutdown_signal_disposes_engine_idempotently(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    disposed: list[str] = []

    class FakeWorkerEngine:
        async def dispose(self) -> None:
            disposed.append("disposed")

    monkeypatch.setattr(tasks_module, "_worker_engine", FakeWorkerEngine())
    monkeypatch.setattr(tasks_module, "_worker_session_factory", object())

    tasks_module._shutdown_worker_engine_signal()
    assert disposed == ["disposed"]
    assert tasks_module._worker_engine is None
    assert tasks_module._worker_session_factory is None

    # 二次调用安全幂等
    tasks_module._shutdown_worker_engine_signal()
    assert disposed == ["disposed"]
