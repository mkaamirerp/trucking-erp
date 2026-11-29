"""Shared helpers for the auth tests (workspace host, fake provisioning) + email normalisation.

The platform-mode login/refresh/reset/flip tests were removed with the legacy platform login mode (checkpoint B);
tenant-mode sign-in is covered by tests/test_checkpoint_b_company_people_have_no_platform_rows.py and
tests/live_flow/company_signin_flow.py.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select

from app.core.config import settings
from app.models.platform import PlatformTenant, TenantDBStatus, TenantStatus
from app.utils.auth_identity import normalize_auth_email


def _host(slug: str) -> str:
    base = (settings.base_domain or "truckerp.me").lower()
    return f"{slug}.{base}"


async def _fake_provision_tenant_db(tenant_id: int, db, *, activate: bool = True):
    """Mark tenant READY without running CREATE DATABASE / alembic."""
    from sqlalchemy.ext.asyncio import AsyncSession

    result = await db.execute(select(PlatformTenant).where(PlatformTenant.id == tenant_id))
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


def test_normalize_auth_email_trim_lower_no_gmail_dot_plus():
    assert normalize_auth_email("  User.Name+tag@gmail.com ") == "user.name+tag@gmail.com"
    assert normalize_auth_email(None) == ""
