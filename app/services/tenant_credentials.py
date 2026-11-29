"""Credential changes for a company login (tenant_users in the company database)."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant_auth import TenantUser
from app.utils.password import hash_password


async def apply_password_and_session_version_tenant_primary(
    *,
    platform_db: AsyncSession,
    tenant_db: AsyncSession,
    tenant_id: int,
    tenant_user: TenantUser,
    new_password_plain: str | None = None,
    bump_session: bool = True,
    defer_tenant_commit: bool = False,
) -> None:
    """
    Update tenant_users credentials (the company database is the only place logins live).

    When defer_tenant_commit=True, only mutates objects in tenant_db; caller must commit tenant and
    refresh tenant_user.
    """
    if new_password_plain:
        tenant_user.password_hash = hash_password(new_password_plain)
        tenant_user.password_reset_token_hash = None
        tenant_user.password_reset_expires_at = None
    if bump_session:
        tenant_user.session_version = int(getattr(tenant_user, "session_version", 1) or 1) + 1
    if defer_tenant_commit:
        return
    await tenant_db.commit()
    await tenant_db.refresh(tenant_user)
