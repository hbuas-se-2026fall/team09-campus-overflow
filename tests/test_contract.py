"""OpenAPI 契约测试（不连库，进 CI）——步骤 3.7 交付物①。

三个维度：
- 防漂移：复用 scripts/export_openapi.py 的 generate() 单源（X-06 教训：
  不重写序列化逻辑），与仓库 openapi.json 比对，等价于把 CI `--check` 门禁
  升格为本地 pytest 资产；
- 完整性：paths/operations 计数、operationId 全局唯一、全部功能族路径齐备
  （auth / qa / tags / badges / bounty / points / reputation / leaderboard / notifications）；
- 约定：/health 归 ops 标签、securitySchemes 含 bearer 方案。

运行时 422 响应形态不在本文件重复断言——已由
tests/test_validation_handlers.py 覆盖（P-01~P-04），此处只守契约文档本身。
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
OPENAPI_PATH = REPO_ROOT / "openapi.json"
EXPORT_SCRIPT = REPO_ROOT / "scripts" / "export_openapi.py"

# 全部功能族路径（阶段 2-3 + F01–F07 交付的全部 API 面）
_FAMILIES: dict[str, list[str]] = {
    "auth": [
        "/api/v1/auth/register",
        "/api/v1/auth/login",
        "/api/v1/auth/refresh",
        "/api/v1/auth/logout",
        "/api/v1/auth/me",
        "/api/v1/auth/me/profile",
        "/api/v1/auth/me/password",
        "/api/v1/auth/me/verify-email/send",
        "/api/v1/auth/me/verify-email/confirm",
        "/api/v1/auth/password-reset/send",
        "/api/v1/auth/password-reset/confirm",
    ],
    "assistant": [
        "/api/v1/ai/status",
        "/api/v1/ai/chat",
        "/api/v1/questions/{question_id}/ai-answer",
        "/api/v1/questions/{question_id}/ai-summary",
    ],
    "qa": [
        "/api/v1/questions",
        "/api/v1/questions/{question_id}",
        "/api/v1/questions/{question_id}/related",
        "/api/v1/questions/{question_id}/answers",
        "/api/v1/questions/{question_id}/vote",
        "/api/v1/questions/{question_id}/answers/{answer_id}/vote",
        "/api/v1/questions/{question_id}/close",
        "/api/v1/questions/{question_id}/comments",
        "/api/v1/answers/{answer_id}",
        "/api/v1/answers/{answer_id}/comments",
        "/api/v1/answers/{answer_id}/accept",
        "/api/v1/answers/{answer_id}/verify",
    ],
    "admin": [
        "/api/v1/admin/users",
        "/api/v1/admin/users/{user_id}",
        "/api/v1/admin/questions/{question_id}",
        "/api/v1/admin/answers/{answer_id}",
        "/api/v1/admin/users/{user_id}/role",
    ],
    "tags": ["/api/v1/tags"],
    "users": ["/api/v1/users/{user_id}/profile"],
    "badges": ["/api/v1/users/{user_id}/badges"],
    "bounty": ["/api/v1/questions/{question_id}/bounty"],
    "points": ["/api/v1/users/me/points"],
    "reputation": ["/api/v1/users/{user_id}/reputation"],
    "leaderboard": ["/api/v1/leaderboard"],
    "notifications": [
        "/api/v1/notifications",
        "/api/v1/notifications/unread-count",
        "/api/v1/notifications/{notification_id}/read",
        "/api/v1/notifications/read-all",
    ],
    "courses": [
        "/api/v1/courses",
        "/api/v1/courses/{course_id}/enroll",
        "/api/v1/courses/{course_id}/students",
        "/api/v1/courses/{course_id}/leaderboard",
    ],
    "reports": [
        "/api/v1/reports",
        "/api/v1/admin/reports",
        "/api/v1/admin/reports/{report_id}/resolve",
    ],
}

_METHODS = ("get", "post", "put", "patch", "delete")


def _schema() -> dict[str, Any]:
    return json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def schema() -> dict[str, Any]:
    return _schema()


def _load_generate():  # type: ignore[no-untyped-def]
    """按路径加载 scripts/export_openapi.py，取其 generate()（单源复用）。"""
    spec = importlib.util.spec_from_file_location("export_openapi", EXPORT_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.generate


class TestContractDrift:
    """① 防漂移：仓库 openapi.json 必须与当前代码生成结果一致。"""

    def test_openapi_json_matches_generated(self) -> None:
        generate = _load_generate()
        # Windows autocrlf checkout 出 CRLF：与 export 脚本 --check 同款归一化
        committed = OPENAPI_PATH.read_text(encoding="utf-8").replace("\r\n", "\n")
        assert committed == generate(), (
            "openapi.json 与当前代码不一致：API 有变更但未重新导出。"
            "修复：python scripts/export_openapi.py"
        )


class TestContractCompleteness:
    """② 完整性：计数、operationId 唯一、全部功能族路径齐备。"""

    def test_path_and_operation_counts(self, schema: dict[str, Any]) -> None:
        paths: dict[str, Any] = schema["paths"]
        operations = [
            (path, method)
            for path, item in paths.items()
            for method in item
            if method in _METHODS
        ]
        assert len(paths) == 52, f"paths 数量漂移：期望 52，实际 {len(paths)}"
        assert len(operations) == 60, f"operations 数量漂移：期望 60，实际 {len(operations)}"

    def test_operation_ids_unique(self, schema: dict[str, Any]) -> None:
        ids = [
            item[method].get("operationId")
            for item in schema["paths"].values()
            for method in item
            if method in _METHODS
        ]
        assert all(ids), f"存在缺失 operationId 的操作：{ids}"
        duplicates = {i for i in ids if ids.count(i) > 1}  # type: ignore[arg-type]
        assert not duplicates, f"operationId 重复：{duplicates}"

    def test_all_families_present(self, schema: dict[str, Any]) -> None:
        declared = set(schema["paths"])
        for family, expected in _FAMILIES.items():
            missing = [p for p in expected if p not in declared]
            assert not missing, f"{family} 族路径缺失：{missing}"


class TestContractConventions:
    """③ 约定：/health、/metrics 标签与鉴权方案。"""

    def test_health_tagged_ops(self, schema: dict[str, Any]) -> None:
        assert schema["paths"]["/health"]["get"]["tags"] == ["ops"]

    def test_metrics_tagged_ops(self, schema: dict[str, Any]) -> None:
        assert schema["paths"]["/metrics"]["get"]["tags"] == ["ops"]

    def test_bearer_security_scheme(self, schema: dict[str, Any]) -> None:
        schemes = schema["components"]["securitySchemes"]
        bearer = [s for s in schemes.values() if s.get("scheme") == "bearer"]
        assert bearer, f"securitySchemes 缺少 bearer 方案：{list(schemes)}"

    def test_question_status_is_public_and_enum_constrained(
        self, schema: dict[str, Any]
    ) -> None:
        status_schema = schema["components"]["schemas"]["QuestionStatus"]
        assert status_schema["enum"] == ["open", "closed"]
        for name in ("QuestionResponse", "QuestionListItem", "QuestionDetailResponse"):
            question_schema = schema["components"]["schemas"][name]
            assert "status" in question_schema["required"]
            status_ref = question_schema["properties"]["status"]["$ref"]
            assert status_ref == "#/components/schemas/QuestionStatus"

    def test_comment_schemas_expose_nullable_parent_id(
        self, schema: dict[str, Any]
    ) -> None:
        schemas = schema["components"]["schemas"]
        req_props = schemas["CommentRequest"]["properties"]
        resp_props = schemas["CommentResponse"]["properties"]
        assert "parent_id" in req_props
        assert "parent_id" in resp_props
        assert schemas["CommentRequest"].get("additionalProperties") is False
        for prop in (req_props["parent_id"], resp_props["parent_id"]):
            any_of = prop.get("anyOf", [])
            assert {"type": "string", "format": "uuid"} in any_of
            assert {"type": "null"} in any_of

    def test_f15_rbac_and_answer_verification_schemas(
        self, schema: dict[str, Any]
    ) -> None:
        schemas = schema["components"]["schemas"]
        assert schemas["RegisterRequest"]["properties"]["role"]["enum"] == [
            "student",
            "teacher",
        ]
        role_req = schemas["UpdateUserRoleRequest"]
        assert role_req.get("additionalProperties") is False
        assert role_req["properties"]["role"]["enum"] == [
            "student",
            "teacher",
            "ta",
            "admin",
        ]
        admin_item_props = schemas["AdminUserItem"]["properties"]
        assert "password" not in admin_item_props
        assert "password_hash" not in admin_item_props
        ans_props = schemas["AnswerResponse"]["properties"]
        assert {"is_teacher_verified", "verified_by_name", "verified_at"} <= set(
            ans_props.keys()
        )

    def test_f16_course_and_enrollment_schemas(self, schema: dict[str, Any]) -> None:
        schemas = schema["components"]["schemas"]
        create_req = schemas["CreateCourseRequest"]
        assert create_req.get("additionalProperties") is False
        assert {"code", "name", "semester"} <= set(create_req["properties"].keys())

        course_props = schemas["CourseResponse"]["properties"]
        assert {
            "id",
            "code",
            "name",
            "semester",
            "teacher_id",
            "teacher_name",
            "created_at",
        } <= set(course_props.keys())

        enroll_props = schemas["EnrollmentResponse"]["properties"]
        assert {
            "id",
            "course_id",
            "student_id",
            "student_name",
            "enrolled_at",
        } <= set(enroll_props.keys())

        student_item_props = schemas["CourseStudentItem"]["properties"]
        assert set(student_item_props.keys()) == {
            "student_id",
            "student_name",
            "enrolled_at",
        }
        assert "email" not in student_item_props
        assert "password_hash" not in student_item_props

        for list_name in ("CourseListResponse", "CourseStudentListResponse"):
            assert {
                "items",
                "total",
                "page",
                "page_size",
                "total_pages",
            } <= set(schemas[list_name]["properties"].keys())

    def test_f17_question_course_and_leaderboard_schemas(
        self, schema: dict[str, Any]
    ) -> None:
        schemas = schema["components"]["schemas"]
        assert "course_id" in schemas["AskQuestionRequest"]["properties"]
        assert "course_id" in schemas["EditQuestionRequest"]["properties"]
        for name in ("QuestionResponse", "QuestionListItem", "QuestionDetailResponse"):
            props = schemas[name]["properties"]
            assert {"course_id", "course_name"} <= set(props.keys())

        lb_resp = schemas["CourseLeaderboardResponse"]
        assert lb_resp.get("additionalProperties") is False
        assert {"course_id", "course_code", "course_name", "entries"} <= set(
            lb_resp["properties"].keys()
        )

        lb_entry = schemas["CourseLeaderboardEntryResponse"]
        assert lb_entry.get("additionalProperties") is False
        assert {
            "user_id",
            "display_name",
            "accepted_count",
            "net_votes",
            "answer_count",
            "rank",
        } <= set(lb_entry["properties"].keys())

    def test_f18_report_and_admin_resolution_schemas(
        self, schema: dict[str, Any]
    ) -> None:
        schemas = schema["components"]["schemas"]
        assert schemas["ReportTargetType"]["enum"] == ["question", "answer"]
        assert schemas["ReportAction"]["enum"] == [
            "dismiss",
            "close_question",
            "soft_delete",
        ]
        assert schemas["ReportStatus"]["enum"] == ["pending", "resolved", "dismissed"]

        create_req = schemas["CreateReportRequest"]
        assert create_req.get("additionalProperties") is False
        assert {"target_type", "target_id", "reason"} <= set(
            create_req["properties"].keys()
        )
        assert create_req["properties"]["target_type"]["$ref"] == (
            "#/components/schemas/ReportTargetType"
        )

        resolve_req = schemas["ResolveReportRequest"]
        assert resolve_req.get("additionalProperties") is False
        assert {"action", "note"} <= set(resolve_req["properties"].keys())
        assert resolve_req["properties"]["action"]["$ref"] == (
            "#/components/schemas/ReportAction"
        )

        rep_resp = schemas["ReportResponse"]
        assert rep_resp.get("additionalProperties") is False
        assert {
            "id",
            "reporter_id",
            "reporter_name",
            "target_type",
            "target_id",
            "target_question_id",
            "target_title",
            "target_body",
            "target_is_deleted",
            "reason",
            "status",
            "resolution_action",
            "resolution_note",
            "resolved_by",
            "resolved_by_name",
            "created_at",
            "resolved_at",
        } <= set(rep_resp["properties"].keys())

        admin_params = {
            p["name"]: p
            for p in schema["paths"]["/api/v1/admin/reports"]["get"]["parameters"]
        }
        status_schema = admin_params["status"]["schema"]
        assert status_schema["default"] == "pending"
        assert {"const": "all", "type": "string"} in status_schema["anyOf"]
        assert {"$ref": "#/components/schemas/ReportStatus"} in status_schema["anyOf"]

    def test_password_management_auth_schemas_and_security(
        self, schema: dict[str, Any]
    ) -> None:
        schemas = schema["components"]["schemas"]
        change_req = schemas["ChangePasswordRequest"]
        assert change_req.get("additionalProperties") is False
        assert set(change_req["required"]) == {"current_password", "new_password"}

        send_req = schemas["SendPasswordResetRequest"]
        assert send_req.get("additionalProperties") is False
        assert set(send_req["required"]) == {"email"}

        confirm_req = schemas["ConfirmPasswordResetRequest"]
        assert confirm_req.get("additionalProperties") is False
        assert set(confirm_req["required"]) == {"email", "code", "new_password"}

        change_op = schema["paths"]["/api/v1/auth/me/password"]["post"]
        assert "204" in change_op["responses"]
        assert change_op.get("security")

        for anon_path in (
            "/api/v1/auth/password-reset/send",
            "/api/v1/auth/password-reset/confirm",
        ):
            op = schema["paths"][anon_path]["post"]
            assert "204" in op["responses"]
            assert not op.get("security")
