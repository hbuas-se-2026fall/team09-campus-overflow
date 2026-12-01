"""结构化脱敏 JSON 日志配置（F19，守 A7：仅 platform/main/interfaces 可导）。

设计要点：
- 复用 app.shared.log_sanitizer 单源脱敏规则；
- configure_logging() 幂等：每次调用先清空既有 loguru sink 与标准库目标 logger 的
  handler，防止测试或工厂多次 create_app() 造成重复日志输出；
- 关闭 loguru diagnose（diagnose=False），避免异常栈回显局部变量中的密钥或密码。
"""

from __future__ import annotations

import json
import logging
import sys
import traceback
from collections.abc import Callable
from types import FrameType
from typing import Any, TextIO

from loguru import logger as loguru_logger

from app.shared.log_sanitizer import sanitize_log_message as sanitize_log_message
from app.shared.log_sanitizer import sanitize_value

_INTERCEPTED_LOGGERS = (
    "app",
    "uvicorn",
    "uvicorn.error",
    "uvicorn.access",
)


def _normalize_level(level: str) -> str:
    candidate = level.strip().upper()
    if candidate in {"TRACE", "DEBUG", "INFO", "SUCCESS", "WARNING", "ERROR", "CRITICAL"}:
        return candidate
    return "INFO"


def _format_exception(record_exc: Any) -> str | None:
    if record_exc is None:
        return None
    exc_type, exc_value, exc_tb = record_exc
    rendered = "".join(traceback.format_exception(exc_type, exc_value, exc_tb)).strip()
    return sanitize_log_message(rendered)


def _serialize_record(record: Any) -> str:
    payload: dict[str, Any] = {
        "timestamp": record["time"].isoformat(),
        "level": record["level"].name,
        "logger": record["extra"].get("logger_name") or record["name"],
        "message": sanitize_log_message(str(record["message"])),
    }
    extra = {
        str(k): sanitize_value(v, key_hint=str(k))
        for k, v in record["extra"].items()
        if k != "logger_name"
    }
    if extra:
        payload["extra"] = extra
    formatted_exc = _format_exception(record["exception"])
    if formatted_exc:
        payload["exception"] = formatted_exc
    return json.dumps(payload, ensure_ascii=False, default=str)


def _format_text_record(record: Any) -> str:
    logger_name = record["extra"].get("logger_name") or record["name"]
    msg = sanitize_log_message(str(record["message"]))
    extra_parts = [
        f"{k}={sanitize_value(v, key_hint=str(k))}"
        for k, v in record["extra"].items()
        if k != "logger_name"
    ]
    suffix = f" | {' '.join(extra_parts)}" if extra_parts else ""
    line = f"{record['time'].isoformat()} | {record['level'].name} | {logger_name} | {msg}{suffix}"
    formatted_exc = _format_exception(record["exception"])
    if formatted_exc:
        return f"{line}\n{formatted_exc}"
    return line


def _build_sink(stream: TextIO, *, json_logs: bool) -> Callable[[Any], None]:
    def _sink(message: Any) -> None:
        record = message.record
        rendered = _serialize_record(record) if json_logs else _format_text_record(record)
        stream.write(rendered + "\n")
        stream.flush()

    return _sink


class _InterceptHandler(logging.Handler):
    """将标准库 logging 日志统一汇入 loguru 脱敏管道。"""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            level: str | int = loguru_logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        frame: FrameType | None = sys._getframe(1)
        depth = 1
        while frame is not None and frame.f_code.co_filename in (
            logging.__file__,
            __file__,
        ):
            frame = frame.f_back
            depth += 1

        loguru_logger.bind(logger_name=record.name).opt(
            depth=depth,
            exception=record.exc_info,
        ).log(level, record.getMessage())


def configure_logging(
    *,
    level: str = "INFO",
    json_logs: bool = True,
    sink: TextIO | None = None,
) -> None:
    """幂等配置 loguru 结构化脱敏日志与标准库拦截器。"""
    normalized_level = _normalize_level(level)
    target_stream = sink if sink is not None else sys.stderr

    loguru_logger.remove()
    loguru_logger.add(
        _build_sink(target_stream, json_logs=json_logs),
        level=normalized_level,
        backtrace=False,
        diagnose=False,
    )

    stdlib_level = getattr(logging, normalized_level, logging.INFO)
    intercept_handler = _InterceptHandler()
    for logger_name in _INTERCEPTED_LOGGERS:
        target_logger = logging.getLogger(logger_name)
        target_logger.handlers.clear()
        target_logger.addHandler(intercept_handler)
        target_logger.setLevel(stdlib_level)
        target_logger.propagate = False
