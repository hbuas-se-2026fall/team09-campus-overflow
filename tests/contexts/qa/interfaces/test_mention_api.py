"""F21 @提醒端到端集成测试：真 PostgreSQL + Redis。"""

from __future__ import annotations

import uuid
from typing import Any

import httpx
import pytest

from app.main import create_app

pytestmark = pytest.mark.integration

BASE_URL = "http://test"


@pytest.fixture
async def client(redis_cleanup: None) -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url=BASE_URL) as c:
        yield c


async def _register_and_login(client: httpx.AsyncClient) -> str:
    payload: dict[str, Any] = {
        "role": "student",
        "email": f"{uuid.uuid4()}@stu.edu.cn",
        "password": "Passw0rd8",
        "student_id": str(uuid.uuid4().int)[:10],
    }
    reg = await client.post("/api/v1/auth/register", json=payload)
    assert reg.status_code == 201, reg.text
    login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": payload["student_id"], "password": payload["password"]},
    )
    assert login.status_code == 200, login.text
    return login.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_mention_creates_notification_for_nickname(
    client: httpx.AsyncClient,
) -> None:
    alice_token = await _register_and_login(client)
    nickname = f"Alice{uuid.uuid4().hex[:8]}"
    profile = await client.patch(
        "/api/v1/auth/me/profile",
        json={"nickname": nickname},
        headers=_auth(alice_token),
    )
    assert profile.status_code == 200, profile.text

    bob_token = await _register_and_login(client)
    question = await client.post(
        "/api/v1/questions",
        json={
            "title": f"@提醒集成测试 {uuid.uuid4().hex[:6]}",
            "body": f"请 @{nickname} 帮忙看一下",
        },
        headers=_auth(bob_token),
    )
    assert question.status_code == 201, question.text
    question_id = question.json()["id"]

    notifications = await client.get(
        "/api/v1/notifications?unread_only=true&page_size=100",
        headers=_auth(alice_token),
    )
    assert notifications.status_code == 200, notifications.text
    items = notifications.json()["items"]
    matched = [
        item
        for item in items
        if item["type"] == "mention" and item["question_id"] == question_id
    ]
    assert len(matched) == 1
    assert matched[0]["target_type"] == "question"
    assert matched[0]["target_id"] == question_id

    unread = await client.get(
        "/api/v1/notifications/unread-count",
        headers=_auth(alice_token),
    )
    assert unread.status_code == 200
    assert unread.json()["count"] >= 1
