"""WhatsApp test transport, throwaway group. Real: tenant migrations, service, routes, signature check. Simulated: Meta and AWS."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
from types import SimpleNamespace

import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.authz.routes import PUBLIC_ROUTES, binding_for
from app.core.db_url import to_async_pg_url
from app.deps.tenant import require_tenant, require_tenant_slug
from app.deps.tenant_db import get_tenant_db
from app.middleware.tenant_context import PUBLIC_AUTH_PATHS
from app.routers import whatsapp as routes
from app.services.whatsapp import service
from app.services.whatsapp.secrets import SecretStoreError, WhatsAppSecretStore
from tests.test_migration_boundary_db import _alembic, _db_url, pytestmark, scratch_db  # noqa: F401

T, T2 = 3001, 3002
PHONE, WABA, ME, SECRET = "111222333", "444555666", "14165550100", "test-app-secret"


class FakeSsm:
    def __init__(self):
        self.values = {}

    def put_parameter(self, Name, Value, **_):
        self.values[Name] = Value
        return {"Version": 1}

    def get_parameter(self, Name, **_):
        return {"Parameter": {"Value": self.values[Name.rsplit(":", 1)[0]]}}

    def delete_parameter(self, Name):
        self.values.pop(Name, None)


@pytest_asyncio.fixture
async def db(scratch_db):  # noqa: F811
    url = _db_url(scratch_db())
    done = _alembic("alembic_tenant.ini", "ALEMBIC_TENANT_DATABASE_URL", url, "upgrade", "head")
    assert done.returncode == 0, done.stderr[-2000:]
    engine = create_async_engine(to_async_pg_url(url))
    async with async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)() as s:
        yield s
    await engine.dispose()


def meta(sent, status=200, body=None):
    def handler(request):
        sent.append((str(request.url), json.loads(request.content or b"null"), request.headers["authorization"]))
        return httpx.Response(status, json=body or {"messages": [{"id": f"wamid.out{len(sent)}"}]})
    return httpx.MockTransport(handler)


async def connect(db, store, tenant=T):
    return await service.save_account(db, tenant, 1, store, phone_number_id=PHONE, waba_id=WABA, test_recipient="+1 416-555-0100",
                                      access_token="token-one", app_secret=SECRET, api_version="")


def event(*, messages=(), statuses=(), phone=PHONE, waba=WABA):
    return {"object": "whatsapp_business_account", "entry": [{"id": waba, "changes": [{"field": "messages", "value": {
        "metadata": {"phone_number_id": phone}, "messages": list(messages), "statuses": list(statuses)}}]}]}


@pytest.mark.asyncio
async def test_secrets_live_in_the_store_only_and_a_company_cannot_read_anothers(db):
    ssm = FakeSsm()
    store = WhatsAppSecretStore(ssm, env="demo", tenant_id=T)
    row = await connect(db, store)
    first = row.secret_name
    assert first.startswith(f"/truckerp/demo/tenants/{T}/whatsapp/") and row.test_recipient == ME
    kept = await service.save_account(db, T, 1, store, phone_number_id=PHONE, waba_id=WABA, test_recipient=ME,
                                      access_token="token-two", app_secret="", api_version="v25.0")
    value = store.get(kept.secret_name, kept.secret_version)
    assert (value["access_token"], value["app_secret"]) == ("token-two", SECRET) and first not in ssm.values
    with pytest.raises(SecretStoreError):
        WhatsAppSecretStore(ssm, env="demo", tenant_id=T2).get(kept.secret_name, 1)


@pytest.mark.asyncio
async def test_send_uses_the_template_first_then_marked_text_after_a_reply_and_statuses_only_move_forward(db):
    store, sent = WhatsAppSecretStore(FakeSsm(), env="demo", tenant_id=T), []
    account = await connect(db, store)
    first = await service.send_test(db, T, 1, store, meta(sent))
    assert sent[0][1]["to"] == ME and sent[0][1]["template"]["name"] == "hello_world" and sent[0][2] == "Bearer token-one"
    with pytest.raises(service.WhatsAppError):  # double click
        await service.send_test(db, T, 1, store, meta(sent))

    st = lambda s: {"id": first.provider_message_id, "status": s, "timestamp": "1781000000"}
    for name in ("delivered", "sent", "read", "delivered", "failed"):
        await service.record_events(db, account, event(statuses=[st(name)]))
    [row] = await service.history(db, T)
    assert row["status"] == "read"

    reply = {"from": ME, "id": "wamid.in1", "type": "text", "timestamp": str(int(row["at"].timestamp())), "text": {"body": "got it"}}
    assert (await service.record_events(db, account, event(messages=[reply])))["received"] == 1
    assert (await service.record_events(db, account, event(messages=[reply])))["received"] == 0  # repeated delivery
    from sqlalchemy import text
    await db.execute(text("UPDATE whatsapp_messages SET occurred_at = occurred_at - interval '1 minute' WHERE direction='out'"))
    await db.commit()
    await service.send_test(db, T, 1, store, meta(sent))
    assert sent[-1][1]["text"]["body"].startswith("[TruckERP TEST]")


@pytest.mark.asyncio
async def test_other_numbers_accounts_and_senders_are_ignored_and_a_refused_send_is_recorded(db):
    store = WhatsAppSecretStore(FakeSsm(), env="demo", tenant_id=T)
    account = await connect(db, store)
    msg = {"from": ME, "id": "wamid.x", "type": "text", "text": {"body": "x"}}
    for bad in (event(messages=[msg], phone="999"), event(messages=[msg], waba="999"), event(messages=[{**msg, "from": "19995550000"}])):
        assert (await service.record_events(db, account, bad))["received"] == 0
    assert await service.history(db, T) == [] and await service.history(db, T2) == []
    with pytest.raises(service.WhatsAppError) as e:
        await service.send_test(db, T, 1, store, meta([], 401, {"error": {"code": 190, "message": "expired"}}))
    assert e.value.status_code == 409
    [row] = await service.history(db, T)
    assert row["status"] == "failed" and "token" in row["error"] and "token-one" not in row["error"]


@pytest.mark.asyncio
async def test_webhook_routes_need_the_verify_token_and_a_valid_signature_and_work_only_for_a_test_company(db):
    store = WhatsAppSecretStore(FakeSsm(), env="demo", tenant_id=T)
    account = await connect(db, store)
    verify = store.get(account.secret_name, account.secret_version)["verify_token"]
    slug = SimpleNamespace(value="demo")
    app = FastAPI()
    app.include_router(routes.router)
    app.dependency_overrides.update({require_tenant: lambda: T, require_tenant_slug: lambda: slug.value,
                                     get_tenant_db: lambda: db, routes.get_store: lambda: store})
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://demo.test") as client:
        url = routes.WEBHOOK_PATH
        ok = await client.get(url, params={"hub.mode": "subscribe", "hub.verify_token": verify, "hub.challenge": "42"})
        assert (ok.status_code, ok.text) == (200, "42")
        assert (await client.get(url, params={"hub.mode": "subscribe", "hub.verify_token": "no", "hub.challenge": "42"})).status_code == 403
        raw = json.dumps(event(messages=[{"from": ME, "id": "wamid.r", "type": "text", "text": {"body": "hi"}}])).encode()
        good = "sha256=" + hmac.new(SECRET.encode(), raw, hashlib.sha256).hexdigest()
        for header in ({}, {"X-Hub-Signature-256": "sha256=" + "0" * 64}):
            assert (await client.post(url, content=raw, headers=header)).status_code == 403
        assert await service.history(db, T) == []
        for _ in range(2):
            assert (await client.post(url, content=raw, headers={"X-Hub-Signature-256": good})).status_code == 200
        assert len(await service.history(db, T)) == 1
        slug.value = "zayan"
        assert (await client.post(url, content=raw, headers={"X-Hub-Signature-256": good})).status_code == 404


@pytest.mark.asyncio
async def test_a_status_that_arrives_before_the_send_is_saved_waits_and_is_applied(db):
    store = WhatsAppSecretStore(FakeSsm(), env="demo", tenant_id=T)
    account = await connect(db, store)
    other = async_sessionmaker(db.bind, expire_on_commit=False, class_=AsyncSession)
    early: list[asyncio.Task] = []

    async def webhook():
        async with other() as second:
            acct = await service.get_account(second, T)
            return await service.record_events(second, acct, event(statuses=[{"id": "wamid.race", "status": "delivered", "timestamp": "1781000000"}]))

    async def handler(request):
        early.append(asyncio.create_task(webhook()))
        await asyncio.sleep(0.5)
        assert not early[0].done()  # waiting for the send, not dropping the status
        return httpx.Response(200, json={"messages": [{"id": "wamid.race"}]})

    await service.send_test(db, T, 1, store, httpx.MockTransport(handler))
    assert (await asyncio.wait_for(early[0], 10))["updated"] == 1
    async with other() as fresh:
        [row] = await service.history(fresh, T)
    assert row["status"] == "delivered"


def test_no_whatsapp_secret_can_reach_a_log_line_or_a_production_path():
    from app.middleware.tenant_context import redact_tokens_for_log
    from app.services.whatsapp import secrets

    line = "/api/v1/webhooks/whatsapp?hub.mode=subscribe&hub.challenge=1&hub.verify_token=SENTINEL"
    assert "SENTINEL" not in redact_tokens_for_log(line)
    assert secrets.SSM_ENV == "demo"


def test_the_webhook_is_public_and_the_admin_routes_are_not():
    assert {("GET", routes.WEBHOOK_PATH), ("POST", routes.WEBHOOK_PATH)} <= set(PUBLIC_ROUTES) and routes.WEBHOOK_PATH in PUBLIC_AUTH_PATHS
    for method, path in (("GET", "connection"), ("PUT", "connection"), ("POST", "subscribe"), ("POST", "send"), ("GET", "messages")):
        key = (method, f"/api/v1/whatsapp-test/{path}")
        assert key not in PUBLIC_ROUTES and binding_for(*key).pair is not None
