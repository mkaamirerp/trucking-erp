"""Public workspace intake: stateless. Nothing is written to the database (draft until OTP, commit at OTP).

The emailed link and the continuation cookie are signed JWTs (app/utils/signup_tokens.py).
"""

from __future__ import annotations

import logging
import os
import secrets
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.workspace_intake import WORKSPACE_INTAKE_COOKIE_NAME
from app.core.config import settings
from app.utils.cookie_domain import effective_cookie_domain
from app.core.database import get_db
from app.schemas.workspace_intake import (
    WorkspaceIntakeConsumeRequest,
    WorkspaceIntakeConsumeResponse,
    WorkspaceIntakeCreateRequest,
    WorkspaceIntakeCreateResponse,
    WorkspaceIntakeEmailCheckResponse,
    WorkspaceIntakeSessionResponse,
    WorkspaceReactivationRequest,
    WorkspaceRecoverCompaniesRequest,
    WorkspaceRecoverCompaniesResponse,
    WorkspaceRecoverRequest,
    WorkspaceRecoverResponse,
)
from app.services.workspace_intake import returning_owner_company_hints
from app.services.signup_revocation import is_revoked, live_or_none
from app.services.workspace_intake import owner_companies_for_verified_email, public_intake_outcome, workspace_intake_owner_check
from app.utils.signup_tokens import (
    PURPOSE_CONTINUE,
    PURPOSE_INTAKE,
    PURPOSE_RECOVER,
    TTL_CONTINUE,
    TTL_INTAKE,
    TTL_RECOVER,
    SignupTokenError,
    decode_signup_token,
    encode_signup_token,
    intake_fields_from_claims,
    read_continuation_claims,
)
from app.utils.email import send_reactivation_request_email, send_workspace_intake_continue_email, send_workspace_recovery_email
from app.utils.rate_limit import (
    rate_limit_workspace_intake_check_email,
    rate_limit_workspace_intake_consume,
    rate_limit_workspace_intake_submit,
    rate_limit_workspace_recover,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["workspace-intake"])


def _web_app_base_url() -> str:
    env = os.getenv("PUBLIC_WEB_BASE_URL")
    if env:
        return env.rstrip("/")
    if settings.base_domain:
        return f"https://{settings.base_domain}".rstrip("/")
    return "https://truckerp.me"


def _intake_continue_url(intake_token: str) -> str:
    return f"{_web_app_base_url()}/create-workspace?intake_token={intake_token}"


def _continuation_cookie_params() -> dict:
    secure = bool(settings.secure_cookies)
    domain = effective_cookie_domain()
    out = {
        "httponly": True,
        "secure": secure,
        "samesite": settings.jwt_same_site,
        "path": "/",
        "max_age": int(TTL_CONTINUE.total_seconds()),
    }
    if domain:
        out["domain"] = domain
    return out


@router.get("/workspace-intake/check-email", response_model=WorkspaceIntakeEmailCheckResponse)
async def check_workspace_intake_email(
    request: Request, email: str, db: AsyncSession = Depends(get_db)
):
    email_norm = (email or "").strip().lower()
    if not email_norm or "@" not in email_norm or len(email_norm) > 255:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid email")
    await rate_limit_workspace_intake_check_email(request, email_norm)
    detail = await workspace_intake_owner_check(db, email_norm)
    outcome = public_intake_outcome(str(detail["outcome"]))
    return WorkspaceIntakeEmailCheckResponse(
        outcome=outcome,
        normalized_email=email_norm,
        support_email=detail.get("support_email"),
        support_phone=detail.get("support_phone"),
        companies=await returning_owner_company_hints(db, email_norm) if outcome == "returning" else [],
    )


def _recovery_url(token: str) -> str:
    return f"{_web_app_base_url()}/returning-owner?token={token}"


def _email_ref(email_norm: str) -> str:
    import hashlib
    return hashlib.sha256(email_norm.encode()).hexdigest()[:12]


@router.post("/workspace-intake/recover", response_model=WorkspaceRecoverResponse)
async def recover_workspace_owner(request: Request, body: WorkspaceRecoverRequest, db: AsyncSession = Depends(get_db)):
    """'Email me a verification link' for a returning owner. The answer is the same for every email (known or not), so it reveals
    nothing; a link is sent only when the email owns a company. Writes nothing (stateless signed link, 30 minutes)."""
    email_norm = (body.email or "").strip().lower()
    if not email_norm or "@" not in email_norm or len(email_norm) > 255:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid email")
    await rate_limit_workspace_recover(request, email_norm)
    detail = await workspace_intake_owner_check(db, email_norm)
    if public_intake_outcome(str(detail["outcome"])) == "returning":
        token = encode_signup_token(PURPOSE_RECOVER, {"email": email_norm}, TTL_RECOVER)
        try:
            await send_workspace_recovery_email(to=email_norm, link=_recovery_url(token))
            logger.info("workspace_recovery_link_sent ref=%s", _email_ref(email_norm))
        except Exception:
            logger.exception("workspace_recovery_email_failed ref=%s", _email_ref(email_norm))
    else:
        logger.info("workspace_recovery_requested_unknown ref=%s", _email_ref(email_norm))
    return WorkspaceRecoverResponse()


def _verified_email(token: str) -> str:
    try:
        claims = decode_signup_token(token.strip(), PURPOSE_RECOVER)
    except SignupTokenError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired link. Request a new verification link.")
    return str(claims.get("email") or "").strip().lower()


