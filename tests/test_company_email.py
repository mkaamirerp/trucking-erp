"""Company mail goes out from the company's own mailbox; the system sender (SES) is separate and never a fallback."""
from __future__ import annotations

import pytest

from app.utils import email as mail

COMPANY = {"COMPANY_SMTP_HOST": "smtp.company.test", "COMPANY_SMTP_PORT": "587", "COMPANY_SMTP_USERNAME": "hr@company.test",
           "COMPANY_SMTP_PASSWORD": "pw-company", "COMPANY_SMTP_FROM_ADDRESS": "hr@company.test",
           "COMPANY_SMTP_FROM_NAME": "Company HR", "COMPANY_SMTP_ENCRYPTION": "starttls", "COMPANY_SMTP_TENANT_IDS": "1"}


class FakeSMTP:
    sent: list[dict] = []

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
        self.log.append(("login", user, password))

    def send_message(self, msg):
        self.log.append(("message", msg["From"], msg["To"], msg["Subject"], msg.get_content()))


@pytest.fixture(autouse=True)
def fake_smtp(monkeypatch):
    FakeSMTP.sent = []
    monkeypatch.setattr(mail.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(mail.smtplib, "SMTP_SSL", FakeSMTP)
    for key in COMPANY:
        monkeypatch.delenv(key, raising=False)
    system = mail.SMTPConfig.__new__(mail.SMTPConfig)
    system.host, system.port, system.username, system.password = "email-smtp.system.test", 587, "ses-user", "ses-pw"
    system.from_address, system.from_name, system.use_tls, system.use_ssl = "noreply@truckerp.test", None, True, False
    monkeypatch.setattr(mail, "_config", system)


@pytest.mark.asyncio
async def test_company_mail_never_falls_back_to_the_system_sender():
    assert not mail.company_mail_configured()
    with pytest.raises(mail.CompanyMailNotConfigured):
        await mail.send_company_email("daniel@example.com", "Rate", "Hello", tenant_id=1)
    assert FakeSMTP.sent == []  # the system SMTP (SES) was not used either


@pytest.mark.asyncio
async def test_company_mail_comes_from_the_company_mailbox(monkeypatch):
    for key, value in COMPANY.items():
        monkeypatch.setenv(key, value)
    assert mail.company_mail_configured()
    await mail.send_company_email("daniel@example.com", "Your compensation rate has been updated", "Hi Daniel,\n\nThank you.", tenant_id=1)
    (connection,) = FakeSMTP.sent
    assert (connection["host"], connection["port"]) == ("smtp.company.test", 587)
    assert connection["log"][0] == "starttls" and connection["log"][1] == ("login", "hr@company.test", "pw-company")
    _, sender, to, subject, body = connection["log"][2]
    assert sender == "Company HR <hr@company.test>" and to == "daniel@example.com"
    assert subject == "Your compensation rate has been updated"
    assert body.strip() == "Hi Daniel,\n\nThank you." and "TruckERP" not in body and "noreply" not in body


@pytest.mark.asyncio
async def test_system_mail_still_uses_the_system_sender_and_footer(monkeypatch):
    for key, value in COMPANY.items():
        monkeypatch.setenv(key, value)
    await mail.send_email("someone@example.com", "Your TruckERP verification code", "Code: 123456")
    (connection,) = FakeSMTP.sent
    assert connection["host"] == "email-smtp.system.test" and connection["log"][1] == ("login", "ses-user", "ses-pw")
    assert connection["log"][2][1] == "noreply@truckerp.test" and "Terms:" in connection["log"][2][4]


@pytest.mark.asyncio
async def test_only_the_enabled_company_can_send_from_the_company_mailbox(monkeypatch):
    for key, value in COMPANY.items():
        monkeypatch.setenv(key, value)
    assert mail.company_mail_configured(1) and not mail.company_mail_configured(2)
    with pytest.raises(mail.CompanyMailNotConfigured):
        await mail.send_company_email("x@example.com", "Rate", "Hello", tenant_id=2)  # another company: refused
    assert FakeSMTP.sent == []
    monkeypatch.delenv("COMPANY_SMTP_TENANT_IDS")
    with pytest.raises(mail.CompanyMailNotConfigured):  # no company enabled: nobody sends
        await mail.send_company_email("x@example.com", "Rate", "Hello", tenant_id=1)
    assert FakeSMTP.sent == []
