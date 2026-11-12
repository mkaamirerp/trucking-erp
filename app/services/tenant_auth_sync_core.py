"""
Idempotent sync: platform members -> tenant_users (workspace_role/status), platform_tenant_user_map.

Uses a direct tenant DB URL (no Host / ACTIVE guard). Callers: provision READY repair, CLI sync script.
"""

from __future__ import annotations

import logging

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import AsyncSessionLocal
from app.core.db_url import to_async_pg_url
from app.models.platform import (
    PlatformTenant,
    PlatformTenantMember,
    PlatformUser,
    PlatformTenantUserMap,
    TenantMembership,
)
from app.services.tenant_auth_constants import tenant_uses_tenant_db_auth
from app.models.person import Person
from app.models.tenant_auth import TenantUser
from app.utils.auth_identity import normalize_auth_email

logger = logging.getLogger(__name__)


async def _find_existing_person(
    tdb: AsyncSession, *, tenant_id: int, platform_user_id: str, email_norm: str
) -> Person | None:
    """Existing Person by platform_user_id, else by normalized email if exactly one. Never creates."""
    person = await tdb.scalar(
        select(Person).where(Person.tenant_id == tenant_id, Person.platform_user_id == platform_user_id)
    )
    if person is not None:
        return person
    matches = (
        await tdb.scalars(
            select(Person)
            .where(Person.tenant_id == tenant_id, func.lower(func.trim(Person.email)) == email_norm)
            .limit(2)
        )
    ).all()
    return matches[0] if len(matches) == 1 else None


async def sync_tenant_auth_from_platform_members(tenant_id: int, tenant_db_url: str) -> None:
    """
    For each PlatformTenantMember with TenantMembership, upsert tenant auth rows and map.
    Mirrors app.scripts.sync_tenant_auth_from_platform loops; does not require tenant.status == ACTIVE.
    """
    async with AsyncSessionLocal() as pdb:
        tenant_row = await pdb.scalar(select(PlatformTenant).where(PlatformTenant.id == int(tenant_id)))
        if tenant_uses_tenant_db_auth(getattr(tenant_row, "tenant_auth_mode", None) if tenant_row else None):
            logger.info("tenant_auth_sync_skipped_tenant_mode tenant_id=%s", tenant_id)
            return

    async_url = to_async_pg_url(tenant_db_url)
    engine = create_async_engine(async_url)
    SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with AsyncSessionLocal() as pdb:
        members = (
            await pdb.scalars(
                select(PlatformTenantMember).where(PlatformTenantMember.tenant_id == int(tenant_id))
            )
        ).all()

    try:
        for ptm in members:
            async with AsyncSessionLocal() as pdb_r:
                user = await pdb_r.scalar(select(PlatformUser).where(PlatformUser.id == str(ptm.platform_user_id)))
                if not user:
                    continue
                tm = await pdb_r.scalar(
                    select(TenantMembership).where(
                        TenantMembership.user_id == user.id,
                        TenantMembership.tenant_id == int(tenant_id),
                    )
                )
                if not tm:
                    continue
                email_norm = normalize_auth_email(user.email)
                if not email_norm:
                    continue
                twm_status = "active" if (tm.status or "").lower() == "active" else (tm.status or "invited")

            async with SessionLocal() as tdb:
                tu = await tdb.scalar(
                    select(TenantUser).where(
                        TenantUser.tenant_id == int(tenant_id),
                        TenantUser.email_norm == email_norm,
                    )
                )
                role = ptm.role or "TENANT_MEMBER"
                if not tu:
                    # Link-only: sync never creates a Person (only door into People is onboarding).
                    sync_person = await _find_existing_person(
                        tdb, tenant_id=int(tenant_id), platform_user_id=str(user.id), email_norm=email_norm
                    )
                    if sync_person is None:
                        logger.warning(
                            "sync_skipped_no_person tenant_id=%s platform_user_id=%s",
                            tenant_id,
                            user.id,
                        )
                        continue
                    tu = TenantUser(
                        tenant_id=int(tenant_id),
                        email_norm=email_norm,
                        person_id=int(sync_person.id),
                        password_hash=user.password_hash,
                        password_reset_token_hash=user.password_reset_token_hash,
                        password_reset_expires_at=user.password_reset_expires_at,
                        session_version=int(getattr(user, "session_version", 1) or 1),
                        status="ACTIVE" if getattr(user, "status", "ACTIVE") == "ACTIVE" else "DISABLED",
                        workspace_status=twm_status,
                        workspace_role=role,
                    )
                    tdb.add(tu)
                    await tdb.flush()
                else:
                    tu.password_hash = user.password_hash
                    tu.password_reset_token_hash = user.password_reset_token_hash
                    tu.password_reset_expires_at = user.password_reset_expires_at
                    tu.session_version = int(getattr(user, "session_version", 1) or 1)
                    tu.workspace_status = twm_status
                    tu.workspace_role = role

                await tdb.flush()
                tenant_uid = int(tu.id)

                from app.services.people_workspace import reconcile_workspace_identity_links_for_auth

                try:
                    await reconcile_workspace_identity_links_for_auth(
                        tdb,
                        tenant_id=int(tenant_id),
                        tenant_user_id=tenant_uid,
                        platform_user_id=str(user.id),
                    )
                except ValueError as exc:
                    if str(exc) == "identity_link_conflict":
                        logger.warning(
                            "tenant auth sync: identity_link_conflict tenant_id=%s platform_user_id=%s tenant_user_id=%s",
                            tenant_id,
                            user.id,
                            tenant_uid,
                        )
                    else:
                        raise

                await tdb.commit()

            async with AsyncSessionLocal() as pdb_w:
                existing = await pdb_w.scalar(
                    select(PlatformTenantUserMap).where(
                        PlatformTenantUserMap.tenant_id == int(tenant_id),
                        PlatformTenantUserMap.platform_user_id == str(user.id),
                    )
                )
                if not existing:
                    pdb_w.add(
                        PlatformTenantUserMap(
                            platform_user_id=str(user.id),
                            tenant_id=int(tenant_id),
                            tenant_user_id=tenant_uid,
                        )
                    )
                    await pdb_w.commit()
    finally:
        await engine.dispose()
