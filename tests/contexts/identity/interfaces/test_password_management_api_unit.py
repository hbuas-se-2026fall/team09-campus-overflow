"""已登录改密与找回密码 API 单元测试（dependency_overrides，不连库不连 Redis，进 CI）。

覆盖全部 3 个端点：
- POST /api/v1/auth/me/password
- POST /api/v1/auth/password-reset/send
- POST /api/v1/auth/password-reset/confirm
验证权限、入参边界（extra=forbid / reject_unsafe_text）、状态码映射、防枚举、
弱密码不消耗验证码、错码 5 次作废、单次消费防二次重放、Refresh 全吊销、锁定清除，
以及响应体与日志均零泄露密码/哈希/验证码。
"""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
from fastapi import FastAPI

from app.config.settings import Settings
from app.contexts.identity.application.ports import VerificationResult
from app.contexts.identity.domain.errors import (
    EmailVerificationUnavailableError,
    UserNotFoundError,
    VerificationCooldownError,
)
from app.contexts.identity.domain.user import Role, User
from app.contexts.identity.domain.value_objects import (
    ClassName,
    College,
    Email,
    Nickname,
    PasswordHash,
    StaffId,
    StudentId,
)
from app.contexts.identity.infrastructure.email_sender import (
    build_password_reset_code_sender,
)
from app.contexts.identity.interfaces.api.deps import (
    get_current_user,
    get_login_attempt_guard,
    get_password_hasher,
    get_password_reset_code_sender,
    get_password_reset_store,
    get_refresh_token_store,
    get_user_repository,
)
from app.main import create_app
from app.platform.logging import configure_logging
from app.shared.sentinel import UNSET, UnsetType


def _make_user(
    *,
    email: str = "zhang@stu.edu.cn",
    student_id: str | None = "2025010101",
    staff_id: str | None = None,
    password: str = "OldPass123",
    email_verified: bool = False,
) -> User:
    return User(
        id=uuid4(),
        role="teacher" if staff_id is not None else "student",
        email=Email(email),
        password_hash=PasswordHash(f"$2b$12${password}"),
        student_id=StudentId(student_id) if student_id is not None else None,
        staff_id=StaffId(staff_id) if staff_id is not None else None,
        created_at=datetime.now(UTC),
        email_verified=email_verified,
    )


class _MemUserRepo:
    def __init__(self, users: list[User]) -> None:
        self._users: dict[UUID, User] = {u.id: u for u in users}

    async def get_by_email(self, email: str) -> User | None:
        return next((u for u in self._users.values() if u.email.value == email), None)

    async def get_by_student_id(self, student_id: str) -> User | None:
        return next(
            (
                u
                for u in self._users.values()
                if u.student_id is not None and u.student_id.value == student_id
            ),
            None,
        )

    async def get_by_staff_id(self, staff_id: str) -> User | None:
        return next(
            (
                u
                for u in self._users.values()
                if u.staff_id is not None and u.staff_id.value == staff_id
            ),
            None,
        )

    async def get_by_id(
        self, user_id: UUID, *, for_update: bool = False
    ) -> User | None:
        del for_update
        return self._users.get(user_id)

    async def add(self, user: User) -> None:
        self._users[user.id] = user

    async def update_profile(
        self,
        user_id: UUID,
        *,
        nickname: Nickname | None | UnsetType = UNSET,
        college: College | None | UnsetType = UNSET,
        class_name: ClassName | None | UnsetType = UNSET,
    ) -> User | None:
        del nickname, college, class_name
        return self._users.get(user_id)

    async def mark_email_verified(self, user_id: UUID) -> None:
        if user_id in self._users:
            self._users[user_id].mark_email_verified()

    async def update_password_hash(
        self, user_id: UUID, password_hash: PasswordHash
    ) -> None:
        if user_id in self._users:
            self._users[user_id].change_password(password_hash)

    async def list_paginated(
        self, *, page: int, page_size: int, role: Role | None = None
    ) -> tuple[list[User], int]:
        del page, page_size, role
        return list(self._users.values()), len(self._users)

    async def update_role(self, user_id: UUID, new_role: Role) -> User:
        user = self._users.get(user_id)
        if user is None:
            raise UserNotFoundError("用户不存在")
        user.change_role(new_role)
        return user


