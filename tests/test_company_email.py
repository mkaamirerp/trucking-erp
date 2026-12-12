"""Company email: many mailboxes per company, module mapping, access, audit, isolation (owner 2026-12-12).

Real Postgres (the tenant schema built by the migrations, throwaway group: ``tools/run_tests.sh --throwaway``) with these
simulated parts, so nothing here proves delivery by a real mail server:
* the SMTP library (a fake that records connections, TLS contexts, logins and messages),
* DNS (fixed public addresses per test host name),
* the platform secret store (in-memory, keyed by tenant id + credential_ref).
Several companies share one scratch database and are told apart only by ``tenant_id`` (the same column every real query uses).
"""
from __future__ import annotations

import json
import smtplib
import socket
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
import pytest_asyncio
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.db_url import to_async_pg_url
from app.models.person import Person
from app.models.tenant import AuditEvent
from app.models.tenant_company_email import PURPOSES
from app.services import company_email_settings as svc
from app.services import tenant_email as te
from app.utils import email as mail
from app.utils import tenant_smtp
from tests.test_migration_boundary_db import _alembic, _db_url, _tables, pytestmark, scratch_db  # noqa: F401

A, B, C = 101, 102, 103  # three companies: five mailboxes, one mailbox, none
HOSTS = {"smtp.alpha.test": "8.8.8.8", "smtp.beta.test": "8.8.4.4", "smtp.gamma.test": "1.1.1.1", "email-smtp.system.test": "9.9.9.9",
         "intranet.test": "10.0.0.7", "metadata.test": "169.254.169.254"}


def _dns(getaddrinfo):
    """A stand-in for the socket module seen only by tenant_smtp (the database driver keeps the real one)."""
    return SimpleNamespace(getaddrinfo=getaddrinfo, SOCK_STREAM=socket.SOCK_STREAM, AF_INET=socket.AF_INET, gaierror=socket.gaierror)


class FakeSMTP:
    connections: list["FakeSMTP"] = []
    auth_fail_for: set[str] = set()
    on_send = None  # callback run while a message is being sent (to change settings mid-test)

    def __init__(self, host=None, port=None, timeout=None, context=None, **_):
        self.host, self.port, self.context, self.log, self._host = host, port, context, [], host
        FakeSMTP.connections.append(self)
        if host:
            self.connect(host, port)

    def connect(self, host, port=0):
        self.address, self.port = host, port
        self.log.append(("connect", host, port))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def ehlo(self):
        pass

    def starttls(self, context=None):
        self.context = context or self.context
        self.log.append(("starttls", self._host))

    def login(self, user, password):
        if user in FakeSMTP.auth_fail_for:
            raise smtplib.SMTPAuthenticationError(535, b"5.7.8 rejected " + password.encode())
        self.log.append(("login", user, password))

    def send_message(self, msg):
        if FakeSMTP.on_send:
            FakeSMTP.on_send()
        self.log.append(("message", msg))
        self.msg = msg

    def quit(self):
        pass

    def close(self):
        pass


def company_sends():
    return [c for c in FakeSMTP.connections if any(e[0] == "message" for e in c.log)]


def last_message():
    return company_sends()[-1].msg


@pytest.fixture(autouse=True)
def fake_network(monkeypatch):
    FakeSMTP.connections, FakeSMTP.auth_fail_for, FakeSMTP.on_send = [], set(), None
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTP)

    def getaddrinfo(host, port, *a, **k):
        if host in HOSTS:
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (HOSTS[host], port))]
        raise socket.gaierror("unknown host")

    monkeypatch.setattr(tenant_smtp, "socket", _dns(getaddrinfo))
    system = mail.SMTPConfig.__new__(mail.SMTPConfig)
    system.host, system.port, system.username, system.password = "email-smtp.system.test", 587, "ses-user", "ses-pw"
    system.from_address, system.from_name, system.use_tls, system.use_ssl = "noreply@truckerp.test", None, True, False
    monkeypatch.setattr(mail, "_config", system)


@pytest.fixture(scope="session")
def tenant_template():
    """One database migrated to head, built once; each test gets a fast copy of it."""
    import uuid

    from sqlalchemy import create_engine

    from tests.test_migration_boundary_db import _admin_url

    admin = create_engine(_admin_url(), isolation_level="AUTOCOMMIT")
    name = f"cetpl_{uuid.uuid4().hex[:8]}"
    with admin.connect() as c:
        c.execute(text(f'CREATE DATABASE "{name}"'))
    proc = _alembic("alembic_tenant.ini", "ALEMBIC_TENANT_DATABASE_URL", _db_url(name), "upgrade", "head")
    assert proc.returncode == 0, proc.stderr[-2000:]
    yield name
    with admin.connect() as c:
        c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    admin.dispose()


