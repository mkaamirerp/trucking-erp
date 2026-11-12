"""Person-scoped workspace login account (moved from /admin/users)."""

from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.deps.admin import access_level_to_role, has_full_access, role_to_access_level
from app.deps.auth import CurrentUser, get_current_user
from app.deps.entitlements import require_entitlement
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db, open_tenant_session_by_id
from app.models.platform import (
    PlatformTenant,
    PlatformTenantMember,
    PlatformTenantUserMap,
    PlatformUser,
    TenantMembership,
    UserInvite,
)
from app.models.tenant_auth import WORKSPACE_STATUS_ACTIVE, WORKSPACE_STATUS_SUSPENDED, TenantUser, TenantUserInvite
from app.models.person import Person
from app.services.login_password_abuse import clear_login_password_fail_streak
from app.services.login_unlock_step_up_pending import set_login_step_up_pending_after_unlock
from app.services.people_workspace import (
    ensure_person_linked_for_workspace_user_invite,
    find_or_create_person_for_workspace_invite,
)
from app.services.sign_in_lock_state import build_sign_in_lock_state, build_sign_in_security_panel
from app.services.tenant_auth_constants import tenant_uses_tenant_db_auth
from app.services.workspace_login_guard import assert_last_signing_admin_guard
from app.utils.auth_identity import normalize_auth_email
from app.utils.rate_limit import clear_login_unlock_throttles_for_tenant_email
from app.utils.email import send_user_invite_email

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/people",
    tags=["people-account"],
    dependencies=[Depends(require_entitlement("admin_sensitive"))],
)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


INVITE_EXPIRY_HOURS = 24


def _invite_identity_http_error(exc: ValueError) -> HTTPException:
    code = str(exc)
    if code == "people_email_duplicate":
        return HTTPException(
            status_code=409,
            detail="Another person in this company already uses this login email. Link them in People before inviting.",
        )
    if code == "identity_link_conflict":
        return HTTPException(
            status_code=409,
            detail="This workspace user is already linked to a different person record.",
        )
    raise exc


async def _ensure_invited_tenant_user_person_link(
    tdb: AsyncSession,
    *,
    tenant_id: int,
    tenant_user_id: int,
    platform_user: PlatformUser,
    actor_user_id: int | None,
) -> None:
    tu = await tdb.scalar(
        select(TenantUser).where(
            TenantUser.tenant_id == int(tenant_id),
            TenantUser.id == int(tenant_user_id),
        )
    )
    if tu is None:
        return
    try:
        await ensure_person_linked_for_workspace_user_invite(
            tdb,
            tenant_id=int(tenant_id),
            tenant_user=tu,
            platform_user=platform_user,
            actor_user_id=actor_user_id,
        )
    except ValueError as exc:
        raise _invite_identity_http_error(exc) from exc


