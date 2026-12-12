"""Company mail goes out from each company's own tested mailbox (Settings, Company email); the system sender (SES) is
separate and never a fallback; one company can never send as another (owner 2026-12-12). Fakes only: no database
writes, no real mail server."""
from __future__ import annotations

import smtplib
from types import SimpleNamespace

import pytest

from app.services import company_email_settings as svc
from app.utils import email as mail


class FakeSMTP:
    sent: list[dict] = []
    fail_with: Exception | None = None

    def __init__(self, host, port, timeout=None):
        self.host, self.port, self.log = host, port, []
        FakeSMTP.sent.append({"host": host, "port": port, "log": self.log})

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def starttls(self):
        self.log.append("starttls")

    def login(self, user, password):
        if FakeSMTP.fail_with:
            raise FakeSMTP.fail_with
        self.log.append(("login", user, password))

    def send_message(self, msg):
        self.log.append(("message", msg["From"], msg["To"], msg["Subject"], msg.get_content()))


class FakeDB:
    def __init__(self):
        self.added, self.commits = [], 0

    def add(self, obj):
        self.added.append(obj)

    async def commit(self):
        self.commits += 1

    async def rollback(self):
        pass

    async def refresh(self, obj):
        pass

    async def delete(self, obj):
        pass


def make_row(tenant_id=1, status="READY", **over):
    values = dict(tenant_id=tenant_id, sender_name="Zayan Logistics", sender_email="info@company.test", smtp_host="smtp.company.test",
                  smtp_port=587, smtp_username="info@company.test", encryption="starttls", credential_ref="ref-1", status=status,
                  last_tested_at=None, last_test_recipient=None, last_test_error=None, updated_by_user_id=None)
    values.update(over)
    return SimpleNamespace(**values)


@pytest.fixture(autouse=True)
def fakes(monkeypatch):
    FakeSMTP.sent, FakeSMTP.fail_with = [], None
    monkeypatch.setattr(mail.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(mail.smtplib, "SMTP_SSL", FakeSMTP)
    system = mail.SMTPConfig.__new__(mail.SMTPConfig)
    system.host, system.port, system.username, system.password = "email-smtp.system.test", 587, "ses-user", "ses-pw"
    system.from_address, system.from_name, system.use_tls, system.use_ssl = "noreply@truckerp.test", None, True, False
    monkeypatch.setattr(mail, "_config", system)
    monkeypatch.setattr(svc, "encrypt_secret", lambda text: text.encode())
    monkeypatch.setattr(svc, "decrypt_secret", lambda blob: blob)


def company_store(monkeypatch, rows: dict[int, SimpleNamespace], passwords: dict[int, str] | None = None):
    """One row (and password) per company, looked up by tenant id exactly as the real code does."""
    passwords = passwords if passwords is not None else {tid: f"pw-{tid}" for tid in rows}
    seen: list[int] = []

    async def get_settings(_db, tenant_id):
        seen.append(int(tenant_id))
        return rows.get(int(tenant_id))

    async def load_password(_db, row):
        return passwords.get(int(row.tenant_id))

    async def sessions(tenant_id):
        yield FakeDB()

    class PlatformSession:
        async def __aenter__(self):
            return FakeDB()

        async def __aexit__(self, *a):
            return False

    monkeypatch.setattr(svc, "get_settings", get_settings)
    monkeypatch.setattr(svc, "load_password", load_password)
    monkeypatch.setattr("app.deps.tenant_db.open_tenant_session_by_id", sessions)
    monkeypatch.setattr("app.core.database.AsyncSessionLocal", PlatformSession)
    return seen


@pytest.mark.asyncio
async def test_company_mail_never_falls_back_to_the_system_sender(monkeypatch):
    company_store(monkeypatch, {})  # this company has no mailbox set up
    with pytest.raises(mail.CompanyMailNotConfigured):
        await mail.send_company_email("daniel@example.com", "Rate", "Hello", tenant_id=1)
    assert FakeSMTP.sent == []  # the system SMTP (SES) was not used either


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["NOT_TESTED", "FAILED"])
async def test_company_mail_needs_a_passed_test(monkeypatch, status):
    company_store(monkeypatch, {1: make_row(status=status)})
    with pytest.raises(mail.CompanyMailNotConfigured):
        await mail.send_company_email("daniel@example.com", "Rate", "Hello", tenant_id=1)
    assert FakeSMTP.sent == []


@pytest.mark.asyncio
async def test_company_mail_needs_the_stored_password(monkeypatch):
    company_store(monkeypatch, {1: make_row()}, passwords={})
    with pytest.raises(mail.CompanyMailNotConfigured):
        await mail.send_company_email("daniel@example.com", "Rate", "Hello", tenant_id=1)
    assert FakeSMTP.sent == []


@pytest.mark.asyncio
async def test_company_mail_comes_from_that_companys_mailbox(monkeypatch):
    seen = company_store(monkeypatch, {1: make_row(1), 2: make_row(2, sender_name="Maple Freight", sender_email="hr@maple.test",
                                                                    smtp_host="smtp.maple.test", smtp_username="hr@maple.test")})
    await mail.send_company_email("daniel@example.com", "Your compensation rate has been updated", "Hi Daniel,\n\nThank you.", tenant_id=2)
    (connection,) = FakeSMTP.sent
    assert (connection["host"], connection["port"]) == ("smtp.maple.test", 587)
    assert connection["log"][0] == "starttls" and connection["log"][1] == ("login", "hr@maple.test", "pw-2")
    _, sender, to, subject, body = connection["log"][2]
    assert sender == "Maple Freight <hr@maple.test>" and to == "daniel@example.com"
    assert subject == "Your compensation rate has been updated"
    assert body.strip() == "Hi Daniel,\n\nThank you." and "TruckERP" not in body and "noreply" not in body
    assert seen == [2]  # company 1's mailbox was never read for company 2's mail


