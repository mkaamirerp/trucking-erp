"""Public lookups are rate limited like workspace-intake/check-email, answers unchanged; tenant/{slug} hides db_status."""
from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

pytestmark = pytest.mark.asyncio
P = "/api/v1/public"


@pytest.fixture
async def client():
    from app.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.mark.parametrize(
    "path",
    [
        f"{P}/check-signup-email?email=test-limit-a@example.com",
        f"{P}/check-signup-phone?phone=5195550177",
        f"{P}/check-slug-availability?slug=test-limit-slug",
    ],
)
async def test_lookup_is_limited_after_eight_identical_calls(client, path) -> None:
    codes = [(await client.get(path)).status_code for _ in range(10)]
    assert codes[:8] == [200] * 8 and codes[8:] == [429, 429], codes


async def test_tenant_status_has_no_db_status(client) -> None:
    r = await client.get(f"{P}/tenant/demo")
    assert r.status_code == 200 and "db_status" not in r.json() and r.json()["ready"] is True