async def _perform_invite_resend(
    db: AsyncSession,
    *,
    tenant_id: int,
    tenant: PlatformTenant,
    user: PlatformUser,
    inviter_user_id: str,
    request: Request,
    actor_user_id: int | None = None,
) -> dict:
    now = datetime.now(timezone.utc)
    stale_invites = (
        await db.scalars(
            select(UserInvite).where(
                UserInvite.user_id == user.id,
                UserInvite.tenant_id == tenant_id,
                UserInvite.consumed_at.is_(None),
            )
        )
    ).all()
    for inv in stale_invites:
        inv.consumed_at = now
    await db.flush()

    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_token(raw_token)
    expires_at = now + timedelta(hours=INVITE_EXPIRY_HOURS)

    if tenant_uses_tenant_db_auth(getattr(tenant, "tenant_auth_mode", None)):
        pmap_u = await db.scalar(
            select(PlatformTenantUserMap).where(
                PlatformTenantUserMap.tenant_id == int(tenant_id),
                PlatformTenantUserMap.platform_user_id == str(user.id),
            )
        )
        if pmap_u:
            async for tdb in open_tenant_session_by_id(int(tenant_id)):
                _ti_res = await tdb.execute(
                    select(TenantUserInvite).where(
                        TenantUserInvite.tenant_id == int(tenant_id),
                        TenantUserInvite.tenant_user_id == int(pmap_u.tenant_user_id),
                        TenantUserInvite.consumed_at.is_(None),
                    )
                )
                stale_ti = list(_ti_res.scalars().all())
                for ti in stale_ti:
                    ti.consumed_at = now
                await tdb.flush()
                imap = await db.scalar(
                    select(PlatformTenantUserMap).where(
                        PlatformTenantUserMap.tenant_id == int(tenant_id),
                        PlatformTenantUserMap.platform_user_id == str(inviter_user_id),
                    )
                )
                inviter_tid = imap.tenant_user_id if imap else None
                tinv = TenantUserInvite(
                    tenant_id=int(tenant_id),
                    token_hash=token_hash,
                    tenant_user_id=int(pmap_u.tenant_user_id),
                    inviter_tenant_user_id=inviter_tid,
                    expires_at=expires_at,
                )
                tdb.add(tinv)
                await _ensure_invited_tenant_user_person_link(
                    tdb,
                    tenant_id=int(tenant_id),
                    tenant_user_id=int(pmap_u.tenant_user_id),
                    platform_user=user,
                    actor_user_id=actor_user_id,
                )
                await tdb.commit()
                break

    invite = UserInvite(
        token_hash=token_hash,
        user_id=user.id,
        tenant_id=tenant_id,
        inviter_user_id=inviter_user_id,
        expires_at=expires_at,
    )
    db.add(invite)

    base = settings.base_domain or request.url.hostname or "truckerp.me"
    scheme = request.url.scheme or "https"
    invite_link = f"{scheme}://{tenant.slug}.{base}/accept-invite?token={raw_token}"

    email_sent = True
    try:
        await send_user_invite_email(
            to=user.email,
            workspace_name=tenant.name,
            workspace_slug=tenant.slug,
            invite_link=invite_link,
            expires_hours=INVITE_EXPIRY_HOURS,
        )
    except Exception as e:
        logger.warning("invite resend: send_email failed: %s", e)
        email_sent = False
        if not getattr(settings, "secure_cookies", True):
            logger.warning("invite resend: DEV invite_link email=%s link=%s", user.email, invite_link)

    await db.commit()
    return {
        "ok": True,
        "email": user.email,
        "status": "invited",
        "message": (
            "Invite email sent again."
            if email_sent
            else "Invite renewed but email failed to send. Configure SMTP (Admin → Integrations) or copy the link from server logs."
        ),
        "email_sent": email_sent,
    }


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


class InviteUserRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=200)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=50)
    access_level: str = Field(default="READ_ONLY", description="READ_ONLY or FULL_ACCESS")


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


async def resolve_platform_user_id_for_person(
    db: AsyncSession,
    tenant_db: AsyncSession,
    tenant_id: int,
    person_id: int,
) -> str:
    person = await _load_person(tenant_db, tenant_id, person_id)
    if person.platform_user_id:
        return str(person.platform_user_id)
    tu = await tenant_db.scalar(
        select(TenantUser).where(
            TenantUser.tenant_id == int(tenant_id),
            TenantUser.person_id == int(person_id),
        ).limit(1)
    )
    if tu is not None:
        pmap = await db.scalar(
            select(PlatformTenantUserMap).where(
                PlatformTenantUserMap.tenant_id == int(tenant_id),
                PlatformTenantUserMap.tenant_user_id == int(tu.id),
            ).limit(1)
        )
        if pmap is not None:
            return str(pmap.platform_user_id)
    raise HTTPException(status_code=404, detail="No workspace login linked to this person")


