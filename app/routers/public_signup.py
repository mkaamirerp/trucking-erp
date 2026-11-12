from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status, File, UploadFile, Response
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.utils.cookie_domain import effective_cookie_domain
from app.utils.workspace_urls import build_workspace_url
from app.core.database import get_db
from app.deps.tenant import tenant_slug_from_request
from app.core.storage import save_company_doc_upload, serve_file
from app.services.load_parser_tenant_identity_exclusion import (
    invalidate_load_parser_tenant_identity_cache,
)
from app.models.platform import (
    OTPPurpose,
    PlatformCompanyProfile,
    PlatformOnboardingPayload,
    PlatformOTPToken,
    PlatformSecurityEvent,
    PlatformOwnerProfile,
    PlatformTenant,
    PlatformTenantUserMap,
    PlatformUser,
    TenantDBStatus,
    TenantStatus,
)
from app.schemas.signup import (
    CompanySetupRequest,
    CompanySetupResponse,
    SignupRequest,
    SignupResponse,
    SlugAvailabilityResponse,
    SignupFieldAvailabilityResponse,
    SetupPrefillResponse,
    ResendOTPRequest,
    VerifyOTPRequest,
    VerifyOTPResponse,
    _normalize_phone_digits,
)
from app.utils.email import send_otp_email, send_signup_failure_alert, send_signup_welcome_email
from app.utils.jwt_auth import create_access_token, create_refresh_token, TokenType
from app.utils.otp import check_otp, generate_otp, get_otp_expiration, hash_otp
from app.utils.password import hash_password
from app.utils.rate_limit import (
    check_resend_otp_identity_limit,
    check_verify_otp_identity_limit,
    rate_limit_resend_otp,
    rate_limit_verify_otp,
)
from app.utils.slug import SLUG_REGEX, generate_slug_suggestions, is_slug_available, normalize_slug
from app.services.tenant_provisioning import provision_tenant_db
from app.services.workspace_bootstrap import provision_new_workspace_for_platform_user
from app.deps.tenant_db import open_tenant_session_by_id
from app.models.tenant_auth import TenantUser
from app.services.tenant_auth_constants import tenant_uses_tenant_db_auth
from app.constants.workspace_intake import WORKSPACE_INTAKE_COOKIE_NAME
from app.services.workspace_intake import workspace_intake_email_check
from app.utils.signup_tokens import (
    COOKIE_DRAFT,
    PURPOSE_DRAFT,
    TTL_DRAFT,
    encode_signup_token,
    read_continuation_cookie,
    read_draft_cookie,
)

router = APIRouter(prefix="/api/v1/public", tags=["public-signup"])
logger = logging.getLogger(__name__)


async def _tenant_from_host_for_company_setup(request: Request, db: AsyncSession) -> PlatformTenant:
    slug = tenant_slug_from_request(request)
    if not slug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tenant required: open company setup from your workspace URL (tenant subdomain).",
        )
    tenant = await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == slug.lower()))
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
    return tenant


def _request_host(request: Request) -> str | None:
    host = request.headers.get("host") or request.url.hostname
    if not host:
        return None
    return host.split(":", 1)[0].lower().strip()


def _is_tenant_subdomain(host: str | None) -> bool:
    if not host:
        return False
    if host in {"localhost", "127.0.0.1"}:
        return False
    base_domain = (settings.base_domain or "").lower().strip()
    if not base_domain:
        return False
    if host == base_domain:
        return False
    if host in {f"www.{base_domain}", f"auth.{base_domain}"}:
        return False
    return host.endswith(f".{base_domain}")


def _public_sign_in_client_config() -> dict[str, str | None]:
    """
    Non-secret values for workspace sign-in UI (Turnstile widget).
    Expose site key only when server-side secret is also configured.
    """
    sec = (settings.turnstile_secret_key or "").strip()
    site = (getattr(settings, "turnstile_site_key", None) or "").strip()
    if sec and site:
        return {"turnstile_site_key": site}
    return {"turnstile_site_key": None}


