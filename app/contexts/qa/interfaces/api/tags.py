"""标签路由：目录浏览（访客可用）与分类标签创建（登录用户）。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.contexts.identity.interfaces.api.deps import CurrentUser
from app.contexts.qa.application.commands import CreateTagCommand
from app.contexts.qa.application.create_tag_use_case import CreateTagUseCase
from app.contexts.qa.application.list_tags_use_case import ListTagsUseCase
from app.contexts.qa.domain.tag import TagKind
from app.contexts.qa.interfaces.api.deps import TagCatalogRepo
from app.contexts.qa.interfaces.api.schemas import (
    CreateTagRequest,
    TagItem,
    TagListResponse,
)

tags_router = APIRouter(prefix="/api/v1/tags", tags=["tags"])


@tags_router.get(
    "",
    response_model=TagListResponse,
    summary="标签目录（访客可用，US-T01；码点序、同名唯一，可按分类过滤）",
)
async def list_tags(
    tag_catalog: TagCatalogRepo,
    kind: Annotated[
        TagKind | None, Query(description="course / tech / custom；缺省返回全部")
    ] = None,
) -> TagListResponse:
    tags = await ListTagsUseCase(tag_catalog).execute(kind)
    return TagListResponse(
        tags=[t.value for t in tags],
        items=[
            TagItem(id=t.id, name=t.value, kind=t.kind)
            for t in tags
            if t.id is not None
        ],
    )


@tags_router.post(
    "",
    response_model=TagItem,
    summary="创建/确保分类标签（登录用户；course 仅教师/助教/管理员）",
)
async def create_tag(
    payload: CreateTagRequest,
    user: CurrentUser,
    tag_catalog: TagCatalogRepo,
) -> TagItem:
    tag = await CreateTagUseCase(tag_catalog).execute(
        CreateTagCommand(
            name=payload.name,
            kind=payload.kind.value,
            actor_role=user.role,
        )
    )
    assert tag.id is not None
    return TagItem(id=tag.id, name=tag.value, kind=tag.kind)
