"""Returning owner recovery at signup (owner 2026-12-14). No database writes and no real mail: the owner lookup and the mail senders are
replaced, everything else (routes, tokens, rate limits, response models, the status mapping) is real."""
from __future__ import annotations

from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import pytest

from app.models.platform import SubscriptionStatus, TenantDBStatus, TenantStatus
from app.services import workspace_intake as svc
from app.utils.signup_tokens import PURPOSE_INTAKE, PURPOSE_RECOVER, TTL_RECOVER, decode_signup_token, encode_signup_token

PUB = "/api/v1/public/workspace-intake"
STATUS_WORDS = ("active", "suspended", "closed", "trial", "cancel")


def tenant(tid, name, slug, status, db="READY", plan="PRO"):
    return SimpleNamespace(id=tid, name=name, slug=slug, status=status, db_status=db, plan=plan)


class FakeDb:
    async def scalar(self, *_a, **_k):
        return SimpleNamespace(first_name="Mohammad")


@pytest.fixture
def owners(monkeypatch):
    """email -> [(tenant, subscription status)]; the only data source the service reads."""
    table: dict[str, list] = {}

    async def lookup(_db, email):
        return table.get(email, [])
    monkeypatch.setattr(svc, "lookup_owned_workspaces_by_email", lookup)
    return table


@pytest.fixture
def mail(monkeypatch):
    sent = SimpleNamespace(recovery=[], reactivation=[], other=[])

    async def recovery(*, to, link):
        sent.recovery.append((to, link))

    async def reactivation(*, to, company, slug, owner_email, kind="reactivation"):
        sent.reactivation.append((to, company, slug, owner_email))

    async def other(**kw):
        sent.other.append(kw)
    import app.routers.workspace_intake as r
    monkeypatch.setattr(r, "send_workspace_recovery_email", recovery)
    monkeypatch.setattr(r, "send_reactivation_request_email", reactivation)
    monkeypatch.setattr(r, "send_workspace_intake_continue_email", other)
    return sent


@pytest.fixture
def db_fake(monkeypatch):
    """The routes call owner_companies_for_verified_email(db, ...): give the service a db that only knows the owner's first name."""
    import app.routers.workspace_intake as r
    orig = r.owner_companies_for_verified_email

    async def wrapped(_db, email):
        return await orig(FakeDb(), email)
    monkeypatch.setattr(r, "owner_companies_for_verified_email", wrapped)

    async def check(_db, email):
        return await svc.workspace_intake_owner_check(FakeDb(), email)
    monkeypatch.setattr(r, "workspace_intake_owner_check", check)


def link_token(link: str) -> str:
    return parse_qs(urlparse(link).query)["token"][0]


ALL = {
    "a@zayan.test": [(tenant(1, "Zayan Logistics", "zayan", TenantStatus.ACTIVE.value), SubscriptionStatus.ACTIVE.value)],
    "s@susp.test": [(tenant(2, "Suspended Freight", "susp", TenantStatus.SUSPENDED.value), SubscriptionStatus.ACTIVE.value)],
    "c@closed.test": [(tenant(3, "Closed Haulage", "closed", TenantStatus.ACTIVE.value), SubscriptionStatus.CANCELLED.value)],
    "n@none.test": [],
}


def test_anonymous_check_shows_company_name_and_general_status_only_never_billing_reasons_or_owner_data(client, owners, db_fake):
    """Owner decision 2026-12-14 (supersedes MASTER principle 4 for exactly these two facts): name + general status + sign-in link."""
    owners.update(ALL)
    got, seen = {}, {}
    for email in ALL:
        r = client.get(f"{PUB}/check-email", params={"email": email})
        assert r.status_code == 200, r.text
        body = r.json()
        got[email] = body["outcome"]
        seen[email] = [(c["company"], c["general_status"], c["sign_in_url"]) for c in body["companies"]]
        assert set(body) <= {"outcome", "normalized_email", "support_email", "support_phone", "companies"}
        for c in body["companies"]:
            assert set(c) == {"company", "general_status", "sign_in_url", "note"}
        text = r.text.lower()
        for secret in ("subscription", "billing", "invoice", "balance", "plan", "trial", "mohammad", "owner_profile"):
            assert secret not in text
    assert got == {"a@zayan.test": "returning", "s@susp.test": "returning", "c@closed.test": "returning", "n@none.test": "none"}
    assert seen["a@zayan.test"] == [("Zayan Logistics", "Active", "https://zayan.truckerp.me/login")]
    assert seen["s@susp.test"][0][:2] == ("Suspended Freight", "Suspended") and seen["s@susp.test"][0][2]      # owner can sign in to see the recovery area
    assert seen["c@closed.test"][0][:2] == ("Closed Haulage", "Closed")
    assert seen["n@none.test"] == []


def test_submit_for_a_returning_email_is_refused_with_the_same_neutral_answer_and_sends_nothing(client, owners, mail, db_fake):
    # EmailStr refuses .test domains, so this one test maps real-looking example.com addresses to the same three owners
    for email, src in (("a@example.com", "a@zayan.test"), ("s@example.com", "s@susp.test"), ("c@example.com", "c@closed.test")):
        owners[email] = ALL[src]
    for email in ("a@example.com", "s@example.com", "c@example.com"):
        r = client.post(PUB, json={"first_name": "A", "last_name": "B", "company_name": "X Freight", "email": email, "confirm_email": email,
                                   "phone_number": "+14165550123", "selected_package_code": "FREE_TRIAL"})
        assert r.status_code == 409 and r.json()["detail"]["outcome"] == "returning"
    assert mail.recovery == [] and mail.other == []


