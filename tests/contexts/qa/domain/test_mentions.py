"""@提及解析纯函数测试（F21）。"""

from __future__ import annotations

from app.contexts.qa.domain.mentions import extract_mention_names


def test_extracts_chinese_and_ascii_display_names() -> None:
    assert extract_mention_names("请 @张三 和 @Alice 看一下") == ("张三", "Alice")


def test_mention_without_leading_space_after_chinese_text() -> None:
    assert extract_mention_names("这题请@王五，回答一下") == ("王五",)


def test_ignores_email_addresses() -> None:
    assert extract_mention_names("联系 a@b.com 或 foo_bar@example.com") == ()


def test_strips_trailing_punctuation() -> None:
    assert extract_mention_names("请问 @李四，这个怎么解？") == ("李四",)
    assert extract_mention_names("cc @学生#a1b2c3d4.") == ("学生#a1b2c3d4",)


def test_deduplicates_case_insensitively_across_fields() -> None:
    assert extract_mention_names("@Alice 请看", "@alice 补充") == ("Alice",)


def test_caps_at_ten_unique_mentions() -> None:
    text = " ".join(f"@用户{i}" for i in range(12))
    assert extract_mention_names(text) == tuple(f"用户{i}" for i in range(10))


def test_empty_and_blank_text_returns_empty() -> None:
    assert extract_mention_names("", "   ") == ()
