"""Login success JSON must not expose JWTs; cookies remain the session channel."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from starlette.responses import Response

from app.routers.auth import LoginRequest, _cookie_params, login
from app.utils.jwt_auth import TokenType
from tests.support.auth_cookies import cookie_path_from_response, cookie_value_from_response


def _tenant():
    t = SimpleNamespace(
        id=1,
        slug="demo",
        name="Demo",
        status="ACTIVE",
        db_status="READY",
        tenant_auth_mode="platform",
        company_profile=None,
    )
    return t


def _tenant_user():
    """The company-database login row (sign-in reads tenant_users in the company DB, not a platform user)."""
    return SimpleNamespace(
        id=11,
        status="ACTIVE",
        workspace_status="active",
        workspace_role="TENANT_OWNER",
        password_hash="hashed",
        session_version=3,
    )


@pytest.mark.asyncio
async def test_login_success_sets_cookies_and_omits_tokens_from_json():
    tenant = _tenant()
    tu = _tenant_user()

    db = MagicMock()  # platform session: only the tenant lookup
    db.scalar = AsyncMock(side_effect=[tenant])
    tdb = MagicMock()  # company session: the tenant_users row
    tdb.scalar = AsyncMock(return_value=tu)

    async def _open_tenant_session(_tenant_id):
        yield tdb

    request = MagicMock()
    request.state = SimpleNamespace(tenant_id=1, tenant_slug="demo")
    request.url = SimpleNamespace(scheme="https", hostname="demo.truckerp.me")
    response = Response()
    payload = LoginRequest(email="owner@example.com", password="password123456")

    with (
        patch("app.routers.auth.rate_limit_login_ip", AsyncMock()),
        patch("app.routers.auth.rate_limit_login_tenant_email", AsyncMock()),
        patch("app.routers.auth.verify_login_trust_cookie", return_value=False),
        patch("app.routers.auth.assert_login_human_verification_if_armed", AsyncMock()),
        patch("app.routers.auth.login_step_up_challenge_gate_after_password", AsyncMock(return_value=None)),
        patch("app.routers.auth.open_tenant_session_by_id", _open_tenant_session),
        patch("app.routers.auth.verify_password", return_value=True),
        patch("app.routers.auth.clear_login_password_fail_streak", AsyncMock(return_value=0)),
    ):
        body = await login(payload, request, response, db)

    assert body.get("ok") is True
    assert "access_token" not in body
    assert "refresh_token" not in body
    assert cookie_value_from_response(response, "access_token")
    assert cookie_value_from_response(response, "refresh_token")
    assert cookie_path_from_response(response, "refresh_token") == "/api/v1/auth/refresh"
    assert cookie_path_from_response(response, "access_token") in ("/", None)


def test_auth_refresh_cookie_params_path():
    assert _cookie_params(TokenType.REFRESH)["path"] == "/api/v1/auth/refresh"
    assert _cookie_params(TokenType.ACCESS)["path"] == "/"
