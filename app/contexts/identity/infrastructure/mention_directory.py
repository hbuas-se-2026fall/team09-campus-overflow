"""展示名 → 用户 ID 只读解析（F21）：昵称精确匹配 + 默认回退展示名解析。

- 昵称（`users.nickname`）精确匹配；同名多用户视为歧义，不返回，避免误通知。
- 默认回退展示名 `学生#8位hex` / `教师#...` / `助教#...` / `管理员#...` / `用户#...`
  按 user_id 前 8 位 hex + 角色反查，同样要求唯一。
- 只投影 id/nickname/role，不读取邮箱、学工号、密码哈希。
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable
from uuid import UUID

from sqlalchemy import String, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.contexts.identity.application.ports import MentionDirectory
from app.contexts.identity.domain.user import normalize_public_nickname
from app.contexts.identity.infrastructure.models import (
    RoleModel,
    UserModel,
    UserRoleModel,
)

_FALLBACK_PATTERN = re.compile(r"^(学生|教师|助教|管理员|用户)#([0-9a-fA-F]{8})$")
_ROLE_BY_PREFIX: dict[str, str | None] = {
    "学生": "student",
    "教师": "teacher",
    "助教": "ta",
    "管理员": "admin",
    "用户": None,
}


class SqlAlchemyMentionDirectory(MentionDirectory):
    """SQLAlchemy 只读实现；空输入 0 SQL，混合批次至多 2 条 IN 查询。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def resolve_display_names(
        self, names: Iterable[str]
    ) -> dict[str, UUID]:
        cleaned = list(dict.fromkeys(n.strip() for n in names if n.strip()))
        if not cleaned:
            return {}

        result = await self._resolve_nicknames(cleaned)
        result.update(await self._resolve_fallback_names(cleaned, result))
        return result

    async def _resolve_nicknames(self, names: list[str]) -> dict[str, UUID]:
        rows = (
            await self._session.execute(
                select(UserModel.id, UserModel.nickname).where(
                    UserModel.nickname.in_(names)
                )
            )
        ).all()
        buckets: dict[str, set[UUID]] = defaultdict(set)
        for user_id, raw_nickname in rows:
            nickname = normalize_public_nickname(raw_nickname)
            if nickname is not None:
                buckets[nickname].add(user_id)
        return {
            name: next(iter(user_ids))
            for name, user_ids in buckets.items()
            if len(user_ids) == 1
        }

    async def _resolve_fallback_names(
        self, names: list[str], already_resolved: dict[str, UUID]
    ) -> dict[str, UUID]:
        parsed: list[tuple[str, str | None, str]] = []
        for name in names:
            if name in already_resolved:
                continue
            match = _FALLBACK_PATTERN.fullmatch(name)
            if match is not None:
                prefix, hex_prefix = match.groups()
                parsed.append((name, _ROLE_BY_PREFIX[prefix], hex_prefix.lower()))
        if not parsed:
            return {}

        hex_prefixes = {hex_prefix for _, _, hex_prefix in parsed}
        rows = (
            await self._session.execute(
                select(UserModel.id, RoleModel.name)
                .outerjoin(UserRoleModel, UserRoleModel.user_id == UserModel.id)
                .outerjoin(RoleModel, RoleModel.id == UserRoleModel.role_id)
                .where(
                    func.substr(cast(UserModel.id, String), 1, 8).in_(hex_prefixes)
                )
            )
        ).all()

        candidates: dict[str, dict[str | None, set[UUID]]] = defaultdict(
            lambda: defaultdict(set)
        )
        for user_id, role_name in rows:
            candidates[user_id.hex[:8]][role_name or None].add(user_id)

        resolved: dict[str, UUID] = {}
        for name, role, hex_prefix in parsed:
            by_role = candidates.get(hex_prefix, {})
            if role is None:
                user_ids = {uid for ids in by_role.values() for uid in ids}
            else:
                user_ids = by_role.get(role, set())
            if len(user_ids) == 1:
                resolved[name] = next(iter(user_ids))
        return resolved
