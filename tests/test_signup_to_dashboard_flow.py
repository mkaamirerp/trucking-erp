"""
Mock integration test: full flow from signup → dashboard (and legacy verify_otp → dashboard).

Runs without a browser. Requires DATABASE_URL; skips if unset.

To run with a real database (e.g. local Postgres):
  export DATABASE_URL=postgresql+asyncpg://user:pass@localhost/dbname
  pytest tests/test_signup_to_dashboard_flow.py -v

Flows covered:
- Draft until OTP: POST /signup (OTP row only) → POST /verify-otp (commit; mocked provision_tenant_db) → GET /api/v1/auth/me.
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform import (
    OTPPurpose,
    PlatformOTPToken,
    PlatformSubscription,
    PlatformTenant,
    PlatformTenantMember,
    PlatformUser,
    SubscriptionPlan,
    SubscriptionStatus,
    TenantDBStatus,
    TenantStatus,
)
from app.utils.otp import get_otp_expiration, hash_otp
from app.utils.password import hash_password
from tests.support.auth_cookies import access_token_from_login_response

# Skip when DATABASE_URL is not set (e.g. CI without Postgres)
SKIP_NO_DB = not os.environ.get("DATABASE_URL")


async def _fake_provision_tenant_db(tenant_id: int, db: AsyncSession, *, activate: bool = True):
    """Update tenant to READY/ACTIVE without running real CREATE DATABASE or alembic."""
    result = await db.execute(
        select(PlatformTenant).where(PlatformTenant.id == tenant_id)
    )
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    tenant.db_status = TenantDBStatus.READY.value
    tenant.db_name = tenant.db_name or f"tenant_{tenant.slug.replace('-', '_')}"
    if activate:
        tenant.status = TenantStatus.ACTIVE.value
    tenant.provisioned_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(tenant)
    return tenant


@pytest.mark.skipif(SKIP_NO_DB, reason="DATABASE_URL required for signup flow test")
def test_signup_otp_commit_then_dashboard(client):
    """Draft-until-OTP flow: POST /signup (OTP only) -> POST /verify-otp (commit, cookies) -> GET /api/v1/auth/me."""
    from tests.support.signup_flow import sync_signup_and_commit

    slug_suffix = uuid.uuid4().hex[:8]
    workspace_slug = f"flowtest_{slug_suffix}"
    email = f"flowtest_{slug_suffix}@example.com"

    signup_resp, response = sync_signup_and_commit(client, workspace_slug, email, "password123456")
    assert signup_resp.json().get("requires_otp") is True
    assert "access_token" not in signup_resp.cookies  # /signup logs nobody in

    assert response.status_code == 200, response.text
    data = response.json()
    assert data.get("verified") is True
    tenant_slug = data.get("slug")
    assert tenant_slug and tenant_slug in data["workspace_url"]
    assert "access_token" in response.cookies
    assert "refresh_token" in response.cookies

    me_response = client.get("/api/v1/auth/me", headers={"host": "truckerp.me"})
    assert me_response.status_code == 200, me_response.text
    me_data = me_response.json()
    assert me_data.get("email") == email
    assert me_data.get("tenant_slug") == tenant_slug
    assert me_data.get("tenant_id") is not None


@pytest.mark.skipif(SKIP_NO_DB, reason="DATABASE_URL required for cookie /me test")
def test_login_then_me_with_httponly_cookies(client):
    """Login sets HttpOnly cookies and does not put JWTs in JSON; GET /auth/me succeeds with cookies."""
    slug_suffix = uuid.uuid4().hex[:8]
    workspace_slug = f"beartest_{slug_suffix}"
    email = f"beartest_{slug_suffix}@example.com"
    password = "password123456"
    from tests.support.signup_flow import sync_signup_and_commit

    _signup, verify = sync_signup_and_commit(client, workspace_slug, email, password)
    assert verify.status_code == 200, verify.text
    tenant_slug = verify.json().get("slug")
    assert tenant_slug

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
        headers={"host": f"{tenant_slug}.truckerp.me"},
    )
    assert login_resp.status_code == 200, login_resp.text
    login_data = login_resp.json()
    assert "access_token" not in login_data
    assert "refresh_token" not in login_data
    assert login_data.get("ok") is True
    access_token = access_token_from_login_response(login_resp)

    me_cookie = client.get(
        "/api/v1/auth/me",
        headers={"host": f"{tenant_slug}.truckerp.me"},
    )
    assert me_cookie.status_code == 200, me_cookie.text
    assert me_cookie.json().get("tenant_slug") == tenant_slug

    # Cookie value remains a valid JWT if presented as Bearer, but login JSON no longer exposes it.
    me_bearer = client.get(
        "/api/v1/me",
        headers={
            "Authorization": f"Bearer {access_token}",
            "host": f"{tenant_slug}.truckerp.me",
        },
    )
    assert me_bearer.status_code == 200, me_bearer.text
    assert me_bearer.json().get("tenant_id") is not None
