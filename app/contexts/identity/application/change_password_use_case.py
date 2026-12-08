"""已登录修改密码用例。"""

from __future__ import annotations

from app.contexts.identity.application.commands import ChangePasswordCommand
from app.contexts.identity.application.ports import (
    LoginAttemptGuard,
    PasswordHasher,
    RefreshTokenStore,
)
from app.contexts.identity.domain.errors import (
    InvalidCredentialsError,
    SamePasswordError,
)
from app.contexts.identity.domain.repository import UserRepository
from app.contexts.identity.domain.user import validate_password_strength
from app.contexts.identity.domain.value_objects import PasswordHash


class ChangePasswordUseCase:
    """校验新密码与当前密码，加行锁更新哈希，随后吊销全量 Refresh 并清零登录锁定。"""

    def __init__(
        self,
        users: UserRepository,
        hasher: PasswordHasher,
        refresh_store: RefreshTokenStore,
        login_attempt_guard: LoginAttemptGuard,
    ) -> None:
        self._users = users
        self._hasher = hasher
        self._refresh_store = refresh_store
        self._login_attempt_guard = login_attempt_guard

    async def execute(self, command: ChangePasswordCommand) -> None:
        validate_password_strength(command.new_password)
        if command.new_password == command.current_password:
            raise SamePasswordError("新密码不能与当前密码相同")

        user = await self._users.get_by_id(command.user_id, for_update=True)
        if user is None:
            raise InvalidCredentialsError("用户不存在")

        password_ok = await self._hasher.verify(
            command.current_password, user.password_hash.value
        )
        if not password_ok:
            raise InvalidCredentialsError("当前密码错误")

        new_hash = await self._hasher.hash(command.new_password)
        user.change_password(PasswordHash(new_hash))
        await self._users.update_password_hash(user.id, user.password_hash)

        await self._refresh_store.revoke_all_for_user(user.id)
        if user.student_id is not None:
            await self._login_attempt_guard.clear(user.student_id.value)
        if user.staff_id is not None:
            await self._login_attempt_guard.clear(user.staff_id.value)