async def resolve_person_id_for_platform_user(
    db: AsyncSession,
    tenant_db: AsyncSession,
    tenant_id: int,
    platform_user_id: str,
) -> int | None:
    person = await tenant_db.scalar(
        select(Person).where(
            Person.tenant_id == int(tenant_id),
            Person.platform_user_id == str(platform_user_id),
        ).limit(1)
    )
    if person is not None:
        return int(person.id)
    pmap = await db.scalar(
        select(PlatformTenantUserMap).where(
            PlatformTenantUserMap.tenant_id == int(tenant_id),
            PlatformTenantUserMap.platform_user_id == str(platform_user_id),
        ).limit(1)
    )
    if pmap is not None and pmap.tenant_user_id is not None:
        tu = await tenant_db.scalar(
            select(TenantUser).where(
                TenantUser.tenant_id == int(tenant_id),
                TenantUser.id == int(pmap.tenant_user_id),
            )
        )
        if tu is not None and tu.person_id is not None:
            return int(tu.person_id)
    return None


async def _build_user_account_out(
    db: AsyncSession,
    tenant_db: AsyncSession,
    tenant_id: int,
    platform_user_id: str,
    person_id: int,
) -> UserAccountOut:
    ptm = await db.scalar(
        select(PlatformTenantMember)
        .where(
            PlatformTenantMember.tenant_id == int(tenant_id),
            PlatformTenantMember.platform_user_id == str(platform_user_id),
        )
        .options(selectinload(PlatformTenantMember.platform_user))
        .limit(1)
    )
    if not ptm:
        raise HTTPException(status_code=404, detail="User not found in this workspace")

    membership = await db.scalar(
        select(TenantMembership).where(
            TenantMembership.user_id == ptm.platform_user_id,
            TenantMembership.tenant_id == int(tenant_id),
        ).limit(1)
    )
    pu = ptm.platform_user
    platform_display = (
        (pu.username or "").strip()
        or f"{(pu.first_name or '')} {(pu.last_name or '')}".strip()
        or pu.email
    )
    person = await tenant_db.get(Person, person_id)
    workforce_display_name: str | None = None
    if person is not None:
        workforce_display_name = (
            f"{person.first_name or ''} {person.last_name or ''}".strip() or None
        )
    display = workforce_display_name or platform_display
    return UserAccountOut(
        user_id=str(ptm.platform_user_id),
        username=display,
        email=pu.email,
        phone=getattr(pu, "phone", None) or None,
        access_level=role_to_access_level(ptm.role or "TENANT_MEMBER"),
        membership_status=membership.status if membership else "unknown",
        joined_at=membership.joined_at.isoformat() if membership and membership.joined_at else "",
        person_id=int(person_id),
        workforce_display_name=workforce_display_name,
    )


