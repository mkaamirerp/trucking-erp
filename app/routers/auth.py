from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from app.utils.jwt_auth import TokenType, create_access_token, create_refresh_token, decode_token, extract_sv
from app.core.config import settings
from app.services.password_reset_links import build_password_reset_link
from app.deps.auth import get_current_user, CurrentUser, get_current_workspace_owner
from app.deps.tenant_db import open_tenant_session_by_id
from app.models.platform import (
    PlatformLoginOtpChallenge,
    PlatformOwnerProfile,
    PlatformTenant,
    TenantStatus,
)
from app.models.tenant_auth import WORKSPACE_STATUS_ACTIVE, TenantUser, TenantUserInvite
from app.routers.me import _account_setup_missing
from app.services.billing_catalogue import active_grant
from app.services.subscription_state import current_subscription, current_subscription_status, view_dict as subscription_view
from app.services.workspace_access import classify as classify_workspace
from app.services.company_profile import fetch_company_profile
from app.core.database import get_db
from app.utils.auth_identity import normalize_auth_email
from app.utils.password import verify_password
from app.deps.tenant import require_tenant
from app.services.tenant_credentials import apply_password_and_session_version_tenant_primary
from app.utils.email import send_password_reset_email
from app.utils.rate_limit import (
    check_create_workspace_rate_limits,
    forgot_password_may_send,
    rate_limit_login_ip,
    check_login_tenant_email_not_blocked,
    rate_limit_login_tenant_email,
    record_login_tenant_email_failure,
    rate_limit_login_step_up_issue,
    rate_limit_login_step_up_verify,
)
from app.utils.cookie_domain import effective_cookie_domain
from app.utils.login_trust_cookie import clear_login_trust_cookie, set_login_trust_cookie, verify_login_trust_cookie
from app.utils.workspace_urls import build_workspace_url
from app.utils.slug import is_slug_available
from app.schemas.signup import CreateWorkspaceRequest, VerifyOTPResponse, _normalize_phone_digits
from app.services.owner_profile_sync import to_e164
from app.services.workspace_bootstrap import provision_new_company
from app.services.login_failure_audit import (
    LOGIN_FAIL_APEX_NO_PLATFORM_TENANT,
    LOGIN_FAIL_NO_PLATFORM_MEMBERSHIP,
    LOGIN_FAIL_NO_PLATFORM_USER,
    LOGIN_FAIL_NO_TENANT_USER,
    LOGIN_FAIL_NO_WORKSPACE_MEMBER,
    LOGIN_FAIL_TENANT_AUTH_INCOMPLETE,
    LOGIN_FAIL_VERIFY_PLATFORM_PASSWORD,
    LOGIN_FAIL_VERIFY_TENANT_PASSWORD,
    log_and_persist_login_failure,
)
from app.services.login_password_abuse import (
    assert_login_human_verification_if_armed,
    clear_login_password_fail_streak,
    record_login_password_verify_failure,
)
from app.services.login_step_up_otp import (
    challenge_carries_prior_human_verification,
    issue_login_step_up_otp_for_challenge,
    login_step_up_challenge_gate_after_password,
    verify_login_step_up_otp_for_challenge,
)
from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field

router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])
logger = logging.getLogger(__name__)


def _cookie_params(token_type: str) -> dict:
    secure = bool(settings.secure_cookies)
    domain = effective_cookie_domain()
    max_age = settings.jwt_access_minutes * 60 if token_type == TokenType.ACCESS else settings.jwt_refresh_days * 24 * 3600
    base = {
        "httponly": True,
        "secure": secure,
        "samesite": settings.jwt_same_site,
        "max_age": max_age,
    }
    if domain:
        base["domain"] = domain
    if token_type == TokenType.REFRESH:
        base["path"] = "/api/v1/auth/refresh"
    else:
        base["path"] = "/"
    return base


def _workspace_url(request: Request, slug: str, path_suffix: str = "/dashboard") -> str:
    return build_workspace_url(request, slug, path_suffix)


