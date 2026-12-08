"""发送密码重置验证码用例（匿名可用，防邮箱枚举）。"""

from __future__ import annotations

import secrets

from app.contexts.identity.application.commands import SendPasswordResetCommand
from app.contexts.identity.application.ports import (
    PASSWORD_RESET_CODE_TTL_SECONDS,
    PASSWORD_RESET_COOLDOWN_SECONDS,
    PasswordResetCodeSender,
    PasswordResetStore,
)
from app.contexts.identity.domain.repository import UserRepository
from app.contexts.identity.domain.value_objects import Email


class SendPasswordResetUseCase:
    """校验邮箱格式后查用户；不存在静默返回（防枚举）；存在则生成 6 位码并发送。"""

    def __init__(
        self,
        users: UserRepository,
        store: PasswordResetStore,
        sender: PasswordResetCodeSender,
    ) -> None:
        self._users = users
        self._store = store
        self._sender = sender

    async def execute(self, command: SendPasswordResetCommand) -> None:
        email = Email(command.email).value
        user = await self._users.get_by_email(email)
        if user is None:
            return

        code = f"{secrets.randbelow(1_000_000):06d}"
        send_token = await self._store.prepare_send(
            user.id,
            code,
            cooldown_seconds=PASSWORD_RESET_COOLDOWN_SECONDS,
            code_ttl_seconds=PASSWORD_RESET_CODE_TTL_SECONDS,
        )
        try:
            await self._sender.send(user.email.value, code)
        except Exception:
            await self._store.rollback_send(user.id, send_token)
            raise
