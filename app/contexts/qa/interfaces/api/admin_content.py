"""独立管理操作：不放宽普通作者的编辑或删除规则。"""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Response
from sqlalchemy import select

from app.contexts.identity.interfaces.api.deps import AdminUser
from app.contexts.qa.domain.errors import AnswerNotFoundError, QuestionNotFoundError
from app.contexts.qa.infrastructure.models import AnswerModel, QuestionModel
from app.contexts.qa.interfaces.api.deps import BountyServiceDep
from app.platform.http.deps import SessionDep

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


async def _lock_question(session: SessionDep, question_id: UUID) -> QuestionModel:
    row = await session.scalar(
        select(QuestionModel)
        .where(QuestionModel.id == question_id, QuestionModel.deleted_at.is_(None))
        .with_for_update()
    )
    if row is None:
        raise QuestionNotFoundError("问题不存在或已删除")
    return row


@router.delete("/questions/{question_id}", status_code=204, summary="管理员下架问题及关联讨论")
async def remove_question(
    question_id: UUID, _admin: AdminUser, session: SessionDep, bounties: BountyServiceDep
) -> Response:
    question = await _lock_question(session, question_id)
    question.deleted_at = datetime.now(UTC)
    await bounties.refund_on_delete(question_id)
    return Response(status_code=204)


@router.delete("/answers/{answer_id}", status_code=204, summary="管理员下架回答并解除关联采纳")
async def remove_answer(answer_id: UUID, _admin: AdminUser, session: SessionDep) -> Response:
    # 与采纳和作者删除保持一致的锁顺序：先锁父问题，后重读并锁定回答。
    parent = await session.scalar(
        select(AnswerModel.question_id).where(AnswerModel.id == answer_id)
    )
    if parent is None:
        raise AnswerNotFoundError("回答不存在")
    question = await _lock_question(session, parent)
    answer = await session.scalar(
        select(AnswerModel)
        .where(
            AnswerModel.id == answer_id,
            AnswerModel.question_id == parent,
            AnswerModel.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if answer is None:
        raise AnswerNotFoundError("回答不存在或已删除")
    if question.accepted_answer_id == answer_id:
        question.accepted_answer_id = None
    answer.is_accepted = False
    answer.deleted_at = datetime.now(UTC)
    return Response(status_code=204)