@router.post("/refresh")
async def refresh(request: Request, response: Response, db=Depends(get_db)):
    token = request.cookies.get("refresh_token")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing refresh token")
    payload = decode_token(token, expected_type=TokenType.REFRESH)
    user_id = payload.get("sub")
    tenant_id = payload.get("tenant_id")
    tenant_slug = payload.get("tenant_slug")
    roles = payload.get("roles") or []
    if not user_id or not tenant_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    # The host names a company: the token must be that company's (same rule as get_current_user). On the main
    # domain the middleware takes the company from the token itself.
    host_tenant_id = getattr(request.state, "tenant_id", None)
    if host_tenant_id is not None and int(host_tenant_id) != int(tenant_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Session workspace does not match this host; open the app from your workspace URL.",
        )
    sv = extract_sv(payload)
    if sv is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    tenant_row = await db.scalar(select(PlatformTenant).where(PlatformTenant.id == int(tenant_id)))
    if not tenant_row:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")

    try:
        tu_id = int(str(user_id))
    except (TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
    sub: int | None = None
    sv_out: int | None = None
    roles_for_tokens: list = []
    async for tdb in open_tenant_session_by_id(int(tenant_id), allow_restricted=True):
        tu = await tdb.scalar(
            select(TenantUser).where(TenantUser.tenant_id == int(tenant_id), TenantUser.id == tu_id)
        )
        if not tu or (tu.status or "").upper() != "ACTIVE":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
        if int(getattr(tu, "session_version", 1) or 1) != int(sv):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
        if (tu.workspace_status or "").lower() != WORKSPACE_STATUS_ACTIVE:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
        roles_for_tokens = [tu.workspace_role] if tu.workspace_role else []
        sub = tu.id
        sv_out = int(tu.session_version)
        break

    if sub is None or sv_out is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
    access = create_access_token(
        user_id=sub, tenant_id=int(tenant_id), tenant_slug=tenant_slug, roles=roles_for_tokens, sv=sv_out
    )
    new_refresh = create_refresh_token(
        user_id=sub, tenant_id=int(tenant_id), tenant_slug=tenant_slug, roles=roles_for_tokens, sv=sv_out
    )

    response.set_cookie("access_token", access, **_cookie_params(TokenType.ACCESS))
    response.set_cookie("refresh_token", new_refresh, **_cookie_params(TokenType.REFRESH))
    return {"ok": True}


def _clear_cookie_params(token_type: str) -> dict:
    """Params for clearing a cookie (path/domain must match how it was set)."""
    base = _cookie_params(token_type)
    # Remove max_age so we can set 0; omit domain if None (some servers choke on domain=None)
    out = {
        "path": base["path"],
        "httponly": base["httponly"],
        "secure": base["secure"],
        "samesite": base["samesite"],
        "max_age": 0,
        "expires": 0,
    }
    if base.get("domain") is not None:
        out["domain"] = base["domain"]
    return out


@router.post("/logout")
async def logout(response: Response):
    # Clear auth cookies so no traces remain. Same path/domain as set_cookie so the browser removes them.
    try:
        params_access = _clear_cookie_params(TokenType.ACCESS)
        params_refresh = _clear_cookie_params(TokenType.REFRESH)
        response.set_cookie("access_token", "", **params_access)
        response.set_cookie("refresh_token", "", **params_refresh)
        clear_login_trust_cookie(response)
    except Exception:
        # Still return 200 so client can clear local state
        pass
    return {"ok": True}


@router.get("/me")
async def auth_me(current: CurrentUser = Depends(get_current_user), db=Depends(get_db)):
    tenant = current.tenant
    requires_setup, missing_fields, country = _account_setup_missing(tenant)
    _subscription = await current_subscription(db, tenant.id)
    _sub = _subscription.status if _subscription is not None else None
    access_mode = classify_workspace(tenant, _sub).mode
    company_profile = None
    p = await fetch_company_profile(int(tenant.id)) if tenant else None
    if p is not None:
        company_profile = {
            "legal_name": p.legal_name,
            "address": {
                "street": p.address_street or "",
                "city": p.address_city or "",
                "region": p.address_region or "",
                "postal": p.address_postal or "",
                "country": p.address_country or "",
            },
        }
    theme = (
        current.tenant_user.theme if current.tenant_user is not None else current.user.theme
    ) or "dark"
    profile_email = current.user.email
    profile_first = current.user.first_name or None
    profile_last = current.user.last_name or None
    if current.tenant_user is not None:
        tu = current.tenant_user
        profile_email = tu.email_norm or profile_email
        person = getattr(current, "person", None)
        if person is not None:
            profile_first = (person.first_name or "").strip() or profile_first
            profile_last = (person.last_name or "").strip() or profile_last
    out = {
        "user_id": current.user.id,
        "email": profile_email,
        "username": getattr(current.user, "username", None) or None,
        "first_name": profile_first,
        "last_name": profile_last,
        "tenant_id": tenant.id,
        "tenant_slug": tenant.slug,
        "tenant_name": tenant.name,
        "role": current.role,
        "email_verified": bool(getattr(current.user, "is_email_verified", True)),
        "access_mode": access_mode,
        # observation only (owner 2026-12-15): package, trial dates, days left, expired flag; nothing is restricted on it yet
        "subscription": subscription_view(_subscription, grant=await active_grant(db, tenant.id)),
        "requires_account_setup": requires_setup,
        "account_setup_missing": missing_fields,
        "country_code": country,
        "company_profile": company_profile,
        "tenant_auth_mode": "tenant",
        "theme": theme,
    }
    if current.tenant_user is not None:
        out["tenant_local_user_id"] = int(current.tenant_user.id)
    return out


class LoginRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    email: EmailStr
    password: str
    turnstile_token: str | None = Field(
        default=None,
        validation_alias=AliasChoices("turnstile_token", "cf_turnstile_response", "cf-turnstile-response"),
    )
    login_challenge_id: str | None = None
    # After successful login: if true, set optional device-trust cookie. Default false (opt-in, e.g. MFA checkbox).
    trust_this_device: bool = False


class LoginStepUpIssueRequest(BaseModel):
    login_challenge_id: str = Field(..., min_length=36, max_length=36)


class LoginStepUpVerifyRequest(BaseModel):
    login_challenge_id: str = Field(..., min_length=36, max_length=36)
    otp: str = Field(..., min_length=4, max_length=32)


def _hash_reset_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


RESET_TOKEN_EXPIRY_MINUTES = 60


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


async def _send_reset_email_safely(to: str, reset_link: str) -> None:
    """Runs after the response is sent, so a real account answers as fast as an unknown one."""
    try:
        await send_password_reset_email(to=to, reset_link=reset_link,
                                        expires_minutes=RESET_TOKEN_EXPIRY_MINUTES)
    except Exception as e:
        logger.warning("forgot_password: send_email failed: %s", e)


@router.post("/forgot-password")
async def forgot_password(payload: ForgotPasswordRequest, request: Request,
                          background_tasks: BackgroundTasks, db=Depends(get_db)):
    """Request a password reset email. Public (no login). Tenant-aware via host subdomain: only a person with a
    login in that company's database gets an email. Always returns 200 with a generic message (no enumeration).
    No visible limit (owner 2026-12-15): a locked-out user can always get a link. A silent bot guard (forgot_password_may_send) only
    stops floods: 1 email per account per minute, 10 per hour, 30 per 15 min per network address."""
    ok_msg = {
        "ok": True,
        "sent": True,
        "message": "If an account exists with that email, you will receive a password reset link shortly.",
    }
    try:
        email_norm = normalize_auth_email(payload.email)
        tenant_id = getattr(request.state, "tenant_id", None)
        if tenant_id is None:
            return ok_msg  # company passwords are reset on the company's own web address
        tenant_row = await db.scalar(select(PlatformTenant).where(PlatformTenant.id == int(tenant_id)))
        if tenant_row is None:
            return ok_msg
        if not forgot_password_may_send(request, int(tenant_id), email_norm):
            return ok_msg   # silent bot guard: same answer, nothing sent, the user's existing link stays valid

        raw_token = secrets.token_urlsafe(32)
        token_hash = _hash_reset_token(raw_token)
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=RESET_TOKEN_EXPIRY_MINUTES)

        async for tdb in open_tenant_session_by_id(int(tenant_id), allow_restricted=True):
            tu = await tdb.scalar(
                select(TenantUser).where(
                    TenantUser.tenant_id == int(tenant_id),
                    TenantUser.email_norm == email_norm,
                )
            )
            if not tu:
                return ok_msg
            tu.password_reset_token_hash = token_hash
            tu.password_reset_expires_at = expires_at
            await tdb.commit()
            recipient_email = tu.email_norm
            tenant_slug = getattr(request.state, "tenant_slug", None)
            reset_link = build_password_reset_link(raw_token=raw_token, tenant_slug=tenant_slug)
            if not bool(settings.secure_cookies):
                logger.warning("DEV_PASSWORD_RESET_LINK email=%s link=%s", recipient_email, reset_link)
            background_tasks.add_task(_send_reset_email_safely, recipient_email, reset_link)
            break
        return ok_msg
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("forgot_password: error (returning generic 200): %s", e)
        return ok_msg


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=12, max_length=256)


class AcceptInviteRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=12, max_length=256)


@router.post("/reset-password")
async def reset_password(payload: ResetPasswordRequest, request: Request, db=Depends(get_db)):
    """Set a new password using the token from the reset email (the token lives on the person's login in the
    company database)."""
    try:
        token_hash = _hash_reset_token(payload.token)
        now = datetime.now(timezone.utc)
        tenant_id = getattr(request.state, "tenant_id", None)
        if tenant_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Open the reset link from your company's web address.",
            )
        async for tdb in open_tenant_session_by_id(int(tenant_id), allow_restricted=True):
            tu = await tdb.scalar(
                select(TenantUser).where(
                    TenantUser.tenant_id == int(tenant_id),
                    TenantUser.password_reset_token_hash == token_hash,
                    TenantUser.password_reset_expires_at > now,
                )
                # One link, one use: a second request waits here until the first commits, then no longer matches.
                .with_for_update()
            )
            if tu:
                await apply_password_and_session_version_tenant_primary(
                    platform_db=db,
                    tenant_db=tdb,
                    tenant_id=int(tenant_id),
                    tenant_user=tu,
                    new_password_plain=payload.new_password,
                    bump_session=True,
                )
                return {"ok": True, "message": "Your password has been reset. You can now sign in."}
            break
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset link. Please request a new password reset.",
        )
    except HTTPException:
        raise
    except SQLAlchemyError as e:
        logger.exception("reset_password: database error")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password reset is temporarily unavailable. Please try again in a few minutes.",
        ) from e
    except Exception as e:
        logger.exception("reset_password: unexpected error")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Something went wrong. Please try again later.",
        ) from e