@router.get("/tenant/{slug}")
async def get_tenant_status(slug: str, db: AsyncSession = Depends(get_db)):
    """
    Public endpoint to check tenant status by slug.

    Returns tenant status information without requiring authentication.
    Used by frontend to validate tenant before routing to protected pages.

    **Sign-in:** When Turnstile is fully configured on the API (`TURNSTILE_SECRET_KEY` + `TURNSTILE_SITE_KEY`),
    the JSON includes `turnstile_site_key` (public widget key) so the SPA can load Turnstile **at runtime**
    without relying on a frontend build-time env var.

    Returns:
    - 200: Tenant exists and is ACTIVE/READY
    - 404: Tenant does not exist
    - 403: Tenant exists but is NOT ACTIVE or NOT READY
    """
    tenant = await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == slug.lower().strip()))
    
    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found"
        )
    
    if tenant.status == TenantStatus.SUSPENDED.value:
        return {
            "exists": True,
            "slug": tenant.slug,
            "status": tenant.status,
            "db_status": tenant.db_status,
            "ready": False,
            "reason": "Tenant account is suspended",
            **_public_sign_in_client_config(),
        }

    if tenant.db_status != TenantDBStatus.READY.value:
        return {
            "exists": True,
            "slug": tenant.slug,
            "status": tenant.status,
            "db_status": tenant.db_status,
            "ready": False,
            "reason": "Tenant database is not ready",
            **_public_sign_in_client_config(),
        }

    # Tenant is ready for app access only when ACTIVE
    return {
        "exists": True,
        "slug": tenant.slug,
        "status": tenant.status,
        "db_status": tenant.db_status,
        "ready": tenant.status == TenantStatus.ACTIVE.value,
        **_public_sign_in_client_config(),
    }


@router.get("/check-slug-availability", response_model=SlugAvailabilityResponse)
async def check_slug_availability(slug: str, db: AsyncSession = Depends(get_db)):
    try:
        normalized = normalize_slug(slug)
        # Reject if normalization altered invalid characters or pattern does not match
        if normalized != slug.strip().lower() or not SLUG_REGEX.match(normalized):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Slug must contain only lowercase letters, numbers, and hyphens",
            )
        available = await is_slug_available(db, normalized)
        if available:
            return SlugAvailabilityResponse(available=True, slug=normalized, suggestions=None)
        suggestions = await generate_slug_suggestions(db, normalized)
        return SlugAvailabilityResponse(available=False, slug=normalized, suggestions=suggestions)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("check_slug_availability failed slug=%s: %s", slug, exc)
        # Never 500: return 200 with error so UI can distinguish system failure from "slug taken".
        # If we returned only available=False without error, the UI would show "slug already taken".
        try:
            safe_slug = normalize_slug(slug) if slug else ""
        except Exception:
            safe_slug = (slug or "")[:63]
        return SlugAvailabilityResponse(
            available=False,
            slug=safe_slug or "slug",
            suggestions=None,
            error="temporary_check_failure",
        )


@router.get("/check-signup-email", response_model=SignupFieldAvailabilityResponse)
async def check_signup_email_availability(email: str, db: AsyncSession = Depends(get_db)):
    """
    Pre-submit UX: reports whether the email is already registered.
    Does not change POST /signup anti-enumeration behavior.
    """
    email_lower = (email or "").strip().lower()
    if not email_lower or "@" not in email_lower or len(email_lower) > 255:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid email")
    owner_outcome = await workspace_intake_email_check(db, email_lower)
    return SignupFieldAvailabilityResponse(
        available=owner_outcome == "none",
        normalized=email_lower,
    )


@router.get("/check-signup-phone", response_model=SignupFieldAvailabilityResponse)
async def check_signup_phone_availability(phone: str, db: AsyncSession = Depends(get_db)):
    """
    Pre-submit UX: phone uniqueness for new workspace owners only (platform_owner_profiles).
    """
    digits = _normalize_phone_digits(phone or "")
    if len(digits) < 7 or len(digits) > 15:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid phone")
    owner_phone_digits = func.nullif(
        func.regexp_replace(func.coalesce(PlatformOwnerProfile.phone, ""), "[^0-9]", "", "g"),
        "",
    )
    existing = await db.scalar(select(PlatformOwnerProfile.id).where(owner_phone_digits == digits))
    return SignupFieldAvailabilityResponse(available=existing is None, normalized=digits)


def _signup_cookie_params(max_age: int, *, samesite: str) -> dict:
    out: dict = {
        "httponly": True,
        "secure": True,  # wi_draft: HttpOnly + Secure + SameSite=Lax (locked rule); independent of SECURE_COOKIES
        "samesite": samesite,
        "path": "/",
        "max_age": max_age,
    }
    domain = effective_cookie_domain()
    if domain:
        out["domain"] = domain
    return out


