"""已登录改密与找回密码接口集成测试：真实 PostgreSQL + 真实 Redis。"""

from __future__ import annotations

import uuid
from typing import Any

import httpx
import pytest

from app.contexts.identity.interfaces.api.deps import (
    get_password_reset_code_sender,
    get_verification_code_sender,
)
from app.main import create_app
from app.shared.redis import get_redis

pytestmark = pytest.mark.integration

BASE_URL = "http://test"


class _CapturingSender:
    def __init__(self) -> None:
        self.codes: list[tuple[str, str]] = []

    async def send(self, email: str, code: str) -> None:
        self.codes.append((email, code))


async def _register_and_login(
    client: httpx.AsyncClient,
) -> tuple[str, str, str, str, str]:
    email = f"{uuid.uuid4()}@stu.edu.cn"
    student_id = str(uuid.uuid4().int)[:10]
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "role": "student",
            "email": email,
            "password": "Passw0rd8",
            "student_id": student_id,
        },
    )
    assert reg.status_code == 201, reg.text
    user_id = str(reg.json()["id"])
    login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": student_id, "password": "Passw0rd8"},
    )
    assert login.status_code == 200, login.text
    body = login.json()
    return (
        user_id,
        email,
        student_id,
        str(body["access_token"]),
        str(body["refresh_token"]),
    )


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def client_with_senders(
    redis_cleanup: None,
) -> tuple[httpx.AsyncClient, _CapturingSender, _CapturingSender]:
    reset_sender = _CapturingSender()
    verify_sender = _CapturingSender()
    app = create_app()
    app.dependency_overrides[get_password_reset_code_sender] = lambda: reset_sender
    app.dependency_overrides[get_verification_code_sender] = lambda: verify_sender
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url=BASE_URL) as client:
        yield client, reset_sender, verify_sender


async def test_change_password_revokes_all_devices_and_updates_credentials(
    client_with_senders: tuple[httpx.AsyncClient, _CapturingSender, _CapturingSender],
) -> None:
    client, _, _ = client_with_senders
    user_id, _, student_id, access1, refresh1 = await _register_and_login(client)

    # 第二台设备再登录一次，生成第二个 Refresh Token
    login2 = await client.post(
        "/api/v1/auth/login",
        json={"identifier": student_id, "password": "Passw0rd8"},
    )
    assert login2.status_code == 200
    refresh2 = str(login2.json()["refresh_token"])

    # 修改密码成功 → 204
    changed = await client.post(
        "/api/v1/auth/me/password",
        headers=_auth(access1),
        json={"current_password": "Passw0rd8", "new_password": "NewPass999"},
    )
    assert changed.status_code == 204

    # 两个设备的旧 Refresh Token 必须全部吊销 → 401
    assert (
        await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1})
    ).status_code == 401
    assert (
        await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh2})
    ).status_code == 401
    assert await get_redis().smembers(f"refresh_user:{user_id}") == set()

    # 旧密码登录失败 401，新密码登录成功 200
    assert (
        await client.post(
            "/api/v1/auth/login",
            json={"identifier": student_id, "password": "Passw0rd8"},
        )
    ).status_code == 401
    assert (
        await client.post(
            "/api/v1/auth/login",
            json={"identifier": student_id, "password": "NewPass999"},
        )
    ).status_code == 200


async def test_password_reset_full_flow_unlocks_423_and_isolates_from_f10(
    client_with_senders: tuple[httpx.AsyncClient, _CapturingSender, _CapturingSender],
) -> None:
    client, reset_sender, verify_sender = client_with_senders
    user_id, email, student_id, access_token, old_refresh = await _register_and_login(
        client
    )

    # 同时发一封 F10 邮箱验证码，验证与密码重置验证码跨用途隔离
    f10_send = await client.post(
        "/api/v1/auth/me/verify-email/send", headers=_auth(access_token)
    )
    assert f10_send.status_code == 204
    _, f10_code = verify_sender.codes[0]

    # 故意连续输错 5 次密码触发 423 登录锁定
    for _ in range(5):
        resp = await client.post(
            "/api/v1/auth/login",
            json={"identifier": student_id, "password": "WrongPass1"},
        )
        assert resp.status_code == 401
    locked = await client.post(
        "/api/v1/auth/login",
        json={"identifier": student_id, "password": "Passw0rd8"},
    )
    assert locked.status_code == 423

    # 发送密码重置验证码（204），校验 Redis 无明文且使用 pwd_reset:* 键前缀
    send_resp = await client.post(
        "/api/v1/auth/password-reset/send", json={"email": email}
    )
    assert send_resp.status_code == 204
    _, reset_code = reset_sender.codes[0]

    redis = get_redis()
    cd_val = await redis.get(f"pwd_reset:cd:{user_id}")
    code_fields: dict[str, Any] = await redis.hgetall(f"pwd_reset:code:{user_id}")
    assert cd_val is not None and reset_code not in str(cd_val)
    assert "hash" in code_fields and reset_code not in code_fields.values()

    # F10 邮箱验证码不得用于密码重置（除非极低概率两码巧合相等）
    if f10_code != reset_code:
        cross = await client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"email": email, "code": f10_code, "new_password": "ResetPass88"},
        )
        assert cross.status_code == 400

    # 弱密码 422 不消耗有效验证码
    weak = await client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"email": email, "code": reset_code, "new_password": "weak"},
    )
    assert weak.status_code == 422

    # 正常确认重置 → 204
    ok = await client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"email": email, "code": reset_code, "new_password": "ResetPass88"},
    )
    assert ok.status_code == 204

    # 严格单次消费：Redis 键已删除，二次重放 400
    assert await redis.hgetall(f"pwd_reset:code:{user_id}") == {}
    replay = await client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"email": email, "code": reset_code, "new_password": "ResetPass99"},
    )
    assert replay.status_code == 400

    # 旧 Refresh Token 全部吊销 → 401
    assert (
        await client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    ).status_code == 401

    # 423 登录锁定已清除，新密码可直接登录 200
    relogin = await client.post(
        "/api/v1/auth/login",
        json={"identifier": student_id, "password": "ResetPass88"},
    )
    assert relogin.status_code == 200