@router.post("/accept-invite")
async def accept_invite(
    payload: AcceptInviteRequest,
    request: Request,
    response: Response,
    tenant_id: int = Depends(require_tenant),
    db=Depends(get_db),
):
    """Set password and activate membership using invite token from email."""
    token_hash = _hash_reset_token(payload.token)
    now = datetime.now(timezone.utc)
    tenant = await db.scalar(
        select(PlatformTenant).where(PlatformTenant.id == tenant_id)
    )
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")

    sub: int | None = None
    sv_out: int | None = None
    roles: list = []
    async for tdb in open_tenant_session_by_id(int(tenant_id), allow_restricted=True):
        tinv = await tdb.scalar(
            select(TenantUserInvite).where(
                TenantUserInvite.token_hash == token_hash,
                TenantUserInvite.tenant_id == int(tenant_id),
                TenantUserInvite.expires_at > now,
                TenantUserInvite.consumed_at.is_(None),
            )
        )
        if not tinv:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired invite link. Ask your admin to send a new invite.",
            )
        tu = await tdb.scalar(
            select(TenantUser).where(
                TenantUser.tenant_id == int(tenant_id), TenantUser.id == tinv.tenant_user_id
            )
        )
        if not tu:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid invite")
        await apply_password_and_session_version_tenant_primary(
            platform_db=db,
            tenant_db=tdb,
            tenant_id=int(tenant_id),
            tenant_user=tu,
            new_password_plain=payload.new_password,
            bump_session=True,
            defer_tenant_commit=True,
        )
        tinv.consumed_at = now
        tu.workspace_status = WORKSPACE_STATUS_ACTIVE
        await tdb.commit()
        await tdb.refresh(tu)
        roles = [tu.workspace_role] if tu.workspace_role else []
        sv_out = int(tu.session_version)
        sub = tu.id
        break

    if sub is None or sv_out is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Invite acceptance could not be completed. Please try again or contact support.",
        )
    access = create_access_token(
        user_id=sub, tenant_id=tenant.id, tenant_slug=tenant.slug, roles=roles, sv=sv_out
    )
    refresh = create_refresh_token(
        user_id=sub, tenant_id=tenant.id, tenant_slug=tenant.slug, roles=roles, sv=sv_out
    )
    response.set_cookie("access_token", access, **_cookie_params(TokenType.ACCESS))
    response.set_cookie("refresh_token", refresh, **_cookie_params(TokenType.REFRESH))
    workspace_url = _workspace_url(request, tenant.slug, "/dashboard")
    return {"ok": True, "message": "Welcome! You can now sign in.", "workspace_url": workspace_url}