@pytest.fixture
def scratch_copy(tenant_template):
    import uuid

    from sqlalchemy import create_engine

    from tests.test_migration_boundary_db import _admin_url

    admin = create_engine(_admin_url(), isolation_level="AUTOCOMMIT")
    name = f"cecopy_{uuid.uuid4().hex[:8]}"
    with admin.connect() as c:
        c.execute(text(f'CREATE DATABASE "{name}" TEMPLATE "{tenant_template}"'))
    yield name
    with admin.connect() as c:
        c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    admin.dispose()


@pytest_asyncio.fixture
async def env(scratch_copy, monkeypatch):
    url = _db_url(scratch_copy)
    engine = create_async_engine(to_async_pg_url(url))
    maker = async_sessionmaker(engine, expire_on_commit=False)
    secrets: dict[tuple[int, str], str] = {}

    async def store_password(_pdb, tenant_id, existing_ref, password):
        ref = existing_ref if (int(tenant_id), existing_ref) in secrets else f"ref-{len(secrets) + 1}"
        previous = secrets.get((int(tenant_id), ref))
        secrets[(int(tenant_id), ref)] = password
        return (None if existing_ref == ref else ref), (previous.encode() if previous else None)

    async def undo_password(_pdb, tenant_id, existing_ref, new_ref, previous):
        if new_ref:
            secrets.pop((int(tenant_id), new_ref), None)
        elif previous is not None:
            secrets[(int(tenant_id), existing_ref)] = previous.decode()

    async def load_password(_pdb, row):
        return secrets.get((int(row.tenant_id), row.credential_ref))

    async def sessions(tenant_id):
        async with maker() as session:
            yield session

    class PlatformSession:
        async def __aenter__(self):
            return SimpleNamespace()

        async def __aexit__(self, *_):
            return False

    monkeypatch.setattr(svc, "_store_password", store_password)
    monkeypatch.setattr(svc, "_undo_password", undo_password)
    monkeypatch.setattr(svc, "load_password", load_password)
    monkeypatch.setattr(te, "open_tenant_session_by_id", sessions)
    monkeypatch.setattr(te, "AsyncSessionLocal", PlatformSession)
    monkeypatch.setattr("app.services.company_profile.fetch_company_profile", _profile)
    e = SimpleNamespace(maker=maker, secrets=secrets, engine=engine)
    yield e
    await engine.dispose()


async def _profile(tenant_id, strict=False):
    return SimpleNamespace(operating_name=None, legal_name={A: "Alpha Freight Ltd", B: "Beta Haulage Inc"}.get(int(tenant_id), "Company"))


def fields(email, host="smtp.alpha.test", **over):
    base = dict(sender_name=email.split("@")[0].title(), sender_email=email, description=f"{email} mailbox", smtp_host=host, smtp_port=587,
                smtp_username=email, encryption="starttls", smtp_password=f"pw-{email}")
    base.update(over)
    return base


async def add_mailbox(env, tenant_id, email, *, host="smtp.alpha.test", active=True, **over):
    """Create a mailbox the way an admin does: save, test, activate."""
    async with env.maker() as db:
        row = await svc.save_mailbox(db, SimpleNamespace(), tenant_id=tenant_id, user_id="7", mailbox_id=None, **fields(email, host, **over))
        if active:
            row = await svc.run_test(db, SimpleNamespace(), tenant_id=tenant_id, user_id="7", mailbox_id=row.id, recipient="owner@example.com")
            assert row.status == "READY", row.last_test_error
            row = await svc.set_active(db, tenant_id=tenant_id, user_id="7", mailbox_id=row.id, active=True)
        FakeSMTP.connections.clear()  # the set-up test message is not part of what the test then checks
        return row


async def add_person(env, tenant_id, first, last, **over):
    async with env.maker() as db:
        person = Person(tenant_id=tenant_id, first_name=first, last_name=last, status=over.pop("status", "ACTIVE"), **over)
        db.add(person)
        await db.commit()
        return person


async def map_all(env, tenant_id, mailbox_id):
    async with env.maker() as db:
        await svc.set_mappings(db, tenant_id=tenant_id, user_id="7", assignments={p: mailbox_id for p in PURPOSES})


async def send(tenant_id, purpose="hr", *, actor=None, to="daniel@example.com", event="test_event", **kw):
    return await te.send_tenant_email(tenant_id=tenant_id, purpose=purpose, to=to, subject="Your offer", body="Hello Daniel,\n\nThank you.",
                                      event=event, actor=actor or te.EmailActor.system("test_service"), **kw)


async def audits(env, action=None):
    async with env.maker() as db:
        q = select(AuditEvent).where(AuditEvent.module == "email").order_by(AuditEvent.id)
        return [a for a in (await db.scalars(q)).all() if action is None or a.action == action]


# =============================================================== the 11 tests kept from the single-mailbox version

