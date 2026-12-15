"""One company per signup email (owner 2026-12-15). Every company the email owns blocks a new signup, including one whose setup never
finished; adding another company is switched off until the owner's portal offers it. No database: owner lookup, mail and limits are
replaced; routes, tokens and response rules are real."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.constants.workspace_intake import WORKSPACE_INTAKE_COOKIE_NAME
from app.services import workspace_access as wa
from app.services.workspace_intake import aggregate_intake_owner_outcome, public_intake_outcome
from app.utils.otp import hash_otp
from app.utils.signup_tokens import COOKIE_DRAFT, PURPOSE_DRAFT, encode_signup_token
from tests.support.signup_flow import continue_cookie, signup_body
from tests.test_signup_draft_until_otp import _FakeDB, _fake_api

BLOCKING = ["active", "suspended", "closed", "incomplete"]


def test_every_owned_company_blocks_including_an_unfinished_one():
    assert aggregate_intake_owner_outcome([]) == "none"
    assert aggregate_intake_owner_outcome(["incomplete"]) == "incomplete"
    assert aggregate_intake_owner_outcome(["incomplete", "incomplete"]) == "incomplete"
    assert aggregate_intake_owner_outcome(["incomplete", "closed"]) == "closed"
    assert aggregate_intake_owner_outcome(["incomplete", "active"]) == "active"
    assert public_intake_outcome("incomplete") == "returning"   # the first page shows "Welcome back", never a new signup


@pytest.mark.parametrize("outcome", BLOCKING)
def test_first_page_refuses_any_owner_email_and_sends_nothing(outcome):
    email = f"oc_{uuid.uuid4().hex[:8]}@example.com"
    fake = _FakeDB()
    with _fake_api(fake, owner_outcome=outcome) as (c, sent):
        r = c.post("/api/v1/public/workspace-intake", json={
            "first_name": "Ann", "last_name": "Owner", "email": email, "confirm_email": email,
            # own phone per test: the in-process per-phone intake limit (8/day) is shared by every test in the run
            "phone_number": f"+1416{uuid.uuid4().int % 10**7:07d}", "company_name": "Ann Freight Inc", "selected_package_code": "FREE_TRIAL"})
    assert r.status_code == 409 and r.json()["detail"]["outcome"] == "returning"
    sent.assert_not_awaited()
    assert fake.added == [] and fake.commits == 0


@pytest.mark.parametrize("outcome", BLOCKING)
def test_code_request_for_an_owner_email_creates_no_code(outcome):
    email = f"oc_{uuid.uuid4().hex[:8]}@example.com"
    fake = _FakeDB()
    with _fake_api(fake, owner_outcome=outcome) as (c, _sent):
        r = c.post("/api/v1/public/signup", json=signup_body(f"oc{uuid.uuid4().hex[:8]}", email),
                   headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={continue_cookie(email)}"})
    assert r.status_code == 201                       # same neutral answer as a new email (anti-enumeration) ...
    assert fake.added == [] and fake.commits == 0     # ... but no code row and no draft
    assert COOKIE_DRAFT not in r.cookies


@pytest.mark.parametrize("outcome", BLOCKING)
def test_code_confirmation_for_an_owner_email_never_creates_a_company(outcome):
    email = f"oc_{uuid.uuid4().hex[:8]}@example.com"
    otp_row = SimpleNamespace(consumed_at=None, superseded_at=None, expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
                              otp_hash=hash_otp("612088"), user_id=None)
    fake = _FakeDB(scalar_value=otp_row)
    draft = encode_signup_token(PURPOSE_DRAFT, {
        "email": email, "workspace_slug": f"oc{uuid.uuid4().hex[:8]}", "first_name": "Ann", "last_name": "Owner",
        "mobile_phone": "+14165550123", "work_phone": None, "company_name": "Ann Freight Inc",
        "address": {"street": "12 Owner Lane", "city": "Brampton", "region": "ON", "postal_code": "L6Y 1A1", "country": "CA"}},
        timedelta(minutes=5))
    with _fake_api(fake, owner_outcome=outcome) as (c, _sent):
        with patch("app.routers.public_signup.provision_new_company", new_callable=AsyncMock) as prov:
            v = c.post("/api/v1/public/verify-otp", json={"email": email, "otp": "612088", "password": "password123456",
                                                          "confirm_password": "password123456"},
                       headers={"Cookie": f"{COOKIE_DRAFT}={draft}"})
    assert v.status_code == 400, v.text
    prov.assert_not_awaited()
    assert fake.added == [] and otp_row.consumed_at is None
    if outcome == "incomplete":
        assert "not finished" in v.json()["detail"]


def test_add_company_is_switched_off_and_never_a_recovery_path():
    from app.routers import auth
    assert auth.ADDITIONAL_COMPANY_ENABLED is False
    for mode in ("setup", "suspended", "closed"):
        assert not wa.path_allowed(mode, "/api/v1/auth/workspaces")
        assert wa.path_allowed(mode, "/api/v1/auth/login")