def _clear_signup_cookies(response: Response) -> None:
    domain = effective_cookie_domain()
    for name in (COOKIE_DRAFT, WORKSPACE_INTAKE_COOKIE_NAME):
        response.delete_cookie(name, path="/", domain=domain or None)


async def _delete_unconsumed_signup_otps(db: AsyncSession, email_lower: str) -> None:
    """Remove this email's pending signup OTP rows, plus any other pending signup OTP row that has expired.

    Consumed rows are kept: they are the record of a completed signup. Run before every new OTP and on cancel,
    so an abandoned signup leaves at most one OTP row, and expired rows from abandoned signups are swept by the
    next signup / resend / cancel from anyone (there is no scheduler).
    """
    await db.execute(
        delete(PlatformOTPToken).where(
            PlatformOTPToken.purpose == OTPPurpose.SIGNUP_EMAIL_VERIFY.value,
            PlatformOTPToken.consumed_at.is_(None),
            or_(PlatformOTPToken.email == email_lower, PlatformOTPToken.expires_at < func.now()),
        )
    )


@router.post("/signup", response_model=SignupResponse, status_code=status.HTTP_201_CREATED)
async def public_signup(
    request: Request, response: Response, payload: SignupRequest, db: AsyncSession = Depends(get_db)
):
    """
    Step 3 of signup (request OTP). Draft until OTP: the only row written is the hashed OTP in
    platform_otp_tokens. Everything else is kept in the signed, short-lived ``wi_draft`` cookie.
    The password is NOT collected here; it is chosen at /verify-otp, the only commit point.

    Requires a valid ``wi_continue`` cookie (from the emailed intake link) whose email equals payload.email.

    Anti-enumeration: when the email already owns a workspace we return the same "OTP sent" shape
    (no cookie, no OTP) rather than revealing it.
    """
    async def notify_failure(error_message: str) -> None:
        try:
            await send_signup_failure_alert(
                first_name=payload.first_name or "",
                last_name=payload.last_name or "",
                email=payload.email,
                phone=payload.phone or None,
                company_name=payload.company_legal_name or payload.workspace_slug,
                slug=payload.workspace_slug,
                error_message=error_message,
            )
        except Exception as exc:
            logger.warning("signup_failure_alert_failed error=%s", exc)

    try:
        if _is_tenant_subdomain(_request_host(request)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Signup must be performed on truckerp.me, not a tenant subdomain.",
            )

        logger.info("signup_attempt slug=%s", payload.workspace_slug)  # log only: nothing is stored pre-OTP

        # ── validate slug format ──────────────────────────────────────────────
        normalized_slug = normalize_slug(payload.workspace_slug)
        if not SLUG_REGEX.match(normalized_slug):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Slug must contain only lowercase letters, numbers, and hyphens",
            )

        # ── intake gate: signup only from the emailed intake link (signed continuation cookie) ──
        email_lower = payload.email.lower()
        intake = read_continuation_cookie(request)
        if intake is None or (intake.get("email") or "").lower().strip() != email_lower:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Please start from the link we emailed you.",
            )

        # ── anti-enumeration: check email + slug together ─────────────────────
        owner_outcome = await workspace_intake_email_check(db, email_lower)
        if owner_outcome in ("active", "suspended", "closed"):
            logger.info("signup_attempt_existing_workspace_owner email=%s outcome=%s", email_lower, owner_outcome)
            return SignupResponse(success=True, requires_otp=True)

        available = await is_slug_available(db, normalized_slug)
        if not available:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Slug is not available")

        # ── signed draft cookie (no password, nothing in the DB) ──────────────
        draft_claims: dict = {
            "workspace_slug": normalized_slug,
            "email": email_lower,
            "first_name": (payload.first_name or "").strip(),
            "last_name": (payload.last_name or "").strip(),
            "phone": payload.phone.strip() if payload.phone else None,
            "company_legal_name": payload.company_legal_name.strip(),
            "address": {
                "street": payload.address.street.strip(),
                "city": payload.address.city.strip(),
                "region": payload.address.region.strip(),
                "postal": payload.address.postal.strip(),
                "country": payload.address.country.strip().upper(),
            },
        }
        if intake.get("selected_package_code"):
            draft_claims["selected_package_code"] = intake["selected_package_code"]
        draft_token = encode_signup_token(PURPOSE_DRAFT, draft_claims, TTL_DRAFT)

        # ── the only DB write: the hashed OTP (old pending rows for this email removed first) ──
        await _delete_unconsumed_signup_otps(db, email_lower)
        otp = generate_otp()
        db.add(
            PlatformOTPToken(
                purpose=OTPPurpose.SIGNUP_EMAIL_VERIFY.value,
                email=email_lower,
                user_id=None,
                onboarding_payload_id=None,
                otp_hash=hash_otp(otp),
                expires_at=get_otp_expiration(),
                request_ip=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
            )
        )
        await db.commit()

        response.set_cookie(
            COOKIE_DRAFT, draft_token, **_signup_cookie_params(int(TTL_DRAFT.total_seconds()), samesite="lax")
        )

        # ── send OTP email (non-fatal) ────────────────────────────────────────
        try:
            await send_otp_email(email_lower, otp)
        except Exception as exc:
            logger.warning("send_otp_email_failed error=%s", exc)

        return SignupResponse(success=True, requires_otp=True)

    except HTTPException:
        try:
            await db.rollback()
        except Exception:
            pass
        raise
    except Exception as exc:
        try:
            await db.rollback()
        except Exception:
            pass
        logger.exception("public_signup_failed: %s", exc)
        try:
            await notify_failure(str(exc))
        except Exception as alert_exc:
            logger.warning("notify_failure raised: %s", alert_exc)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error")


