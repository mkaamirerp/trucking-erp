"""Helpers for the "draft until OTP, commit at OTP" signup flow (no DB write before the OTP step).

Flow: intake link (signed token) -> continuation cookie -> POST /signup (OTP row + wi_draft cookie)
      -> POST /verify-otp (otp + password + confirm_password = the commit).
"""
from __future__ import annotations

import contextlib
from unittest.mock import AsyncMock, patch

from app.constants.workspace_intake import WORKSPACE_INTAKE_COOKIE_NAME
from app.utils.signup_tokens import (
    COOKIE_DRAFT,
    PURPOSE_CONTINUE,
    PURPOSE_INTAKE,
    TTL_CONTINUE,
    TTL_INTAKE,
    encode_signup_token,
)

def intake_fields(
    email: str, first: str = "Flow", last: str = "Test", package: str = "FREE_TRIAL", company: str = "Flow Test Inc"
) -> dict:
    return {
        "first_name": first,
        "last_name": last,
        "email": email,
        "phone_number": "+15551234567",
        "company_name": company,
        "selected_package_code": package,
    }


def intake_token(email: str, **kw) -> str:
    return encode_signup_token(PURPOSE_INTAKE, intake_fields(email, **kw), TTL_INTAKE)


def continue_cookie(email: str, **kw) -> str:
    return encode_signup_token(PURPOSE_CONTINUE, intake_fields(email, **kw), TTL_CONTINUE)


OWNER_ADDRESS = {
    "street": "12 Owner Lane",
    "city": "Brampton",
    "region": "ON",
    "postal_code": "l6y 1a1",
    "country": "CA",
}


def signup_body(slug: str, email: str) -> dict:
    """Step-3 body: web address + owner name/phone + the OWNER's address. Company name comes from the intake cookie."""
    return {
        "address": dict(OWNER_ADDRESS),
        "workspace_slug": slug,
        "email": email,
        "first_name": "Flow",
        "last_name": "Test",
        "mobile_phone": "+15551234567",
        "work_phone": None,
    }


def cookie_from_response(resp, name: str) -> str | None:
    """Value of a Set-Cookie on the response (parsed from headers; independent of the client cookie jar)."""
    for raw in resp.headers.get_list("set-cookie"):
        first = raw.split(";", 1)[0]
        k, _, v = first.partition("=")
        if k.strip() == name:
            return v.strip().strip('"')
    return None


def _patches(otp: str):
    from app.utils import rate_limit
    from tests.test_tenant_auth_matrix import _fake_provision_tenant_db

    return (
        # in-process IP limiter is shared by every test in the session; these tests are not about throttling
        patch.object(rate_limit.verify_otp_per_ip, "allow", return_value=True),
        patch("app.routers.public_signup.send_signup_failure_alert", new_callable=AsyncMock),
        patch("app.routers.public_signup.send_signup_welcome_email", new_callable=AsyncMock),
        patch("app.routers.public_signup.send_otp_email", new_callable=AsyncMock),
        patch("app.routers.public_signup.generate_otp", return_value=otp),
        patch("app.routers.public_signup.provision_tenant_db", AsyncMock(side_effect=_fake_provision_tenant_db)),
    )


def sync_signup_and_commit(client, slug: str, email: str, password: str, otp: str = "612088", host: str = "truckerp.me"):
    """Run signup -> verify-otp with a TestClient. Returns (signup_response, verify_response)."""
    ps = _patches(otp)
    with contextlib.ExitStack() as stack:
        for p in ps:
            stack.enter_context(p)
        r = client.post(
            "/api/v1/public/signup",
            json=signup_body(slug, email),
            headers={"host": host, "Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={continue_cookie(email)}"},
        )
        assert r.status_code == 201, r.text
        draft = cookie_from_response(r, COOKIE_DRAFT)
        assert draft, "wi_draft cookie not set"
        v = client.post(
            "/api/v1/public/verify-otp",
            json={"email": email, "otp": otp, "password": password, "confirm_password": password},
            headers={"host": host, "Cookie": f"{COOKIE_DRAFT}={draft}"},
        )
    return r, v


async def async_signup_and_commit(ac, slug: str, email: str, password: str, otp: str = "612088"):
    ps = _patches(otp)
    with contextlib.ExitStack() as stack:
        for p in ps:
            stack.enter_context(p)
        r = await ac.post(
            "/api/v1/public/signup",
            json=signup_body(slug, email),
            headers={"Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={continue_cookie(email)}"},
        )
        assert r.status_code == 201, r.text
        draft = cookie_from_response(r, COOKIE_DRAFT)
        assert draft, "wi_draft cookie not set"
        v = await ac.post(
            "/api/v1/public/verify-otp",
            json={"email": email, "otp": otp, "password": password, "confirm_password": password},
            headers={"Cookie": f"{COOKIE_DRAFT}={draft}"},
        )
    return r, v