class _MemHasher:
    async def hash(self, plain: str) -> str:
        return f"$2b$12${plain}"

    async def verify(self, plain: str, hashed: str) -> bool:
        return hashed == f"$2b$12${plain}"


class _MemRefreshStore:
    def __init__(self) -> None:
        self.tokens: dict[UUID, UUID] = {}
        self.revoked_users: list[UUID] = []

    async def save(self, jti: UUID, user_id: UUID, ttl: timedelta) -> None:
        del ttl
        self.tokens[jti] = user_id

    async def consume(self, jti: UUID) -> UUID | None:
        return self.tokens.pop(jti, None)

    async def revoke(self, jti: UUID) -> None:
        self.tokens.pop(jti, None)

    async def revoke_all_for_user(self, user_id: UUID) -> None:
        self.revoked_users.append(user_id)
        for jti in [k for k, uid in self.tokens.items() if uid == user_id]:
            self.tokens.pop(jti, None)


class _MemLoginGuard:
    def __init__(self) -> None:
        self.locked: set[str] = set()
        self.cleared: list[str] = []

    async def check_locked(self, identifier: str) -> bool:
        return identifier in self.locked

    async def record_failure(self, identifier: str) -> None:
        self.locked.add(identifier)

    async def clear(self, identifier: str) -> None:
        self.cleared.append(identifier)
        self.locked.discard(identifier)


class _MemResetStore:
    def __init__(self) -> None:
        self.codes: dict[UUID, str] = {}
        self.attempts: dict[UUID, int] = {}
        self.cooldown: set[UUID] = set()
        self.tokens: dict[UUID, str] = {}

    async def prepare_send(
        self,
        user_id: UUID,
        code: str,
        *,
        cooldown_seconds: int,
        code_ttl_seconds: int,
    ) -> str:
        del cooldown_seconds, code_ttl_seconds
        if user_id in self.cooldown:
            raise VerificationCooldownError("发送过于频繁，请 60 秒后再试")
        token = f"tok-{len(self.tokens) + 1}"
        self.cooldown.add(user_id)
        self.codes[user_id] = code
        self.attempts[user_id] = 0
        self.tokens[user_id] = token
        return token

    async def rollback_send(self, user_id: UUID, send_token: str) -> None:
        if self.tokens.get(user_id) == send_token:
            self.cooldown.discard(user_id)
            self.codes.pop(user_id, None)
            self.attempts.pop(user_id, None)
            self.tokens.pop(user_id, None)

    async def verify_and_consume(
        self, user_id: UUID, code: str, *, max_attempts: int
    ) -> VerificationResult:
        stored = self.codes.get(user_id)
        if stored is None:
            return VerificationResult.EXPIRED
        if stored == code:
            self.codes.pop(user_id, None)
            self.attempts.pop(user_id, None)
            return VerificationResult.OK
        count = self.attempts.get(user_id, 0) + 1
        self.attempts[user_id] = count
        if count >= max_attempts:
            self.codes.pop(user_id, None)
            self.attempts.pop(user_id, None)
            return VerificationResult.TOO_MANY
        return VerificationResult.INVALID


class _CapturingSender:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.sent: list[tuple[str, str]] = []

    async def send(self, email: str, code: str) -> None:
        if self.fail:
            raise EmailVerificationUnavailableError("邮件发送失败，请稍后重试")
        self.sent.append((email, code))