def _workspace_url(request: Request, slug: str, path_suffix: str = "/company-setup") -> str:
    return build_workspace_url(request, slug, path_suffix)


def _account_setup_missing_for_payload(country: str, payload: CompanySetupRequest) -> list[str]:
    missing: list[str] = []
    country = (country or "").upper()

    def _require(label: str, value: str | None) -> None:
        if not value or not str(value).strip():
            missing.append(label)

    # Address
    if not all(
        [
            payload.address.street,
            payload.address.city,
            payload.address.region,
            payload.address.postal,
            payload.address.country,
        ]
    ):
        missing.append("company_address")

    if country == "US":
        _require("usdot_number", payload.usdot_number)
    return missing


@router.post("/verify-otp", response_model=VerifyOTPResponse)
async def verify_otp(
    payload: VerifyOTPRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    _rate_limit: None = Depends(rate_limit_verify_otp),
):
    """
    Step 4 of signup: THE commit point. Body: email, otp, password, confirm_password.

    Nothing exists in the database before this call except the hashed OTP. We verify the signed ``wi_draft``
    cookie, the OTP and the password, re-check owner gate + slug (race safety), then create owner profile,
    tenant, subscription, company DB, owner people + tenant_users login (with this password) and the platform
    company profile (name/address for company setup). Slug taken => 409 and nothing is created; the draft
    cookie is kept so the user can go back and pick another web address.

    Transaction strategy (Option A): all platform rows + otp.consumed_at are written in a single commit
    AFTER provision_tenant_db succeeds; if provisioning fails the platform rows are never committed.
    """
    context = {
        "email": payload.email.lower(),
        "slug": None,
        "tenant_id": None,
        "request_host": request.headers.get("host"),
        "db_name": None,
        "provisioning_step": "start",
    }
    try:
        now = datetime.now(timezone.utc)
        email_lower = payload.email.lower()

        # Per-identity rate limit (email-hash)
        check_verify_otp_identity_limit(None, email_lower)

        # ── 1. Verify the signed draft cookie ────────────────────────────────
        context["provisioning_step"] = "verify_draft"
        p = read_draft_cookie(request)
        if p is None or (p.get("email") or "").lower().strip() != email_lower:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Signup session expired or not found. Please sign up again.",
            )
        if payload.password != payload.confirm_password:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Passwords do not match")

        # ── 2. Locate and check the OTP ───────────────────────────────────────
        context["provisioning_step"] = "lookup_otp"
        otp_row = await db.scalar(
            select(PlatformOTPToken)
            .where(
                PlatformOTPToken.email == email_lower,
                PlatformOTPToken.purpose == OTPPurpose.SIGNUP_EMAIL_VERIFY.value,
                PlatformOTPToken.consumed_at.is_(None),
                PlatformOTPToken.superseded_at.is_(None),
            )
            .order_by(PlatformOTPToken.created_at.desc())
            .limit(1)
        )
        if otp_row is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired code")
        is_valid, reason = check_otp(payload.otp, otp_row)
        if not is_valid:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired code")

        # ── 3. Extract draft fields ───────────────────────────────────────────
        normalized_slug = (p.get("workspace_slug") or "").strip().lower()
        if not normalized_slug:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid signup session")
        tenant_name = (p.get("company_legal_name") or normalized_slug).strip() or normalized_slug
        addr = p.get("address") or {}
        country_code = (addr.get("country") or "").strip().upper() or None
        first_name = (p.get("first_name") or "").strip()
        last_name = (p.get("last_name") or "").strip()
        phone_raw = p.get("phone")
        phone_digits = _normalize_phone_digits(phone_raw) if phone_raw else None
        password_hash = hash_password(payload.password)

        # ── 4. Block only existing workspace owners (not employees in other tenants) ──
        owner_outcome = await workspace_intake_email_check(db, email_lower)
        if owner_outcome == "active":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "This email already has an active TruckERP workspace. "
                    "Sign in at your company TruckERP web address (the subdomain you chose when you signed up)."
                ),
            )
        if owner_outcome == "suspended":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This company account is suspended. Contact TruckERP support to restore access.",
            )
        if owner_outcome == "closed":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "This company account is closed. Reactivation will be offered from the platform console later."
                ),
            )

        # ── 4b. Race safety: the web address may have been taken since step 3 ──
        if not await is_slug_available(db, normalized_slug):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="That web address was just taken. Please choose another web address.",
            )

        existing_user = await db.scalar(
            select(PlatformUser).where(func.lower(PlatformUser.email) == email_lower)
        )

        # ── 5. Create or reuse platform user, tenant, membership, provision DB ──
        context["provisioning_step"] = "create_user"
        if existing_user:
            user = existing_user
        else:
            user = PlatformUser(
                first_name=first_name,
                last_name=last_name,
                email=email_lower,
                password_hash=password_hash,
                phone=f"+{phone_digits}" if phone_digits else None,
                is_email_verified=True,
                status="ACTIVE",
            )
            db.add(user)
            await db.flush()
        created_new_platform_user = existing_user is None

        otp_row.consumed_at = now
        otp_row.user_id = user.id

        context["provisioning_step"] = "provision_workspace"
        creator_phone = f"+{phone_digits}" if phone_digits else None
        tenant, membership = await provision_new_workspace_for_platform_user(
            db,
            user=user,
            normalized_slug=normalized_slug,
            tenant_display_name=tenant_name,
            country_code=country_code,
            creator_first_name=first_name,
            creator_last_name=last_name,
            now=now,
            onboarding_draft=None,
            creator_password_hash=password_hash,
            creator_phone=creator_phone,
        )
        context["tenant_id"] = int(tenant.id)
        context["slug"] = tenant.slug
        context["db_name"] = tenant.db_name

        # Company name/address from the signup form live on the committed platform company profile
        # (setup not completed yet); /company-setup/prefill reads them from here.
        if all((addr.get(k) or "").strip() for k in ("street", "city", "region", "postal", "country")):
            db.add(
                PlatformCompanyProfile(
                    tenant_id=int(tenant.id),
                    legal_name=tenant_name,
                    address_street=addr["street"].strip(),
                    address_city=addr["city"].strip(),
                    address_region=addr["region"].strip(),
                    address_postal=addr["postal"].strip(),
                    address_country=addr["country"].strip().upper(),
                    company_phone=(phone_raw or "").strip() or None,
                    company_email=email_lower,
                    setup_completed_at=None,
                )
            )
            await db.flush()

        await db.refresh(tenant)
        if created_new_platform_user and tenant_uses_tenant_db_auth(
            getattr(tenant, "tenant_auth_mode", None)
        ):
            user.password_hash = None

        # ── 6. Single final commit (Option A) ─────────────────────────────────
        await db.commit()

        # ── 7. Build redirect URLs ─────────────────────────────────────────────
        requires_company_setup = tenant.status == TenantStatus.PENDING_SETUP.value
        workspace_url = _workspace_url(
            request,
            tenant.slug,
            "/company-setup" if requires_company_setup else "/",
        )

        # ── 8. Welcome email (non-fatal) ──────────────────────────────────────
        try:
            await send_signup_welcome_email(
                to=user.email,
                company_name=tenant.name,
                slug=tenant.slug,
                login_url=workspace_url,
            )
        except Exception as exc:
            logger.warning("send_signup_welcome_email_failed error=%s", exc)

        # ── 9. Issue auth cookies (tenant DB auth: JWT sub = tenant_users.id) ─
        context["provisioning_step"] = "issue_tokens"
        token_sub: str | int = user.id
        sv_tok = int(getattr(user, "session_version", 1) or 1)
        token_roles = [membership.role]
        if tenant_uses_tenant_db_auth(getattr(tenant, "tenant_auth_mode", None)):
            pmap = await db.scalar(
                select(PlatformTenantUserMap).where(
                    PlatformTenantUserMap.tenant_id == int(tenant.id),
                    PlatformTenantUserMap.platform_user_id == str(user.id),
                )
            )
            if not pmap:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Workspace setup incomplete. Please contact support.",
                )
            async for tdb in open_tenant_session_by_id(int(tenant.id)):
                tu = await tdb.scalar(
                    select(TenantUser).where(
                        TenantUser.tenant_id == int(tenant.id),
                        TenantUser.id == int(pmap.tenant_user_id),
                    )
                )
                if not tu:
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail="Workspace setup incomplete. Please contact support.",
                    )
                token_sub = int(tu.id)
                sv_tok = int(getattr(tu, "session_version", 1) or 1)
                token_roles = [tu.workspace_role or membership.role]
                break

        access = create_access_token(
            user_id=token_sub,
            tenant_id=int(tenant.id),
            tenant_slug=tenant.slug,
            roles=token_roles,
            sv=sv_tok,
        )
        refresh = create_refresh_token(
            user_id=token_sub,
            tenant_id=int(tenant.id),
            tenant_slug=tenant.slug,
            roles=token_roles,
            sv=sv_tok,
        )
        secure = bool(settings.secure_cookies)
        domain = effective_cookie_domain()
        access_cookie: dict = {
            "httponly": True,
            "secure": secure,
            "samesite": settings.jwt_same_site,
            "max_age": settings.jwt_access_minutes * 60,
            "path": "/",
        }
        refresh_cookie: dict = {
            "httponly": True,
            "secure": secure,
            "samesite": settings.jwt_same_site,
            "max_age": settings.jwt_refresh_days * 24 * 3600,
            "path": "/api/v1/auth/refresh",
        }
        if domain:
            access_cookie["domain"] = domain
            refresh_cookie["domain"] = domain
        response.set_cookie("access_token", access, **access_cookie)
        response.set_cookie("refresh_token", refresh, **refresh_cookie)
        _clear_signup_cookies(response)  # wi_draft + wi_continue: the signup is done

        return VerifyOTPResponse(
            message="Email verified.",
            verified=True,
            requires_company_setup=requires_company_setup,
            workspace_url=workspace_url,
            tenant_id=int(tenant.id),
            slug=tenant.slug,
        )
    except HTTPException:
        raise
    except IntegrityError:
        logger.exception("verify_otp failed", extra=context)
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="OTP verification conflict")
    except Exception:
        logger.exception("verify_otp failed", extra=context)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="OTP verification failed",
        )