async def test_company_mail_never_falls_back_to_the_system_sender(env):
    with pytest.raises(mail.CompanyMailNotConfigured) as err:
        await mail.send_company_email("daniel@example.com", "Rate", "Hello", tenant_id=C, purpose="hr")
    assert err.value.code == "no_mapping"
    assert FakeSMTP.connections == []  # the system SMTP (SES) was not used either


@pytest.mark.parametrize("failed_test", [False, True])
async def test_company_mail_needs_a_passed_test(env, failed_test):
    row = await add_mailbox(env, A, "hr@alpha.test", active=False)
    if failed_test:
        FakeSMTP.auth_fail_for = {"hr@alpha.test"}
        async with env.maker() as db:
            row = await svc.run_test(db, SimpleNamespace(), tenant_id=A, user_id="7", mailbox_id=row.id, recipient="owner@example.com")
        assert row.status == "FAILED"
    await map_all(env, A, row.id)
    with pytest.raises(mail.CompanyMailNotConfigured) as err:
        await send(A)
    assert err.value.code == "mailbox_inactive" and company_sends() == []


async def test_company_mail_needs_the_stored_password(env):
    row = await add_mailbox(env, A, "hr@alpha.test")
    await map_all(env, A, row.id)
    env.secrets.clear()
    with pytest.raises(mail.CompanyMailNotConfigured) as err:
        await send(A)
    assert err.value.code == "no_password" and company_sends() == []


async def test_company_mail_comes_from_that_companys_mailbox(env):
    alpha = await add_mailbox(env, A, "hr@alpha.test")
    beta = await add_mailbox(env, B, "office@beta.test", host="smtp.beta.test")
    await map_all(env, A, alpha.id)
    await map_all(env, B, beta.id)
    await mail.send_company_email("daniel@example.com", "Your compensation rate has been updated", "Hi Daniel,\n\nThank you.", tenant_id=B, purpose="hr")
    (connection,) = company_sends()
    assert connection.address == "8.8.4.4" and connection.port == 587  # Beta's server, never Alpha's
    assert ("login", "office@beta.test", "pw-office@beta.test") in connection.log
    msg = connection.msg
    assert msg["From"] == "Office <office@beta.test>" and msg["To"] == "daniel@example.com"
    assert msg["Subject"] == "Your compensation rate has been updated"
    body = msg.get_content()
    assert body.strip() == "Hi Daniel,\n\nThank you." and "TruckERP" not in body and "noreply" not in body


async def test_a_company_without_its_own_mailbox_cannot_use_another_companys(env):
    alpha = await add_mailbox(env, A, "hr@alpha.test")
    await map_all(env, A, alpha.id)
    with pytest.raises(mail.CompanyMailNotConfigured):
        await send(C)
    with pytest.raises(mail.CompanyMailNotConfigured) as err:  # naming Alpha's mailbox id from Beta
        await send(B, mailbox_id=alpha.id)
    assert err.value.code == "mailbox_not_found"
    assert company_sends() == [] or all(c.address == "8.8.8.8" for c in company_sends())  # only the earlier test sends, never Beta via Alpha


async def test_system_mail_still_uses_the_system_sender_and_footer(env):
    alpha = await add_mailbox(env, A, "hr@alpha.test")
    await map_all(env, A, alpha.id)
    FakeSMTP.connections.clear()
    await mail.send_email("someone@example.com", "Your TruckERP verification code", "Code: 123456")
    (connection,) = FakeSMTP.connections
    assert connection.host == "email-smtp.system.test" and ("login", "ses-user", "ses-pw") in connection.log
    msg = connection.msg
    assert msg["From"] == "noreply@truckerp.test" and "Terms:" in msg.get_content()


async def test_test_button_sends_a_real_message_and_marks_the_mailbox_ready(env):
    async with env.maker() as db:
        row = await svc.save_mailbox(db, SimpleNamespace(), tenant_id=A, user_id="7", mailbox_id=None, **fields("info@alpha.test", sender_name="Alpha Freight"))
        assert row.status == "NOT_TESTED" and not row.is_active and not row.verified
        row = await svc.run_test(db, SimpleNamespace(), tenant_id=A, user_id="7", mailbox_id=row.id, recipient="owner@example.com")
    assert row.status == "READY" and row.verified and row.last_test_error is None and row.last_test_recipient == "owner@example.com"
    msg = last_message()
    assert msg["From"] == "Alpha Freight <info@alpha.test>" and msg["To"] == "owner@example.com" and "pw-info@alpha.test" not in msg.get_content()


async def test_test_failure_is_reported_in_plain_words_without_the_password(env):
    row = await add_mailbox(env, A, "hr@alpha.test")
    FakeSMTP.auth_fail_for = {"hr@alpha.test"}
    async with env.maker() as db:
        row = await svc.run_test(db, SimpleNamespace(), tenant_id=A, user_id="7", mailbox_id=row.id, recipient="owner@example.com")
    assert row.status == "FAILED" and row.last_test_error == "The mail server rejected the username or password."
    assert "pw-hr@alpha.test" not in row.last_test_error and not row.verified
    await map_all(env, A, row.id)
    with pytest.raises(mail.CompanyMailNotConfigured):  # a failed test blocks sending
        await send(A)


