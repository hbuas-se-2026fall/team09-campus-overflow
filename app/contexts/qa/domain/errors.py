"""qa 领域错误：用例抛出业务语义异常，路由层映射 HTTP 状态码（对齐 identity 模式）。"""


class QADomainError(Exception):
    """qa 领域错误基类。"""


class QuestionNotFoundError(QADomainError):
    """目标问题不存在（路由层转 404，不泄露内部信息）。"""


class AnswerNotFoundError(QADomainError):
    """目标回答不存在（路由层转 404）。"""


class CommentNotFoundError(QADomainError):
    """目标父评论不存在（F14，路由层转 404）。"""


class AlreadyVotedError(QADomainError):
    """同一用户对同一目标已有票：一人一票不变式（v3 裁定 #5：不可改票，路由层转 409）。"""


class NotQuestionAuthorError(QADomainError):
    """非提问者尝试采纳：仅提问者可采纳其问题的回答（US-V03，路由层转 403）。"""


class NotAnswerAuthorError(QADomainError):
    """非回答者尝试编辑：仅回答者本人可编辑自己的回答（US-A02 / F12，路由层转 403）。"""


class AnswerAlreadyAcceptedError(QADomainError):
    """问题已有采纳答案：一题仅一个最佳答案，重复采纳一律 409（US-V03 幂等）。

    亦作关闭守卫：已采纳答案的问题不可关闭（不变式 5，Q08 × V03，路由层转 409）。
    """


class QuestionAlreadyClosedError(QADomainError):
    """重复关闭：问题已是关闭态（US-Q08，路由层转 409）。"""


class QuestionClosedError(QADomainError):
    """对已关闭问题的受禁操作：编辑/新增回答/投票/评论/采纳（US-Q08/V02，路由层转 409）。

    关闭为终态（2026-09-29 裁定全冻结）；消息按调用点语义具体化。
    """


class InsufficientPointsError(QADomainError):
    """教师积分不足，无法发起悬赏（F07，路由层转 409）。"""


class BountyAlreadyActiveError(QADomainError):
    """同一问题已有进行中的悬赏（F07，D13：部分唯一索引兜底，路由层转 409）。"""


class AcceptedAnswerCannotDeleteError(QADomainError):
    """已采纳内容不可删除（F13，D2：问题已有采纳答案或回答已被采纳均不可删除，路由层转 409）。"""


class CourseNotFoundError(QADomainError):
    """关联或查询的课程不存在（F17，路由层转 404）。"""


class CourseEnrollmentRequiredError(QADomainError):
    """学生未选修目标课程，禁止在该课程下发问或关联（F17，路由层转 403）。"""


class ReportNotFoundError(QADomainError):
    """目标举报不存在（F18，路由层转 404）。"""


class DuplicatePendingReportError(QADomainError):
    """同一用户对同一目标存在未处理举报（F18，部分唯一索引兜底，路由层转 409）。"""


class ReportAlreadyResolvedError(QADomainError):
    """举报已被处置，不可重复处置（F18，条件更新兜底，路由层转 409）。"""


class InvalidReportActionError(QADomainError):
    """举报处理动作与目标类型不兼容（F18，路由层转 422）。"""


class TagKindConflictError(QADomainError):
    """同名标签已存在且分类不同（2.3.2，路由层转 409）。"""


class TagPermissionDeniedError(QADomainError):
    """非教职/管理员尝试创建课程标签（2.3.2，路由层转 403）。"""