@router.get("/resolve-login-user/{platform_user_id}", response_model=ResolveLoginUserOut)
async def resolve_login_user(
    platform_user_id: str,
    tenant_id: int = Depends(require_tenant),
    _: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    person_id = await resolve_person_id_for_platform_user(db, tenant_db, tenant_id, platform_user_id)
    return ResolveLoginUserOut(person_id=person_id)


@router.get("/{person_id}/account", response_model=UserAccountOut)
async def get_person_account(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    _: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    await _load_person(tenant_db, tenant_id, person_id)
    platform_user_id = await resolve_platform_user_id_for_person(db, tenant_db, tenant_id, person_id)
    return await _build_user_account_out(db, tenant_db, tenant_id, platform_user_id, person_id)


@router.get("/{person_id}/account/sign-in-security", response_model=SignInSecurityOut)
async def get_person_sign_in_security(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    _: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    platform_user_id = await resolve_platform_user_id_for_person(db, tenant_db, tenant_id, person_id)
    ptm = await db.scalar(
        select(PlatformTenantMember).where(
            PlatformTenantMember.tenant_id == tenant_id,
            PlatformTenantMember.platform_user_id == platform_user_id,
        ).limit(1)
    )
    if not ptm:
        raise HTTPException(status_code=404, detail="User not found in this workspace")

    pu = await db.get(PlatformUser, platform_user_id)
    if not pu or not (pu.email or "").strip():
        raise HTTPException(status_code=400, detail="User has no email")

    email_norm = normalize_auth_email(pu.email)
    if not email_norm:
        raise HTTPException(status_code=400, detail="Invalid email for user")

    panel = await build_sign_in_security_panel(tenant_id, email_norm)
    return SignInSecurityOut.model_validate(panel)


@router.post("/account/invite")
async def invite_user(
    payload: InviteUserRequest,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not has_full_access(current_user.role):
        raise HTTPException(
            status_code=403,
            detail="Full access required to invite users. Your role has read-only access.",
        )

    email_norm = normalize_auth_email(payload.email)
    role = access_level_to_role(payload.access_level)

    tenant = await db.scalar(select(PlatformTenant).where(PlatformTenant.id == tenant_id))
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    user = await db.scalar(select(PlatformUser).where(PlatformUser.email == email_norm))
    existing_ptm = await db.scalar(
        select(PlatformTenantMember).where(
            PlatformTenantMember.tenant_id == tenant_id,
            PlatformTenantMember.platform_user_id == user.id,
        ).limit(1)
    ) if user else None

    if existing_ptm:
        tm_row = await db.scalar(
            select(TenantMembership).where(
                TenantMembership.user_id == user.id,
                TenantMembership.tenant_id == tenant_id,
            ).limit(1)
        )
        mstatus = (tm_row.status if tm_row else "").strip().lower()
        if mstatus == "active":
            raise HTTPException(status_code=400, detail="User is already a member of this workspace")
        if mstatus == "invited":
            if existing_ptm.role != role:
                existing_ptm.role = role
                await db.flush()
            return await _perform_invite_resend(
                db,
                tenant_id=tenant_id,
                tenant=tenant,
                user=user,
                inviter_user_id=current_user.user.id,
                request=request,
                actor_user_id=current_user.tenant_local_member_id or current_user.member_id,
            )

        raise HTTPException(
            status_code=400,
            detail=f"User already has access in this workspace (status: {tm_row.status or 'unknown'}).",
        )

    if not user:
        username_val = (payload.username or "").strip() or email_norm
        existing_username = await db.scalar(
            select(PlatformUser.id).where(
                func.lower(PlatformUser.username) == username_val.lower(),
                PlatformUser.username.isnot(None),
            ).limit(1)
        )
        if existing_username:
            raise HTTPException(status_code=400, detail="Username already taken")
        user = PlatformUser(
            email=email_norm,
            username=username_val,
            first_name=None,
            last_name=None,
            phone=(payload.phone or "").strip() or None,
            password_hash=None,
            status="ACTIVE",
        )
        db.add(user)
        await db.flush()

    ptm = PlatformTenantMember(
        tenant_id=tenant_id,
        platform_user_id=user.id,
        role=role,
    )
    db.add(ptm)
    await db.flush()

    tm = TenantMembership(
        user_id=user.id,
        tenant_id=tenant_id,
        status="invited",
        is_break_glass_owner=False,
    )
    db.add(tm)
    await db.flush()

    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_token(raw_token)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=INVITE_EXPIRY_HOURS)

    if tenant_uses_tenant_db_auth(getattr(tenant, "tenant_auth_mode", None)):
        imap = await db.scalar(
            select(PlatformTenantUserMap).where(
                PlatformTenantUserMap.tenant_id == int(tenant_id),
                PlatformTenantUserMap.platform_user_id == str(current_user.user.id),
            )
        )
        inviter_tid = imap.tenant_user_id if imap else None
        tenant_uid: int | None = None
        async for tdb in open_tenant_session_by_id(int(tenant_id)):
            # A login is created from a person: find-or-create the person first, then link the login.
            try:
                invite_person, _ = await find_or_create_person_for_workspace_invite(
                    tdb,
                    tenant_id=int(tenant_id),
                    platform_user=user,
                    actor_user_id=current_user.tenant_local_member_id or current_user.member_id,
                )
            except ValueError as exc:
                raise _invite_identity_http_error(exc) from exc
            tu = TenantUser(
                tenant_id=int(tenant_id),
                email_norm=email_norm,
                person_id=int(invite_person.id),
                password_hash=None,
                status="ACTIVE",
                workspace_status="invited",
                workspace_role=role,
            )
            tdb.add(tu)
            await tdb.flush()
            tinv = TenantUserInvite(
                tenant_id=int(tenant_id),
                token_hash=token_hash,
                tenant_user_id=tu.id,
                inviter_tenant_user_id=inviter_tid,
                expires_at=expires_at,
            )
            tdb.add(tinv)
            await _ensure_invited_tenant_user_person_link(
                tdb,
                tenant_id=int(tenant_id),
                tenant_user_id=int(tu.id),
                platform_user=user,
                actor_user_id=current_user.tenant_local_member_id or current_user.member_id,
            )
            await tdb.commit()
            tenant_uid = int(tu.id)
            break
        db.add(
            PlatformTenantUserMap(
                platform_user_id=str(user.id),
                tenant_id=int(tenant_id),
                tenant_user_id=int(tenant_uid),
            )
        )
        await db.flush()

    invite = UserInvite(
        token_hash=token_hash,
        user_id=user.id,
        tenant_id=tenant_id,
        inviter_user_id=current_user.user.id,
        expires_at=expires_at,
    )
    db.add(invite)

    base = settings.base_domain or request.url.hostname or "truckerp.me"
    scheme = request.url.scheme or "https"
    invite_link = f"{scheme}://{tenant.slug}.{base}/accept-invite?token={raw_token}"

    email_sent = True
    try:
        await send_user_invite_email(
            to=user.email,
            workspace_name=tenant.name,
            workspace_slug=tenant.slug,
            invite_link=invite_link,
            expires_hours=INVITE_EXPIRY_HOURS,
        )
    except Exception as e:
        logger.warning("invite_user: send_email failed: %s", e)
        email_sent = False
        if not getattr(settings, "secure_cookies", True):
            logger.warning("invite_user: DEV invite_link email=%s link=%s", user.email, invite_link)

    await db.commit()
    return {
        "ok": True,
        "email": user.email,
        "status": "invited",
        "message": (
            "Invite sent"
            if email_sent
            else "Invite created but email failed to send. Configure SMTP or check server logs."
        ),
        "email_sent": email_sent,
    }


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

    platform_user_id = await resolve_platform_user_id_for_person(db, tenant_db, tenant_id, person_id)
    ptm = await db.scalar(
        select(PlatformTenantMember).where(
            PlatformTenantMember.tenant_id == tenant_id,
            PlatformTenantMember.platform_user_id == platform_user_id,
        ).limit(1)
    )
    if not ptm:
        raise HTTPException(status_code=404, detail="User not found in this workspace")

    pu = await db.get(PlatformUser, platform_user_id)
    if not pu or not (pu.email or "").strip():
        raise HTTPException(status_code=400, detail="User has no email")

    email_norm = normalize_auth_email(pu.email)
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
        "people_account.unlock_sign_in tenant_id=%s actor=%s target=%s email_norm=%s streak_deleted=%s "
        "mandated_next_sign_in_verification=%s",
        tenant_id,
        current_user.user.id,
        platform_user_id,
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
    db: AsyncSession = Depends(get_db),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    if not has_full_access(current_user.role):
        raise HTTPException(
            status_code=403,
            detail="Full access required to suspend users. Your role has read-only access.",
        )

    platform_user_id = await resolve_platform_user_id_for_person(db, tenant_db, tenant_id, person_id)
    if platform_user_id == current_user.user.id:
        raise HTTPException(status_code=400, detail="Cannot suspend yourself")

    await assert_last_signing_admin_guard(
        db,
        tenant_db,
        tenant_id=tenant_id,
        target_platform_user_id=platform_user_id,
        action="suspend",
        actor_user_id=current_user.tenant_local_member_id or current_user.member_id,
        person_id=person_id,
    )

    tm = await db.scalar(
        select(TenantMembership).where(
            TenantMembership.user_id == platform_user_id,
            TenantMembership.tenant_id == tenant_id,
        ).limit(1)
    )
    if not tm:
        raise HTTPException(status_code=404, detail="User not found in this workspace")
    tm.status = "suspended"
    tenant = await db.scalar(select(PlatformTenant).where(PlatformTenant.id == int(tenant_id)))
    if tenant and tenant_uses_tenant_db_auth(getattr(tenant, "tenant_auth_mode", None)):
        pmap = await db.scalar(
            select(PlatformTenantUserMap).where(
                PlatformTenantUserMap.tenant_id == int(tenant_id),
                PlatformTenantUserMap.platform_user_id == str(platform_user_id),
            )
        )
        if pmap:
            async for tdb in open_tenant_session_by_id(int(tenant_id)):
                tu = await tdb.scalar(
                    select(TenantUser).where(
                        TenantUser.tenant_id == int(tenant_id),
                        TenantUser.id == int(pmap.tenant_user_id),
                    )
                )
                if tu:
                    tu.workspace_status = WORKSPACE_STATUS_SUSPENDED
                await tdb.commit()
                break
    await db.commit()
    return {"ok": True, "status": "suspended"}


@router.post("/{person_id}/account/reactivate")
async def reactivate_person_workspace_access(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    if not has_full_access(current_user.role):
        raise HTTPException(
            status_code=403,
            detail="Full access required to reactivate users. Your role has read-only access.",
        )

    platform_user_id = await resolve_platform_user_id_for_person(db, tenant_db, tenant_id, person_id)

    tm = await db.scalar(
        select(TenantMembership).where(
            TenantMembership.user_id == platform_user_id,
            TenantMembership.tenant_id == tenant_id,
        ).limit(1)
    )
    if not tm:
        raise HTTPException(status_code=404, detail="User not found in this workspace")
    tm.status = "active"
    tenant = await db.scalar(select(PlatformTenant).where(PlatformTenant.id == int(tenant_id)))
    if tenant and tenant_uses_tenant_db_auth(getattr(tenant, "tenant_auth_mode", None)):
        pmap = await db.scalar(
            select(PlatformTenantUserMap).where(
                PlatformTenantUserMap.tenant_id == int(tenant_id),
                PlatformTenantUserMap.platform_user_id == str(platform_user_id),
            )
        )
        if pmap:
            async for tdb in open_tenant_session_by_id(int(tenant_id)):
                tu = await tdb.scalar(
                    select(TenantUser).where(
                        TenantUser.tenant_id == int(tenant_id),
                        TenantUser.id == int(pmap.tenant_user_id),
                    )
                )
                if tu:
                    tu.workspace_status = WORKSPACE_STATUS_ACTIVE
                await tdb.commit()
                break
    await db.commit()
    return {"ok": True, "status": "active"}


@router.post("/{person_id}/account/resend-invite")
async def resend_invite_for_person(
    person_id: int,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    if not has_full_access(current_user.role):
        raise HTTPException(
            status_code=403,
            detail="Full access required to resend invites.",
        )

    platform_user_id = await resolve_platform_user_id_for_person(db, tenant_db, tenant_id, person_id)
    if platform_user_id == current_user.user.id:
        raise HTTPException(status_code=400, detail="Cannot resend invite to yourself")

    tenant = await db.scalar(select(PlatformTenant).where(PlatformTenant.id == tenant_id))
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    user = await db.get(PlatformUser, platform_user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    ptm = await db.scalar(
        select(PlatformTenantMember).where(
            PlatformTenantMember.tenant_id == tenant_id,
            PlatformTenantMember.platform_user_id == platform_user_id,
        ).limit(1)
    )
    if not ptm:
        raise HTTPException(status_code=404, detail="User is not in this workspace")

    tm = await db.scalar(
        select(TenantMembership).where(
            TenantMembership.user_id == platform_user_id,
            TenantMembership.tenant_id == tenant_id,
        ).limit(1)
    )
    if not tm or (tm.status or "").strip().lower() != "invited":
        raise HTTPException(
            status_code=400,
            detail="Resend is only for users who have not finished accepting their invite yet.",
        )

    return await _perform_invite_resend(
        db,
        tenant_id=tenant_id,
        tenant=tenant,
        user=user,
        inviter_user_id=current_user.user.id,
        request=request,
    )


@router.post("/{person_id}/account/remove-workspace-access")
async def remove_person_workspace_access(
    person_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    if not has_full_access(current_user.role):
        raise HTTPException(
            status_code=403,
            detail="Full access required to remove users.",
        )

    platform_user_id = await resolve_platform_user_id_for_person(db, tenant_db, tenant_id, person_id)
    if platform_user_id == current_user.user.id:
        raise HTTPException(status_code=400, detail="Cannot remove yourself from the workspace")

    await assert_last_signing_admin_guard(
        db,
        tenant_db,
        tenant_id=tenant_id,
        target_platform_user_id=platform_user_id,
        action="remove",
        actor_user_id=current_user.tenant_local_member_id or current_user.member_id,
        person_id=person_id,
    )

    ptm = await db.scalar(
        select(PlatformTenantMember).where(
            PlatformTenantMember.tenant_id == tenant_id,
            PlatformTenantMember.platform_user_id == platform_user_id,
        ).limit(1)
    )
    if not ptm:
        raise HTTPException(status_code=404, detail="User not found in this workspace")

    await db.execute(
        delete(UserInvite).where(
            UserInvite.user_id == platform_user_id,
            UserInvite.tenant_id == tenant_id,
        )
    )
    await db.execute(
        delete(TenantMembership).where(
            TenantMembership.user_id == platform_user_id,
            TenantMembership.tenant_id == tenant_id,
        )
    )
    await db.execute(
        delete(PlatformTenantMember).where(
            PlatformTenantMember.platform_user_id == platform_user_id,
            PlatformTenantMember.tenant_id == tenant_id,
        )
    )
    await db.flush()

    other_memberships = await db.scalar(
        select(func.count()).select_from(PlatformTenantMember).where(
            PlatformTenantMember.platform_user_id == platform_user_id
        )
    )
    if other_memberships == 0:
        orphan = await db.get(PlatformUser, platform_user_id)
        if orphan:
            await db.delete(orphan)

    await db.commit()
    return {"ok": True, "message": "User removed from this workspace"}


@router.patch("/{person_id}/account/access-level")
async def patch_person_workspace_access_level(
    person_id: int,
    body: AccessLevelPatch,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    if not has_full_access(current_user.role):
        raise HTTPException(
            status_code=403,
            detail="Full access required to change workspace access level.",
        )

    platform_user_id = await resolve_platform_user_id_for_person(db, tenant_db, tenant_id, person_id)
    new_role = access_level_to_role(body.access_level)

    ptm = await db.scalar(
        select(PlatformTenantMember).where(
            PlatformTenantMember.tenant_id == tenant_id,
            PlatformTenantMember.platform_user_id == platform_user_id,
        ).limit(1)
    )
    if not ptm:
        raise HTTPException(status_code=404, detail="User not found in this workspace")

    old_full = has_full_access(ptm.role)
    new_full = has_full_access(new_role)
    if old_full and not new_full:
        await assert_last_signing_admin_guard(
            db,
            tenant_db,
            tenant_id=tenant_id,
            target_platform_user_id=platform_user_id,
            action="demote_access",
            actor_user_id=current_user.tenant_local_member_id or current_user.member_id,
            person_id=person_id,
        )

    ptm.role = new_role
    tenant = await db.scalar(select(PlatformTenant).where(PlatformTenant.id == int(tenant_id)))
    if tenant and tenant_uses_tenant_db_auth(getattr(tenant, "tenant_auth_mode", None)):
        pmap = await db.scalar(
            select(PlatformTenantUserMap).where(
                PlatformTenantUserMap.tenant_id == int(tenant_id),
                PlatformTenantUserMap.platform_user_id == str(platform_user_id),
            )
        )
        if pmap:
            async for tdb in open_tenant_session_by_id(int(tenant_id)):
                tu = await tdb.scalar(
                    select(TenantUser).where(
                        TenantUser.tenant_id == int(tenant_id),
                        TenantUser.id == int(pmap.tenant_user_id),
                    )
                )
                if tu:
                    tu.workspace_role = new_role
                await tdb.commit()
                break

    await db.commit()
    return {
        "ok": True,
        "access_level": role_to_access_level(new_role),
    }
