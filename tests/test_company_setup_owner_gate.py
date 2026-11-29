"""All four company-setup routes need the signed-in Owner of the workspace named by the Host (demo company)."""
from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from tests.support.company_setup_sessions import DEMO_HOST, OTHER_HOST, demo_sessions

pytestmark = pytest.mark.asyncio

BASE = "/api/v1/public/company-setup"


@pytest.fixture
async def client():
    from app.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def _call_all(client, headers: dict) -> dict[str, int]:
    """Valid bodies on purpose, so the answer comes from the session check, not from body validation."""
    return {
        "prefill": (await client.get(f"{BASE}/prefill", headers=headers)).status_code,
        "document": (await client.get(f"{BASE}/document?storage_key=demo/company_docs/x.pdf", headers=headers)).status_code,
        "w9-upload": (
            await client.post(f"{BASE}/w9-upload", files={"file": ("w9.pdf", b"%PDF-1.4", "application/pdf")}, headers=headers)
        ).status_code,
        "save": (await client.post(BASE, json={"save_for_later": True}, headers=headers)).status_code,
    }


async def test_no_session_is_401_on_all_four(client) -> None:
    assert set((await _call_all(client, {"host": DEMO_HOST})).values()) == {401}


async def test_staff_who_is_not_the_owner_is_403_on_all_four(client) -> None:
    staff = (await demo_sessions()).get("staff")
    if staff is None:
        pytest.skip("demo has no active non-owner staff member")
    got = await _call_all(client, {"host": DEMO_HOST, **staff})
    assert got == {"prefill": 403, "document": 403, "w9-upload": 403, "save": 403}, got


async def test_owner_of_one_company_on_another_companys_host_is_403_on_all_four(client) -> None:
    owner = (await demo_sessions())["owner"]
    got = await _call_all(client, {"host": OTHER_HOST, **owner})
    assert got == {"prefill": 403, "document": 403, "w9-upload": 403, "save": 403}, got


async def test_owner_on_own_host_can_read_prefill(client) -> None:
    owner = (await demo_sessions())["owner"]
    r = await client.get(f"{BASE}/prefill", headers={"host": DEMO_HOST, **owner})
    assert r.status_code == 200, r.text