@router.post("/workspace-intake/recover/companies", response_model=WorkspaceRecoverCompaniesResponse)
async def recovered_companies(request: Request, body: WorkspaceRecoverCompaniesRequest, db: AsyncSession = Depends(get_db)):
    """After the emailed link: the verified owner's companies, each with its real status and next step."""
    await rate_limit_workspace_intake_consume(request)
    email_norm = _verified_email(body.token)
    data = await owner_companies_for_verified_email(db, email_norm)
    if data is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No company is linked to this email.")
    logger.info("workspace_recovery_viewed ref=%s companies=%d", _email_ref(email_norm), len(data["companies"]))
    return WorkspaceRecoverCompaniesResponse(**data)


@router.post("/workspace-intake/recover/request-reactivation", response_model=WorkspaceRecoverResponse)
async def request_reactivation(request: Request, body: WorkspaceReactivationRequest, db: AsyncSession = Depends(get_db)):
    """A verified owner asks TruckERP to review reactivating a CLOSED company. Only emails support; nothing is reactivated, no new
    company or trial is created, and the status is untouched (Platform Admin approval is a future workflow)."""
    await rate_limit_workspace_intake_consume(request)
    email_norm = _verified_email(body.token)
    data = await owner_companies_for_verified_email(db, email_norm)
    mine = next((c for c in (data or {}).get("companies", []) if c["tenant_id"] == body.tenant_id), None)
    if mine is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found for this owner.")
    if mine["action"] != "request_reactivation":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This company does not need a reactivation request.")
    await send_reactivation_request_email(to=data["support_email"], company=mine["company"], slug=mine["workspace"], owner_email=email_norm)
    logger.info("workspace_reactivation_requested ref=%s tenant_id=%s", _email_ref(email_norm), body.tenant_id)
    return WorkspaceRecoverResponse(message="Your request was sent to TruckERP support. Nothing was changed yet; support will contact you.")


@router.post("/workspace-intake", response_model=WorkspaceIntakeCreateResponse)
async def create_workspace_intake(
    request: Request,
    body: WorkspaceIntakeCreateRequest,
    db: AsyncSession = Depends(get_db),
):
    """Step 1: email a signed 24 h link carrying the intake fields. Writes nothing to the database."""
    await rate_limit_workspace_intake_submit(request, str(body.email).lower(), body.phone_number)
    email_norm = str(body.email).lower().strip()
    detail = await workspace_intake_owner_check(db, email_norm)
    outcome = str(detail["outcome"])
    if outcome != "none":   # every owned company blocks, including one whose setup never finished (owner 2026-12-15)
        # Anonymous callers learn only that the email is linked to a company (never which status). The company and its status are
        # shown after the owner opens the emailed verification link (POST /workspace-intake/recover).
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "workspace_owner_exists",
                "outcome": "returning",
                "support_email": detail.get("support_email"),
                "support_phone": detail.get("support_phone"),
            },
        )
    # every emailed link is its own attempt: cancelling one never touches another (owner 2026-12-14)
    token = encode_signup_token(PURPOSE_INTAKE, {**_intake_fields(body, email_norm), "aid": secrets.token_urlsafe(24)}, TTL_INTAKE)
    try:
        await send_workspace_intake_continue_email(to=email_norm, continue_url=_intake_continue_url(token))
    except Exception:
        logger.exception("workspace_intake_email_failed email=%s", email_norm)
    return WorkspaceIntakeCreateResponse()


def _intake_fields(body: WorkspaceIntakeCreateRequest, email_norm: str) -> dict:
    return {
        "first_name": body.first_name.strip(),
        "last_name": body.last_name.strip(),
        "email": email_norm,
        "phone_number": body.phone_number.strip(),
        "company_name": body.company_name.strip(),
        "selected_package_code": body.selected_package_code,
    }


@router.post("/workspace-intake/consume", response_model=WorkspaceIntakeConsumeResponse)
async def consume_workspace_intake(
    request: Request,
    response: Response,
    body: WorkspaceIntakeConsumeRequest,
    db: AsyncSession = Depends(get_db),
):
    """Step 2: verify the emailed link and set the 2 h continuation cookie. Writes nothing to the database.

    The link stays usable until it expires (24 h); the OTP at the end of signup still proves the inbox.
    """
    await rate_limit_workspace_intake_consume(request)
    try:
        claims = decode_signup_token(body.intake_token.strip(), PURPOSE_INTAKE)
    except SignupTokenError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired link.")
    if await is_revoked(db, claims):                      # the owner cancelled this attempt: its emailed link is dead
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired link.")
    fields = intake_fields_from_claims(claims)
    carried = {"aid": claims["aid"]} if claims.get("aid") else {}
    cookie_value = encode_signup_token(PURPOSE_CONTINUE, {**fields, **carried}, TTL_CONTINUE)
    response.set_cookie(WORKSPACE_INTAKE_COOKIE_NAME, cookie_value, **_continuation_cookie_params())
    return WorkspaceIntakeConsumeResponse(**fields)


@router.get("/workspace-intake/session", response_model=WorkspaceIntakeSessionResponse)
async def workspace_intake_session(request: Request, db: AsyncSession = Depends(get_db)):
    claims = await live_or_none(db, read_continuation_claims(request))
    fields = intake_fields_from_claims(claims) if claims is not None else None
    if fields is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No active workspace intake session.")
    return WorkspaceIntakeSessionResponse(**fields)