async def test_changing_anything_that_affects_delivery_requires_a_new_test(env):
    row = await add_mailbox(env, A, "hr@alpha.test")
    base = fields("hr@alpha.test", smtp_password=None)
    async with env.maker() as db:
        r = await svc.save_mailbox(db, SimpleNamespace(), tenant_id=A, user_id="7", mailbox_id=row.id, **{**base, "sender_name": "Alpha HR", "description": "People team"})
        assert r.verified and r.config_version == 1 and r.sender_name == "Alpha HR"  # display text only: still tested
        r = await svc.save_mailbox(db, SimpleNamespace(), tenant_id=A, user_id="7", mailbox_id=row.id, **{**base, "smtp_port": 465, "encryption": "ssl"})
        assert not r.verified and r.status == "NOT_TESTED" and r.config_version == 2
        r = await svc.run_test(db, SimpleNamespace(), tenant_id=A, user_id="7", mailbox_id=row.id, recipient="owner@example.com")
        assert r.verified
        r = await svc.save_mailbox(db, SimpleNamespace(), tenant_id=A, user_id="7", mailbox_id=row.id, **{**base, "smtp_port": 465, "encryption": "ssl", "smtp_password": "new-pw"})
        assert not r.verified and r.config_version == 3  # a new password also needs a new test


async def test_first_save_needs_a_password_and_valid_settings(env):
    base = fields("hr@alpha.test")
    async with env.maker() as db:
        with pytest.raises(svc.MailboxInvalid, match="password"):
            await svc.save_mailbox(db, SimpleNamespace(), tenant_id=A, user_id=None, mailbox_id=None, **{**base, "smtp_password": None})
        for bad in ({"sender_email": "nobody"}, {"smtp_host": ""}, {"smtp_port": 0}, {"encryption": "none"}, {"sender_name": "A\nBcc: x@y.z"}):
            with pytest.raises(svc.MailboxInvalid):
                await svc.save_mailbox(db, SimpleNamespace(), tenant_id=A, user_id=None, mailbox_id=None, **{**base, **bad})
    async with env.maker() as db:
        assert await svc.list_mailboxes(db, A) == []  # nothing was saved by the refused attempts


# =============================================================== the 15 owner scenarios

async def test_01_to_05_tenants_a_b_c_and_their_module_mappings(env):
    names = ["info", "hr", "dispatch", "accounting", "owner"]
    five = {n: await add_mailbox(env, A, f"{n}@alpha.test") for n in names}  # 1: Tenant A has five mailboxes
    async with env.maker() as db:
        assert len(await svc.list_mailboxes(db, A)) == 5
        await svc.set_mappings(db, tenant_id=A, user_id="7", assignments={
            "general": five["info"].id, "onboarding": five["hr"].id, "hr": five["hr"].id, "dispatch": five["dispatch"].id,
            "payroll": five["accounting"].id, "accounting": five["accounting"].id, "management": five["owner"].id})
    only = await add_mailbox(env, B, "office@beta.test", host="smtp.beta.test")  # 2: Tenant B has one mailbox
    async with env.maker() as db:
        assert len(await svc.list_mailboxes(db, B)) == 1 and await svc.list_mailboxes(db, C) == []  # 3: Tenant C has none
    await map_all(env, B, only.id)  # 4: Tenant B uses the same mailbox for every module
    for purpose in PURPOSES:
        FakeSMTP.connections.clear()
        sent = await send(B, purpose)
        assert sent.sender_email == "office@beta.test" and last_message()["From"] == "Office <office@beta.test>"
    for purpose, expected in (("hr", "hr@alpha.test"), ("dispatch", "dispatch@alpha.test"), ("payroll", "accounting@alpha.test"), ("management", "owner@alpha.test")):
        assert (await send(A, purpose)).sender_email == expected  # 5: separate HR and Dispatch mailboxes
    with pytest.raises(mail.CompanyMailNotConfigured):
        await send(C, "hr")


async def test_06_many_dispatchers_share_one_authorized_mailbox_and_the_audit_tells_them_apart(env):
    box = await add_mailbox(env, A, "dispatch@alpha.test")
    await map_all(env, A, box.id)
    john, mary = await add_person(env, A, "John", "Smith"), await add_person(env, A, "Mary", "Jones")
    async with env.maker() as db:
        for p in (john, mary):
            await svc.grant_access(db, tenant_id=A, user_id="7", mailbox_id=box.id, person_id=p.id)
    for p in (john, mary):
        await send(A, "dispatch", actor=te.EmailActor.person(p.id, user_id=str(p.id + 40)), to="broker@example.com")
        msg = last_message()
        assert msg["From"] == f"{p.first_name} {p.last_name} | Alpha Freight Ltd <dispatch@alpha.test>"
        assert msg["Reply-To"] == "dispatch@alpha.test"
    sent = await audits(env, "email_sent")
    assert [a.context_json["person_id"] for a in sent] == [john.id, mary.id]  # the employee ...
    assert {a.context_json["mailbox_id"] for a in sent} == {box.id} and {a.context_json["mailbox_email"] for a in sent} == {"dispatch@alpha.test"}  # ... and the mailbox
    assert all(a.context_json["purpose"] == "dispatch" and a.context_json["tenant_id"] == A and a.context_json["recipient_domain"] == "example.com" for a in sent)