@pytest.mark.asyncio
async def test_a_company_without_its_own_mailbox_cannot_use_another_companys(monkeypatch):
    company_store(monkeypatch, {1: make_row(1)})
    with pytest.raises(mail.CompanyMailNotConfigured):
        await mail.send_company_email("x@example.com", "Rate", "Hello", tenant_id=2)
    assert FakeSMTP.sent == []


@pytest.mark.asyncio
async def test_system_mail_still_uses_the_system_sender_and_footer():
    await mail.send_email("someone@example.com", "Your TruckERP verification code", "Code: 123456")
    (connection,) = FakeSMTP.sent
    assert connection["host"] == "email-smtp.system.test" and connection["log"][1] == ("login", "ses-user", "ses-pw")
    assert connection["log"][2][1] == "noreply@truckerp.test" and "Terms:" in connection["log"][2][4]


@pytest.mark.asyncio
async def test_test_button_sends_a_real_message_and_marks_the_mailbox_ready(monkeypatch):
    row = make_row(status="NOT_TESTED")
    company_store(monkeypatch, {1: row})
    result = await svc.run_test(FakeDB(), FakeDB(), tenant_id=1, recipient="owner@example.com")
    assert result.status == "READY" and result.last_test_error is None and result.last_test_recipient == "owner@example.com"
    _, sender, to, subject, body = FakeSMTP.sent[0]["log"][2]
    assert sender == "Zayan Logistics <info@company.test>" and to == "owner@example.com" and "pw-1" not in body


@pytest.mark.asyncio
async def test_test_failure_is_reported_in_plain_words_without_the_password(monkeypatch):
    row = make_row(status="READY")
    company_store(monkeypatch, {1: row})
    FakeSMTP.fail_with = smtplib.SMTPAuthenticationError(535, b"5.7.8 bad credentials pw-1")
    result = await svc.run_test(FakeDB(), FakeDB(), tenant_id=1, recipient="owner@example.com")
    assert result.status == "FAILED" and result.last_test_error == "The mail server rejected the username or password."
    assert "pw-1" not in result.last_test_error
    with pytest.raises(mail.CompanyMailNotConfigured):  # a failed test blocks sending
        monkeypatch.setattr(svc, "get_settings", lambda *_: _async(row))
        await mail.send_company_email("x@example.com", "Rate", "Hello", tenant_id=1)


async def _async(value):
    return value


@pytest.mark.asyncio
async def test_changing_anything_that_affects_delivery_requires_a_new_test(monkeypatch):
    row = make_row(status="READY", last_tested_at="then", last_test_recipient="owner@example.com")

    async def get_settings(_db, tenant_id):
        return row

    async def no_secret(*_a, **_k):
        return None

    monkeypatch.setattr(svc, "get_settings", get_settings)
    monkeypatch.setattr(svc, "_secret_row", no_secret)
    same = dict(sender_name="Zayan Logistics", sender_email="info@company.test", smtp_host="smtp.company.test", smtp_port=587,
                smtp_username="info@company.test", encryption="starttls", smtp_password=None)
    await svc.save_settings(FakeDB(), FakeDB(), tenant_id=1, user_id="u1", **{**same, "sender_name": "Zayan Logistics Inc."})
    assert row.status == "READY" and row.sender_name == "Zayan Logistics Inc."  # display name only: still tested
    await svc.save_settings(FakeDB(), FakeDB(), tenant_id=1, user_id="u1", **{**same, "smtp_port": 465, "encryption": "ssl"})
    assert row.status == "NOT_TESTED" and row.last_tested_at is None
    row.status = "READY"
    await svc.save_settings(FakeDB(), FakeDB(), tenant_id=1, user_id="u1", **{**same, "smtp_port": 465, "encryption": "ssl", "smtp_password": "new-pw"})
    assert row.status == "NOT_TESTED"  # a new password also needs a new test


@pytest.mark.asyncio
async def test_first_save_needs_a_password_and_valid_settings(monkeypatch):
    async def none(*_a, **_k):
        return None

    monkeypatch.setattr(svc, "get_settings", none)
    base = dict(sender_name=None, sender_email="info@company.test", smtp_host="smtp.company.test", smtp_port=587,
                smtp_username="info@company.test", encryption="starttls", smtp_password=None)
    with pytest.raises(svc.CompanyEmailInvalid, match="password"):
        await svc.save_settings(FakeDB(), FakeDB(), tenant_id=1, user_id=None, **base)
    for bad in ({"sender_email": "nobody"}, {"smtp_host": ""}, {"smtp_port": 0}, {"encryption": "tls13"}, {"sender_name": "A\nBcc: x@y.z"}):
        with pytest.raises(svc.CompanyEmailInvalid):
            await svc.save_settings(FakeDB(), FakeDB(), tenant_id=1, user_id=None, **{**base, "smtp_password": "pw", **bad})