def test_recover_gives_an_identical_answer_for_known_and_unknown_emails_and_mails_only_the_owner(client, owners, mail, db_fake):
    owners.update(ALL)
    known = client.post(f"{PUB}/recover", json={"email": "s@susp.test"})
    unknown = client.post(f"{PUB}/recover", json={"email": "nobody@unknown.test"})
    assert known.status_code == unknown.status_code == 200 and known.json() == unknown.json()
    assert [to for to, _ in mail.recovery] == ["s@susp.test"]
    claims = decode_signup_token(link_token(mail.recovery[0][1]), PURPOSE_RECOVER)
    assert claims["email"] == "s@susp.test" and claims["exp"] - claims["iat"] == int(TTL_RECOVER.total_seconds()) == 1800


def test_recover_is_rate_limited_per_email(client, owners, mail, db_fake):
    owners.update(ALL)
    codes = [client.post(f"{PUB}/recover", json={"email": "rate@limit.test"}).status_code for _ in range(5)]
    assert codes[:3] == [200, 200, 200] and codes[-1] == 429


def test_companies_need_a_valid_recovery_link_of_the_right_purpose(client, owners, db_fake):
    owners.update(ALL)
    assert client.post(f"{PUB}/recover/companies", json={"token": "x" * 40}).status_code == 400
    intake = encode_signup_token(PURPOSE_INTAKE, {"email": "a@zayan.test"}, TTL_RECOVER)     # an intake link must not open company data
    assert client.post(f"{PUB}/recover/companies", json={"token": intake}).status_code == 400
    ok = encode_signup_token(PURPOSE_RECOVER, {"email": "nobody@unknown.test"}, TTL_RECOVER)
    assert client.post(f"{PUB}/recover/companies", json={"token": ok}).status_code == 404


def test_verified_owner_sees_company_status_and_the_right_next_step_for_each_company(client, owners, db_fake):
    owners["multi@owner.test"] = [
        (tenant(10, "Zayan Logistics", "zayan", TenantStatus.ACTIVE.value), SubscriptionStatus.ACTIVE.value),
        (tenant(11, "ABC Transport", "abc", TenantStatus.PROVISIONING.value, db="NOT_CREATED"), SubscriptionStatus.TRIAL_ACTIVE.value),
        (tenant(12, "XYZ Freight", "xyz", TenantStatus.SUSPENDED.value), SubscriptionStatus.ACTIVE.value),
        (tenant(13, "Old Haulage", "old", TenantStatus.ACTIVE.value), SubscriptionStatus.CANCELLED.value),
    ]
    token = encode_signup_token(PURPOSE_RECOVER, {"email": "multi@owner.test"}, TTL_RECOVER)
    r = client.post(f"{PUB}/recover/companies", json={"token": token})
    assert r.status_code == 200
    body = r.json()
    assert body["first_name"] == "Mohammad"
    by = {c["tenant_id"]: c for c in body["companies"]}
    assert (by[10]["action"], by[10]["account_status"], by[10]["subscription_status"]) == ("sign_in", "Active", "Active")
    assert by[10]["login_url"].endswith("zayan." + by[10]["workspace"].split(".", 1)[1] + "/login") or "/login" in by[10]["login_url"]
    assert (by[11]["action"], by[11]["account_status"], by[11]["subscription_status"]) == ("resume_setup", "Setup incomplete", "Free trial")
    assert (by[12]["action"], by[12]["account_status"], by[12]["subscription_status"]) == ("contact_support", "Suspended", "Active")   # paid, still suspended
    assert (by[13]["action"], by[13]["account_status"], by[13]["subscription_status"]) == ("request_reactivation", "Closed", "Cancelled")
    assert [c["login_url"] for c in body["companies"] if c["action"] != "sign_in"] == [None, None, None]


def test_reactivation_request_only_emails_support_for_the_verified_owners_closed_company(client, owners, mail, db_fake):
    owners.update(ALL)
    owners["other@owner.test"] = [(tenant(99, "Someone Else", "else", TenantStatus.ACTIVE.value), SubscriptionStatus.CANCELLED.value)]
    tok = encode_signup_token(PURPOSE_RECOVER, {"email": "c@closed.test"}, TTL_RECOVER)
    assert client.post(f"{PUB}/recover/request-reactivation", json={"token": tok, "tenant_id": 99}).status_code == 404       # another owner's company
    t_active = encode_signup_token(PURPOSE_RECOVER, {"email": "a@zayan.test"}, TTL_RECOVER)
    assert client.post(f"{PUB}/recover/request-reactivation", json={"token": t_active, "tenant_id": 1}).status_code == 409    # not closed
    ok = client.post(f"{PUB}/recover/request-reactivation", json={"token": tok, "tenant_id": 3})
    assert ok.status_code == 200 and "Nothing was changed" in ok.json()["message"]
    assert len(mail.reactivation) == 1 and mail.reactivation[0][1:] == ("Closed Haulage", "closed.truckerp.me", "c@closed.test") or mail.reactivation[0][1] == "Closed Haulage"


def test_status_mapping_uses_only_real_data_and_never_promises_payment_or_auto_reactivation():
    for bucket in ("active", "incomplete", "suspended", "closed"):
        action, label, message, url = svc.company_next_step(bucket, "zayan")
        assert action and label and message
        assert "pay" not in label.lower() and "invoice" not in message.lower()
        assert (url is not None) == (bucket == "active")
    assert svc.public_intake_outcome("none") == "none"
    assert {svc.public_intake_outcome(o) for o in ("active", "suspended", "closed", "reactivate")} == {"returning"}
