"""@提醒应用服务测试（F21）：解析、收件人隔离、自提及与去重。"""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID, uuid4

import pytest

from app.contexts.qa.application.mention_notifier import MentionNotifier


class FakeMentionDirectory:
    def __init__(self, mapping: dict[str, UUID]) -> None:
        self.mapping = mapping
        self.calls: list[tuple[str, ...]] = []

    async def resolve_display_names(self, names: list[str]) -> dict[str, UUID]:
        self.calls.append(tuple(names))
        return {name: self.mapping[name] for name in names if name in self.mapping}


@dataclass
class FakeNotificationWriter:
    writes: list[dict[str, object]] = field(default_factory=list)

    async def write(self, **kwargs: object) -> None:
        self.writes.append(kwargs)


@pytest.mark.asyncio
async def test_writes_mention_for_resolved_recipients() -> None:
    actor_id = uuid4()
    alice_id = uuid4()
    directory = FakeMentionDirectory({"Alice": alice_id})
    writer = FakeNotificationWriter()
    notifier = MentionNotifier(directory, writer)

    await notifier.notify(
        texts=("请 @Alice 回答",),
        actor_id=actor_id,
        target_type="answer",
        target_id=uuid4(),
        source_event_id=uuid4(),
        question_id=uuid4(),
    )

    assert len(writer.writes) == 1
    write = writer.writes[0]
    assert write["recipient_id"] == alice_id
    assert write["type"] == "mention"
    assert write["actor_id"] == actor_id
    assert write["target_type"] == "answer"


@pytest.mark.asyncio
async def test_skips_self_mention_and_unknown_names() -> None:
    actor_id = uuid4()
    directory = FakeMentionDirectory({"自己": actor_id})
    writer = FakeNotificationWriter()
    notifier = MentionNotifier(directory, writer)

    await notifier.notify(
        texts=("请 @自己 和 @不存在 看",),
        actor_id=actor_id,
        target_type="question",
        target_id=uuid4(),
        source_event_id=uuid4(),
    )

    assert writer.writes == []


@pytest.mark.asyncio
async def test_deduplicates_same_recipient_and_never_writes_without_names() -> None:
    actor_id = uuid4()
    alice_id = uuid4()
    directory = FakeMentionDirectory({"Alice": alice_id, "Alicia": alice_id})
    writer = FakeNotificationWriter()
    notifier = MentionNotifier(directory, writer)

    await notifier.notify(
        texts=("@Alice @Alicia",),
        actor_id=actor_id,
        target_type="comment",
        target_id=uuid4(),
        source_event_id=uuid4(),
    )
    await notifier.notify(
        texts=("没有提及",),
        actor_id=actor_id,
        target_type="comment",
        target_id=uuid4(),
        source_event_id=uuid4(),
    )

    assert len(writer.writes) == 1
    assert writer.writes[0]["recipient_id"] == alice_id
