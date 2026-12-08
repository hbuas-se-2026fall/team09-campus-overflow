"""确认重置密码用例（匿名可用，严格单次消费验证码）。"""

from __future__ import annotations

from app.contexts.identity.application.commands import ConfirmPasswordResetCommand
from app.contexts.identity.application.ports import (
    PASSWORD_RESET_MAX_ATTEMPTS,
    LoginAttemptGuard,
    PasswordHasher,
    PasswordResetStore,
    RefreshTokenStore,
    VerificationResult,
)
from app.contexts.identity.domain.errors import InvalidVerificationCodeError
from app.contexts.identity.domain.repository import UserRepository
from app.contexts.identity.domain.user import validate_password_strength
from app.contexts.identity.domain.value_objects import (
    Email,
    PasswordHash,
    VerificationCode,
)


class ConfirmPasswordResetUseCase:
    """先校验邮箱/码格式与新密码强度，再锁行并单次消费验证码，改密后吊销全量 Refresh 并解绑锁定。"""

    def __init__(
        self,
        users: UserRepository,
        hasher: PasswordHasher,
        store: PasswordResetStore,
        refresh_store: RefreshTokenStore,
        login_attempt_guard: LoginAttemptGuard,
    ) -> None:
        self._users = users
        self._hasher = hasher
        self._store = store
        self._refresh_store = refresh_store
        self._login_attempt_guard = login_attempt_guard

    async def execute(self, command: ConfirmPasswordResetCommand) -> None:
        email = Email(command.email).value
        code = VerificationCode(command.code).value
        validate_password_strength(command.new_password)

        found = await self._users.get_by_email(email)
        if found is None:
            raise InvalidVerificationCodeError("验证码无效或已过期")

        user = await self._users.get_by_id(found.id, for_update=True)
        if user is None:
            raise InvalidVerificationCodeError("验证码无效或已过期")

        result = await self._store.verify_and_consume(
            user.id,
            code,
            max_attempts=PASSWORD_RESET_MAX_ATTEMPTS,
        )
        if result is not VerificationResult.OK:
            raise InvalidVerificationCodeError("验证码无效或已过期")

        new_hash = await self._hasher.hash(command.new_password)
        user.change_password(PasswordHash(new_hash))
        await self._users.update_password_hash(user.id, user.password_hash)

        await self._refresh_store.revoke_all_for_user(user.id)
        if user.student_id is not None:
            await self._login_attempt_guard.clear(user.student_id.value)
        if user.staff_id is not None:
            await self._login_attempt_guard.clear(user.staff_id.value)
