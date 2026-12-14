"""Company Email OAuth sending, end to end on a disposable PostgreSQL (throwaway group: ``tools/run_tests.sh --throwaway``).

REAL: the tenant schema built by the migrations, the real application code (accounts, mailbox_setup, worker, requests), the real
HTTP client code (the provider calls go through ``httpx.MockTransport``), and, for the SMTP regression, a real local SMTP server.
SIMULATED: Google and Microsoft themselves (the mock checks every request and answers like the providers). So this proves our code,
not that a real Google or Microsoft account works: that is the separate real-credentials check.
"""
from __future__ import annotations

import base64
import dataclasses
import hashlib
import json
import ssl
import sys
from email import message_from_bytes
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.db_url import to_async_pg_url
from app.services.email_send import accounts, mailbox_setup as ms, oauth, settings as es, worker as wk
from app.services.email_send.oauth_transport import OAuthSession
from app.services.email_send.requests import Recipient, create_request
from app.services.email_send.transport import SmtpSession
from tests.test_migration_boundary_db import _alembic, _db_url, pytestmark, scratch_db  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "docs/email/validation"))
from sink import Sink  # noqa: E402

T, T2, USER = 3001, 3002, 7
MASTER_KEY = b"disposable-test-master-key-not-secret"
PAYROLL, DISPATCH, MAIN = "payroll@northline-freight.example", "dispatch@northline-freight.example", "office@northline-freight.example"