@router.post("/resend-otp")
async def resend_otp(
    payload: ResendOTPRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _rate_limit: None = Depends(rate_limit_resend_otp),
):
    """
    Resend the signup OTP. Needs a valid ``wi_draft`` cookie whose email matches; the old pending OTP rows are
    deleted and one new row is written. Always returns 200 (anti-enumeration: no OTP is sent without a draft).
    """
    email_lower = payload.email.lower()
    check_resend_otp_identity_limit(None, email_lower)
    msg = "If a pending signup exists for this email, a new code has been sent."
    try:
        draft = read_draft_cookie(request)
        if draft is None or (draft.get("email") or "").lower().strip() != email_lower:
            logger.info("resend_otp_no_draft email=%s", email_lower)
            return {"ok": True, "message": msg}

        await _delete_unconsumed_signup_otps(db, email_lower)
        otp = generate_otp()
        db.add(
            PlatformOTPToken(
                purpose=OTPPurpose.SIGNUP_EMAIL_VERIFY.value,
                email=email_lower,
                user_id=None,
                onboarding_payload_id=None,
                otp_hash=hash_otp(otp),
                expires_at=get_otp_expiration(),
                request_ip=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
            )
        )
        await db.commit()
        try:
            await send_otp_email(email_lower, otp)
        except Exception as exc:
            logger.warning("resend_otp_send_failed error=%s", exc)
        return {"ok": True, "message": msg, "debug_otp": None}
    except Exception:
        try:
            await db.rollback()
        except Exception:
            pass
        logger.exception("resend_otp_failed email=%s", email_lower)
        return {"ok": True, "message": msg}


