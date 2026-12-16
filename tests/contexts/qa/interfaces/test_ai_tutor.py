from types import SimpleNamespace as NS
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr
from redis.exceptions import RedisError

from app.config.settings import Settings
from app.contexts.identity.interfaces.api.deps import get_current_user
from app.contexts.qa.infrastructure import ai_tutor as service
from app.contexts.qa.interfaces.api import ai
from app.contexts.qa.interfaces.api.deps import get_answer_repository, get_question_repository
from app.main import create_app

QID = uuid4()
PATH = f"/api/v1/questions/{QID}/ai-"


@pytest.fixture
async def site(monkeypatch):
    cfg = Settings(
        ai_enabled=True,
        ai_base_url="https://example.invalid/v1",
        ai_model="test",
        ai_api_key=SecretStr("fixture-only"),
    )
    monkeypatch.setattr(ai, "get_settings", lambda: cfg)
    app = create_app()
    data = NS(
        q=NS(title=NS(value="并发"), body=NS(value="12345678901 a@example.com")),
        answers=[NS(body=NS(value="行锁"))],
        retry=0,
        calls=[],
        cfg=cfg,
        app=app,
    )

    class Repo:
        async def get_by_id(self, key):
            return data.q

        async def list_by_question(self, key):
            return data.answers

    app.dependency_overrides[get_question_repository] = Repo
    app.dependency_overrides[get_answer_repository] = Repo
    app.dependency_overrides[get_current_user] = lambda: NS(id=uuid4())

    async def reserve(*args):
        if data.retry < 0:
            raise RedisError("private")
        return data.retry

    async def stream(cfg, messages):
        data.calls.append(messages[1]["content"])
        yield "第一段\n"
        yield "第二段"

    monkeypatch.setattr(service, "reserve", reserve)
    monkeypatch.setattr(service, "generate", stream)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        data.client = client
        yield data


async def test_auth(site):
    site.app.dependency_overrides.pop(get_current_user)
    assert (await site.client.post(PATH + "answer")).status_code == 401


async def test_disabled(site):
    site.cfg.ai_enabled = False
    assert (await site.client.get("/api/v1/ai/status")).json() == {"enabled": False}
    assert (await site.client.post(PATH + "answer")).status_code == 503
    assert not site.calls


async def test_stream(site):
    r = await site.client.post(PATH + "answer")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    assert r.headers["x-accel-buffering"] == "no"
    assert r.text.count("data: ") == 3 and '"done":true' in r.text
    assert "行锁" not in site.calls[0]
    assert "12345678901" not in site.calls[0] and "@example" not in site.calls[0]
    site.answers *= 10
    assert (await site.client.post(PATH + "summary")).status_code == 200
    assert site.calls[1].count("行锁") == 8


async def test_missing(site):
    site.answers = []
    assert (await site.client.post(PATH + "summary")).status_code == 409
    site.q = None
    assert (await site.client.post(PATH + "answer")).status_code == 404
    assert not site.calls


async def test_quota(site):
    site.retry = 30
    r = await site.client.post(PATH + "answer")
    assert r.status_code == 429 and r.headers["retry-after"] == "30"
    site.retry = -1
    assert (await site.client.post(PATH + "summary")).status_code == 503
    assert not site.calls


async def test_failure(site, monkeypatch):
    async def broken(*args):
        yield "part"
        raise RuntimeError("private")

    monkeypatch.setattr(service, "generate", broken)
    r = await site.client.post(PATH + "answer")
    assert '"error":true' in r.text and "private" not in r.text and "done" not in r.text


async def test_upstream_parser(monkeypatch):
    client = httpx.AsyncClient

    def upstream(req):
        assert req.headers["authorization"] == "Bearer fixture-only"
        return httpx.Response(
            200, text='data: {"choices":[{"delta":{"content":"你好"}}]}\n\ndata: [DONE]\n\n'
        )

    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kwargs: client(transport=httpx.MockTransport(upstream))
    )
    cfg = Settings(ai_base_url="https://example.invalid/v1", ai_api_key=SecretStr("fixture-only"))
    assert [t async for t in service.generate(cfg, [])] == ["你好"]


async def test_only_configured_user_bypasses_both_windows(monkeypatch):
    owner = uuid4()
    other = uuid4()
    cfg = Settings(ai_unlimited_user_id=str(owner))
    calls = []

    class FullQuota:
        async def eval(self, script, count, user_key, day_key, *args):
            calls.append((user_key, day_key))
            return 50

    monkeypatch.setattr(service, "get_redis", FullQuota)
    for _ in range(5):
        assert await service.reserve(owner, cfg) == 0
    assert not calls
    assert await service.reserve(other, cfg) == 50
    assert calls[0][0] == f"campus:ai:user:{other}"
    assert calls[0][1].startswith("campus:ai:day:")
    cfg.ai_unlimited_user_id = ""
    assert await service.reserve(owner, cfg) == 50
    assert len(calls) == 2


async def test_chat_context(site, monkeypatch):
    async def record(cfg, messages):
        site.calls.extend(messages)
        yield "回答"

    monkeypatch.setattr(service, "generate", record)
    body = {
        "question": " 再举个例子 ",
        "history": [{"question": "问 a@example.com", "answer": "答"}],
    }
    r = await site.client.post("/api/v1/ai/chat", json=body)
    assert r.status_code == 200 and '"done":true' in r.text
    assert [x["role"] for x in site.calls] == ["system", "user", "assistant", "user"]
    assert "@example.com" not in site.calls[1]["content"]
    assert site.calls[-1]["content"] == "再举个例子"


async def test_chat_guards(site):
    url = "/api/v1/ai/chat"
    for data in (
        {"question": "  "},
        {"question": "a" * 2001},
        {"question": "x", "role": "system"},
        {"question": "x", "history": [{"question": "a", "answer": "b"}] * 4},
    ):
        assert (await site.client.post(url, json=data)).status_code == 422
    data = {"question": "什么是事务"}
    site.retry = 15
    assert (await site.client.post(url, json=data)).status_code == 429
    site.cfg.ai_enabled = False
    assert (await site.client.post(url, json=data)).status_code == 503
    site.app.dependency_overrides.pop(get_current_user)
    assert (await site.client.post(url, json=data)).status_code == 401
    assert not site.calls