@router.post("/login")
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db=Depends(get_db),
):
    await rate_limit_login_ip(request)
    email_norm = normalize_auth_email(payload.email)
    tenant_id_ctx = getattr(request.state, "tenant_id", None)
    if tenant_id_ctx is None:
        base = (settings.base_domain or "truckerp.me").strip().lower()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Company sign-in is only available on your workspace web address "
                f"(for example https://your-company.{base}/login). "
                "Platform console access is separate."
            ),
        )
    tenant_id = int(tenant_id_ctx)
    await check_login_tenant_email_not_blocked(request, tenant_id, email_norm)   # only FAILED sign-ins count (owner 2026-12-15)
    tenant: PlatformTenant | None = await db.scalar(
        select(PlatformTenant).where(PlatformTenant.id == tenant_id)
    )
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
    _sub = await current_subscription_status(db, tenant.id)
    access = classify_workspace(tenant, _sub)
    if not access.authenticates:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tenant not ready")
    if access.restricted:
        # suspended / closed / setup not finished: only the company owner may sign in, and only to the recovery paths (tenant gate)
        owner_email = await db.scalar(select(PlatformOwnerProfile.email_normalized).where(PlatformOwnerProfile.id == tenant.owner_profile_id))
        if not owner_email or normalize_auth_email(owner_email) != email_norm:
            await log_and_persist_login_failure(request=request, tenant_id=tenant_id, tenant_slug=tenant.slug, tenant_auth_mode="tenant",
                                                email_norm=email_norm, reason_code=LOGIN_FAIL_NO_WORKSPACE_MEMBER)
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This company is restricted. Only the company owner can sign in right now.")

    familiar_device = verify_login_trust_cookie(request, int(tenant_id))
    human_verification_already_satisfied = await challenge_carries_prior_human_verification(
        db,
        tenant_id=int(tenant_id),
        email_norm=email_norm,
        login_challenge_id=payload.login_challenge_id,
    )

    sub: int | None = None
    sv_out: int | None = None
    roles: list = []
    async for tdb in open_tenant_session_by_id(int(tenant_id), allow_restricted=True):
        tu = await tdb.scalar(
            select(TenantUser).where(
                TenantUser.tenant_id == int(tenant_id),
                TenantUser.email_norm == email_norm,
            )
        )
        if not tu:
            await log_and_persist_login_failure(
                request=request,
                tenant_id=tenant_id,
                tenant_slug=tenant.slug,
                tenant_auth_mode="tenant",
                email_norm=email_norm,
                reason_code=LOGIN_FAIL_NO_TENANT_USER,
            )
            record_login_tenant_email_failure(tenant_id, email_norm)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
        if (tu.status or "").upper() != "ACTIVE":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is deactivated. Contact your workspace admin or support.",
            )
        if (tu.workspace_status or "").lower() != WORKSPACE_STATUS_ACTIVE:
            await log_and_persist_login_failure(
                request=request,
                tenant_id=tenant_id,
                tenant_slug=tenant.slug,
                tenant_auth_mode="tenant",
                email_norm=email_norm,
                reason_code=LOGIN_FAIL_NO_WORKSPACE_MEMBER,
            )
            record_login_tenant_email_failure(tenant_id, email_norm)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
        if not tu.password_hash:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Password not set for this account. Use 'Forgot password' to set one.",
            )
        await assert_login_human_verification_if_armed(
            tenant_id,
            email_norm,
            payload.turnstile_token,
            request=request,
            already_satisfied=human_verification_already_satisfied,
        )
        if not verify_password(payload.password, tu.password_hash):
            await record_login_password_verify_failure(tenant_id, email_norm)
            await log_and_persist_login_failure(
                request=request,
                tenant_id=tenant_id,
                tenant_slug=tenant.slug,
                tenant_auth_mode="tenant",
                email_norm=email_norm,
                reason_code=LOGIN_FAIL_VERIFY_TENANT_PASSWORD,
            )
            record_login_tenant_email_failure(tenant_id, email_norm)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

        gate = await login_step_up_challenge_gate_after_password(
            db,
            tenant_id=tenant_id,
            email_norm=email_norm,
            login_challenge_id=payload.login_challenge_id,
        )
        if gate is not None:
            return gate
        roles = [tu.workspace_role] if tu.workspace_role else []
        sv_out = int(getattr(tu, "session_version", 1) or 1)
        sub = tu.id
        break

    if sub is None or sv_out is None:
        await log_and_persist_login_failure(
            request=request,
            tenant_id=tenant_id,
            tenant_slug=tenant.slug,
            tenant_auth_mode="tenant",
            email_norm=email_norm,
            reason_code=LOGIN_FAIL_TENANT_AUTH_INCOMPLETE,
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    await clear_login_password_fail_streak(tenant_id, email_norm)
    access = create_access_token(
        user_id=sub, tenant_id=tenant.id, tenant_slug=tenant.slug, roles=roles, sv=sv_out
    )
    refresh = create_refresh_token(
        user_id=sub, tenant_id=tenant.id, tenant_slug=tenant.slug, roles=roles, sv=sv_out
    )
    response.set_cookie("access_token", access, **_cookie_params(TokenType.ACCESS))
    response.set_cookie("refresh_token", refresh, **_cookie_params(TokenType.REFRESH))
    if payload.trust_this_device:
        set_login_trust_cookie(response, int(tenant_id))
    workspace_url = _workspace_url(request, tenant.slug, "/dashboard")
    return {
        "ok": True,
        "workspace_url": workspace_url,
        "familiar_device": familiar_device,
    }


@router.post("/login-step-up/issue")
async def login_step_up_issue(
    payload: LoginStepUpIssueRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Issue login step-up OTP for an active login_challenge_id on this workspace Host. Uniform success body.
    """
    tenant_id = getattr(request.state, "tenant_id", None)
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant context required")
    ch = await db.scalar(
        select(PlatformLoginOtpChallenge).where(
            PlatformLoginOtpChallenge.id == payload.login_challenge_id.strip(),
            PlatformLoginOtpChallenge.tenant_id == int(tenant_id),
        )
    )
    email_for_rl = ch.email_norm if ch is not None else payload.login_challenge_id.strip()
    await rate_limit_login_step_up_issue(request, int(tenant_id), email_for_rl)
    await issue_login_step_up_otp_for_challenge(
        db=db,
        request=request,
        tenant_id=int(tenant_id),
        login_challenge_id=payload.login_challenge_id.strip(),
    )
    return {
        "ok": True,
        "message": "If an account exists for this workspace, you will receive a code shortly.",
    }


@router.post("/login-step-up/verify")
async def login_step_up_verify(
    payload: LoginStepUpVerifyRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Verify login step-up OTP for login_challenge_id on this workspace Host."""
    tenant_id = getattr(request.state, "tenant_id", None)
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant context required")
    ch = await db.scalar(
        select(PlatformLoginOtpChallenge).where(
            PlatformLoginOtpChallenge.id == payload.login_challenge_id.strip(),
            PlatformLoginOtpChallenge.tenant_id == int(tenant_id),
        )
    )
    email_for_rl = ch.email_norm if ch is not None else payload.login_challenge_id.strip()
    await rate_limit_login_step_up_verify(request, int(tenant_id), email_for_rl)
    ok = await verify_login_step_up_otp_for_challenge(
        db=db,
        request=request,
        tenant_id=int(tenant_id),
        login_challenge_id=payload.login_challenge_id.strip(),
        otp_code=payload.otp.strip(),
    )
    if not ok:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    return {"ok": True}


# Owner 2026-12-15: one company per email at signup; another company only from the owner's own portal, and that is future work.
# The route and its code stay for that design; until then it refuses everyone (also closes the restricted-owner free-trial hole).
ADDITIONAL_COMPANY_ENABLED = False


@router.post("/workspaces", response_model=VerifyOTPResponse)
async def create_workspace(
    payload: CreateWorkspaceRequest,
    request: Request,
    response: Response,
    owner: CurrentUser = Depends(get_current_workspace_owner),
    db=Depends(get_db),
):
    """
    The signed-in company OWNER adds another company (new platform tenant + its own database). The owner profile is
    shared; the new company gets the owner's same login (email + password hash) and a new people row. No platform
    user / map / membership rows are created. Uses platform DB + provisioning only.
    """
    if not ADDITIONAL_COMPANY_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "ADD_COMPANY_NOT_AVAILABLE",
                    "message": "Adding another company is not available yet. It will be offered later from your company portal."},
        )
    check_create_workspace_rate_limits(request, str(owner.user_id))

    normalized_slug = payload.workspace_slug
    if not await is_slug_available(db, normalized_slug):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Slug is not available")

    tu = owner.tenant_user
    if tu is None or not tu.password_hash:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Account has no password set")
    owner_phone = to_e164(payload.phone)
    if not owner_phone:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Phone is required")
    addr = payload.address
    owner_address = {
        "street": addr.street, "city": addr.city, "region": addr.region,
        "postal_code": addr.postal, "country": addr.country.strip().upper(),
    }

    now = datetime.now(timezone.utc)
    try:
        tenant = await provision_new_company(
            db,
            owner_email=tu.email_norm,
            owner_first_name=payload.first_name.strip(),
            owner_last_name=payload.last_name.strip(),
            owner_phone=owner_phone,
            owner_password_hash=tu.password_hash,
            normalized_slug=normalized_slug,
            company_name=payload.company_legal_name.strip(),
            country_code=owner_address["country"],
            now=now,
            owner_address=owner_address,
            owner_mobile_phone=owner_phone,
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        logger.exception("create_workspace integrity_error owner=%s slug=%s", owner.user_id, normalized_slug)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not create workspace. Try a different slug.",
        ) from None
    except HTTPException:
        await db.rollback()
        raise
    except Exception as exc:
        await db.rollback()
        logger.exception("create_workspace failed owner=%s", owner.user_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Workspace creation failed",
        ) from exc

    requires_company_setup = tenant.status == TenantStatus.PENDING_SETUP.value
    workspace_url = _workspace_url(
        request,
        tenant.slug,
        "/company-setup" if requires_company_setup else "/",
    )

    new_tu_id: int | None = None
    new_sv = 1
    new_roles = ["TENANT_ADMIN"]
    async for tdb in open_tenant_session_by_id(int(tenant.id), allow_restricted=True):
        new_tu = await tdb.scalar(
            select(TenantUser).where(
                TenantUser.tenant_id == int(tenant.id), TenantUser.email_norm == tu.email_norm
            )
        )
        if new_tu is not None:
            new_tu_id = int(new_tu.id)
            new_sv = int(getattr(new_tu, "session_version", 1) or 1)
            new_roles = [new_tu.workspace_role or "TENANT_ADMIN"]
        break
    if new_tu_id is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Workspace setup incomplete. Please contact support.",
        )
    access = create_access_token(
        user_id=new_tu_id, tenant_id=int(tenant.id), tenant_slug=tenant.slug, roles=new_roles, sv=new_sv
    )
    refresh = create_refresh_token(
        user_id=new_tu_id, tenant_id=int(tenant.id), tenant_slug=tenant.slug, roles=new_roles, sv=new_sv
    )
    response.set_cookie("access_token", access, **_cookie_params(TokenType.ACCESS))
    response.set_cookie("refresh_token", refresh, **_cookie_params(TokenType.REFRESH))

    return VerifyOTPResponse(
        message="Workspace created.",
        verified=True,
        requires_company_setup=requires_company_setup,
        workspace_url=workspace_url,
        tenant_id=int(tenant.id),
        slug=tenant.slug,
    )