async def test_07_an_employee_without_access_cannot_send_through_the_owners_mailbox(env):
    owner_box = await add_mailbox(env, A, "owner@alpha.test")
    await map_all(env, A, owner_box.id)
    dave = await add_person(env, A, "Dave", "Brown")
    with pytest.raises(te.MailboxAccessDenied) as err:
        await send(A, "management", actor=te.EmailActor.person(dave.id))
    assert err.value.code == "no_mailbox_access"
    with pytest.raises(te.MailboxAccessDenied):  # naming the mailbox directly does not help
        await send(A, "general", actor=te.EmailActor.person(dave.id), mailbox_id=owner_box.id)
    assert company_sends() == []
    blocked = await audits(env, "email_blocked")
    assert len(blocked) == 2 and blocked[0].context_json["person_id"] == dave.id and blocked[0].context_json["code"] == "no_mailbox_access"


async def test_08_a_company_cannot_reach_another_companys_mailbox_by_id(env):
    alpha = await add_mailbox(env, A, "hr@alpha.test")
    beta = await add_mailbox(env, B, "office@beta.test", host="smtp.beta.test")
    person_b = await add_person(env, B, "Bea", "Lee")
    async with env.maker() as db:
        with pytest.raises(svc.MailboxNotFound):
            await svc.get_mailbox(db, B, alpha.id)
        with pytest.raises(svc.MailboxNotFound):
            await svc.save_mailbox(db, SimpleNamespace(), tenant_id=B, user_id="9", mailbox_id=alpha.id, **fields("hr@alpha.test", smtp_password="x"))
        with pytest.raises(svc.MailboxNotFound):
            await svc.run_test(db, SimpleNamespace(), tenant_id=B, user_id="9", mailbox_id=alpha.id, recipient="x@example.com")
        with pytest.raises(svc.MailboxNotFound):
            await svc.set_active(db, tenant_id=B, user_id="9", mailbox_id=alpha.id, active=False)
        with pytest.raises(svc.MailboxNotFound):
            await svc.set_mappings(db, tenant_id=B, user_id="9", assignments={"hr": alpha.id})
        with pytest.raises(svc.MailboxNotFound):
            await svc.grant_access(db, tenant_id=B, user_id="9", mailbox_id=alpha.id, person_id=person_b.id)
        with pytest.raises(svc.MailboxNotFound):
            await svc.list_access(db, B, alpha.id)
        with pytest.raises(svc.MailboxNotFound):  # the other direction: Alpha asking for Beta's person
            await svc.grant_access(db, tenant_id=A, user_id="9", mailbox_id=alpha.id, person_id=person_b.id)
    async with env.maker() as db:  # and the database itself refuses a cross-company mapping or grant
        with pytest.raises(IntegrityError):
            await db.execute(text("insert into tenant_company_email_mappings (tenant_id, purpose, mailbox_id) values (:t, 'hr', :m)"), {"t": B, "m": alpha.id})
        await db.rollback()
        with pytest.raises(IntegrityError):
            await db.execute(text("insert into tenant_company_mailbox_access (tenant_id, mailbox_id, person_id) values (:t, :m, :p)"), {"t": B, "m": alpha.id, "p": person_b.id})
    async with env.maker() as db:
        assert [m.id for m in await svc.list_mailboxes(db, B)] == [beta.id]  # still only its own


async def test_09_changing_one_mailboxs_credentials_leaves_the_others_working(env):
    hr, dispatch = await add_mailbox(env, A, "hr@alpha.test"), await add_mailbox(env, A, "dispatch@alpha.test")
    async with env.maker() as db:
        await svc.set_mappings(db, tenant_id=A, user_id="7", assignments={"hr": hr.id, "dispatch": dispatch.id})
        changed = await svc.save_mailbox(db, SimpleNamespace(), tenant_id=A, user_id="7", mailbox_id=hr.id, **fields("hr@alpha.test", smtp_password="rotated"))
        other = await svc.get_mailbox(db, A, dispatch.id)
    assert not changed.verified and changed.config_version == 2
    assert other.verified and other.usable and other.config_version == 1 and env.secrets[(A, other.credential_ref)] == "pw-dispatch@alpha.test"
    assert (await send(A, "dispatch")).sender_email == "dispatch@alpha.test"
    with pytest.raises(mail.CompanyMailNotConfigured) as err:
        await send(A, "hr")
    assert err.value.code == "mailbox_unverified"