@router.post("/cancel-signup")
async def cancel_signup(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    """Abandon an in-progress signup: clears the signup cookies and deletes this email's pending signup OTP rows."""
    draft = read_draft_cookie(request) or read_continuation_cookie(request)
    email_lower = ((draft or {}).get("email") or "").lower().strip()
    if email_lower:
        await _delete_unconsumed_signup_otps(db, email_lower)
        await db.commit()
    _clear_signup_cookies(response)
    return {"ok": True, "message": "Signup cancelled."}


@router.post("/company-setup/w9-upload")
async def upload_w9_document(
    request: Request,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    tenant = await _tenant_from_host_for_company_setup(request, db)

    stored = await save_company_doc_upload(tenant.slug, tenant.id, file)
    payload_row = await db.scalar(
        select(PlatformOnboardingPayload).where(
            PlatformOnboardingPayload.tenant_id == tenant.id,
            PlatformOnboardingPayload.consumed_at.is_(None),
            PlatformOnboardingPayload.expires_at > datetime.now(timezone.utc),
        )
    )
    profile = await db.scalar(select(PlatformCompanyProfile).where(PlatformCompanyProfile.tenant_id == tenant.id))
    if payload_row and payload_row.payload_json is not None:
        updated = dict(payload_row.payload_json)
        updated["w9_storage_key"] = stored.storage_key
        payload_row.payload_json = updated
    elif profile:
        profile.w9_storage_key = stored.storage_key
    if payload_row or profile:
        await db.commit()
    return {
        "storage_key": stored.storage_key,
        "original_filename": stored.original_filename,
        "content_type": stored.content_type,
        "file_size_bytes": stored.file_size_bytes,
        "sha256": stored.sha256,
    }


@router.get("/company-setup/document")
async def download_company_setup_document(
    request: Request,
    storage_key: str,
    db: AsyncSession = Depends(get_db),
):
    """Download a company doc (e.g. W9) by storage_key. Tenant from Host subdomain only; validates ownership."""
    tenant_slug = tenant_slug_from_request(request)
    if not tenant_slug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tenant required: use your workspace subdomain in the URL.",
        )
    if not storage_key.startswith(f"{tenant_slug}/"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Storage key not valid for tenant")
    tenant = await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == tenant_slug))
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
    payload_row = await db.scalar(
        select(PlatformOnboardingPayload).where(
            PlatformOnboardingPayload.tenant_id == tenant.id,
            PlatformOnboardingPayload.consumed_at.is_(None),
            PlatformOnboardingPayload.expires_at > datetime.now(timezone.utc),
        )
    )
    profile = await db.scalar(select(PlatformCompanyProfile).where(PlatformCompanyProfile.tenant_id == tenant.id))
    in_payload = bool(
        payload_row and payload_row.payload_json and payload_row.payload_json.get("w9_storage_key") == storage_key
    )
    in_profile = bool(profile and profile.w9_storage_key == storage_key)
    # Require an explicit platform record to reference this key (blocks slug-prefix-only guesses when no setup rows exist).
    if not in_payload and not in_profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found for this tenant")
    return serve_file(storage_key, "company_docs", tenant_slug=tenant_slug)


