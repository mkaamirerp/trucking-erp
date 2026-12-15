"""Part 1 cleanup: tenant-primary auth isolation (/me, reset, owner list)."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import BackgroundTasks
from fastapi import HTTPException

from app.deps.auth import CurrentUser
from app.models.platform import TenantStatus
from app.services.people_directory.read_models import build_people_list_items_out
from app.services.tenant_auth_constants import tenant_uses_tenant_db_auth


@pytest.mark.asyncio
async def test_tenant_mode_reset_password_no_tenant_token_returns_400_without_platform_lookup():
    from fastapi import Request

    from app.routers.auth import ResetPasswordRequest, reset_password

    payload = ResetPasswordRequest(token="unused-token-value-1234567890ab", new_password="newpassword12")
    request = MagicMock(spec=Request)
    request.state = SimpleNamespace(tenant_id=99, tenant_slug="acme")
    tenant_row = SimpleNamespace(tenant_auth_mode="tenant")
    platform_db = MagicMock()
    platform_db.scalar = AsyncMock(side_effect=[tenant_row, None])

    async def fake_open(_tid, **_kw):
        tdb = MagicMock()
        tdb.scalar = AsyncMock(return_value=None)
        yield tdb

    with patch("app.routers.auth.open_tenant_session_by_id", fake_open):
        with pytest.raises(HTTPException) as exc:
            await reset_password(payload, request, platform_db)
    assert exc.value.status_code == 400
    assert platform_db.scalar.await_count == 0  # no platform lookup at all (tenant lives in the company DB)


@pytest.mark.asyncio
async def test_tenant_mode_forgot_password_writes_no_token_to_platform_users():
    from fastapi import Request

    from app.routers.auth import ForgotPasswordRequest, forgot_password

    tu = SimpleNamespace(
        id=1,
        email_norm="owner@acme-corp.example.com",
        password_reset_token_hash=None,
        password_reset_expires_at=None,
    )
    request = MagicMock(spec=Request)
    request.state = SimpleNamespace(tenant_id=99, tenant_slug="acme")
    tenant_row = SimpleNamespace(tenant_auth_mode="tenant")
    platform_db = MagicMock()
    platform_db.scalar = AsyncMock(return_value=tenant_row)
    platform_db.commit = AsyncMock()

    async def fake_open(_tid, **_kw):
        tdb = MagicMock()
        tdb.scalar = AsyncMock(return_value=tu)
        tdb.commit = AsyncMock()
        yield tdb

    with (
        patch("app.routers.auth.open_tenant_session_by_id", fake_open),
        patch("app.routers.auth.send_password_reset_email", AsyncMock()),
    ):
        out = await forgot_password(
            ForgotPasswordRequest(email="owner@acme-corp.example.com"), request, BackgroundTasks(), platform_db
        )
    assert out["ok"] is True
    platform_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_auth_me_tenant_mode_uses_people_names_when_tenant_not_active():
    from app.routers.auth import auth_me

    tenant = SimpleNamespace(
        id=99,
        slug="acme",
        name="Acme",
        status=TenantStatus.SUSPENDED.value,
        tenant_auth_mode="tenant",
        company_profile=None,
    )
    platform_user = SimpleNamespace(
        id="plat-1",
        email="legacy@example.com",
        first_name="Legacy",
        last_name="Name",
        theme="dark",
        is_email_verified=True,
        username=None,
    )
    tenant_user = SimpleNamespace(
        id=7,
        email_norm="owner@company.test",
        theme="light",
    )
    person = SimpleNamespace(first_name="Tenant", last_name="Owner")
    current = CurrentUser(
        user=platform_user,
        tenant=tenant,
        role="TENANT_ADMIN",
        member_id=1,
        tenant_user=tenant_user,
        tenant_local_member_id=7,
        person=person,
    )
    with patch("app.routers.auth._account_setup_missing", return_value=(False, [], "US")):
        fake_db = MagicMock()
        fake_db.scalar = AsyncMock(return_value=None)   # no subscription row: /auth/me now reads the current subscription
        out = await auth_me(current, db=fake_db)
    assert out["first_name"] == "Tenant"
    assert out["last_name"] == "Owner"
    assert out["email"] == "owner@company.test"
    assert tenant_uses_tenant_db_auth(tenant.tenant_auth_mode)


@pytest.mark.asyncio
async def test_build_people_list_items_owner_flag_without_owner_in_role_codes():
    now = datetime.now(timezone.utc)
    owner = SimpleNamespace(
        id=1,
        tenant_id=5,
        user_id="u-1",
        employee_number=300,
        first_name="Ada",
        last_name="Owner",
        email="owner@company.test",
        city=None,
        region=None,
        status="ACTIVE",
        created_at=now,
        updated_at=now,
        phones=[],
        platform_user_id="pu-1",
    )
    employee = SimpleNamespace(
        id=2,
        tenant_id=5,
        user_id="u-2",
        employee_number=301,
        first_name="Bob",
        last_name="Driver",
        email="bob@company.test",
        city=None,
        region=None,
        status="ACTIVE",
        created_at=now,
        updated_at=now,
        phones=[],
        platform_user_id="pu-2",
    )
    db = MagicMock()
    db.scalars = AsyncMock(return_value=MagicMock(all=MagicMock(return_value=[])))
    with patch(
        "app.services.people_directory.read_models.batch_latest_hire_packets_for_people",
        AsyncMock(return_value={}),
    ):
        items = await build_people_list_items_out(
            db,
            tenant_id=5,
            people=[owner, employee],
            owner_person_ids={1},
        )
    by_id = {int(i.id): i for i in items}
    assert by_id[1].is_owner is True
    assert "Owner" not in by_id[1].active_role_codes
    assert by_id[2].is_owner is False
    assert "Owner" not in by_id[2].active_role_codes
