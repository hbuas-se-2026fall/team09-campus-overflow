from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_EMAIL_VERIFY_HMAC_SECRET = "dev-email-verify-secret-change-me"


class Settings(BaseSettings):
    app_name: str = "CampusOverflow"
    app_env: Literal["dev", "test", "prod"] = "dev"
    debug: bool = False
    database_url: str = "postgresql+asyncpg://campus:campus@localhost:5432/campus"
    # 连接池参数。db_pool_size=0 是哨兵：表示继续用 NullPool（默认，测试/CI 零影响），
    # 绝不直接传入池——SQLAlchemy 语义下 pool_size=0 是"无上限池"（max_overflow 被强制为 -1）。
    # >0 时启用 AsyncAdaptedQueuePool，单进程连接上限 = db_pool_size + db_max_overflow。
    db_pool_size: int = 0
    db_max_overflow: int = 10
    db_pool_timeout: int = 10
    # asyncpg 建连超时（秒）：驱动默认 60s，PG"黑洞"（不拒连）时请求会挂满 60s，
    # 5s 快速失败转 503（第六路观察点闭环）
    db_connect_timeout: int = 5
    # 服务端语句/锁等待超时（毫秒，经 server_settings 下发）：防外部行锁令写请求
    # 无上限挂起、NullPool 下堆积连接（第八路观察点 2）；超时错误（55P03/57014）
    # 经分层落 503 可重试
    db_statement_timeout_ms: int = 5000
    db_lock_timeout_ms: int = 5000
    redis_url: str = "redis://localhost:6379/0"
    # Celery broker（分支 4 声誉事件）：默认 redis db1，与身份 refresh token 的 db0 隔离
    celery_broker_url: str = "redis://localhost:6379/1"
    # JWT 签名密钥：默认仅开发用，生产必须从环境变量覆盖（.env 不入库）
    jwt_secret: str = "dev-secret-change-me-in-production"
    # F08 排行榜热榜缓存 TTL（秒）；<=0 时跳过缓存直查库
    leaderboard_cache_ttl_seconds: int = 60
    # F10 邮箱验证码 HMAC 密钥与 SMTP 配置（prod 下禁止默认密钥且需完整 SMTP）
    email_verify_hmac_secret: str = DEFAULT_EMAIL_VERIFY_HMAC_SECRET
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_use_tls: bool = True
    smtp_timeout_seconds: float = 10.0
    # F19 可观测性、结构化日志与 Celery 死信防噪配置
    ai_expires_at: int = 0
    ai_enabled: bool = False
    ai_base_url: str = ""
    ai_model: str = ""
    ai_api_key: SecretStr = SecretStr("")
    ai_unlimited_user_id: str = ""
    ai_per_minute: int = Field(default=3, ge=1, le=30)
    ai_daily_limit: int = Field(default=100, ge=1)

    metrics_access_token: str = ""
    log_level: str = "INFO"
    log_json: bool = True
    celery_dlq_key: str = "campus:celery:dlq"
    celery_dlq_max_entries: int = 1000

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