def _required_remaining_fields_for_country(country: str) -> list[str]:
    """Country-driven editable fields at step 3 (address + compliance)."""
    c = (country or "").upper()
    return ["address", "usdot_number"]


@router.get("/company-setup/prefill", response_model=SetupPrefillResponse)
async def company_setup_prefill(request: Request, db: AsyncSession = Depends(get_db)):
    """Return prefill from the committed records (tenant + platform company profile + owner profile).

    Read-only; empty once company setup has been completed. No signup draft is read.
    """
    tenant = await _tenant_from_host_for_company_setup(request, db)

    profile = await db.scalar(select(PlatformCompanyProfile).where(PlatformCompanyProfile.tenant_id == tenant.id))
    if profile is None or profile.setup_completed_at is not None:
        country = (tenant.country_code or "US").upper()
        return SetupPrefillResponse(
            prefill={},
            required_remaining_fields=_required_remaining_fields_for_country(country),
            country=country,
        )

    owner = None
    if tenant.owner_profile_id is not None:
        owner = await db.scalar(select(PlatformOwnerProfile).where(PlatformOwnerProfile.id == tenant.owner_profile_id))
    country = (profile.address_country or tenant.country_code or "US").upper()
    prefill = {
        "company_legal_name": profile.legal_name or tenant.name,
        "country": country,
        "owner_email": owner.email if owner else profile.company_email,
        "owner_phone": owner.phone if owner else profile.company_phone,
        "address": {
            "street": profile.address_street,
            "city": profile.address_city,
            "region": profile.address_region,
            "postal": profile.address_postal,
            "country": profile.address_country,
        },
    }
    return SetupPrefillResponse(
        prefill=prefill,
        required_remaining_fields=_required_remaining_fields_for_country(country),
        country=country,
    )


