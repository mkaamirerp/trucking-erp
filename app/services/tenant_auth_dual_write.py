"""Dual-write platform_users <-> tenant_users on credential changes when tenant uses tenant DB auth."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform import PlatformTenant, PlatformUser, PlatformTenantUserMap
from app.models.tenant_auth import TenantUser
from app.services.tenant_auth_constants import tenant_uses_tenant_db_auth
from app.utils.password import hash_password

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)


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
    Update tenant_users credentials (tenant-primary auth; no mirror to platform_users).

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


async def apply_password_and_session_version_platform_primary(
    *,
    platform_db: AsyncSession,
    tenant_db: AsyncSession,
    tenant_id: int,
    platform_user: PlatformUser,
    tenant_auth_mode: str,
    new_password_plain: str | None = None,
    bump_session: bool = True,
) -> None:
    """Update platform user first; mirror to tenant_users if map exists and tenant DB auth is active."""
    if new_password_plain:
        platform_user.password_hash = hash_password(new_password_plain)
        platform_user.password_reset_token_hash = None
        platform_user.password_reset_expires_at = None
    if bump_session:
        platform_user.session_version = int(getattr(platform_user, "session_version", 1) or 1) + 1
    await platform_db.commit()
    await platform_db.refresh(platform_user)

    if not tenant_uses_tenant_db_auth(tenant_auth_mode):
        return

    pmap = await platform_db.scalar(
        select(PlatformTenantUserMap).where(
            PlatformTenantUserMap.tenant_id == int(tenant_id),
            PlatformTenantUserMap.platform_user_id == str(platform_user.id),
        )
    )
    if not pmap:
        msg = (
            f"dual_write_missing_map tenant_id={tenant_id} platform_user_id={platform_user.id} "
            "tenant_auth_mode=tenant requires map row"
        )
        logger.critical(msg)
        raise RuntimeError(msg)

    tu = await tenant_db.scalar(
        select(TenantUser).where(
            TenantUser.tenant_id == int(tenant_id),
            TenantUser.id == int(pmap.tenant_user_id),
        )
    )
    if not tu:
        msg = f"dual_write_missing_tenant_user id={pmap.tenant_user_id}"
        logger.critical(msg)
        raise RuntimeError(msg)

    if new_password_plain:
        tu.password_hash = platform_user.password_hash
    if bump_session:
        tu.session_version = int(platform_user.session_version)
    tu.password_reset_token_hash = platform_user.password_reset_token_hash
    tu.password_reset_expires_at = platform_user.password_reset_expires_at
    await tenant_db.commit()


async def mirror_committed_platform_credentials_to_tenant_user(
    *,
    tenant_db: AsyncSession,
    tenant_id: int,
    tenant_user_id: int,
    platform_user: PlatformUser,
    commit: bool = True,
) -> TenantUser:
    """Copy platform password/session/reset fields onto the mapped tenant_user."""
    tu = await tenant_db.scalar(
        select(TenantUser).where(
            TenantUser.tenant_id == int(tenant_id),
            TenantUser.id == int(tenant_user_id),
        )
    )
    if not tu:
        msg = f"dual_write_missing_tenant_user id={tenant_user_id}"
        logger.critical(msg)
        raise RuntimeError(msg)
    tu.password_hash = platform_user.password_hash
    tu.session_version = int(getattr(platform_user, "session_version", 1) or 1)
    tu.password_reset_token_hash = platform_user.password_reset_token_hash
    tu.password_reset_expires_at = platform_user.password_reset_expires_at
    if commit:
        await tenant_db.commit()
    return tu


async def tenant_auth_maps_for_platform_user(
    platform_db: AsyncSession,
    platform_user_id: str,
) -> list[tuple[int, int]]:
    """
    Deterministic list of (tenant_id, tenant_user_id) for tenant-auth workspaces mapped to this user.
    Does not pick a single tenant when several exist; callers must apply the same credential to all.
    """
    maps = (
        await platform_db.execute(
            select(PlatformTenantUserMap)
            .where(PlatformTenantUserMap.platform_user_id == str(platform_user_id))
            .order_by(PlatformTenantUserMap.tenant_id.asc(), PlatformTenantUserMap.tenant_user_id.asc())
        )
    ).scalars().all()
    out: list[tuple[int, int]] = []
    for pmap in maps:
        pt = await platform_db.get(PlatformTenant, int(pmap.tenant_id))
        if not pt or not tenant_uses_tenant_db_auth(getattr(pt, "tenant_auth_mode", None)):
            continue
        out.append((int(pmap.tenant_id), int(pmap.tenant_user_id)))
    return out


async def apply_apex_password_reset_sync_mapped_tenants(
    *,
    platform_db: AsyncSession,
    platform_user: PlatformUser,
    new_password_plain: str,
    open_tenant_session,
) -> list[int]:
    """
    Apex/marketing-host reset updates platform_users only.

    Tenant-primary companies are never updated from apex; each company resets on its own host.
    ``open_tenant_session`` is accepted for API compatibility and is not used.
    """
    _ = open_tenant_session
    new_hash = hash_password(new_password_plain)
    new_sv = int(getattr(platform_user, "session_version", 1) or 1) + 1
    platform_user.password_hash = new_hash
    platform_user.session_version = new_sv
    platform_user.password_reset_token_hash = None
    platform_user.password_reset_expires_at = None
    await platform_db.commit()
    await platform_db.refresh(platform_user)
    return []


async def mirror_reset_tokens_to_platform(
    *,
    platform_db: AsyncSession,
    platform_user_id: str,
    token_hash: str | None,
    expires_at,
) -> None:
    puser = await platform_db.get(PlatformUser, platform_user_id)
    if not puser:
        msg = f"dual_write_reset_missing_platform_user id={platform_user_id}"
        logger.critical(msg)
        raise RuntimeError(msg)
    puser.password_reset_token_hash = token_hash
    puser.password_reset_expires_at = expires_at
    await platform_db.commit()


async def mirror_reset_tokens_to_tenant(
    *,
    tenant_db: AsyncSession,
    tenant_id: int,
    tenant_user_id: int,
    token_hash: str | None,
    expires_at,
) -> None:
    tu = await tenant_db.scalar(
        select(TenantUser).where(TenantUser.tenant_id == int(tenant_id), TenantUser.id == int(tenant_user_id))
    )
    if not tu:
        msg = f"dual_write_reset_missing_tenant_user id={tenant_user_id}"
        logger.critical(msg)
        raise RuntimeError(msg)
    tu.password_reset_token_hash = token_hash
    tu.password_reset_expires_at = expires_at
    await tenant_db.commit()
