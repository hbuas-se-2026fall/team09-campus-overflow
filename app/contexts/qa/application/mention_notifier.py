"""@提醒应用服务（F21）：解析正文 → 解析展示名 → 同事务写 mention 通知。"""

from __future__ import annotations

from uuid import UUID

from app.contexts.qa.application.ports import MentionDirectory, NotificationWriter
from app.contexts.qa.domain.mentions import extract_mention_names


class MentionNotifier:
    """把正文中的 @展示名 转为站内通知；未知/重名用户静默忽略，自提及跳过。"""

    def __init__(
        self,
        directory: MentionDirectory,
        writer: NotificationWriter,
    ) -> None:
        self._directory = directory
        self._writer = writer

    async def notify(
        self,
        *,
        texts: tuple[str, ...],
        actor_id: UUID,
        target_type: str,
        target_id: UUID,
        source_event_id: UUID,
        question_id: UUID | None = None,
    ) -> None:
        names = extract_mention_names(*texts)
        if not names:
            return
        resolved = await self._directory.resolve_display_names(names)
        # 不同展示名可能指向同一用户（理论上不会，但目录实现可能返回别名），按收件人去重。
        recipient_ids = dict.fromkeys(resolved.values())
        for recipient_id in recipient_ids:
            if recipient_id == actor_id:
                continue
            await self._writer.write(
                recipient_id=recipient_id,
                type="mention",
                actor_id=actor_id,
                target_type=target_type,
                target_id=target_id,
                source_event_id=source_event_id,
                question_id=question_id,
            )
