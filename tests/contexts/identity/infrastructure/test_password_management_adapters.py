"""密码重置存储、刷新令牌批量吊销与密码重置邮件发送器单元测试（纯内存，进 CI）。"""

from __future__ import annotations

import logging
import smtplib
from dataclasses import dataclass
from datetime import timedelta
from email.message import EmailMessage
from typing import Any
from uuid import uuid4

import pytest
from redis.exceptions import RedisError

from app.config.settings import Settings
from app.contexts.identity.application.ports import VerificationResult
from app.contexts.identity.domain.errors import (
    EmailVerificationUnavailableError,
    VerificationCooldownError,
)
from app.contexts.identity.infrastructure.email_sender import (
    DevLogPasswordResetCodeSender,
    SmtpPasswordResetCodeSender,
    UnconfiguredVerificationCodeSender,
    build_password_reset_code_sender,
)
from app.contexts.identity.infrastructure.email_verification_store import (
    RedisEmailVerificationStore,
)
from app.contexts.identity.infrastructure.password_reset_store import (
    RedisPasswordResetStore,
)
from app.contexts.identity.infrastructure.refresh_store import RedisRefreshTokenStore


class FakeUnifiedLuaRedis:
    """精确模拟 RedisEmailVerificationStore / RedisPasswordResetStore / RedisRefreshTokenStore
    所使用的 Lua 脚本语义（含跨用途键隔离与原子删除）。
    """

    def __init__(self) -> None:
        self.kv: dict[str, str] = {}
        self.ttls: dict[str, int] = {}
        self.hashes: dict[str, dict[str, str]] = {}
        self.sets: dict[str, set[str]] = {}
        self.fail = False

    async def eval(self, script: str, numkeys: int, *args: Any) -> Any:
        del numkeys
        if self.fail:
            raise RedisError("redis down")

        # 1. RefreshTokenStore: save
        if "SADD" in script and "TTL" in script:
            token_key, user_key = str(args[0]), str(args[1])
            user_id, jti, ttl = str(args[2]), str(args[3]), int(args[4])
            self.kv[token_key] = user_id
            self.ttls[token_key] = ttl
            self.sets.setdefault(user_key, set()).add(jti)
            cur_ttl = self.ttls.get(user_key, -2)
            if cur_ttl < ttl:
                self.ttls[user_key] = ttl
            return 1

        # 2. RefreshTokenStore: consume / revoke
        if "GETDEL" in script and "SREM" in script:
            token_key, jti, user_prefix = str(args[0]), str(args[1]), str(args[2])
            user_id = self.kv.pop(token_key, None)
            self.ttls.pop(token_key, None)
            if user_id is None:
                return None
            user_key = f"{user_prefix}{user_id}"
            members = self.sets.get(user_key)
            if members is not None:
                members.discard(jti)
                if not members:
                    self.sets.pop(user_key, None)
                    self.ttls.pop(user_key, None)
            return user_id

        # 3. RefreshTokenStore: revoke_all_for_user
        if "SMEMBERS" in script:
            user_key, prefix = str(args[0]), str(args[1])
            jtis = list(self.sets.pop(user_key, set()))
            self.ttls.pop(user_key, None)
            for jti in jtis:
                self.kv.pop(f"{prefix}{jti}", None)
                self.ttls.pop(f"{prefix}{jti}", None)
            return len(jtis)

        # 4. Verification / Reset store: prepare_send
        if "EXISTS" in script:
            cd_key, code_key = str(args[0]), str(args[1])
            token, code_hash = str(args[2]), str(args[4])
            if cd_key in self.kv:
                return 0
            self.kv[cd_key] = token
            self.hashes[code_key] = {
                "hash": code_hash,
                "attempts": "0",
                "token": token,
            }
            return 1

        # 5. Verification / Reset store: rollback_send
        if "HGET" in script and "DEL" in script and "HINCRBY" not in script:
            cd_key, code_key, token = str(args[0]), str(args[1]), str(args[2])
            if self.kv.get(cd_key) == token:
                self.kv.pop(cd_key, None)
            if self.hashes.get(code_key, {}).get("token") == token:
                self.hashes.pop(code_key, None)
            return 1

        # 6. Verification / Reset store: verify vs verify_and_consume
        code_key, code_hash, max_attempts = str(args[0]), str(args[1]), int(args[2])
        entry = self.hashes.get(code_key)
        if not entry or "hash" not in entry:
            return "expired"
        if entry["hash"] == code_hash:
            # 区分 verify_and_consume（命中立即 DEL）与 F10 verify（命中保留至 TTL）
            ok_branch = script.split("if stored == ARGV[1] then", 1)[1].split("end", 1)[0]
            if "DEL" in ok_branch:
                self.hashes.pop(code_key, None)
            return "ok"
        attempts = int(entry["attempts"]) + 1
        entry["attempts"] = str(attempts)
        if attempts >= max_attempts:
            self.hashes.pop(code_key, None)
            return "too_many"
        return "invalid"


