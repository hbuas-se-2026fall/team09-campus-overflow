"""创建/确保标签目录项（2.3.2：课程/技术/自定义三分类）。"""

from __future__ import annotations

from app.contexts.qa.application.commands import CreateTagCommand
from app.contexts.qa.domain.errors import (
    TagKindConflictError,
    TagPermissionDeniedError,
)
from app.contexts.qa.domain.repository import TagCatalogRepository
from app.contexts.qa.domain.tag import Tag, TagKind

_COURSE_TAG_ROLES = frozenset({"teacher", "ta", "admin"})


class CreateTagUseCase:
    """确保标签存在且分类一致；同名不同类 → 409，非教职建课程标签 → 403。"""

    def __init__(self, tag_repository: TagCatalogRepository) -> None:
        self._tag_repository = tag_repository

    async def execute(self, command: CreateTagCommand) -> Tag:
        tag = Tag(value=command.name, kind=TagKind(command.kind))
        if tag.kind is TagKind.COURSE and command.actor_role not in _COURSE_TAG_ROLES:
            raise TagPermissionDeniedError("仅教师/助教/管理员可创建课程标签")
        persisted = await self._tag_repository.get_or_create(tag)
        if persisted.kind is not tag.kind:
            raise TagKindConflictError("同名标签已存在且分类不同")
        return persisted
