"""Person-scoped workspace login account (moved from /admin/users)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.deps.admin import access_level_to_role, has_full_access, role_to_access_level
from app.deps.auth import CurrentUser, get_current_user
from app.deps.entitlements import require_entitlement
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.models.tenant_auth import WORKSPACE_STATUS_ACTIVE, WORKSPACE_STATUS_SUSPENDED, TenantUser
from app.models.person import Person
from app.services.login_password_abuse import clear_login_password_fail_streak
from app.services.login_unlock_step_up_pending import set_login_step_up_pending_after_unlock
from app.services.sign_in_lock_state import build_sign_in_lock_state, build_sign_in_security_panel
from app.services.workspace_login_guard import assert_last_signing_admin_guard_tenant
from app.utils.rate_limit import clear_login_unlock_throttles_for_tenant_email

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/people",
    tags=["people-account"],
    dependencies=[Depends(require_entitlement("admin_sensitive"))],
)


class UserAccountOut(BaseModel):
    user_id: str
    username: str
    email: str
    phone: str | None
    access_level: str
    membership_status: str
    joined_at: str
    person_id: int
    workforce_display_name: str | None = None


class SignInSecurityOut(BaseModel):
    sign_in_status: str
    all_clear: bool
    reasons: list[str]
    trigger_sources: list[str]
    timestamps: dict[str, str | None]
    restriction_summary: dict[str, Any]
    lock_scope: dict[str, Any]
    note: str


class AccessLevelPatch(BaseModel):
    access_level: str = Field(..., description="READ_ONLY or FULL_ACCESS")


class ResolveLoginUserOut(BaseModel):
    person_id: int | None


async def _load_person(
    tenant_db: AsyncSession,
    tenant_id: int,
    person_id: int,
) -> Person:
    person = await tenant_db.scalar(
        select(Person).where(Person.tenant_id == int(tenant_id), Person.id == int(person_id))
    )
    if person is None:
        raise HTTPException(status_code=404, detail="Person not found")
    return person


async def _tenant_user_for_person(tenant_db: AsyncSession, tenant_id: int, person_id: int) -> TenantUser:
    """The person's workspace login in the company database (``tenant_users.person_id`` is unique)."""
    tu = await tenant_db.scalar(
        select(TenantUser).where(TenantUser.tenant_id == int(tenant_id), TenantUser.person_id == int(person_id))
    )
    if tu is None:
        raise HTTPException(status_code=404, detail="No workspace login linked to this person")
    return tu


def _account_out(tu: TenantUser, person: Person) -> UserAccountOut:
    name = f"{person.first_name or ''} {person.last_name or ''}".strip() or None
    return UserAccountOut(
        user_id=str(person.user_id),
        username=name or tu.email_norm,
        email=tu.email_norm,
        phone=person.work_phone or person.mobile_phone or person.phone or None,
        access_level=role_to_access_level(tu.workspace_role or "TENANT_MEMBER"),
        membership_status=(tu.workspace_status or "unknown"),
        joined_at=tu.created_at.isoformat() if tu.created_at else "",
        person_id=int(person.id),
        workforce_display_name=name,
    )


