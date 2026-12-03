"""声誉记账 Celery 任务（分支 4 / F19）：薄壳 + 死信防噪 + Worker 优雅清理。

worker 数据库策略（v3.1 必修项 1）：任务内 asyncio.run() 每次新建事件循环，
**强制 NullPool 独立引擎**——池化连接绑定创建它的 loop，跨 asyncio.run 复用必挂
（"attached to a different loop"）；NullPool 每次取用即新建连接，对多 loop 免疫
（与 engine.py 默认路径同源决策）。

重试与死信防噪口径（v3.1 G2 + F19）：
- 瞬态失败（DB 连接类/服务端错误）→ autoretry 退避重试，幂等由
  (source, event_id) 唯一索引兜底；达到 max_retries 最终失败后由 task_failure
  信号写入有界 Redis 死信队列（settings.celery_dlq_key）；
- 不可重试毒载荷（_POISON_ERRORS: ValueError / KeyError / TypeError，含 DomainValidationError）
  → 捕获后写死信 1 次 + 单条脱敏 error 日志，返回 False 让 acks_late 确认丢弃，
  绝不引发无限重投或刷屏异常栈。
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import asyncpg  # type: ignore[import-untyped]  # asyncpg 无 py.typed，mypy strict 下豁免
import redis
from celery.signals import task_failure, worker_process_shutdown, worker_shutdown
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.config.settings import Settings, get_settings
from app.contexts.reputation.application.apply_reputation import (
    apply_accept_event,
    apply_vote_event,
)
from app.contexts.reputation.application.ports import (
    AcceptEventPayload,
    VoteEventPayload,
)
from app.contexts.reputation.infrastructure.celery_app import celery_app
from app.contexts.reputation.infrastructure.repository import (
    SqlAlchemyReputationLedgerRepository,
)
from app.shared.engine import build_engine
from app.shared.log_sanitizer import sanitize_log_message, sanitize_value

logger = logging.getLogger(__name__)

_worker_engine: AsyncEngine | None = None
_worker_session_factory: async_sessionmaker[Any] | None = None

# 不可重试毒载荷异常（含 DomainValidationError，其为 ValueError 子类）
_POISON_ERRORS = (ValueError, KeyError, TypeError)

# 瞬态错误族：SQLAlchemy 包装层 + asyncpg 连接层 + 内置 TimeoutError（黑洞建连超时）
_RETRYABLE = (
    SQLAlchemyError,
    asyncpg.exceptions.PostgresError,
    OSError,
    TimeoutError,
)


def _get_worker_session_factory() -> async_sessionmaker[Any]:
    """worker 专用会话工厂：独立 NullPool 引擎（进程内缓存，跨 loop 安全）。

    引擎构建与 HTTP 侧共用 shared.engine.build_engine，连接/超时参数单源。
    """
    global _worker_engine, _worker_session_factory
    if _worker_session_factory is None:
        _worker_engine = build_engine(force_null_pool=True)
        _worker_session_factory = async_sessionmaker(_worker_engine, expire_on_commit=False)
        logger.info("worker 专用 NullPool 引擎已创建")
    return _worker_session_factory


def dispose_worker_engine() -> None:
    """优雅释放 worker 独立 AsyncEngine（幂等，进程关闭时调用）。"""
    global _worker_engine, _worker_session_factory
    engine_to_dispose = _worker_engine
    _worker_engine = None
    _worker_session_factory = None
    if engine_to_dispose is not None:
        asyncio.run(engine_to_dispose.dispose())


def _resolve_dlq_redis_url(settings: Settings) -> str:
    broker_url = settings.celery_broker_url.strip()
    if broker_url.startswith(("redis://", "rediss://", "unix://")):
        return broker_url
    return settings.redis_url


def _build_dlq_redis_client(settings: Settings) -> redis.Redis:
    return redis.Redis.from_url(
        _resolve_dlq_redis_url(settings),
        decode_responses=True,
        socket_connect_timeout=2.0,
        socket_timeout=2.0,
    )


def record_dead_letter(
    *,
    task_name: str,
    task_id: str | None,
    error_type: str,
    error_message: str,
    payload: Any,
    redis_client: Any | None = None,
) -> bool:
    """将脱敏后的死信记录写入有界 Redis 列表（LPUSH + LTRIM）。

    Redis 不可达或写入异常时仅记 warning 降级返回 False，绝不抛异常引发重试风暴。
    """
    settings = get_settings()
    max_entries = settings.celery_dlq_max_entries
    if max_entries <= 0:
        return False

    entry = {
        "task_name": task_name,
        "task_id": task_id,
        "error_type": error_type,
        "error_message": sanitize_log_message(error_message),
        "payload": sanitize_value(payload),
        "recorded_at": datetime.now(UTC).isoformat(),
    }
    serialized = json.dumps(entry, ensure_ascii=False, default=str)

    owned_client = redis_client is None
    client: Any = None
    try:
        client = _build_dlq_redis_client(settings) if owned_client else redis_client
        pipe = client.pipeline()
        pipe.lpush(settings.celery_dlq_key, serialized)
        pipe.ltrim(settings.celery_dlq_key, 0, max_entries - 1)
        pipe.execute()
        return True
    except Exception as exc:
        logger.warning(
            "写入 Celery 死信队列失败（降级跳过）: task=%s task_id=%s err=%s",
            task_name,
            task_id,
            type(exc).__name__,
        )
        return False
    finally:
        if owned_client and client is not None:
            close_fn = getattr(client, "close", None)
            if callable(close_fn):
                close_fn()


def _current_task_id(task_self: Any) -> str | None:
    req = getattr(task_self, "request", None)
    task_id = getattr(req, "id", None)
    return str(task_id) if task_id is not None else None


def _handle_poison_payload(
    *,
    task_name: str,
    task_id: str | None,
    exc: BaseException,
    payload: Any,
) -> None:
    error_type = type(exc).__name__
    safe_msg = sanitize_log_message(str(exc))
    record_dead_letter(
        task_name=task_name,
        task_id=task_id,
        error_type=error_type,
        error_message=safe_msg,
        payload=payload,
    )
    logger.error(
        "Celery 不可重试毒载荷已写入死信并丢弃: task=%s task_id=%s error_type=%s detail=%s",
        task_name,
        task_id,
        error_type,
        safe_msg,
    )


def _to_uuid(value: Any) -> UUID:
    """载荷回转：kombu JSON 出入为字符串（UUID → str），统一在此还原。"""
    return value if isinstance(value, UUID) else UUID(str(value))


def _to_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))


def _vote_payload(data: dict[str, Any]) -> VoteEventPayload:
    return VoteEventPayload(
        vote_id=_to_uuid(data["vote_id"]),
        user_id=_to_uuid(data["user_id"]),
        target_type=str(data["target_type"]),
        target_id=_to_uuid(data["target_id"]),
        direction=str(data["direction"]),
        target_author_id=_to_uuid(data["target_author_id"]),
        occurred_at=_to_datetime(data["occurred_at"]),
    )


def _accept_payload(data: dict[str, Any]) -> AcceptEventPayload:
    return AcceptEventPayload(
        event_id=_to_uuid(data["event_id"]),
        answer_id=_to_uuid(data["answer_id"]),
        answer_author_id=_to_uuid(data["answer_author_id"]),
        occurred_at=_to_datetime(data["occurred_at"]),
    )


async def _apply_vote(data: dict[str, Any]) -> bool:
    async with _get_worker_session_factory()() as session:
        repo = SqlAlchemyReputationLedgerRepository(session)
        recorded = await apply_vote_event(_vote_payload(data), repo)
        await session.commit()
        return recorded


async def _apply_accept(data: dict[str, Any]) -> bool:
    async with _get_worker_session_factory()() as session:
        repo = SqlAlchemyReputationLedgerRepository(session)
        recorded = await apply_accept_event(_accept_payload(data), repo)
        await session.commit()
        return recorded


@celery_app.task(
    name="reputation.apply_vote_delta",
    bind=True,
    autoretry_for=_RETRYABLE,
    retry_backoff=True,
    retry_backoff_max=60,
    retry_jitter=True,
    max_retries=5,
)
def apply_vote_delta(self: Any, payload: dict[str, Any]) -> bool:
    """投票事件记账（US-REP01）。载荷 = 发布端事件 dict（UUID/datetime 已字符串化）。"""
    try:
        recorded = asyncio.run(_apply_vote(payload))
    except _POISON_ERRORS as exc:
        _handle_poison_payload(
            task_name="reputation.apply_vote_delta",
            task_id=_current_task_id(self),
            exc=exc,
            payload=payload,
        )
        return False
    if not recorded:
        logger.info("投票事件跳过（自投或已记账）: vote_id=%s", payload.get("vote_id"))
    return recorded


@celery_app.task(
    name="reputation.apply_accept_bonus",
    bind=True,
    autoretry_for=_RETRYABLE,
    retry_backoff=True,
    retry_backoff_max=60,
    retry_jitter=True,
    max_retries=5,
)
def apply_accept_bonus(self: Any, payload: dict[str, Any]) -> bool:
    """采纳事件记账（US-REP01）。"""
    try:
        recorded = asyncio.run(_apply_accept(payload))
    except _POISON_ERRORS as exc:
        _handle_poison_payload(
            task_name="reputation.apply_accept_bonus",
            task_id=_current_task_id(self),
            exc=exc,
            payload=payload,
        )
        return False
    if not recorded:
        logger.info("采纳事件已记账（幂等跳过）: event_id=%s", payload.get("event_id"))
    return recorded


@task_failure.connect
def _on_reputation_task_failure(
    sender: Any = None,
    task_id: str | None = None,
    exception: BaseException | None = None,
    args: tuple[Any, ...] | None = None,
    kwargs: dict[str, Any] | None = None,
    **_extra: Any,
) -> None:
    """可重试任务耗尽 max_retries 最终失败时写入死信兜底。"""
    task_name = getattr(sender, "name", None) or str(sender or "unknown")
    if not task_name.startswith("reputation."):
        return
    payload: Any = args[0] if args else (kwargs or {})
    error_type = type(exception).__name__ if exception is not None else "UnknownError"
    error_message = str(exception) if exception is not None else ""
    record_dead_letter(
        task_name=task_name,
        task_id=task_id,
        error_type=error_type,
        error_message=error_message,
        payload=payload,
    )
    logger.error(
        "Celery 声誉任务最终失败，已记录死信: task=%s task_id=%s error_type=%s detail=%s",
        task_name,
        task_id,
        error_type,
        sanitize_log_message(error_message),
    )


def _shutdown_worker_engine_signal(**_kwargs: Any) -> None:
    try:
        dispose_worker_engine()
    except Exception as exc:
        logger.warning("Celery worker 退出释放引擎失败: err=%s", type(exc).__name__)


worker_process_shutdown.connect(_shutdown_worker_engine_signal)
worker_shutdown.connect(_shutdown_worker_engine_signal)