@router.post("/company-setup", response_model=CompanySetupResponse)
async def company_setup(payload: CompanySetupRequest, request: Request, db: AsyncSession = Depends(get_db)):
    tenant = await _tenant_from_host_for_company_setup(request, db)
    tenant_id = int(tenant.id)

    country = (tenant.country_code or payload.address.country or "").upper()
    missing = _account_setup_missing_for_payload(country, payload)
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Missing required fields: {', '.join(missing)}",
        )

    tenant.country_code = country

    # Final write: platform company profile (billing/display). The signup draft no longer exists: the profile
    # row created at the OTP commit supplies the owner phone/email fallback.
    now = datetime.now(timezone.utc)

    existing_profile = await db.scalar(
        select(PlatformCompanyProfile).where(PlatformCompanyProfile.tenant_id == tenant_id)
    )
    company_phone = (payload.company_phone or "").strip() or None
    company_email = (payload.company_email or "").strip() or None
    if existing_profile:
        company_phone = company_phone or existing_profile.company_phone
        company_email = company_email or existing_profile.company_email

    if existing_profile:
        profile = existing_profile
        profile.legal_name = payload.legal_name
        profile.address_street = payload.address.street
        profile.address_city = payload.address.city
        profile.address_region = payload.address.region
        profile.address_postal = payload.address.postal
        profile.address_country = payload.address.country
        profile.company_phone = company_phone
        profile.company_email = company_email
        profile.usdot_number = payload.usdot_number
        profile.mc_number = payload.mc_number
        profile.cvor_number = payload.cvor_number
        profile.operator_license = payload.operator_license
        profile.hst_number = payload.hst_number
        profile.w9_storage_key = payload.w9_storage_key
        profile.w9_original_filename = payload.w9_original_filename
        profile.setup_completed_at = now
    else:
        profile = PlatformCompanyProfile(
            tenant_id=tenant_id,
            legal_name=payload.legal_name,
            address_street=payload.address.street,
            address_city=payload.address.city,
            address_region=payload.address.region,
            address_postal=payload.address.postal,
            address_country=payload.address.country,
            company_phone=company_phone,
            company_email=company_email,
            usdot_number=payload.usdot_number,
            mc_number=payload.mc_number,
            cvor_number=payload.cvor_number,
            operator_license=payload.operator_license,
            hst_number=payload.hst_number,
            w9_storage_key=payload.w9_storage_key,
            w9_original_filename=payload.w9_original_filename,
            setup_completed_at=now,
        )
        db.add(profile)

    await db.commit()
    # Identity fields feed load-parser tenant_identity_exclusion; drop stale cache.
    invalidate_load_parser_tenant_identity_cache(tenant_id)

    tenant = await provision_tenant_db(int(tenant.id), db)
    dashboard_url = _workspace_url(request, tenant.slug, "/dashboard")
    return CompanySetupResponse(tenant_status=tenant.status, db_status=tenant.db_status, dashboard_url=dashboard_url)