async def test_10_a_failed_test_never_activates_a_mailbox(env):
    FakeSMTP.auth_fail_for = {"hr@alpha.test"}
    row = await add_mailbox(env, A, "hr@alpha.test", active=False)
    mailbox_id = row.id
    async with env.maker() as db:
        row = await svc.run_test(db, SimpleNamespace(), tenant_id=A, user_id="7", mailbox_id=mailbox_id, recipient="owner@example.com")
        assert row.status == "FAILED" and not row.verified and not row.is_active
        with pytest.raises(svc.MailboxInvalid):
            await svc.set_active(db, tenant_id=A, user_id="7", mailbox_id=mailbox_id, active=True)
        assert not (await svc.get_mailbox(db, A, mailbox_id)).is_active
    assert (await audits(env, "mailbox_test_failed")) and not await audits(env, "mailbox_activated")


async def test_11_a_disabled_mailbox_cannot_send_and_others_still_can(env):
    hr, dispatch = await add_mailbox(env, A, "hr@alpha.test"), await add_mailbox(env, A, "dispatch@alpha.test")
    async with env.maker() as db:
        await svc.set_mappings(db, tenant_id=A, user_id="7", assignments={"hr": hr.id, "dispatch": dispatch.id})
        await svc.set_active(db, tenant_id=A, user_id="7", mailbox_id=hr.id, active=False)
    with pytest.raises(mail.CompanyMailNotConfigured) as err:
        await send(A, "hr")
    assert err.value.code == "mailbox_inactive"
    assert (await send(A, "dispatch")).sender_email == "dispatch@alpha.test"
    async with env.maker() as db:  # re-enabling needs no new test: the settings did not change
        assert (await svc.set_active(db, tenant_id=A, user_id="7", mailbox_id=hr.id, active=True)).usable


async def test_12_a_leaver_loses_mailbox_access_but_the_shared_mailbox_stays(env):
    box = await add_mailbox(env, A, "dispatch@alpha.test")
    await map_all(env, A, box.id)
    leaver, stayer, suspended, ended = (await add_person(env, A, "Lee", "Leaver"), await add_person(env, A, "Sam", "Stayer"),
                                        await add_person(env, A, "Sue", "Spender"), await add_person(env, A, "Ed", "Ender"))
    async with env.maker() as db:
        for p in (leaver, stayer, suspended, ended):
            await svc.grant_access(db, tenant_id=A, user_id="7", mailbox_id=box.id, person_id=p.id)
        # 1. nobody revoked anything by hand: a past termination date or a suspended person stops sending at once
        await db.execute(text("update people set termination_date = :d where id = :i"), {"d": date.today() - timedelta(days=1), "i": ended.id})
        await db.execute(text("update people set status = 'SUSPENDED' where id = :i"), {"i": suspended.id})
        await db.commit()
        # 2. the leaver is revoked explicitly: only that person's access ends
        assert await svc.revoke_all_for_person(db, tenant_id=A, user_id="7", person_id=leaver.id) == 1
    for gone in (leaver, suspended, ended):
        with pytest.raises(te.MailboxAccessDenied):
            await send(A, "dispatch", actor=te.EmailActor.person(gone.id))
    assert (await send(A, "dispatch", actor=te.EmailActor.person(stayer.id))).sender_email == "dispatch@alpha.test"
    async with env.maker() as db:
        assert (await svc.get_mailbox(db, A, box.id)).usable  # the company mailbox itself is untouched
        rows = (await db.execute(text("select revoke_reason from tenant_company_mailbox_access where person_id = :p"), {"p": leaver.id})).all()
        assert rows == [("terminated",)]  # history kept, not deleted
    assert await audits(env, "mailbox_access_revoked_all")


async def test_13_platform_otp_works_independently_of_company_mailboxes(env):
    broken = await add_mailbox(env, A, "hr@alpha.test")
    FakeSMTP.auth_fail_for = {"hr@alpha.test"}
    async with env.maker() as db:
        await svc.run_test(db, SimpleNamespace(), tenant_id=A, user_id="7", mailbox_id=broken.id, recipient="owner@example.com")
    FakeSMTP.connections.clear()
    await mail.send_otp_email("someone@example.com", "123456")  # system sender only
    (connection,) = FakeSMTP.connections
    assert connection.host == "email-smtp.system.test" and ("login", "ses-user", "ses-pw") in connection.log
    assert connection.msg["From"] == "noreply@truckerp.test"
    FakeSMTP.connections.clear()
    with pytest.raises(mail.CompanyMailNotConfigured):  # and the other way round: company mail does not borrow the OTP sender
        await send(C, "hr")
    assert FakeSMTP.connections == []