class Providers:
    """Simulated Google + Microsoft: token endpoints, Gmail send, Graph sendMail. One refresh token per mailbox."""

    def __init__(self):
        self.refresh_tokens = {}          # refresh token -> address it belongs to
        self.revoked: set[str] = set()
        self.rotate_to: dict[str, str] = {}
        self.sent: list[dict] = []        # {"via": "gmail"|"graph", "account": address, "raw": bytes}
        self.refresh_calls: list[str] = []
        self.access = {}
        self.send_status = {}

    def grant(self, address: str, refresh_token: str):
        self.refresh_tokens[refresh_token] = address

    def handler(self, req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if url in (oauth.GOOGLE_TOKEN_URL,) or url.endswith("/oauth2/v2.0/token"):
            f = parse_qs(req.content.decode())
            rt = f["refresh_token"][0]
            self.refresh_calls.append(rt)
            if rt in self.revoked or rt not in self.refresh_tokens:
                return httpx.Response(400, json={"error": "invalid_grant"})
            at = f"AT-{len(self.refresh_calls)}-{self.refresh_tokens[rt]}"
            self.access[at] = self.refresh_tokens[rt]
            body = {"access_token": at, "expires_in": 3599}
            if rt in self.rotate_to:
                new = self.rotate_to.pop(rt)
                self.refresh_tokens[new] = self.refresh_tokens[rt]
                body["refresh_token"] = new
            return httpx.Response(200, json=body)
        who = self.access.get(req.headers.get("authorization", "").removeprefix("Bearer "))
        if who is None:
            return httpx.Response(401, json={"error": "bad token"})
        if url == "https://gmail.googleapis.com/gmail/v1/users/me/messages/send":
            raw = base64.urlsafe_b64decode(json.loads(req.content)["raw"])
            via, ok = "gmail", 200
        elif url == "https://graph.microsoft.com/v1.0/me/sendMail":
            raw, via, ok = base64.b64decode(req.content), "graph", 202
        else:
            return httpx.Response(404)
        if who in self.send_status:
            return httpx.Response(self.send_status[who], json={"error": {"message": "x"}})
        self.sent.append({"via": via, "account": who, "raw": raw})
        return httpx.Response(ok, json={"id": "m"} if ok == 200 else None)

    def factory(self):
        client = httpx.Client(transport=httpx.MockTransport(self.handler))
        return lambda provider, rt, sender, timeout=30.0: OAuthSession(provider, rt, sender, timeout, client=client)


@pytest.fixture(autouse=True)
def configured(monkeypatch):
    for k, v in (("email_oauth_google_client_id", "g-client"), ("email_oauth_google_client_secret", "g-secret"),
                 ("email_oauth_microsoft_client_id", "m-client"), ("email_oauth_microsoft_client_secret", "m-secret")):
        monkeypatch.setattr(settings, k, v, raising=False)


@pytest_asyncio.fixture
async def db(scratch_db):  # noqa: F811
    url = _db_url(scratch_db())
    done = _alembic("alembic_tenant.ini", "ALEMBIC_TENANT_DATABASE_URL", url, "upgrade", "head")
    assert done.returncode == 0, done.stderr[-2000:]
    engine = create_async_engine(to_async_pg_url(url))
    maker = async_sessionmaker(engine, expire_on_commit=False)
    async with maker() as s:
        for tenant in (T, T2):
            vid = (await s.execute(text("""INSERT INTO email_template_versions (tenant_id,template_key,version,origin,subject_blocks,body_blocks,button_label,created_by_user_id)
                VALUES (:t,'settlement_statement',1,'system_default',CAST(:s AS jsonb),CAST(:b AS jsonb),'View statement',1) RETURNING id"""),
                {"t": tenant, "s": json.dumps([{"t": "text", "v": "Your statement for "}, {"t": "param", "k": "period"}]),
                 "b": json.dumps([{"t": "text", "v": "Hello "}, {"t": "param", "k": "name"}, {"t": "text", "v": ", your statement is ready."}])})).scalar()
            await s.execute(text("UPDATE email_template_versions SET state='published', content_sha256=:h, published_at=now(), published_by_user_id=1 WHERE id=:i"),
                            {"h": hashlib.sha256(f"{tenant}".encode()).hexdigest(), "i": vid})
            await s.execute(text("INSERT INTO email_templates (tenant_id,template_key,active_version_id) VALUES (:t,'settlement_statement',:v)"), {"t": tenant, "v": vid})
        await s.commit()
        yield s
    await engine.dispose()


async def one(db, sql, **p):
    return (await db.execute(text(sql), p)).scalar()


async def rows(db, sql, **p):
    return (await db.execute(text(sql), p)).all()


async def connect(db, prov, store, provider, address, rt, *, master=False, depts=(), mailbox_id=None, tenant=T):
    prov.grant(address, rt)
    return await accounts.save_oauth_account(db, tenant, USER, store, provider=provider, refresh_token=rt, mailbox_id=mailbox_id, email=address,
                                             departments=list(depts), is_master=master, oauth_factory=prov.factory())


async def send(db, prov, store, key, module="payroll", tenant=T, to="maria.santos@example.org"):
    rid = await create_request(db, tenant_id=tenant, module=module, business_event_key=key, source_module=module, source_type="statement", source_id=key,
                               template_key="settlement_statement", params={"name": "Maria Santos", "period": "Dec 1-15", "link_url": "https://app.example/s/1"},
                               recipients=[Recipient("to", to)], actor_user_id=USER)
    await wk.run_once(db, tenant, "w-1", store, payload_master=MASTER_KEY, oauth_factory=prov.factory())
    return rid, await one(db, "SELECT state FROM email_send_requests WHERE id=:i", i=rid)


@pytest.mark.asyncio
async def test_google_master_connects_tests_itself_and_sends_through_gmail_api(db):
    prov, store = Providers(), ms.LocalCredentialStore()
    r = await connect(db, prov, store, "google", MAIN, "RT-main", master=True)
    assert r["ok"] and r["error_class"] is None
    cfg = (await rows(db, "SELECT c.transport, c.auth, c.host, c.port, c.sender_address, c.state, g.kind FROM mailbox_connection_configs c JOIN mailbox_credential_generations g ON g.id=c.credential_generation_id WHERE c.mailbox_id=:m", m=r["mailbox_id"]))[0]
    assert tuple(cfg) == ("gmail_api", "oauth2", None, None, MAIN, "active", "oauth_refresh_token")
    assert [(s["via"], s["account"]) for s in prov.sent] == [("gmail", MAIN)]                  # the real test message went to the account itself
    assert await one(db, "SELECT is_master FROM tenant_email_mailboxes WHERE id=:i", i=r["mailbox_id"]) is True
    # nothing about the token is in the database; only the credential-store reference
    assert "RT-main" not in json.dumps([list(x) for x in await rows(db, "SELECT * FROM mailbox_credential_generations")], default=str)
    rid, state = await send(db, prov, store, "evt-1")
    assert state == "accepted"
    msg = message_from_bytes(prov.sent[-1]["raw"])
    assert msg["From"].endswith(f"<{MAIN}>") and msg["To"] == "maria.santos@example.org" and "Dec 1-15" in msg["Subject"]
    assert await one(db, "SELECT outcome FROM email_send_attempts WHERE request_id=:r", r=rid) == "accepted"


@pytest.mark.asyncio
async def test_microsoft_department_account_routes_and_sends_through_graph(db):
    prov, store = Providers(), ms.LocalCredentialStore()
    r = await connect(db, prov, store, "microsoft", PAYROLL, "RT-pay", depts=["payroll"])
    assert r["ok"]
    assert await one(db, "SELECT transport FROM mailbox_connection_configs WHERE mailbox_id=:m", m=r["mailbox_id"]) == "graph"
    assert (await rows(db, "SELECT module FROM mailbox_module_routes WHERE mailbox_id=:m", m=r["mailbox_id"])) == [("payroll",)]
    rid, state = await send(db, prov, store, "evt-2")
    assert state == "accepted" and prov.sent[-1]["via"] == "graph" and prov.sent[-1]["account"] == PAYROLL


@pytest.mark.asyncio
async def test_several_independent_mailboxes_per_provider_each_use_their_own_token(db):
    prov, store = Providers(), ms.LocalCredentialStore()
    await connect(db, prov, store, "google", MAIN, "RT-main", master=True)
    await connect(db, prov, store, "google", PAYROLL, "RT-pay", depts=["payroll"])
    await connect(db, prov, store, "google", DISPATCH, "RT-dis", depts=["dispatch"])
    prov.sent.clear()
    await send(db, prov, store, "e-pay", module="payroll")
    await send(db, prov, store, "e-dis", module="dispatch")
    await send(db, prov, store, "e-hr", module="hr")                                          # no own account: the master
    assert [s["account"] for s in prov.sent] == [PAYROLL, DISPATCH, MAIN]
    for s in prov.sent:
        assert message_from_bytes(s["raw"])["From"].endswith(f"<{s['account']}>")
    assert await one(db, "SELECT count(DISTINCT ssm_name) FROM mailbox_credential_generations") == 3


@pytest.mark.asyncio
async def test_failed_sign_in_test_leaves_the_working_configuration_untouched(db):
    prov, store = Providers(), ms.LocalCredentialStore()
    first = await connect(db, prov, store, "google", PAYROLL, "RT-1", depts=["payroll"])
    active = await one(db, "SELECT active_config_id FROM mailbox_connections WHERE mailbox_id=:m AND direction='out'", m=first["mailbox_id"])
    prov.revoked.add("RT-2")
    again = await connect(db, prov, store, "google", PAYROLL, "RT-2", depts=["payroll"], mailbox_id=first["mailbox_id"])
    assert again["ok"] is False and again["error_class"] == "reauthorization_required"
    assert await one(db, "SELECT active_config_id FROM mailbox_connections WHERE mailbox_id=:m AND direction='out'", m=first["mailbox_id"]) == active
    assert await one(db, "SELECT state FROM mailbox_connection_configs WHERE id=:i", i=active) == "active"
    rid, state = await send(db, prov, store, "evt-3")
    assert state == "accepted"                                                                  # the old connection still works


@pytest.mark.asyncio
async def test_new_sign_in_for_an_existing_account_supersedes_the_old_token(db):
    prov, store = Providers(), ms.LocalCredentialStore()
    a = await connect(db, prov, store, "google", PAYROLL, "RT-old", depts=["payroll"])
    b = await connect(db, prov, store, "google", PAYROLL, "RT-new", depts=["payroll"], mailbox_id=a["mailbox_id"])
    assert b["ok"] and b["mailbox_id"] == a["mailbox_id"]
    assert sorted(x[0] for x in await rows(db, "SELECT state FROM mailbox_connection_configs WHERE mailbox_id=:m", m=a["mailbox_id"])) == ["active", "superseded"]
    prov.refresh_calls.clear()
    await send(db, prov, store, "evt-4")
    assert prov.refresh_calls == ["RT-new"]


@pytest.mark.asyncio
async def test_rotated_microsoft_refresh_token_is_stored_and_used_next(db):
    prov, store = Providers(), ms.LocalCredentialStore()
    r = await connect(db, prov, store, "microsoft", PAYROLL, "RT-1", depts=["payroll"])
    prov.rotate_to["RT-1"] = "RT-2"
    await send(db, prov, store, "evt-5")
    seq, ver = (await rows(db, "SELECT rotation_seq, ssm_version FROM mailbox_credential_generations WHERE mailbox_id=:m", m=r["mailbox_id"]))[0]
    assert (seq, ver) == (1, 2)
    prov.refresh_calls.clear()
    await send(db, prov, store, "evt-6")
    assert prov.refresh_calls == ["RT-2"]


@pytest.mark.asyncio
async def test_revoked_sign_in_blocks_sending_and_marks_the_account_for_re_sign_in(db):
    prov, store = Providers(), ms.LocalCredentialStore()
    r = await connect(db, prov, store, "google", PAYROLL, "RT-1", depts=["payroll"])
    prov.revoked.add("RT-1")
    rid, state = await send(db, prov, store, "evt-7")
    assert state == "blocked"
    assert await one(db, "SELECT state_reason FROM email_send_requests WHERE id=:i", i=rid) == "reauthorization_required"
    assert (await rows(db, "SELECT health, last_error_class FROM mailbox_connections WHERE mailbox_id=:m AND direction='out'", m=r["mailbox_id"]))[0] == ("failed", "reauthorization_required")
    assert await one(db, "SELECT health FROM mailbox_credential_generations WHERE mailbox_id=:m", m=r["mailbox_id"]) == "needs_reauthorization"
    box = [b for b in (await es.overview(db, T))["mailboxes"] if b["id"] == r["mailbox_id"]][0]
    assert (box["status"], box["transport"], box["auth"], box["last_error_class"]) == ("bad", "gmail_api", "oauth2", "reauthorization_required")
    # nothing was sent from another address: the request is blocked, not rerouted (failed account = on hold)
    assert not [s for s in prov.sent if s["account"] != PAYROLL]


@pytest.mark.asyncio
async def test_provider_rejection_is_not_retried_and_a_server_error_is_retried_later(db):
    prov, store = Providers(), ms.LocalCredentialStore()
    await connect(db, prov, store, "google", PAYROLL, "RT-1", depts=["payroll"])
    prov.send_status[PAYROLL] = 403
    rid, state = await send(db, prov, store, "evt-8")
    assert state == "rejected"
    prov.send_status[PAYROLL] = 503
    rid2, state2 = await send(db, prov, store, "evt-9")
    assert state2 == "deferred" and await one(db, "SELECT next_attempt_at IS NOT NULL FROM email_send_requests WHERE id=:i", i=rid2)


@pytest.mark.asyncio
async def test_test_button_retests_the_signed_in_account_and_sends_a_message(db):
    prov, store = Providers(), ms.LocalCredentialStore()
    r = await connect(db, prov, store, "microsoft", PAYROLL, "RT-1", depts=["payroll"])
    prov.sent.clear()
    ok, err = await ms.retest_active(db, T, r["mailbox_id"], store, send_to=PAYROLL, oauth_factory=prov.factory())
    assert ok and err is None and [(s["via"], s["account"]) for s in prov.sent] == [("graph", PAYROLL)]
    prov.revoked.add("RT-1")
    ok, err = await ms.retest_active(db, T, r["mailbox_id"], store, send_to=PAYROLL, oauth_factory=prov.factory())
    assert (ok, err) == (False, "reauthorization_required")


@pytest.mark.asyncio
async def test_edit_departments_of_a_signed_in_account_keeps_the_sign_in(db):
    prov, store = Providers(), ms.LocalCredentialStore()
    r = await connect(db, prov, store, "google", PAYROLL, "RT-1", depts=["payroll"])
    cfg_before = await one(db, "SELECT active_config_id FROM mailbox_connections WHERE mailbox_id=:m AND direction='out'", m=r["mailbox_id"])
    # the page sends no host and no password for a signed-in account (SMTP code path, unchanged signature)
    sink_tf = lambda s: (_ for _ in ()).throw(AssertionError("no SMTP for a signed-in account"))        # noqa: E731
    e = await accounts.save_account(db, T, USER, store, mailbox_id=r["mailbox_id"], email=PAYROLL, password="", host="", port=587, security="starttls",
                                    departments=["payroll", "accounting"], is_master=False, transport_factory=sink_tf, oauth_factory=prov.factory())
    assert e["ok"] and await one(db, "SELECT active_config_id FROM mailbox_connections WHERE mailbox_id=:m AND direction='out'", m=r["mailbox_id"]) == cfg_before
    assert sorted(x[0] for x in await rows(db, "SELECT module FROM mailbox_module_routes WHERE mailbox_id=:m", m=r["mailbox_id"])) == ["accounting", "payroll"]


@pytest.mark.asyncio
async def test_switching_a_signed_in_account_to_a_password_needs_the_password(db):
    prov, store = Providers(), ms.LocalCredentialStore()
    r = await connect(db, prov, store, "google", PAYROLL, "RT-1", depts=["payroll"])
    with pytest.raises(ms.SetupError) as e:
        await accounts.save_account(db, T, USER, store, mailbox_id=r["mailbox_id"], email=PAYROLL, password="", host="smtp.gmail.com", port=587, security="starttls",
                                    departments=["payroll"], is_master=False)
    assert e.value.code == "password_required"


@pytest.mark.asyncio
async def test_tenant_isolation_a_company_never_sees_or_uses_another_companys_signed_in_account(db):
    prov, store = Providers(), ms.LocalCredentialStore()
    await connect(db, prov, store, "google", PAYROLL, "RT-a", depts=["payroll"], tenant=T)
    assert (await es.overview(db, T2))["mailboxes"] == []
    rid, state = await send(db, prov, store, "evt-iso", tenant=T2)
    assert state == "blocked" and not [s for s in prov.sent if s["account"] == PAYROLL and "evt-iso" in str(s["raw"])]


@pytest.mark.asyncio
async def test_smtp_password_accounts_still_work_unchanged(db):
    """Regression: the existing SMTP path (discovery, STARTTLS login, test message, activate, send) against a real local SMTP server."""
    sink = Sink(); sink.any_user = True
    ctx = ssl.create_default_context(cafile=sink.cafile)
    tf = lambda s: SmtpSession(dataclasses.replace(s, ssl_context=ctx))                          # noqa: E731
    store = ms.LocalCredentialStore()
    r = await accounts.save_account(db, T, USER, store, mailbox_id=None, email=PAYROLL, password=sink.password, host="localhost", port=sink.port, security="starttls",
                                    departments=["payroll"], is_master=False, transport_factory=tf)
    assert r["ok"]
    assert (await rows(db, "SELECT transport, auth FROM mailbox_connection_configs WHERE mailbox_id=:m", m=r["mailbox_id"]))[0] == ("smtp", "password")
    assert len(sink.messages) == 1                                                                # the test message to the account itself
    rid = await create_request(db, tenant_id=T, module="payroll", business_event_key="smtp-1", source_module="payroll", source_type="statement", source_id="1",
                               template_key="settlement_statement", params={"name": "Maria", "period": "Dec", "link_url": "https://app.example/s/1"},
                               recipients=[Recipient("to", "maria.santos@example.org")], actor_user_id=USER)
    await wk.run_once(db, T, "w-1", store, transport_factory=tf, payload_master=MASTER_KEY)
    assert await one(db, "SELECT state FROM email_send_requests WHERE id=:i", i=rid) == "accepted" and len(sink.messages) == 2
    # a wrong password still fails cleanly and leaves the working configuration alone
    bad = await accounts.save_account(db, T, USER, store, mailbox_id=r["mailbox_id"], email=PAYROLL, password="wrong", host="localhost", port=sink.port, security="starttls",
                                      departments=["payroll"], is_master=False, transport_factory=tf)
    assert bad["ok"] is False and bad["error_class"] == "auth_failed"
