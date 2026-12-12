"""Company email through the real HTTP routes of the real app, on a real Postgres built by the migrations (throwaway group).

Simulated: the SMTP library, DNS and the platform secret store (see tests/test_company_email.py). So this proves the
workflow, validation, tenant isolation and what the API returns, NOT delivery by a real mail server."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from tests.test_company_email import (  # noqa: F401  (fixtures and helpers shared with the service tests)
    A, B, FakeSMTP, add_person, company_sends, env, fake_network, last_message, pytestmark, scratch_copy, tenant_template,
)

BASE = "/api/v1/admin/company-email"
PASSWORD = "Sup3r-Secret-Pw"
NEW = dict(sender_name="Alpha HR", sender_email="hr@alpha.test", description="HR and onboarding", smtp_host="smtp.alpha.test", smtp_port=587,
           smtp_username="hr@alpha.test", encryption="starttls", smtp_password=PASSWORD)


@pytest_asyncio.fixture
async def api(env):  # noqa: F811
    from app.core.database import get_db
    from app.deps.auth import CurrentUser, get_current_user
    from app.deps.tenant import require_tenant, require_tenant_slug
    from app.deps.tenant_db import get_tenant_db
    from app.core.config import settings
    from app.main import app

    from sqlalchemy import select

    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformTenant
    from app.utils.jwt_auth import create_access_token

    async with AsyncSessionLocal() as pdb:  # the seeded throwaway workspace the host name and token belong to
        workspace = await pdb.scalar(select(PlatformTenant).where(PlatformTenant.slug == "pytest"))
    token = create_access_token(user_id=7, tenant_id=int(workspace.id), tenant_slug="pytest", roles=["TENANT_ADMIN"], sv=1)
    state = SimpleNamespace(tenant=A, role="TENANT_ADMIN")

    async def tenant_db():
        async with env.maker() as session:
            yield session

    async def platform_db():
        yield SimpleNamespace()

    def user():
        return CurrentUser(SimpleNamespace(id=7), SimpleNamespace(id=state.tenant, slug=f"t{state.tenant}"), state.role, 7, person=None)

    app.dependency_overrides.update({get_current_user: user, require_tenant: lambda: state.tenant, require_tenant_slug: lambda: f"t{state.tenant}",
                                     get_tenant_db: tenant_db, get_db: platform_db})
    async with AsyncClient(transport=ASGITransport(app=app), base_url=f"http://pytest.{settings.base_domain}",
                           headers={"Authorization": f"Bearer {token}"}) as client:
        client.state = state
        yield client
    app.dependency_overrides.clear()


async def test_add_save_test_activate_edit_disable_and_map_through_the_real_routes(api, env):
    seen: list[str] = []

    def keep(response):
        seen.append(response.text)
        return response

    assert keep(await api.get(f"{BASE}/overview")).json()["mailboxes"] == []
    created = keep(await api.post(f"{BASE}/mailboxes", json=NEW))  # Add mailbox + Save
    assert created.status_code == 201, created.text
    box = created.json()
    assert (box["status"], box["is_active"], box["usable"], box["has_password"], box["provider"], box["config_version"]) == ("NOT_TESTED", False, False, True, "SMTP", 1)
    assert "smtp_password" not in box
    refused = keep(await api.post(f"{BASE}/mailboxes/{box['id']}/activate"))  # cannot activate an untested mailbox
    assert refused.status_code == 422 and "test email" in refused.json()["detail"]

    tested = keep(await api.post(f"{BASE}/mailboxes/{box['id']}/test", json={"recipient": "owner@example.com", "expected_version": 1})).json()  # Test
    assert tested["status"] == "READY" and tested["verified"] and not tested["is_active"] and tested["last_success_at"]
    assert last_message()["To"] == "owner@example.com"
    activated = keep(await api.post(f"{BASE}/mailboxes/{box['id']}/activate")).json()  # Activate
    assert activated["is_active"] and activated["usable"]

    mapping = keep(await api.put(f"{BASE}/mappings", json={"assignments": {"hr": box["id"], "onboarding": box["id"]}}))  # Module Mapping
    assert mapping.json() == {"hr": box["id"], "onboarding": box["id"]}
    overview = keep(await api.get(f"{BASE}/overview")).json()
    assert [p["code"] for p in overview["purposes"]] == ["general", "onboarding", "hr", "dispatch", "payroll", "accounting", "management"]
    assert overview["mappings"] == {"hr": box["id"], "onboarding": box["id"]} and overview["mailboxes"][0]["usable"]

    edited = keep(await api.put(f"{BASE}/mailboxes/{box['id']}", json={**NEW, "smtp_password": None, "smtp_port": 465, "encryption": "ssl", "expected_version": 1})).json()  # Edit
    assert (edited["config_version"], edited["status"], edited["verified"], edited["usable"], edited["is_active"]) == (2, "NOT_TESTED", False, False, True)
    stale = keep(await api.put(f"{BASE}/mailboxes/{box['id']}", json={**NEW, "smtp_password": None, "expected_version": 1}))
    assert stale.status_code == 409  # a second admin with the old screen
    stale_test = keep(await api.post(f"{BASE}/mailboxes/{box['id']}/test", json={"recipient": "owner@example.com", "expected_version": 1}))
    assert stale_test.status_code == 409
    again = keep(await api.post(f"{BASE}/mailboxes/{box['id']}/test", json={"recipient": "owner@example.com", "expected_version": 2})).json()
    assert again["usable"] and company_sends()[-1].port == 465

    disabled = keep(await api.post(f"{BASE}/mailboxes/{box['id']}/disable")).json()  # Disable
    assert not disabled["is_active"] and not disabled["usable"] and disabled["verified"]
    from app.utils.email import CompanyMailNotConfigured, send_company_email
    with pytest.raises(CompanyMailNotConfigured) as err:
        await send_company_email("daniel@example.com", "Offer", "Hello", tenant_id=A, purpose="hr")
    assert err.value.code == "mailbox_inactive"
    assert PASSWORD not in "".join(seen)  # in no response, at any step


async def test_validation_errors_are_plain_and_nothing_is_saved(api):
    for bad, word in (({"sender_email": "nobody"}, "Sender email"), ({"smtp_host": "localhost"}, "full server name"), ({"smtp_host": "169.254.169.254"}, "not an IP"),
                      ({"smtp_host": "intranet.test"}, "private or internal"), ({"smtp_host": "metadata.test"}, "private or internal"),
                      ({"smtp_port": 22}, "port"), ({"encryption": "none"}, "STARTTLS"), ({"smtp_host": "no-such-host.test"}, "Could not find"),
                      ({"smtp_password": None}, "password")):
        response = await api.post(f"{BASE}/mailboxes", json={**NEW, **bad})
        assert response.status_code == 422 and word in response.json()["detail"], (bad, response.text)
    assert (await api.get(f"{BASE}/overview")).json()["mailboxes"] == []
    duplicate = await api.post(f"{BASE}/mailboxes", json=NEW)
    assert duplicate.status_code == 201
    assert "already has a mailbox" in (await api.post(f"{BASE}/mailboxes", json={**NEW, "sender_email": "HR@alpha.test"})).json()["detail"]


async def test_only_an_admin_can_manage_company_email(api):
    box = (await api.post(f"{BASE}/mailboxes", json=NEW)).json()
    api.state.role = "DISPATCHER"
    calls = [("get", "/overview", None), ("post", "/mailboxes", NEW), ("put", f"/mailboxes/{box['id']}", NEW),
             ("post", f"/mailboxes/{box['id']}/test", {"recipient": "a@example.com"}), ("post", f"/mailboxes/{box['id']}/activate", None),
             ("post", f"/mailboxes/{box['id']}/disable", None), ("put", "/mappings", {"assignments": {}}), ("get", f"/mailboxes/{box['id']}/access", None),
             ("put", f"/mailboxes/{box['id']}/access/1", None), ("delete", f"/mailboxes/{box['id']}/access/1", None), ("get", "/people/1/access", None),
             ("get", "/people?q=jo", None)]
    for method, path, body in calls:
        response = await api.request(method.upper(), f"{BASE}{path}", json=body)
        assert response.status_code == 403, (method, path, response.status_code)


async def test_another_companys_mailbox_id_is_not_found_on_every_route(api):
    box = (await api.post(f"{BASE}/mailboxes", json=NEW)).json()
    api.state.tenant = B  # the signed-in company is now Beta
    assert (await api.get(f"{BASE}/overview")).json()["mailboxes"] == []
    for method, path, body in (("put", f"/mailboxes/{box['id']}", NEW), ("post", f"/mailboxes/{box['id']}/test", {"recipient": "a@example.com"}),
                               ("post", f"/mailboxes/{box['id']}/activate", None), ("post", f"/mailboxes/{box['id']}/disable", None),
                               ("get", f"/mailboxes/{box['id']}/access", None), ("put", f"/mailboxes/{box['id']}/access/1", None),
                               ("delete", f"/mailboxes/{box['id']}/access/1", None), ("put", "/mappings", {"assignments": {"hr": box["id"]}})):
        response = await api.request(method.upper(), f"{BASE}{path}", json=body)
        assert response.status_code == 404, (method, path, response.status_code, response.text)
    # a client-supplied tenant id is ignored: the company comes from the sign-in, so extra fields change nothing
    forged = await api.post(f"{BASE}/mailboxes", json={**NEW, "tenant_id": A, "sender_email": "x@beta.test"})
    assert forged.status_code == 201
    api.state.tenant = A
    assert [m["sender_email"] for m in (await api.get(f"{BASE}/overview")).json()["mailboxes"]] == ["hr@alpha.test"]


async def test_access_routes_and_people_search(api, env):
    box = (await api.post(f"{BASE}/mailboxes", json=NEW)).json()
    john, mary = await add_person(env, A, "John", "Smith"), await add_person(env, A, "Mary", "Jones")
    stranger = await add_person(env, B, "Bea", "Beta")
    names = [p["name"] for p in (await api.get(f"{BASE}/people?q=jo")).json()]
    assert names == ["Mary Jones", "John Smith"]  # ordered by last name; Beta's people never appear
    assert (await api.put(f"{BASE}/mailboxes/{box['id']}/access/{john.id}")).status_code == 204
    assert (await api.put(f"{BASE}/mailboxes/{box['id']}/access/{john.id}")).status_code == 204  # idempotent
    assert (await api.put(f"{BASE}/mailboxes/{box['id']}/access/{stranger.id}")).status_code == 404  # another company's person
    assert [p["name"] for p in (await api.get(f"{BASE}/mailboxes/{box['id']}/access")).json()] == ["John Smith"]
    assert [m["sender_email"] for m in (await api.get(f"{BASE}/people/{john.id}/access")).json()] == ["hr@alpha.test"]
    assert (await api.get(f"{BASE}/people/{stranger.id}/access")).status_code == 404
    assert (await api.delete(f"{BASE}/mailboxes/{box['id']}/access/{john.id}")).status_code == 204
    assert (await api.get(f"{BASE}/mailboxes/{box['id']}/access")).json() == [] and (await api.get(f"{BASE}/people/{john.id}/access")).json() == []
    assert mary.id
