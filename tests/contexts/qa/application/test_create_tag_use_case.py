"""创建/确保分类标签用例测试（2.3.2）。"""

from __future__ import annotations

from uuid import uuid4

import pytest

from app.contexts.qa.application.commands import CreateTagCommand
from app.contexts.qa.application.create_tag_use_case import CreateTagUseCase
from app.contexts.qa.domain.errors import (
    TagKindConflictError,
    TagPermissionDeniedError,
)
from app.contexts.qa.domain.tag import Tag, TagKind


class FakeTagCatalogRepository:
    def __init__(self) -> None:
        self.by_key: dict[str, Tag] = {}

    async def get_or_create(self, tag: Tag) -> Tag:
        existing = self.by_key.get(tag.key)
        if existing is not None:
            return existing
        persisted = Tag(value=tag.value, id=uuid4(), kind=tag.kind)
        self.by_key[tag.key] = persisted
        return persisted

    async def list_all(self, kind: TagKind | None = None) -> list[Tag]:
        tags = list(self.by_key.values())
        return [t for t in tags if kind is None or t.kind is kind]


@pytest.mark.asyncio
async def test_teacher_can_create_course_tag() -> None:
    repo = FakeTagCatalogRepository()
    tag = await CreateTagUseCase(repo).execute(
        CreateTagCommand(name="数据结构", kind="course", actor_role="teacher")
    )
    assert tag.kind is TagKind.COURSE
    assert tag.id is not None


@pytest.mark.asyncio
async def test_student_cannot_create_course_tag() -> None:
    repo = FakeTagCatalogRepository()
    with pytest.raises(TagPermissionDeniedError):
        await CreateTagUseCase(repo).execute(
            CreateTagCommand(name="数据结构", kind="course", actor_role="student")
        )


@pytest.mark.asyncio
async def test_same_name_different_kind_conflicts() -> None:
    repo = FakeTagCatalogRepository()
    use_case = CreateTagUseCase(repo)
    await use_case.execute(
        CreateTagCommand(name="算法", kind="tech", actor_role="student")
    )
    with pytest.raises(TagKindConflictError):
        await use_case.execute(
            CreateTagCommand(name="算法", kind="custom", actor_role="student")
        )


@pytest.mark.asyncio
async def test_same_name_same_kind_is_idempotent() -> None:
    repo = FakeTagCatalogRepository()
    use_case = CreateTagUseCase(repo)
    first = await use_case.execute(
        CreateTagCommand(name="算法", kind="tech", actor_role="student")
    )
    second = await use_case.execute(
        CreateTagCommand(name="算法", kind="tech", actor_role="student")
    )
    assert first.id == second.id
