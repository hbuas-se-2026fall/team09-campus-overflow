"""User 聚合与值对象的单元测试（不连库、不依赖框架）。"""

from uuid import UUID

import pytest

from app.contexts.identity.domain.errors import (
    IdentityRequiredError,
    UnknownRoleError,
    WeakPasswordError,
)
from app.contexts.identity.domain.user import (
    User,
    normalize_public_nickname,
    resolve_display_name,
    validate_password_strength,
)
from app.contexts.identity.domain.value_objects import (
    ClassName,
    College,
    Email,
    Nickname,
    PasswordHash,
    StaffId,
    StudentId,
    VerificationCode,
)
from app.shared.errors import DomainValidationError
from app.shared.sentinel import UNSET


class TestPasswordStrength:
    def test_valid_password_passes(self) -> None:
        validate_password_strength("Passw0rd8")  # 不抛即通过

    @pytest.mark.parametrize(
        "bad",
        ["abc123", "abcdefgh", "12345678", "Ab1", "A1b2", "........."],
    )
    def test_invalid_password_rejected(self, bad: str) -> None:
        with pytest.raises(WeakPasswordError):
            validate_password_strength(bad)


class TestValueObjects:
    def test_student_id_valid(self) -> None:
        assert StudentId("2025010101").value == "2025010101"

    @pytest.mark.parametrize("bad", ["abc", "2025010", "2025010101010101", "2025-0101"])
    def test_student_id_invalid_format(self, bad: str) -> None:
        with pytest.raises(ValueError, match="学号"):
            StudentId(bad)

    def test_staff_id_valid(self) -> None:
        assert StaffId("T10086").value == "T10086"

    def test_staff_id_invalid_format(self) -> None:
        with pytest.raises(ValueError, match="工号"):
            StaffId("X12345")

    def test_email_invalid_format(self) -> None:
        with pytest.raises(ValueError, match="邮箱"):
            Email("not-an-email")

    def test_email_with_nul_rejected(self) -> None:
        with pytest.raises(ValueError, match="控制字符"):
            Email("n\x00x@stu.edu.cn")

    def test_email_with_lone_surrogate_rejected(self) -> None:
        with pytest.raises(ValueError, match="代理字符"):
            Email("\ud800@x.cn")

    def test_student_id_with_nul_rejected(self) -> None:
        with pytest.raises(ValueError, match="控制字符"):
            StudentId("123\x00456")

    def test_password_hash_rejects_plaintext(self) -> None:
        with pytest.raises(ValueError, match="bcrypt"):
            PasswordHash("PlainPassword1")


class TestUserRegistration:
    def test_register_student(self) -> None:
        user = User.register(
            role="student",
            email_value="zhang@stu.edu.cn",
            password_hash_value="$2b$12$abcdefghijklmnopqrstuv",
            identity_value="2025010101",
        )
        assert user.student_id is not None and user.student_id.value == "2025010101"
        assert user.staff_id is None
        assert user.role == "student"
        assert user.events and user.events[0].user_id == user.id
        assert user.events[0].role == "student"

    def test_register_teacher(self) -> None:
        user = User.register(
            role="teacher",
            email_value="li@edu.cn",
            password_hash_value="$2b$12$abcdefghijklmnopqrstuv",
            identity_value="T10086",
        )
        assert user.staff_id is not None and user.staff_id.value == "T10086"
        assert user.student_id is None
        assert user.events[0].role == "teacher"

    def test_student_requires_student_id(self) -> None:
        with pytest.raises(IdentityRequiredError):
            User.register(
                role="student",
                email_value="zhang@stu.edu.cn",
                password_hash_value="$2b$12$abcdefghijklmnopqrstuv",
                identity_value=None,
            )

    def test_teacher_requires_staff_id(self) -> None:
        with pytest.raises(IdentityRequiredError):
            User.register(
                role="teacher",
                email_value="li@edu.cn",
                password_hash_value="$2b$12$abcdefghijklmnopqrstuv",
                identity_value=None,
            )


class TestProfileAndVerificationValueObjects:
    def test_nickname_college_class_name_strip_and_limits(self) -> None:
        assert Nickname("  张同学  ").value == "张同学"
        assert College("  计算机学院 ").value == "计算机学院"
        assert ClassName(" 软工2401 ").value == "软工2401"

        with pytest.raises(DomainValidationError):
            Nickname("   ")
        with pytest.raises(DomainValidationError):
            Nickname("a" * 31)
        with pytest.raises(DomainValidationError):
            College("a" * 65)
        with pytest.raises(DomainValidationError):
            ClassName("x\x00y")

    def test_verification_code_accepts_six_ascii_digits_only(self) -> None:
        assert VerificationCode("004219").value == "004219"
        for bad in ("12345", "1234567", "12a456", "١٢٣٤٥٦", "123\x0045"):
            with pytest.raises(DomainValidationError):
                VerificationCode(bad)

    def test_user_update_profile_and_mark_verified(self) -> None:
        user = User.register(
            role="student",
            email_value="zhang@stu.edu.cn",
            password_hash_value="$2b$12$abcdefghijklmnopqrstuv",
            identity_value="2025010101",
        )
        assert user.nickname is None
        assert user.email_verified is False

        user.update_profile(nickname=Nickname("小张"), college=College("计算机学院"))
        assert user.nickname == Nickname("小张")
        assert user.college == College("计算机学院")
        assert user.class_name is None

        user.update_profile(nickname=UNSET, college=None, class_name=ClassName("2401"))
        assert user.nickname == Nickname("小张")
        assert user.college is None
        assert user.class_name == ClassName("2401")

        user.mark_email_verified()
        assert user.email_verified is True


