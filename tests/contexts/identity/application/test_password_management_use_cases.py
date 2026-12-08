"""已登录改密与邮箱验证码找回密码用例单元测试（纯内存 fake，不连库不连 Redis，进 CI）。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from app.contexts.identity.application.change_password_use_case import (
    ChangePasswordUseCase,
)
from app.contexts.identity.application.commands import (
    ChangePasswordCommand,
    ConfirmPasswordResetCommand,
    SendPasswordResetCommand,
)
from app.contexts.identity.application.confirm_password_reset_use_case import (
    ConfirmPasswordResetUseCase,
)
from app.contexts.identity.application.ports import VerificationResult
from app.contexts.identity.application.send_password_reset_use_case import (
    SendPasswordResetUseCase,
)
from app.contexts.identity.domain.errors import (
    EmailVerificationUnavailableError,
    InvalidCredentialsError,
    InvalidVerificationCodeError,
    SamePasswordError,
    UserNotFoundError,
    VerificationCooldownError,
    WeakPasswordError,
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
from app.shared.errors import DomainValidationError
from app.shared.sentinel import UNSET, UnsetType


def _make_user(
    *,
    email: str = "zhang@stu.edu.cn",
    student_id: str | None = "2025010101",
    staff_id: str | None = None,
    password_plain: str = "OldPass123",
    email_verified: bool = False,
) -> User:
    return User(
        id=uuid4(),
        role="teacher" if staff_id is not None else "student",
        email=Email(email),
        password_hash=PasswordHash(f"$2b$12${password_plain}"),
        student_id=StudentId(student_id) if student_id is not None else None,
        staff_id=StaffId(staff_id) if staff_id is not None else None,
        created_at=datetime.now(UTC),
        email_verified=email_verified,
    )


class FakeUserRepo:
    def __init__(self, users: list[User] | None = None) -> None:
        self.users: dict[UUID, User] = {u.id: u for u in (users or [])}
        self.last_for_update: bool | None = None
        self.updated_hashes: list[tuple[UUID, PasswordHash]] = []

    async def get_by_email(self, email: str) -> User | None:
        return next((u for u in self.users.values() if u.email.value == email), None)

    async def get_by_student_id(self, student_id: str) -> User | None:
        return next(
            (
                u
                for u in self.users.values()
                if u.student_id is not None and u.student_id.value == student_id
            ),
            None,
        )

    async def get_by_staff_id(self, staff_id: str) -> User | None:
        return next(
            (
                u
                for u in self.users.values()
                if u.staff_id is not None and u.staff_id.value == staff_id
            ),
            None,
        )

    async def get_by_id(
        self, user_id: UUID, *, for_update: bool = False
    ) -> User | None:
        self.last_for_update = for_update
        return self.users.get(user_id)

    async def add(self, user: User) -> None:
        self.users[user.id] = user

    async def update_profile(
        self,
        user_id: UUID,
        *,
        nickname: Nickname | None | UnsetType = UNSET,
        college: College | None | UnsetType = UNSET,
        class_name: ClassName | None | UnsetType = UNSET,
    ) -> User | None:
        return self.users.get(user_id)

    async def mark_email_verified(self, user_id: UUID) -> None:
        if user_id in self.users:
            self.users[user_id].mark_email_verified()

    async def update_password_hash(
        self, user_id: UUID, password_hash: PasswordHash
    ) -> None:
        self.updated_hashes.append((user_id, password_hash))
        if user_id in self.users:
            self.users[user_id].change_password(password_hash)

    async def list_paginated(
        self,
        *,
        page: int,
        page_size: int,
        role: Role | None = None,
    ) -> tuple[list[User], int]:
        items = [u for u in self.users.values() if role is None or u.role == role]
        return items, len(items)

    async def update_role(self, user_id: UUID, new_role: Role) -> User:
        user = self.users.get(user_id)
        if user is None:
            raise UserNotFoundError("用户不存在")
        user.change_role(new_role)
        return user


class FakePasswordHasher:
    async def hash(self, plain: str) -> str:
        return f"$2b$12${plain}"

    async def verify(self, plain: str, hashed: str) -> bool:
        return hashed == f"$2b$12${plain}"


class FakeRefreshStore:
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


class FakeLoginAttemptGuard:
    def __init__(self) -> None:
        self.locked_identifiers: set[str] = set()
        self.cleared: list[str] = []

    async def check_locked(self, identifier: str) -> bool:
        return identifier in self.locked_identifiers

    async def record_failure(self, identifier: str) -> None:
        self.locked_identifiers.add(identifier)

    async def clear(self, identifier: str) -> None:
        self.cleared.append(identifier)
        self.locked_identifiers.discard(identifier)


class FakePasswordResetStore:
    def __init__(self) -> None:
        self.codes: dict[UUID, str] = {}
        self.attempts: dict[UUID, int] = {}
        self.tokens: dict[UUID, str] = {}
        self.rolled_back: list[tuple[UUID, str]] = []
        self.in_cooldown: set[UUID] = set()
        self.verify_calls = 0

    async def prepare_send(
        self,
        user_id: UUID,
        code: str,
        *,
        cooldown_seconds: int,
        code_ttl_seconds: int,
    ) -> str:
        del cooldown_seconds, code_ttl_seconds
        if user_id in self.in_cooldown:
            raise VerificationCooldownError("发送过于频繁，请 60 秒后再试")
        token = f"tok-{len(self.tokens) + 1}"
        self.in_cooldown.add(user_id)
        self.codes[user_id] = code
        self.attempts[user_id] = 0
        self.tokens[user_id] = token
        return token

    async def rollback_send(self, user_id: UUID, send_token: str) -> None:
        self.rolled_back.append((user_id, send_token))
        if self.tokens.get(user_id) == send_token:
            self.in_cooldown.discard(user_id)
            self.tokens.pop(user_id, None)
            self.codes.pop(user_id, None)
            self.attempts.pop(user_id, None)

    async def verify_and_consume(
        self,
        user_id: UUID,
        code: str,
        *,
        max_attempts: int,
    ) -> VerificationResult:
        self.verify_calls += 1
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


class FakeResetSender:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.sent: list[tuple[str, str]] = []

    async def send(self, email: str, code: str) -> None:
        if self.fail:
            raise EmailVerificationUnavailableError("邮件发送失败，请稍后重试")
        self.sent.append((email, code))


class TestChangePasswordUseCase:
    async def test_change_password_success_revokes_all_refresh_and_clears_lockout(
        self,
    ) -> None:
        user = _make_user(student_id="2025010101", password_plain="OldPass123")
        other = _make_user(
            email="other@stu.edu.cn", student_id="2025010102", password_plain="OtherPass1"
        )
        repo = FakeUserRepo([user, other])
        refresh = FakeRefreshStore()
        jti1, jti2, other_jti = uuid4(), uuid4(), uuid4()
        refresh.tokens[jti1] = user.id
        refresh.tokens[jti2] = user.id
        refresh.tokens[other_jti] = other.id
        guard = FakeLoginAttemptGuard()
        guard.locked_identifiers.add("2025010101")

        uc = ChangePasswordUseCase(repo, FakePasswordHasher(), refresh, guard)
        await uc.execute(
            ChangePasswordCommand(
                user_id=user.id,
                current_password="OldPass123",
                new_password="NewPass456",
            )
        )

        assert repo.last_for_update is True
        assert user.password_hash == PasswordHash("$2b$12$NewPass456")
        assert len(repo.updated_hashes) == 1
        assert refresh.revoked_users == [user.id]
        assert jti1 not in refresh.tokens and jti2 not in refresh.tokens
        assert other_jti in refresh.tokens
        assert guard.cleared == ["2025010101"]
        assert not await guard.check_locked("2025010101")

    async def test_change_password_teacher_clears_staff_id_lockout(self) -> None:
        teacher = _make_user(
            email="li@edu.cn",
            student_id=None,
            staff_id="T10086",
            password_plain="OldPass123",
        )
        repo = FakeUserRepo([teacher])
        refresh = FakeRefreshStore()
        guard = FakeLoginAttemptGuard()
        guard.locked_identifiers.add("T10086")

        await ChangePasswordUseCase(repo, FakePasswordHasher(), refresh, guard).execute(
            ChangePasswordCommand(
                user_id=teacher.id,
                current_password="OldPass123",
                new_password="NewPass456",
            )
        )
        assert guard.cleared == ["T10086"]
        assert not await guard.check_locked("T10086")

    async def test_change_password_rejects_wrong_current_password(self) -> None:
        user = _make_user(password_plain="OldPass123")
        repo = FakeUserRepo([user])
        refresh = FakeRefreshStore()
        jti = uuid4()
        refresh.tokens[jti] = user.id
        guard = FakeLoginAttemptGuard()

        with pytest.raises(InvalidCredentialsError, match="当前密码错误"):
            await ChangePasswordUseCase(repo, FakePasswordHasher(), refresh, guard).execute(
                ChangePasswordCommand(
                    user_id=user.id,
                    current_password="WrongPass1",
                    new_password="NewPass456",
                )
            )
        assert repo.updated_hashes == []
        assert jti in refresh.tokens
        assert guard.cleared == []

    async def test_change_password_rejects_missing_user(self) -> None:
        repo = FakeUserRepo([])
        with pytest.raises(InvalidCredentialsError):
            await ChangePasswordUseCase(
                repo, FakePasswordHasher(), FakeRefreshStore(), FakeLoginAttemptGuard()
            ).execute(
                ChangePasswordCommand(
                    user_id=uuid4(),
                    current_password="OldPass123",
                    new_password="NewPass456",
                )
            )

    async def test_change_password_rejects_weak_password(self) -> None:
        user = _make_user(password_plain="OldPass123")
        repo = FakeUserRepo([user])
        with pytest.raises(WeakPasswordError):
            await ChangePasswordUseCase(
                repo, FakePasswordHasher(), FakeRefreshStore(), FakeLoginAttemptGuard()
            ).execute(
                ChangePasswordCommand(
                    user_id=user.id,
                    current_password="OldPass123",
                    new_password="short1",
                )
            )
        assert repo.last_for_update is None

    async def test_change_password_rejects_same_password(self) -> None:
        user = _make_user(password_plain="OldPass123")
        repo = FakeUserRepo([user])
        with pytest.raises(SamePasswordError):
            await ChangePasswordUseCase(
                repo, FakePasswordHasher(), FakeRefreshStore(), FakeLoginAttemptGuard()
            ).execute(
                ChangePasswordCommand(
                    user_id=user.id,
                    current_password="OldPass123",
                    new_password="OldPass123",
                )
            )
        assert repo.last_for_update is None


class TestSendPasswordResetUseCase:
    async def test_send_reset_silent_noop_when_email_not_found(self) -> None:
        store = FakePasswordResetStore()
        sender = FakeResetSender()
        uc = SendPasswordResetUseCase(FakeUserRepo([]), store, sender)

        await uc.execute(SendPasswordResetCommand(email="missing@stu.edu.cn"))
        assert sender.sent == []
        assert store.codes == {}

    async def test_send_reset_allows_unverified_email_and_enforces_cooldown(self) -> None:
        user = _make_user(email="unverified@stu.edu.cn", email_verified=False)
        store = FakePasswordResetStore()
        sender = FakeResetSender()
        uc = SendPasswordResetUseCase(FakeUserRepo([user]), store, sender)

        await uc.execute(SendPasswordResetCommand(email="unverified@stu.edu.cn"))
        assert len(sender.sent) == 1
        sent_email, code = sender.sent[0]
        assert sent_email == "unverified@stu.edu.cn"
        assert len(code) == 6 and code.isdigit()

        with pytest.raises(VerificationCooldownError):
            await uc.execute(SendPasswordResetCommand(email="unverified@stu.edu.cn"))

    async def test_send_reset_rejects_invalid_email_format(self) -> None:
        uc = SendPasswordResetUseCase(
            FakeUserRepo([]), FakePasswordResetStore(), FakeResetSender()
        )
        with pytest.raises(DomainValidationError, match="邮箱"):
            await uc.execute(SendPasswordResetCommand(email="not-an-email"))

    async def test_send_reset_rolls_back_on_sender_failure_503(self) -> None:
        user = _make_user(email="zhang@stu.edu.cn")
        store = FakePasswordResetStore()
        sender = FakeResetSender(fail=True)
        uc = SendPasswordResetUseCase(FakeUserRepo([user]), store, sender)

        with pytest.raises(EmailVerificationUnavailableError):
            await uc.execute(SendPasswordResetCommand(email="zhang@stu.edu.cn"))

        assert len(store.rolled_back) == 1
        assert user.id not in store.codes
        assert user.id not in store.in_cooldown


class TestConfirmPasswordResetUseCase:
    async def test_confirm_reset_success_single_use_revokes_refresh_and_clears_lockout(
        self,
    ) -> None:
        user = _make_user(
            email="zhang@stu.edu.cn",
            student_id="2025010101",
            password_plain="OldPass123",
        )
        repo = FakeUserRepo([user])
        store = FakePasswordResetStore()
        store.codes[user.id] = "123456"
        refresh = FakeRefreshStore()
        jti = uuid4()
        refresh.tokens[jti] = user.id
        guard = FakeLoginAttemptGuard()
        guard.locked_identifiers.add("2025010101")

        uc = ConfirmPasswordResetUseCase(
            repo, FakePasswordHasher(), store, refresh, guard
        )
        await uc.execute(
            ConfirmPasswordResetCommand(
                email="zhang@stu.edu.cn",
                code="123456",
                new_password="ResetPass99",
            )
        )

        assert repo.last_for_update is True
        assert user.password_hash == PasswordHash("$2b$12$ResetPass99")
        assert jti not in refresh.tokens
        assert refresh.revoked_users == [user.id]
        assert guard.cleared == ["2025010101"]
        assert not await guard.check_locked("2025010101")

        # 严格单次消费：同一验证码二次重放必败 400
        with pytest.raises(InvalidVerificationCodeError, match="验证码无效或已过期"):
            await uc.execute(
                ConfirmPasswordResetCommand(
                    email="zhang@stu.edu.cn",
                    code="123456",
                    new_password="AnotherPass88",
                )
            )

    async def test_confirm_reset_weak_password_does_not_consume_valid_code(self) -> None:
        user = _make_user(email="zhang@stu.edu.cn")
        repo = FakeUserRepo([user])
        store = FakePasswordResetStore()
        store.codes[user.id] = "654321"
        uc = ConfirmPasswordResetUseCase(
            repo, FakePasswordHasher(), store, FakeRefreshStore(), FakeLoginAttemptGuard()
        )

        with pytest.raises(WeakPasswordError):
            await uc.execute(
                ConfirmPasswordResetCommand(
                    email="zhang@stu.edu.cn",
                    code="654321",
                    new_password="weak",
                )
            )
        assert store.verify_calls == 0
        assert store.codes[user.id] == "654321"

        # 改用合规新密码后，原验证码仍可正常完成重置
        await uc.execute(
            ConfirmPasswordResetCommand(
                email="zhang@stu.edu.cn",
                code="654321",
                new_password="StrongPass88",
            )
        )
        assert user.password_hash == PasswordHash("$2b$12$StrongPass88")

    async def test_confirm_reset_missing_user_indistinguishable_from_bad_code(self) -> None:
        existing = _make_user(email="real@stu.edu.cn")
        store = FakePasswordResetStore()
        store.codes[existing.id] = "123456"
        uc = ConfirmPasswordResetUseCase(
            FakeUserRepo([existing]),
            FakePasswordHasher(),
            store,
            FakeRefreshStore(),
            FakeLoginAttemptGuard(),
        )

        with pytest.raises(InvalidVerificationCodeError) as exc_missing:
            await uc.execute(
                ConfirmPasswordResetCommand(
                    email="missing@stu.edu.cn",
                    code="123456",
                    new_password="StrongPass88",
                )
            )
        with pytest.raises(InvalidVerificationCodeError) as exc_wrong:
            await uc.execute(
                ConfirmPasswordResetCommand(
                    email="real@stu.edu.cn",
                    code="000000",
                    new_password="StrongPass88",
                )
            )
        assert str(exc_missing.value) == str(exc_wrong.value)

    async def test_confirm_reset_voids_code_after_five_wrong_attempts(self) -> None:
        user = _make_user(email="zhang@stu.edu.cn")
        store = FakePasswordResetStore()
        store.codes[user.id] = "246810"
        uc = ConfirmPasswordResetUseCase(
            FakeUserRepo([user]),
            FakePasswordHasher(),
            store,
            FakeRefreshStore(),
            FakeLoginAttemptGuard(),
        )

        for _ in range(5):
            with pytest.raises(InvalidVerificationCodeError):
                await uc.execute(
                    ConfirmPasswordResetCommand(
                        email="zhang@stu.edu.cn",
                        code="000000",
                        new_password="StrongPass88",
                    )
                )

        assert user.id not in store.codes
        # 第 5 次错码已作废，之后提交正确码也必须拒绝
        with pytest.raises(InvalidVerificationCodeError):
            await uc.execute(
                ConfirmPasswordResetCommand(
                    email="zhang@stu.edu.cn",
                    code="246810",
                    new_password="StrongPass88",
                )
            )
