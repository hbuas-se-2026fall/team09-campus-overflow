"""@提及解析（F21）：从纯文本提取候选展示名，纯函数、零框架依赖。

约定：
- 仅解析 `@` 后首个非空白片段，长度 1~50，尾部标点自动剥离；
- `@` 前不得紧邻 ASCII 字母/数字/下划线，避免把邮箱 `a@b.com` 误判为提及；
- 同一正文内按 casefold 去重，最多保留 10 个候选；
- 是否真实存在、是否重名、是否自提及，由应用层经提及目录裁决。
"""

from __future__ import annotations

import re

_MAX_MENTIONS_PER_CONTENT = 10
# 只吃“词字符”（Unicode 字母/数字/下划线 + # + 中点 + 连字符），
# 从而在中文标点、空白、句号处自然截断；邮箱因 @ 前紧邻词字符被负向断言排除。
_MENTION_PATTERN = re.compile(r"(?<![A-Za-z0-9_])@([\w#·-]{1,50})")
_TRAILING_PUNCTUATION = "，。！？、；：,.!?;:)]}）】》”’\"'"


def extract_mention_names(*texts: str) -> tuple[str, ...]:
    """按出现顺序提取去重后的候选展示名；空文本/空白文本返回空元组。"""
    seen: set[str] = set()
    names: list[str] = []
    for text in texts:
        if not text:
            continue
        for match in _MENTION_PATTERN.finditer(text):
            name = match.group(1).rstrip(_TRAILING_PUNCTUATION).strip()
            if not name:
                continue
            key = name.casefold()
            if key in seen:
                continue
            seen.add(key)
            names.append(name)
            if len(names) >= _MAX_MENTIONS_PER_CONTENT:
                return tuple(names)
    return tuple(names)
