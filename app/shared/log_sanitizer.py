"""日志与死信载荷脱敏纯函数（零 Web 框架依赖，守 A6）。

统一收口密钥/令牌/密码/邮箱验证码脱敏规则（单源，供 platform/logging 与
Celery 死信记录共用），确保日志与死信绝不泄露敏感凭据。
"""

from __future__ import annotations

import re
from typing import Any

REDACTED = "[REDACTED]"

# Authorization: Bearer <token>（兼容冒号/等号与引号包裹）
_AUTH_BEARER_RE = re.compile(
    r"(?i)(authorization\s*[:=]\s*[\"']?\s*bearer\s+)(?!\[REDACTED\])([^\s\"',;}\]]+)"
)
# 独立 Bearer <token>
_BEARER_RE = re.compile(
    r"(?i)(\bbearer\s+)(?!\[REDACTED\])([A-Za-z0-9._~+/=-]+)"
)
# 带引号敏感键值：password / password_hash / secret / token / smtp_password / metrics_access_token
_QUOTED_SECRET_KV_RE = re.compile(
    r"(?i)([\"']?[\w-]*(?:password_hash|smtp_password|metrics_access_token|password|secret|token)"
    r"[\w-]*[\"']?\s*[:=]\s*)([\"'])(?:\\.|[^\"'\\])*\2"
)
# 非引号敏感键值（含 & 终止符，避免 URL 查询串误吞后续参数）
_UNQUOTED_SECRET_KV_RE = re.compile(
    r"(?i)(\b[\w-]*(?:password_hash|smtp_password|metrics_access_token|password|secret|token)"
    r"[\w-]*\s*[:=]\s*)(?![\"'])(?!\[REDACTED\])([^\s,;&}\]]+)"
)
# 6 位邮箱验证码（英文键名与中文提示文本）
_CODE_KV_RE = re.compile(
    r"(?i)([\"']?(?:verification_code|verify_code|email_code|reset_code|code)[\"']?\s*[:=]\s*[\"']?)"
    r"(\d{6})(?!\d)([\"']?)"
)
_CN_CODE_RE = re.compile(r"(验证码(?:为|是)?\s*[：:=\s]*[\"']?)(\d{6})(?!\d)([\"']?)")

_SENSITIVE_KEY_TOKENS = (
    "password",
    "secret",
    "token",
    "authorization",
)
_SIX_DIGIT_RE = re.compile(r"^\d{6}$")


def sanitize_log_message(text: str) -> str:
    """对日志文本或错误消息执行纯函数脱敏，确保不泄露令牌、密钥、密码与 6 位验证码。"""
    if not text:
        return text
    sanitized = _AUTH_BEARER_RE.sub(rf"\1{REDACTED}", text)
    sanitized = _BEARER_RE.sub(rf"\1{REDACTED}", sanitized)
    sanitized = _QUOTED_SECRET_KV_RE.sub(rf"\1\2{REDACTED}\2", sanitized)
    sanitized = _UNQUOTED_SECRET_KV_RE.sub(rf"\1{REDACTED}", sanitized)
    sanitized = _CODE_KV_RE.sub(rf"\1{REDACTED}\3", sanitized)
    sanitized = _CN_CODE_RE.sub(rf"\1{REDACTED}\3", sanitized)
    return sanitized


def _is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return any(token in lowered for token in _SENSITIVE_KEY_TOKENS)


def _is_verification_code_pair(key: str, value: Any) -> bool:
    lowered = key.lower()
    if lowered not in {
        "code",
        "verify_code",
        "verification_code",
        "email_code",
        "reset_code",
    }:
        return False
    return isinstance(value, str) and bool(_SIX_DIGIT_RE.match(value.strip()))


def sanitize_value(value: Any, *, key_hint: str | None = None) -> Any:
    """递归脱敏结构化数据（字典/列表/字符串），用于 JSON 日志 extra 与死信载荷。"""
    if key_hint is not None and (
        _is_sensitive_key(key_hint) or _is_verification_code_pair(key_hint, value)
    ):
        return REDACTED
    if isinstance(value, str):
        return sanitize_log_message(value)
    if isinstance(value, dict):
        return {str(k): sanitize_value(v, key_hint=str(k)) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize_value(item) for item in value]
    if isinstance(value, tuple):
        return [sanitize_value(item) for item in value]
    return value