class TestRedisPasswordResetStore:
    async def test_hmac_only_distinct_keys_and_single_use_consume(self) -> None:
        fake = FakeUnifiedLuaRedis()
        store = RedisPasswordResetStore("shared-secret", lambda: fake)  # type: ignore[arg-type,return-value]
        uid = uuid4()

        token = await store.prepare_send(
            uid, "739104", cooldown_seconds=60, code_ttl_seconds=900
        )
        assert token
        assert f"pwd_reset:cd:{uid}" in fake.kv
        assert f"pwd_reset:code:{uid}" in fake.hashes

        all_values = list(fake.kv.values()) + [
            v for h in fake.hashes.values() for v in h.values()
        ]
        assert "739104" not in all_values

        with pytest.raises(VerificationCooldownError):
            await store.prepare_send(
                uid, "111111", cooldown_seconds=60, code_ttl_seconds=900
            )

        # 首次验证成功并原子删除验证码键（严格单次消费）
        assert (
            await store.verify_and_consume(uid, "739104", max_attempts=5)
            is VerificationResult.OK
        )
        assert f"pwd_reset:code:{uid}" not in fake.hashes

        # 同一验证码二次提交立即返回 EXPIRED，禁止重放
        assert (
            await store.verify_and_consume(uid, "739104", max_attempts=5)
            is VerificationResult.EXPIRED
        )

    async def test_cross_purpose_hmac_isolation_from_f10_email_verification(self) -> None:
        fake = FakeUnifiedLuaRedis()
        uid = uuid4()
        email_store = RedisEmailVerificationStore("same-secret", lambda: fake)  # type: ignore[arg-type,return-value]
        reset_store = RedisPasswordResetStore("same-secret", lambda: fake)  # type: ignore[arg-type,return-value]

        await email_store.prepare_send(
            uid, "555666", cooldown_seconds=60, code_ttl_seconds=900
        )
        await reset_store.prepare_send(
            uid, "555666", cooldown_seconds=60, code_ttl_seconds=900
        )

        # 即使 secret、user_id、6 位码完全相同，两者的键与 HMAC 摘要都完全隔离
        f10_hash = fake.hashes[f"email_verify:code:{uid}"]["hash"]
        reset_hash = fake.hashes[f"pwd_reset:code:{uid}"]["hash"]
        assert f10_hash != reset_hash

        # 即使人为把 F10 摘要拷到 pwd_reset 键，因域分隔符不同也无法通过校验
        fake.hashes[f"pwd_reset:code:{uid}"]["hash"] = f10_hash
        assert (
            await reset_store.verify_and_consume(uid, "555666", max_attempts=5)
            is VerificationResult.INVALID
        )

    async def test_five_wrong_attempts_and_rollback_and_redis_error_503(self) -> None:
        fake = FakeUnifiedLuaRedis()
        store = RedisPasswordResetStore("test-secret", lambda: fake)  # type: ignore[arg-type,return-value]
        uid = uuid4()

        old_token = await store.prepare_send(
            uid, "111111", cooldown_seconds=60, code_ttl_seconds=900
        )
        fake.kv.pop(f"pwd_reset:cd:{uid}", None)
        new_token = await store.prepare_send(
            uid, "222222", cooldown_seconds=60, code_ttl_seconds=900
        )

        # 旧 token 回滚绝不删除新码
        await store.rollback_send(uid, old_token)
        assert f"pwd_reset:cd:{uid}" in fake.kv
        assert f"pwd_reset:code:{uid}" in fake.hashes

        for _ in range(4):
            assert (
                await store.verify_and_consume(uid, "000000", max_attempts=5)
                is VerificationResult.INVALID
            )
        assert (
            await store.verify_and_consume(uid, "000000", max_attempts=5)
            is VerificationResult.TOO_MANY
        )
        assert (
            await store.verify_and_consume(uid, "222222", max_attempts=5)
            is VerificationResult.EXPIRED
        )

        # 匹配 token 正常回滚
        fake.kv.pop(f"pwd_reset:cd:{uid}", None)
        tok3 = await store.prepare_send(
            uid, "333333", cooldown_seconds=60, code_ttl_seconds=900
        )
        assert tok3 != new_token
        await store.rollback_send(uid, tok3)
        assert f"pwd_reset:cd:{uid}" not in fake.kv
        assert f"pwd_reset:code:{uid}" not in fake.hashes

        # Redis 故障转 503 异常，rollback 静默记录 warning 不掩盖主异常
        fake.fail = True
        with pytest.raises(EmailVerificationUnavailableError):
            await store.prepare_send(uid, "123456", cooldown_seconds=60, code_ttl_seconds=900)
        with pytest.raises(EmailVerificationUnavailableError):
            await store.verify_and_consume(uid, "123456", max_attempts=5)
        await store.rollback_send(uid, "tok")