async def test_14_unconfigured_company_mail_never_falls_back_to_platform_mail(env):
    box = await add_mailbox(env, A, "hr@alpha.test")
    cases = {}
    for label, prepare in (("no mapping", None), ("mapped but disabled", "disable"), ("mapped but changed since its test", "change")):
        if prepare:
            async with env.maker() as db:
                await svc.set_mappings(db, tenant_id=A, user_id="7", assignments={"hr": box.id})
                if prepare == "disable":
                    await svc.set_active(db, tenant_id=A, user_id="7", mailbox_id=box.id, active=False)
                else:
                    await svc.set_active(db, tenant_id=A, user_id="7", mailbox_id=box.id, active=True)
                    await svc.save_mailbox(db, SimpleNamespace(), tenant_id=A, user_id="7", mailbox_id=box.id, **fields("hr@alpha.test", smtp_port=2525, smtp_password=None))
        with pytest.raises(mail.CompanyMailNotConfigured) as err:
            await mail.send_company_email("daniel@example.com", "Offer", "Hello", tenant_id=A, purpose="hr")
        cases[label] = err.value.code
    assert cases == {"no mapping": "no_mapping", "mapped but disabled": "mailbox_inactive", "mapped but changed since its test": "mailbox_unverified"}
    assert company_sends() == [] and all(c.host != "email-smtp.system.test" for c in FakeSMTP.connections)
    assert len(await audits(env, "email_blocked")) == 3  # every refusal is on record


async def test_15_background_jobs_keep_tenant_mailbox_and_actor(env):
    box = await add_mailbox(env, A, "dispatch@alpha.test")
    await map_all(env, A, box.id)
    john = await add_person(env, A, "John", "Smith")
    async with env.maker() as db:
        await svc.grant_access(db, tenant_id=A, user_id="7", mailbox_id=box.id, person_id=john.id)
    # a queued job payload: plain JSON, nothing from the web request survives except what is written in it
    payload = json.dumps({"tenant_id": A, "purpose": "dispatch", "to": "broker@example.com", "event": "load_rate_confirmation_sent",
                          "actor": te.EmailActor.person(john.id, user_id="48", source="background_job").as_dict(), "correlation_id": "job-77"})
    job = json.loads(payload)
    await te.send_tenant_email(tenant_id=job["tenant_id"], purpose=job["purpose"], to=job["to"], subject="Rate confirmation", body="Attached.",
                               event=job["event"], actor=te.EmailActor.from_dict(job["actor"]), correlation_id=job["correlation_id"])
    (row,) = await audits(env, "email_sent")
    assert (row.source, row.actor_type, row.correlation_id, row.actor_user_id) == ("background_job", "user", "job-77", 48)
    assert row.context_json["tenant_id"] == A and row.context_json["mailbox_id"] == box.id and row.context_json["person_id"] == john.id
    assert row.context_json["event"] == "load_rate_confirmation_sent" and row.actor_label == f"person:{john.id}"
    # an automated email names its system actor, event, tenant and module instead
    await send(A, "dispatch", actor=te.EmailActor.system("dispatch_service", source="background_job"), event="load_assigned")
    system_row = (await audits(env, "email_sent"))[-1]
    assert system_row.actor_type == "job" and system_row.actor_label == "system:dispatch_service" and system_row.module == "email"
    assert system_row.context_json["event"] == "load_assigned" and system_row.context_json["tenant_id"] == A


# =============================================================== beyond the 15: exact-version testing, security, secrets

async def test_a_test_result_is_discarded_if_the_settings_changed_while_it_ran(env):
    row = await add_mailbox(env, A, "hr@alpha.test", active=False)

    import asyncio
    main_loop = asyncio.get_running_loop()

    async def edit():
        async with env.maker() as db:
            await svc.save_mailbox(db, SimpleNamespace(), tenant_id=A, user_id="8", mailbox_id=row.id, **fields("hr@alpha.test", smtp_port=2525, smtp_password=None))

    def change_during_send():  # runs in the sending thread, while the test message is in flight
        FakeSMTP.on_send = None
        asyncio.run_coroutine_threadsafe(edit(), main_loop).result(timeout=20)

    FakeSMTP.on_send = change_during_send
    async with env.maker() as db:
        with pytest.raises(svc.MailboxVersionConflict):
            await svc.run_test(db, SimpleNamespace(), tenant_id=A, user_id="7", mailbox_id=row.id, recipient="owner@example.com")
    async with env.maker() as db:
        after = await svc.get_mailbox(db, A, row.id)
    assert after.config_version == 2 and not after.verified and after.status == "NOT_TESTED" and after.smtp_port == 2525


