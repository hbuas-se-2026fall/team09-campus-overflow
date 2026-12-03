from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.contexts.qa.domain.comment import CommentTarget
from app.contexts.qa.domain.report import ReportAction, ReportTargetType
from app.contexts.qa.domain.vote import VoteDirection, VoteTarget
from app.shared.sentinel import UNSET, UnsetType


@dataclass(frozen=True, slots=True)
class AskQuestionCommand:
    """提问用例的输入命令。author_id 来自认证依赖（当前登录用户），绝不来自请求体。

    tags 为原始标签串列表（可缺省）；合法性/去重/≤5 上限由用例经 TagCatalog 裁决（Q03）。
    """

    title: str
    body: str
    author_id: UUID
    tags: tuple[str, ...] = ()
    course_id: UUID | None = None
    actor_role: str = "student"


@dataclass(frozen=True, slots=True)
class CreateTagCommand:
    """创建/确保目录标签（2.3.2 分类）：课程标签仅教职/管理员可建。"""

    name: str
    kind: str
    actor_role: str


@dataclass(frozen=True, slots=True)
class PostAnswerCommand:
    """回答用例的输入命令。author_id 来自认证依赖，绝不来自请求体（US-A01）。"""

    question_id: UUID
    body: str
    author_id: UUID


@dataclass(frozen=True, slots=True)
class VoteOnCommand:
    """投票用例的输入命令。user_id 来自认证依赖；方向/目标类型已在 schema 层枚举校验（US-V01）。"""

    target_type: VoteTarget
    target_id: UUID
    direction: VoteDirection
    user_id: UUID


@dataclass(frozen=True, slots=True)
class AcceptAnswerCommand:
    """采纳用例的输入命令。actor_id 来自认证依赖，须为问题提问者（US-V03）。

    问题由 answer.question_id 定位（端点 `POST /answers/{id}/accept` 路径无 question 段）。
    """

    answer_id: UUID
    actor_id: UUID


@dataclass(frozen=True, slots=True)
class CreateCommentCommand:
    """评论用例的输入命令。author_id 来自认证依赖，绝不来自请求体（US-C01 / F14）。"""

    target_type: CommentTarget
    target_id: UUID
    body: str
    author_id: UUID
    parent_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class CloseQuestionCommand:
    """关闭问题命令。actor_id 来自认证依赖，须为提问者（US-Q08）。"""

    question_id: UUID
    actor_id: UUID


@dataclass(frozen=True, slots=True)
class EditQuestionCommand:
    """编辑问题命令（US-Q08，裁定 D6：仅标题+正文）。

    actor_id 来自认证依赖，须为提问者；title/body 可为 None（PATCH 部分更新，
    缺省侧沿用既有值；schema 已保证至少给一个）。
    """

    question_id: UUID
    actor_id: UUID
    title: str | None
    body: str | None
    course_id: UUID | None | UnsetType = UNSET
    actor_role: str = "student"


@dataclass(frozen=True, slots=True)
class EditAnswerCommand:
    """编辑回答命令（US-A02 / F12）：actor_id 来自认证依赖，须为回答作者。"""

    answer_id: UUID
    actor_id: UUID
    body: str


@dataclass(frozen=True, slots=True)
class CreateBountyCommand:
    """发起教师悬赏命令（F07）。teacher_id 来自认证依赖，绝不来自请求体。"""

    question_id: UUID
    teacher_id: UUID
    amount: int


@dataclass(frozen=True, slots=True)
class DeleteQuestionCommand:
    """软删除问题命令（F13）。actor_id 来自认证依赖，须为提问者。"""

    question_id: UUID
    actor_id: UUID


@dataclass(frozen=True, slots=True)
class DeleteAnswerCommand:
    """软删除回答命令（F13）。actor_id 来自认证依赖，须为回答者。"""

    answer_id: UUID
    actor_id: UUID


@dataclass(frozen=True, slots=True)
class VerifyAnswerCommand:
    """认证回答命令（F15）。actor_id 来自认证依赖（teacher / ta / admin）。"""

    answer_id: UUID
    actor_id: UUID


@dataclass(frozen=True, slots=True)
class UnverifyAnswerCommand:
    """取消回答认证命令（F15）。"""

    answer_id: UUID


@dataclass(frozen=True, slots=True)
class CreateReportCommand:
    """提交内容举报命令（F18）。"""

    reporter_id: UUID
    target_type: ReportTargetType
    target_id: UUID
    reason: str


@dataclass(frozen=True, slots=True)
class ResolveReportCommand:
    """管理员处置举报命令（F18）。"""

    report_id: UUID
    admin_id: UUID
    action: ReportAction
    note: str | None = None
