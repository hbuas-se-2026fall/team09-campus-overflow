"""标签分类值对象测试（2.3.2）。"""

from __future__ import annotations

import pytest

from app.contexts.qa.domain.tag import Tag, TagKind
from app.shared.errors import DomainValidationError


def test_tag_defaults_to_custom_kind() -> None:
    tag = Tag("数据库")
    assert tag.kind is TagKind.CUSTOM
    assert tag.key == "数据库"


def test_tag_accepts_explicit_kind_and_normalizes_string() -> None:
    assert Tag("数据结构", kind=TagKind.COURSE).kind is TagKind.COURSE
    assert Tag("Java", kind="tech").kind is TagKind.TECH


def test_tag_rejects_unknown_kind() -> None:
    with pytest.raises(DomainValidationError, match="course / tech / custom"):
        Tag("数据库", kind="unknown")
