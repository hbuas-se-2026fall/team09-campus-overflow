"""按站内问题 ID 生成临时参考文本，不创建 Answer 或声誉事件。"""

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from redis.exceptions import RedisError

from app.config.settings import Settings, get_settings
from app.contexts.identity.interfaces.api.deps import CurrentUser
from app.contexts.qa.infrastructure import ai_tutor
from app.contexts.qa.interfaces.api.deps import AnswerRepo, QuestionRepo

router = APIRouter(prefix="/api/v1", tags=["ai"])
_STREAM: dict[int | str, dict[str, Any]] = {
    200: {"content": {"text/event-stream": {"schema": {"type": "string"}}}}
}


@router.get("/ai/status")
async def ai_status() -> dict[str, bool]:
    return {"enabled": ai_tutor.enabled(get_settings())}


async def _events(cfg: Settings, messages: list[dict[str, str]]) -> AsyncIterator[str]:
    try:
        async with asyncio.timeout(65):
            async for token in ai_tutor.generate(cfg, messages):
                yield "data: " + json.dumps({"text": token}, ensure_ascii=False) + "\n\n"
        yield 'data: {"done":true}\n\n'
    except Exception:
        # 已开始发送 200 响应，错误用流内事件表达，不能回显上游异常。
        yield 'data: {"error":true}\n\n'


async def _respond(
    question_id: UUID, user: CurrentUser, questions: QuestionRepo, answers: AnswerRepo | None
) -> StreamingResponse:
    cfg = get_settings()
    if not ai_tutor.enabled(cfg):
        raise HTTPException(503, "AI 助教尚未启用")
    question = await questions.get_by_id(question_id)
    if not question:
        raise HTTPException(404, "问题不存在")
    texts: list[str] = []
    if answers is not None:
        texts = [a.body.value for a in (await answers.list_by_question(question_id))[:8]]
        if not texts:
            raise HTTPException(409, "暂无可总结的回答")
    try:
        retry = await ai_tutor.reserve(user.id, cfg)
    except (RedisError, TimeoutError) as exc:
        raise HTTPException(503, "限流服务暂不可用") from exc
    if retry:
        raise HTTPException(429, "已达到调用额度", headers={"Retry-After": str(retry)})
    messages = ai_tutor.prompt(question.title.value, question.body.value, texts)
    return StreamingResponse(
        _events(cfg, messages),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no"},
    )


@router.post(
    "/questions/{question_id}/ai-answer",
    response_class=StreamingResponse,
    responses=_STREAM,
    summary="AI 讲解问题",
)
async def ai_answer(
    question_id: UUID, user: CurrentUser, questions: QuestionRepo
) -> StreamingResponse:
    return await _respond(question_id, user, questions, None)


@router.post(
    "/questions/{question_id}/ai-summary",
    response_class=StreamingResponse,
    responses=_STREAM,
    summary="AI 总结前八条公开回答",
)
async def ai_summary(
    question_id: UUID, user: CurrentUser, questions: QuestionRepo, answers: AnswerRepo
) -> StreamingResponse:
    return await _respond(question_id, user, questions, answers)
