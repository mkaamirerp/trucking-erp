"""Protect the last workspace admin who can sign in from suspend, remove, or demotion."""

from __future__ import annotations

import logging

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.admin import has_full_access
from app.models.platform import PlatformTenantMember, TenantMembership
from app.models.tenant_auth import WORKSPACE_STATUS_ACTIVE, TenantUser
from app.services.audit_events import write_audit_event

logger = logging.getLogger(__name__)

GUARD_ACTIONS = frozenset({"suspend", "remove", "demote_access"})


async def count_active_signing_admins(
    db: AsyncSession,
    tenant_id: int,
    *,
    exclude_platform_user_id: str | None = None,
) -> int:
    """Members with full workspace access and an active membership (can sign in)."""
    members = list(
        (
            await db.scalars(
                select(PlatformTenantMember).where(PlatformTenantMember.tenant_id == int(tenant_id))
            )
        ).all()
    )
    count = 0
    for m in members:
        pid = str(m.platform_user_id)
        if exclude_platform_user_id is not None and pid == str(exclude_platform_user_id):
            continue
        if not has_full_access(m.role):
            continue
        tm = await db.scalar(
            select(TenantMembership)
            .where(
                TenantMembership.user_id == m.platform_user_id,
                TenantMembership.tenant_id == int(tenant_id),
            )
            .limit(1)
        )
        if tm is None:
            continue
        if (tm.status or "").strip().lower() != "active":
            continue
        count += 1
    return count


async def assert_last_signing_admin_guard(
    db: AsyncSession,
    tenant_db: AsyncSession,
    *,
    tenant_id: int,
    target_platform_user_id: str,
    action: str,
    actor_user_id: int | None = None,
    person_id: int | None = None,
) -> None:
    """
    Block suspend, remove, or demote when the target is the sole active full-access admin.
    Writes an audit row on block (best-effort).
    """
    if action not in GUARD_ACTIONS:
        return

    ptm = await db.scalar(
        select(PlatformTenantMember)
        .where(
            PlatformTenantMember.tenant_id == int(tenant_id),
            PlatformTenantMember.platform_user_id == str(target_platform_user_id),
        )
        .limit(1)
    )
    if ptm is None or not has_full_access(ptm.role):
        return

    if action == "demote_access":
        pass
    elif action in ("suspend", "remove"):
        pass

    remaining = await count_active_signing_admins(
        db, tenant_id, exclude_platform_user_id=str(target_platform_user_id)
    )
    if remaining >= 1:
        return

    detail = (
        "Cannot change this workspace login: they are the last admin who can sign in. "
        "Promote another member to Admin access first."
    )
    try:
        await write_audit_event(
            tenant_db,
            tenant_id=int(tenant_id),
            module="people",
            entity_type="person",
            entity_id=person_id if person_id is not None else str(target_platform_user_id),
            action="workspace_login_guard_blocked",
            source="api",
            actor_type="user",
            actor_user_id=actor_user_id,
            context_json={
                "guard_action": action,
                "target_platform_user_id": str(target_platform_user_id),
                "person_id": person_id,
            },
            reason_code="last_signing_admin",
            reason_note=detail,
            visibility="admin_sensitive",
        )
    except Exception:
        logger.exception("workspace_login_guard audit write failed")

    raise HTTPException(status_code=400, detail=detail)


async def assert_last_signing_admin_guard_tenant(
    tenant_db: AsyncSession,
    *,
    tenant_id: int,
    target_tenant_user_id: int,
    action: str,
    actor_user_id: int | None = None,
    person_id: int | None = None,
) -> None:
    """Tenant-mode version: the same rule, counted from ``tenant_users`` in the company database."""
    if action not in GUARD_ACTIONS:
        return
    target = await tenant_db.scalar(
        select(TenantUser).where(TenantUser.tenant_id == int(tenant_id), TenantUser.id == int(target_tenant_user_id))
    )
    if target is None or not has_full_access(target.workspace_role):
        return
    others = (
        await tenant_db.scalars(
            select(TenantUser).where(
                TenantUser.tenant_id == int(tenant_id), TenantUser.id != int(target_tenant_user_id)
            )
        )
    ).all()
    remaining = sum(
        1
        for tu in others
        if has_full_access(tu.workspace_role)
        and (tu.status or "").upper() == "ACTIVE"
        and (tu.workspace_status or "").lower() == WORKSPACE_STATUS_ACTIVE
    )
    if remaining >= 1:
        return

    detail = (
        "Cannot change this workspace login: they are the last admin who can sign in. "
        "Promote another member to Admin access first."
    )
    try:
        await write_audit_event(
            tenant_db,
            tenant_id=int(tenant_id),
            module="people",
            entity_type="person",
            entity_id=person_id if person_id is not None else str(target_tenant_user_id),
            action="workspace_login_guard_blocked",
            source="api",
            actor_type="user",
            actor_user_id=actor_user_id,
            context_json={
                "guard_action": action,
                "target_tenant_user_id": int(target_tenant_user_id),
                "person_id": person_id,
            },
            reason_code="last_signing_admin",
            reason_note=detail,
            visibility="admin_sensitive",
        )
    except Exception:
        logger.exception("workspace_login_guard audit write failed")

    raise HTTPException(status_code=400, detail=detail)