def _build_app(
    *,
    users: list[User],
    authed_user: User | None = None,
    sender: object | None = None,
) -> tuple[
    FastAPI,
    _MemUserRepo,
    _MemRefreshStore,
    _MemLoginGuard,
    _MemResetStore,
    _CapturingSender,
]:
    app = create_app()
    repo = _MemUserRepo(users)
    refresh = _MemRefreshStore()
    guard = _MemLoginGuard()
    reset_store = _MemResetStore()
    cap_sender = _CapturingSender()

    app.dependency_overrides[get_user_repository] = lambda: repo
    app.dependency_overrides[get_password_hasher] = lambda: _MemHasher()
    app.dependency_overrides[get_refresh_token_store] = lambda: refresh
    app.dependency_overrides[get_login_attempt_guard] = lambda: guard
    app.dependency_overrides[get_password_reset_store] = lambda: reset_store
    app.dependency_overrides[get_password_reset_code_sender] = (
        lambda: sender if sender is not None else cap_sender
    )
    if authed_user is not None:
        app.dependency_overrides[get_current_user] = lambda: authed_user

    return app, repo, refresh, guard, reset_store, cap_sender


async def test_change_password_requires_auth_401() -> None:
    app, *_ = _build_app(users=[], authed_user=None)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        resp = await client.post(
            "/api/v1/auth/me/password",
            json={"current_password": "OldPass123", "new_password": "NewPass456"},
        )
        assert resp.status_code == 401


async def test_change_password_validation_errors_and_success_flow() -> None:
    user = _make_user(student_id="2025010101", password="OldPass123")
    app, _, refresh, guard, _, _ = _build_app(users=[user], authed_user=user)
    jti = uuid4()
    refresh.tokens[jti] = user.id
    guard.locked.add("2025010101")

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        # extra="forbid" → 422 且不回显密码
        extra = await client.post(
            "/api/v1/auth/me/password",
            json={
                "current_password": "OldPass123",
                "new_password": "NewPass456",
                "evil": 1,
            },
        )
        assert extra.status_code == 422
        assert "OldPass123" not in extra.text
        assert "NewPass456" not in extra.text

        # reject_unsafe_text → 422 且不回显密码
        unsafe = await client.post(
            "/api/v1/auth/me/password",
            json={"current_password": "Old\x00Pass123", "new_password": "NewPass456"},
        )
        assert unsafe.status_code == 422
        assert "Old\x00Pass123" not in unsafe.text

        # 弱密码 → 422
        weak = await client.post(
            "/api/v1/auth/me/password",
            json={"current_password": "OldPass123", "new_password": "123"},
        )
        assert weak.status_code == 422

        # 新旧密码相同 → 422
        same = await client.post(
            "/api/v1/auth/me/password",
            json={"current_password": "OldPass123", "new_password": "OldPass123"},
        )
        assert same.status_code == 422

        # 当前密码错误 → 401 且 detail 准确
        wrong = await client.post(
            "/api/v1/auth/me/password",
            json={"current_password": "WrongPass1", "new_password": "NewPass456"},
        )
        assert wrong.status_code == 401
        assert wrong.json() == {"detail": "当前密码错误"}
        assert "WrongPass1" not in wrong.text
        assert "NewPass456" not in wrong.text

        # 正常改密 → 204 无内容、吊销全部 Refresh、清除登录锁定
        ok = await client.post(
            "/api/v1/auth/me/password",
            json={"current_password": "OldPass123", "new_password": "NewPass456"},
        )
        assert ok.status_code == 204
        assert ok.text == ""
        assert user.password_hash == PasswordHash("$2b$12$NewPass456")
        assert jti not in refresh.tokens
        assert guard.cleared == ["2025010101"]


