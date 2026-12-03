"""Prometheus `/metrics`、HTTP RED 中间件与数据库连接池指标（F19，守 A7）。

设计要点：
- 模块级独立 CollectorRegistry 单例，避免测试多次 create_app() 触发 Duplicated timeseries；
- 纯 ASGI 中间件 ObservabilityMiddleware（不用 BaseHTTPMiddleware）：透传/生成 X-Request-ID、
  按匹配后路由模板记录 RED（防 UUID 高基数爆炸）、跳过 /metrics 本身防抓取污染；
- `/metrics` 独立安全守卫（D2）：配置 METRICS_ACCESS_TOKEN 时强制 Bearer 常量时间校验（401），
  未配置时 prod 一律 403、dev/test 仅放行回环客户端（外部 IP 403）。
"""

from __future__ import annotations

import hmac
import re
import time
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response, status
from loguru import logger as loguru_logger
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Gauge, Histogram
from prometheus_client.exposition import generate_latest
from sqlalchemy.ext.asyncio import AsyncEngine
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config.settings import Settings, get_settings
from app.shared.engine import engine as default_engine

METRICS_REGISTRY = CollectorRegistry()

HTTP_DURATION_BUCKETS = (
    0.005,
    0.01,
    0.025,
    0.05,
    0.1,
    0.25,
    0.5,
    1.0,
    2.5,
    5.0,
    10.0,
)

HTTP_REQUESTS_TOTAL = Counter(
    "campus_http_requests_total",
    "Total HTTP requests handled by CampusOverflow",
    ["method", "route", "status_code"],
    registry=METRICS_REGISTRY,
)
HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "campus_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "route"],
    buckets=HTTP_DURATION_BUCKETS,
    registry=METRICS_REGISTRY,
)
HTTP_REQUESTS_IN_PROGRESS = Gauge(
    "campus_http_requests_in_progress",
    "Number of in-progress HTTP requests",
    ["method"],
    registry=METRICS_REGISTRY,
)

DB_POOL_SIZE = Gauge(
    "campus_db_pool_size",
    "Configured database connection pool size (0 under NullPool)",
    registry=METRICS_REGISTRY,
)
DB_POOL_CHECKED_IN = Gauge(
    "campus_db_pool_checked_in",
    "Idle connections currently checked into database pool",
    registry=METRICS_REGISTRY,
)
DB_POOL_CHECKED_OUT = Gauge(
    "campus_db_pool_checked_out",
    "Active connections currently checked out from database pool",
    registry=METRICS_REGISTRY,
)
DB_POOL_OVERFLOW = Gauge(
    "campus_db_pool_overflow",
    "Current database pool overflow connections above pool_size",
    registry=METRICS_REGISTRY,
)

_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost", "testclient"})
_SAFE_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
_METRICS_PATH = "/metrics"


def _extract_or_create_request_id(scope: Scope) -> str:
    for header_name, header_value in scope.get("headers", ()):
        if header_name.lower() == b"x-request-id":
            candidate = str(header_value.decode("latin-1")).strip()
            if _SAFE_REQUEST_ID_RE.match(candidate):
                return candidate
            break
    return uuid.uuid4().hex


def _inject_request_id_header(message: Message, request_id: str) -> None:
    headers = [
        (name, value)
        for name, value in message.get("headers", [])
        if name.lower() != b"x-request-id"
    ]
    headers.append((b"x-request-id", request_id.encode("ascii")))
    message["headers"] = headers


def _resolve_route_template(scope: Scope) -> str:
    route = scope.get("route")
    path = getattr(route, "path", None)
    return path if isinstance(path, str) and path else "unmatched"


class ObservabilityMiddleware:
    """纯 ASGI 可观测性中间件：X-Request-ID、RED 指标与结构化访问日志。"""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        request_id = _extract_or_create_request_id(scope)
        raw_path = str(scope.get("path", ""))
        method = str(scope.get("method", "UNKNOWN")).upper()
        status_code = 500

        async def send_with_request_id(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                _inject_request_id_header(message, request_id)
            await send(message)

        if raw_path == _METRICS_PATH:
            await self._app(scope, receive, send_with_request_id)
            return

        HTTP_REQUESTS_IN_PROGRESS.labels(method=method).inc()
        start = time.perf_counter()
        try:
            await self._app(scope, receive, send_with_request_id)
        finally:
            duration = time.perf_counter() - start
            HTTP_REQUESTS_IN_PROGRESS.labels(method=method).dec()
            route = _resolve_route_template(scope)
            HTTP_REQUESTS_TOTAL.labels(
                method=method,
                route=route,
                status_code=str(status_code),
            ).inc()
            HTTP_REQUEST_DURATION_SECONDS.labels(method=method, route=route).observe(duration)
            loguru_logger.bind(
                logger_name="app.platform.http.access",
                request_id=request_id,
                method=method,
                route=route,
                status_code=status_code,
                duration_ms=round(duration * 1000.0, 2),
            ).info("HTTP 请求完成")


def _safe_pool_stat(pool_obj: Any, method_name: str) -> float:
    getter = getattr(pool_obj, method_name, None)
    if not callable(getter):
        return 0.0
    try:
        return float(getter())
    except (AttributeError, NotImplementedError, TypeError):
        return 0.0


def collect_db_pool_metrics(target_engine: AsyncEngine) -> None:
    """采集 SQLAlchemy AsyncEngine 连接池指标；NullPool 下安全归零不抛异常。"""
    pool_obj = getattr(target_engine, "pool", None)
    DB_POOL_SIZE.set(max(0.0, _safe_pool_stat(pool_obj, "size")))
    DB_POOL_CHECKED_IN.set(max(0.0, _safe_pool_stat(pool_obj, "checkedin")))
    DB_POOL_CHECKED_OUT.set(max(0.0, _safe_pool_stat(pool_obj, "checkedout")))
    DB_POOL_OVERFLOW.set(max(0.0, _safe_pool_stat(pool_obj, "overflow")))


def _verify_metrics_access(request: Request, settings: Settings) -> None:
    configured_token = settings.metrics_access_token.strip()
    if configured_token:
        auth_header = request.headers.get("authorization", "")
        scheme, _, provided = auth_header.partition(" ")
        if (
            scheme.lower() != "bearer"
            or not provided
            or not hmac.compare_digest(
                provided.encode("utf-8"),
                configured_token.encode("utf-8"),
            )
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="指标访问令牌无效或缺失",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return

    if settings.app_env == "prod":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="生产环境未配置指标访问令牌，禁止访问 /metrics",
        )

    client_host = request.client.host if request.client is not None else ""
    if client_host not in _LOOPBACK_HOSTS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="未配置指标访问令牌，仅允许本机回环访问 /metrics",
        )


metrics_router = APIRouter(tags=["ops"])


@metrics_router.get("/metrics")
def get_metrics(request: Request) -> Response:
    """暴露 Prometheus 指标文本（受 Bearer 令牌或本机回环守卫保护）。"""
    _verify_metrics_access(request, get_settings())
    collect_db_pool_metrics(default_engine)
    return Response(content=generate_latest(METRICS_REGISTRY), media_type=CONTENT_TYPE_LATEST)