async def test_a_stale_edit_or_test_from_an_old_screen_is_refused(env):
    row = await add_mailbox(env, A, "hr@alpha.test")
    async with env.maker() as db:
        await svc.save_mailbox(db, SimpleNamespace(), tenant_id=A, user_id="1", mailbox_id=row.id, **fields("hr@alpha.test", smtp_port=2525, smtp_password=None))
        with pytest.raises(svc.MailboxVersionConflict):
            await svc.save_mailbox(db, SimpleNamespace(), tenant_id=A, user_id="2", mailbox_id=row.id, expected_version=1, **fields("hr@alpha.test", smtp_password=None))
        with pytest.raises(svc.MailboxVersionConflict):
            await svc.run_test(db, SimpleNamespace(), tenant_id=A, user_id="2", mailbox_id=row.id, recipient="o@example.com", expected_version=1)


async def test_the_password_is_never_in_audit_rows_or_the_mailbox_row(env):
    row = await add_mailbox(env, A, "hr@alpha.test", smtp_password="Sup3r-Secret-Pw")
    await map_all(env, A, row.id)
    await send(A, "hr")
    async with env.maker() as db:
        dump = json.dumps([[a.context_json, a.changed_fields, a.snapshot_after, a.reason_note, a.actor_label] for a in await audits(env)], default=str)
        columns = (await db.execute(text("select * from tenant_company_mailboxes"))).all()
    assert "Sup3r-Secret-Pw" not in dump and "Sup3r-Secret-Pw" not in json.dumps([[str(c) for c in r] for r in columns])
    assert len(await audits(env)) >= 5  # created, tested, activated, mapping, sent ... all recorded


async def test_two_mailboxes_cannot_share_an_address_inside_one_company_but_companies_may_use_the_same_name(env):
    await add_mailbox(env, A, "info@same.test", active=False)
    await add_mailbox(env, B, "info@same.test", host="smtp.beta.test", active=False)  # another company: fine
    async with env.maker() as db:
        with pytest.raises(svc.MailboxInvalid, match="already has a mailbox"):
            await svc.save_mailbox(db, SimpleNamespace(), tenant_id=A, user_id="7", mailbox_id=None, **fields("INFO@same.test"))


async def test_a_failed_database_save_puts_the_secret_store_back(env, monkeypatch):
    row = await add_mailbox(env, A, "hr@alpha.test")
    original = env.secrets[(A, row.credential_ref)]
    async with env.maker() as db:
        real_flush = db.flush

        async def boom(*a, **k):
            raise RuntimeError("database went away")

        monkeypatch.setattr(db, "flush", boom)
        with pytest.raises(RuntimeError):
            await svc.save_mailbox(db, SimpleNamespace(), tenant_id=A, user_id="7", mailbox_id=row.id, **fields("hr@alpha.test", smtp_password="half-saved"))
    assert env.secrets[(A, row.credential_ref)] == original


# =============================================================== the migration itself

def test_em02_migration_goes_up_down_up_and_keeps_a_ready_single_mailbox(scratch_db):  # noqa: F811
    from sqlalchemy import create_engine

    from app.core.db_url import to_sync_pg_url

    url = _db_url(scratch_db())
    step = lambda *args: _alembic("alembic_tenant.ini", "ALEMBIC_TENANT_DATABASE_URL", url, *args)  # noqa: E731
    assert step("upgrade", "em01_company_email_settings").returncode == 0
    eng = create_engine(to_sync_pg_url(url))
    with eng.begin() as c:  # a mailbox saved and tested under the earlier single-mailbox design
        c.execute(text("insert into tenant_company_email_settings (tenant_id, sender_email, smtp_host, smtp_port, smtp_username, encryption, status, last_tested_at) "
                       "values (1, 'info@old.test', 'smtp.old.test', 587, 'info@old.test', 'starttls', 'READY', now())"))
    proc = step("upgrade", "head")
    assert proc.returncode == 0, proc.stderr[-2000:]
    assert {"tenant_company_mailboxes", "tenant_company_email_mappings", "tenant_company_mailbox_access"} <= _tables(url)
    assert "tenant_company_email_settings" not in _tables(url)
    with eng.connect() as c:
        row = c.execute(text("select is_active, config_version, verified_version from tenant_company_mailboxes")).one()
    assert tuple(row) == (True, 1, 1)  # still ready and active: it was tested on exactly these settings
    assert step("downgrade", "em01_company_email_settings").returncode == 0
    assert "tenant_company_email_settings" in _tables(url) and "tenant_company_mailboxes" not in _tables(url)
    assert step("upgrade", "head").returncode == 0
    with eng.begin() as c:  # two mailboxes for one company: a downgrade would lose one, so it refuses
        c.execute(text("insert into tenant_company_mailboxes (tenant_id, sender_email, smtp_host, smtp_port, smtp_username) values (1, 'hr@old.test', 'smtp.old.test', 587, 'hr@old.test')"))
    refused = step("downgrade", "em01_company_email_settings")
    assert refused.returncode != 0 and "more than one mailbox" in refused.stderr
    eng.dispose()