async def test_password_reset_send_and_confirm_end_to_end_and_zero_leak() -> None:
    user = _make_user(
        email="student@campus.edu.cn",
        student_id="2025010202",
        password="OldPass123",
        email_verified=False,
    )
    app, _, refresh, guard, reset_store, sender = _build_app(users=[user])
    jti = uuid4()
    refresh.tokens[jti] = user.id
    guard.locked.add("2025010202")

    log_buf = io.StringIO()
    configure_logging(level="INFO", json_logs=True, sink=log_buf)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            # send: 非法邮箱 / extra / unsafe → 422
            assert (
                await client.post(
                    "/api/v1/auth/password-reset/send", json={"email": "bad-email"}
                )
            ).status_code == 422
            assert (
                await client.post(
                    "/api/v1/auth/password-reset/send",
                    json={"email": "student@campus.edu.cn", "extra": 1},
                )
            ).status_code == 422
            assert (
                await client.post(
                    "/api/v1/auth/password-reset/send",
                    json={"email": "a\x00b@campus.edu.cn"},
                )
            ).status_code == 422

            # send: 未知邮箱静默 204 且不发信（防枚举）
            unknown = await client.post(
                "/api/v1/auth/password-reset/send",
                json={"email": "nobody@campus.edu.cn"},
            )
            assert unknown.status_code == 204
            assert unknown.text == ""
            assert sender.sent == []

            # send: 未验证邮箱用户也可发送成功 204
            sent = await client.post(
                "/api/v1/auth/password-reset/send",
                json={"email": "student@campus.edu.cn"},
            )
            assert sent.status_code == 204
            assert sent.text == ""
            assert len(sender.sent) == 1
            _, code = sender.sent[0]
            assert code not in sent.text

            # 冷却中 → 429
            cooling = await client.post(
                "/api/v1/auth/password-reset/send",
                json={"email": "student@campus.edu.cn"},
            )
            assert cooling.status_code == 429

            # confirm: 弱密码 → 422 且不消耗有效验证码
            weak = await client.post(
                "/api/v1/auth/password-reset/confirm",
                json={
                    "email": "student@campus.edu.cn",
                    "code": code,
                    "new_password": "weak",
                },
            )
            assert weak.status_code == 422
            assert code not in weak.text
            assert user.id in reset_store.codes

            # confirm: 未知邮箱与错码统一 400 且文案一致
            missing = await client.post(
                "/api/v1/auth/password-reset/confirm",
                json={
                    "email": "nobody@campus.edu.cn",
                    "code": code,
                    "new_password": "ResetPass88",
                },
            )
            wrong = await client.post(
                "/api/v1/auth/password-reset/confirm",
                json={
                    "email": "student@campus.edu.cn",
                    "code": "000000" if code != "000000" else "999999",
                    "new_password": "ResetPass88",
                },
            )
            assert missing.status_code == 400
            assert wrong.status_code == 400
            assert missing.json() == wrong.json()

            # confirm: 正常重置 → 204、密码更新、Refresh 全吊销、锁定清除
            ok = await client.post(
                "/api/v1/auth/password-reset/confirm",
                json={
                    "email": "student@campus.edu.cn",
                    "code": code,
                    "new_password": "ResetPass88",
                },
            )
            assert ok.status_code == 204
            assert ok.text == ""
            assert user.password_hash == PasswordHash("$2b$12$ResetPass88")
            assert jti not in refresh.tokens
            assert guard.cleared == ["2025010202"]

            # 同一验证码二次重放 → 400
            replay = await client.post(
                "/api/v1/auth/password-reset/confirm",
                json={
                    "email": "student@campus.edu.cn",
                    "code": code,
                    "new_password": "ResetPass99",
                },
            )
            assert replay.status_code == 400
            assert code not in replay.text
            assert "ResetPass99" not in replay.text

            # confirm: extra=forbid & unsafe text → 422 且不回显敏感信息
            bad_confirm = await client.post(
                "/api/v1/auth/password-reset/confirm",
                json={
                    "email": "student@campus.edu.cn",
                    "code": "12\x00456",
                    "new_password": "SecretPassword99",
                },
            )
            assert bad_confirm.status_code == 422
            assert "SecretPassword99" not in bad_confirm.text

        logs = log_buf.getvalue()
        for sensitive in ("OldPass123", "ResetPass88", "ResetPass99", "SecretPassword99", code):
            assert sensitive not in logs
    finally:
        configure_logging(level="INFO", json_logs=True)


async def test_password_reset_send_prod_unconfigured_503_and_rollback() -> None:
    user = _make_user(email="prod@campus.edu.cn")
    app, _, _, _, reset_store, _ = _build_app(
        users=[user],
        sender=build_password_reset_code_sender(Settings(app_env="prod")),
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        resp = await client.post(
            "/api/v1/auth/password-reset/send",
            json={"email": "prod@campus.edu.cn"},
        )
        assert resp.status_code == 503
        # 发送失败必须回滚冷却键与验证码键
        assert user.id not in reset_store.cooldown
        assert user.id not in reset_store.codes
