"""Protect the last workspace admin who can sign in from suspend, remove, or demotion."""

from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps.admin import has_full_access
from app.models.tenant_auth import WORKSPACE_STATUS_ACTIVE, TenantUser
from app.services.audit_events import write_audit_event

GUARD_ACTIONS = frozenset({"suspend", "remove", "demote_access"})


async def assert_last_signing_admin_guard_tenant(
    tenant_db: AsyncSession,
    *,
    tenant_id: int,
    target_tenant_user_id: int,
    action: str,
    actor_user_id: int | None = None,
    person_id: int | None = None,
) -> None:
    """Block suspend / remove / demote when the target is the sole active full-access admin (counted from
    ``tenant_users`` in the company database). Writes and commits an audit row on
    block (best-effort). Call it before changing anything in ``tenant_db``."""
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
    # The refusal below ends the request, which would drop an uncommitted row. Every caller runs this guard before
    # changing anything, so the audit row is all this commits.
    await tenant_db.commit()

    raise HTTPException(status_code=400, detail=detail)
