from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest

from app.contexts.identity.interfaces.api.deps import get_current_user
from app.main import create_app


@pytest.mark.parametrize("resource", ["users", "questions", "answers"])
async def test_admin_delete_denies_guests_and_non_admins(resource):
    app = create_app()
    url = f"/api/v1/admin/{resource}/{uuid4()}"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as c:
        assert (await c.delete(url)).status_code == 401
        for role in ("student", "ta", "teacher"):
            user = SimpleNamespace(id=uuid4(), role=role)
            app.dependency_overrides[get_current_user] = lambda user=user: user
            assert (await c.delete(url)).status_code == 403


async def test_admin_delete_self_denied():
    app = create_app()
    user = SimpleNamespace(id=uuid4(), role="admin")
    app.dependency_overrides[get_current_user] = lambda: user
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as c:
        assert (await c.delete(f"/api/v1/admin/users/{user.id}")).status_code == 409