@router.get("/resolve-login-user/{platform_user_id}", response_model=ResolveLoginUserOut)
async def resolve_login_user(
    platform_user_id: str,  # historical route name; the value is the person's people.user_id
    tenant_id: int = Depends(require_tenant),
    _: CurrentUser = Depends(get_current_user),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    """The id is the person's permanent ``people.user_id`` (the signed-in user's id)."""
    person = await tenant_db.scalar(
        select(Person).where(Person.tenant_id == int(tenant_id), Person.user_id == str(platform_user_id)).limit(1)
    )
    return ResolveLoginUserOut(person_id=int(person.id) if person else None)


@router.get("/{person_id}/account", response_model=UserAccountOut)
async def get_person_account(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    _: CurrentUser = Depends(get_current_user),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    person = await _load_person(tenant_db, tenant_id, person_id)
    return _account_out(await _tenant_user_for_person(tenant_db, tenant_id, person_id), person)


@router.get("/{person_id}/account/sign-in-security", response_model=SignInSecurityOut)
async def get_person_sign_in_security(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    _: CurrentUser = Depends(get_current_user),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    email_norm = (await _tenant_user_for_person(tenant_db, tenant_id, person_id)).email_norm
    if not email_norm:
        raise HTTPException(status_code=400, detail="Invalid email for user")
    panel = await build_sign_in_security_panel(tenant_id, email_norm)
    return SignInSecurityOut.model_validate(panel)


@router.post("/{person_id}/account/unlock-sign-in")
async def unlock_person_sign_in(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    if not has_full_access(current_user.role):
        raise HTTPException(
            status_code=403,
            detail="Full access required to unlock sign-in.",
        )

    target_tu = await _tenant_user_for_person(tenant_db, tenant_id, person_id)
    email_norm = target_tu.email_norm
    if not email_norm:
        raise HTTPException(status_code=400, detail="Invalid email for user")

    state_before = await build_sign_in_lock_state(tenant_id, email_norm)
    had_workspace_sign_in_friction = not bool(
        state_before.get("overall", {}).get("all_clear_for_tenant_email_unlock_tool")
    )

    streak_deleted = await clear_login_password_fail_streak(tenant_id, email_norm)
    rate_cleared = clear_login_unlock_throttles_for_tenant_email(tenant_id, email_norm)
    mandated_next_sign_in_verification = False
    if had_workspace_sign_in_friction:
        await set_login_step_up_pending_after_unlock(db, tenant_id, email_norm)
        mandated_next_sign_in_verification = True
    state_after = await build_sign_in_lock_state(tenant_id, email_norm)

    logger.info(
        "people_account.unlock_sign_in tenant_id=%s actor=%s target_tenant_user=%s email_norm=%s streak_deleted=%s "
        "mandated_next_sign_in_verification=%s",
        tenant_id,
        current_user.user.id,
        target_tu.id,
        email_norm,
        streak_deleted,
        mandated_next_sign_in_verification,
    )

    if mandated_next_sign_in_verification:
        operator_message = (
            "Sign-in limits were cleared for this user. For security, they will need a verification code "
            "the next time they sign in. After that, they can trust the device to skip the code on that browser."
        )
    else:
        operator_message = (
            "No workspace-level sign-in limits were active for this email, so sign-in was already normal. "
            "They will not be asked for an extra email code solely because of this action."
        )

    return {
        "ok": True,
        "mandated_next_sign_in_verification": mandated_next_sign_in_verification,
        "cleared": {
            "platform_login_password_fail_streaks": {"rows_deleted": streak_deleted},
            "rate_limiters": rate_cleared,
        },
        "state_after": state_after,
        "note": "IP-wide login throttle is not cleared. If sign-in still fails, wait or use another network.",
        "operator_message": operator_message,
    }


@router.post("/{person_id}/account/suspend")
async def suspend_person_workspace_access(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    if not has_full_access(current_user.role):
        raise HTTPException(
            status_code=403,
            detail="Full access required to suspend users. Your role has read-only access.",
        )
    target_tu = await _tenant_user_for_person(tenant_db, tenant_id, person_id)
    if int(target_tu.id) == int(current_user.tenant_local_member_id or -1):
        raise HTTPException(status_code=400, detail="Cannot suspend yourself")
    await assert_last_signing_admin_guard_tenant(
        tenant_db,
        tenant_id=tenant_id,
        target_tenant_user_id=int(target_tu.id),
        action="suspend",
        actor_user_id=current_user.tenant_local_member_id,
        person_id=person_id,
    )
    target_tu.workspace_status = WORKSPACE_STATUS_SUSPENDED
    await tenant_db.commit()
    return {"ok": True, "status": "suspended"}


@router.post("/{person_id}/account/reactivate")
async def reactivate_person_workspace_access(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    if not has_full_access(current_user.role):
        raise HTTPException(
            status_code=403,
            detail="Full access required to reactivate users. Your role has read-only access.",
        )
    target_tu = await _tenant_user_for_person(tenant_db, tenant_id, person_id)
    target_tu.workspace_status = WORKSPACE_STATUS_ACTIVE
    await tenant_db.commit()
    return {"ok": True, "status": "active"}


@router.post("/{person_id}/account/remove-workspace-access")
async def remove_person_workspace_access(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    if not has_full_access(current_user.role):
        raise HTTPException(
            status_code=403,
            detail="Full access required to remove users.",
        )
    target_tu = await _tenant_user_for_person(tenant_db, tenant_id, person_id)
    if int(target_tu.id) == int(current_user.tenant_local_member_id or -1):
        raise HTTPException(status_code=400, detail="Cannot remove yourself from the workspace")
    await assert_last_signing_admin_guard_tenant(
        tenant_db,
        tenant_id=tenant_id,
        target_tenant_user_id=int(target_tu.id),
        action="remove",
        actor_user_id=current_user.tenant_local_member_id,
        person_id=person_id,
    )
    # The person stays in People; only the login is switched off (history keeps its actor ids).
    target_tu.status = "REMOVED"
    target_tu.workspace_status = WORKSPACE_STATUS_SUSPENDED
    target_tu.session_version = int(target_tu.session_version or 1) + 1
    await tenant_db.commit()
    return {"ok": True, "message": "User removed from this workspace"}


@router.patch("/{person_id}/account/access-level")
async def patch_person_workspace_access_level(
    person_id: int,
    body: AccessLevelPatch,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    if not has_full_access(current_user.role):
        raise HTTPException(
            status_code=403,
            detail="Full access required to change workspace access level.",
        )
    new_role = access_level_to_role(body.access_level)
    target_tu = await _tenant_user_for_person(tenant_db, tenant_id, person_id)
    if has_full_access(target_tu.workspace_role) and not has_full_access(new_role):
        await assert_last_signing_admin_guard_tenant(
            tenant_db,
            tenant_id=tenant_id,
            target_tenant_user_id=int(target_tu.id),
            action="demote_access",
            actor_user_id=current_user.tenant_local_member_id,
            person_id=person_id,
        )
    target_tu.workspace_role = new_role
    await tenant_db.commit()
    return {"ok": True, "access_level": role_to_access_level(new_role)}