class TestRedisRefreshTokenStore:
    async def test_save_consume_revoke_and_revoke_all_for_user(self) -> None:
        fake = FakeUnifiedLuaRedis()
        store = RedisRefreshTokenStore(client_factory=lambda: fake)  # type: ignore[arg-type,return-value]
        user_a, user_b = uuid4(), uuid4()
        jti_a1, jti_a2, jti_a3, jti_b1 = uuid4(), uuid4(), uuid4(), uuid4()

        await store.save(jti_a1, user_a, timedelta(days=7))
        await store.save(jti_a2, user_a, timedelta(days=3))
        await store.save(jti_a3, user_a, timedelta(days=7))
        await store.save(jti_b1, user_b, timedelta(days=7))

        # 索引 Set 带 TTL 且不会被更短的 TTL 覆盖缩短
        user_a_key = f"refresh_user:{user_a}"
        assert fake.sets[user_a_key] == {str(jti_a1), str(jti_a2), str(jti_a3)}
        assert fake.ttls[user_a_key] == 7 * 86400

        # consume 原子消费并清理索引 Set
        assert await store.consume(jti_a1) == user_a
        assert await store.consume(jti_a1) is None
        assert str(jti_a1) not in fake.sets[user_a_key]

        # revoke 清理单条并同步清理索引 Set（幂等）
        await store.revoke(jti_a2)
        await store.revoke(jti_a2)
        assert f"refresh:{jti_a2}" not in fake.kv
        assert fake.sets[user_a_key] == {str(jti_a3)}

        # revoke_all_for_user 原子删除该用户全部 refresh:{jti} 与 refresh_user:{user_id}
        await store.save(jti_a1, user_a, timedelta(days=7))
        await store.revoke_all_for_user(user_a)
        assert f"refresh:{jti_a1}" not in fake.kv
        assert f"refresh:{jti_a3}" not in fake.kv
        assert user_a_key not in fake.sets

        # 不影响其他用户的 Refresh Token
        assert f"refresh:{jti_b1}" in fake.kv
        assert await store.consume(jti_b1) == user_b

        # 空用户调用 revoke_all_for_user 幂等
        await store.revoke_all_for_user(uuid4())


class TestPasswordResetCodeSender:
    def test_builder_respects_env_and_smtp_completeness(self) -> None:
        assert isinstance(
            build_password_reset_code_sender(Settings(app_env="dev")),
            DevLogPasswordResetCodeSender,
        )
        assert isinstance(
            build_password_reset_code_sender(Settings(app_env="test")),
            DevLogPasswordResetCodeSender,
        )
        assert isinstance(
            build_password_reset_code_sender(Settings(app_env="prod")),
            UnconfiguredVerificationCodeSender,
        )
        assert isinstance(
            build_password_reset_code_sender(
                Settings(app_env="prod", smtp_host="smtp.example.com")
            ),
            UnconfiguredVerificationCodeSender,
        )
        assert isinstance(
            build_password_reset_code_sender(
                Settings(
                    app_env="prod",
                    smtp_host="smtp.example.com",
                    smtp_from_email="no-reply@example.com",
                )
            ),
            SmtpPasswordResetCodeSender,
        )

    async def test_prod_unconfigured_sender_raises_503_error(self) -> None:
        sender = build_password_reset_code_sender(Settings(app_env="prod"))
        with pytest.raises(EmailVerificationUnavailableError):
            await sender.send("stu@edu.cn", "123456")

    async def test_dev_log_sender_never_logs_plaintext_code(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        sender = DevLogPasswordResetCodeSender()
        with caplog.at_level(logging.INFO):
            await sender.send("stu@edu.cn", "847291")
        assert "stu@edu.cn" in caplog.text
        assert "847291" not in caplog.text

    async def test_smtp_reset_sender_uses_distinct_subject_body_and_translates_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        @dataclass
        class _Captured:
            timeout: float | None = None
            message: EmailMessage | None = None

        captured = _Captured()

        class _OkSMTP:
            def __init__(self, host: str, port: int, *, timeout: float) -> None:
                del host, port
                captured.timeout = timeout

            def __enter__(self) -> _OkSMTP:
                return self

            def __exit__(self, *args: object) -> None:
                return None

            def starttls(self) -> None:
                return None

            def send_message(self, msg: EmailMessage) -> None:
                captured.message = msg

        monkeypatch.setattr(smtplib, "SMTP", _OkSMTP)
        sender = SmtpPasswordResetCodeSender(
            host="smtp.example.com",
            port=587,
            from_email="no-reply@example.com",
            timeout_seconds=8.0,
        )
        await sender.send("stu@edu.cn", "908172")
        assert captured.timeout == 8.0
        assert captured.message is not None
        assert "密码重置验证码" in str(captured.message["Subject"])
        body = captured.message.get_content()
        assert "密码重置验证码" in body
        assert "908172" in body

        class _FailingSMTP:
            def __init__(self, host: str, port: int, *, timeout: float) -> None:
                del host, port, timeout

            def __enter__(self) -> _FailingSMTP:
                return self

            def __exit__(self, *args: object) -> None:
                return None

            def starttls(self) -> None:
                raise smtplib.SMTPException("tls error")

        monkeypatch.setattr(smtplib, "SMTP", _FailingSMTP)
        with pytest.raises(EmailVerificationUnavailableError):
            await sender.send("stu@edu.cn", "908172")