class TestDisplayName:
    def test_resolve_display_name_prefers_trimmed_nickname(self) -> None:
        uid = UUID("12345678-90ab-cdef-1234-567890abcdef")
        assert resolve_display_name("student", uid, "  张同学  ") == "张同学"
        assert normalize_public_nickname("   ") is None
        assert normalize_public_nickname(None) is None

    @pytest.mark.parametrize("blank", [None, "", "   ", "\t\n"])
    def test_resolve_display_name_fallbacks_without_pii(self, blank: str | None) -> None:
        uid = UUID("a1b2c3d4-0000-0000-0000-000000000000")
        assert resolve_display_name("student", uid, blank) == "学生#a1b2c3d4"
        assert resolve_display_name("teacher", uid, blank) == "教师#a1b2c3d4"
        assert resolve_display_name("ta", uid, blank) == "助教#a1b2c3d4"
        assert resolve_display_name("admin", uid, blank) == "管理员#a1b2c3d4"
        assert resolve_display_name("guest", uid, blank) == "用户#a1b2c3d4"

    def test_user_display_name_property_uses_nickname_or_fallback(self) -> None:
        student = User.register(
            role="student",
            email_value="zhang@stu.edu.cn",
            password_hash_value="$2b$12$abcdefghijklmnopqrstuv",
            identity_value="2025010101",
        )
        assert student.display_name == f"学生#{student.id.hex[:8]}"
        assert "2025010101" not in student.display_name
        assert "zhang@stu.edu.cn" not in student.display_name

        student.update_profile(nickname=Nickname("小张"))
        assert student.display_name == "小张"

        teacher = User.register(
            role="teacher",
            email_value="li@edu.cn",
            password_hash_value="$2b$12$abcdefghijklmnopqrstuv",
            identity_value="T10086",
        )
        assert teacher.display_name == f"教师#{teacher.id.hex[:8]}"
        assert "T10086" not in teacher.display_name


class TestRbacRoleExtension:
    @pytest.mark.parametrize("disallowed", ["ta", "admin"])
    def test_self_register_rejects_privileged_roles(self, disallowed: str) -> None:
        with pytest.raises(UnknownRoleError):
            User.register(
                role=disallowed,  # type: ignore[arg-type]
                email_value="priv@campus.edu.cn",
                password_hash_value="$2b$12$abcdefghijklmnopqrstuv",
                identity_value="T10086",
            )

    def test_change_role_updates_role_and_preserves_identity_handles(self) -> None:
        student = User.register(
            role="student",
            email_value="stu@campus.edu.cn",
            password_hash_value="$2b$12$abcdefghijklmnopqrstuv",
            identity_value="2025010101",
        )
        student.change_role("ta")
        assert student.role == "ta"
        assert student.student_id is not None and student.student_id.value == "2025010101"
        assert student.staff_id is None
        assert student.display_name == f"助教#{student.id.hex[:8]}"

        student.change_role("admin")
        assert student.role == "admin"
        assert student.student_id is not None and student.student_id.value == "2025010101"
        assert student.display_name == f"管理员#{student.id.hex[:8]}"

        with pytest.raises(UnknownRoleError):
            student.change_role("superadmin")  # type: ignore[arg-type]


class TestChangePassword:
    def test_change_password_updates_bcrypt_hash(self) -> None:
        student = User.register(
            role="student",
            email_value="stu@campus.edu.cn",
            password_hash_value="$2b$12$oldhasholdhasholdhashold",
            identity_value="2025010101",
        )
        new_hash = PasswordHash("$2b$12$newhashnewhashnewhashnew")
        student.change_password(new_hash)
        assert student.password_hash == new_hash

    def test_change_password_rejects_non_bcrypt_hash(self) -> None:
        student = User.register(
            role="student",
            email_value="stu@campus.edu.cn",
            password_hash_value="$2b$12$oldhasholdhasholdhashold",
            identity_value="2025010101",
        )
        with pytest.raises(DomainValidationError, match="bcrypt"):
            student.change_password(PasswordHash("PlainText123"))

        with pytest.raises(DomainValidationError, match="bcrypt"):
            student.change_password("PlainText123")  # type: ignore[arg-type]

        # 构造绕过 __post_init__ 的非法 PasswordHash 同样必须被拦截
        forged = object.__new__(PasswordHash)
        object.__setattr__(forged, "value", "not-a-bcrypt-hash")
        with pytest.raises(DomainValidationError, match="bcrypt"):
            student.change_password(forged)
        assert student.password_hash == PasswordHash("$2b$12$oldhasholdhasholdhashold")
