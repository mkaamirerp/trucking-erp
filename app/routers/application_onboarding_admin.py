"""Admin-only onboarding: invite link generation (tenant-scoped)."""

from __future__ import annotations

import hashlib
import os
import logging
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, field_validator
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.application_role_fields import APPLICATION_ROLE_FIELDS
from app.constants.person_application_workflow import WORKFLOW_LANE_PROCESSING
from app.core.database import get_db
from app.deps.admin import is_tenant_admin
from app.deps.auth import CurrentUser, get_current_user
from app.deps.entitlements import require_entitlement
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.models.application_access_token import ApplicationAccessToken
from app.models.person import (
    PEOPLE_STATUS_ACTIVE,
    PEOPLE_STATUS_DISABLED,
    PEOPLE_STATUS_SUSPENDED,
    Person,
)
from app.models.person_application import (
    JOB_ROLE_CODES,
    PersonApplication,
)
from app.models.tenant_auth import TenantUser
from app.services.company_profile import get_company_profile_row
from app.models.platform import OnboardingTokenLookup, PlatformTenant
from app.schemas.application_onboarding import ApplicationOnboardingStatus
from app.utils.auth_identity import normalize_auth_email
from app.services.email_send.department import queue_department_email, unique

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/admin/onboarding",
    tags=["Admin Onboarding"],
    dependencies=[Depends(require_entitlement("admin_sensitive"))],
)


class InviteCheckRequest(BaseModel):
    email: str | None = None


class InviteCheckPerson(BaseModel):
    id: int
    name: str
    employee_number: int | None = None
    employee_id: str | None = None
    status: str
    termination_date: str | None = None


class InviteCheckApplication(BaseModel):
    id: int
    status: str
    rejection_reason: str | None = None
    reviewed_at: str | None = None
    submitted_at: str | None = None


class InviteCheckSuggestion(BaseModel):
    """Near-miss hint on a clear result: an existing address one typo away from the one typed."""

    email: str
    source: str  # "person" | "login" | "application"


class InviteCheckResponse(BaseModel):
    # clear | active_person | login_exists | former_person | open_application | rejected_application
    result: str
    person: InviteCheckPerson | None = None
    # With active_person this is the person's OPEN application (DRAFT/SUBMITTED), if there is one.
    application: InviteCheckApplication | None = None
    suggestion: InviteCheckSuggestion | None = None


def _app_brief(a: PersonApplication) -> InviteCheckApplication:
    return InviteCheckApplication(
        id=int(a.id),
        status=str(a.status),
        rejection_reason=a.rejection_reason,
        reviewed_at=a.reviewed_at.isoformat() if a.reviewed_at else None,
        submitted_at=a.submitted_at.isoformat() if a.submitted_at else None,
    )


def _within_one_edit(a: str, b: str) -> bool:
    """True when a and b differ by exactly one inserted, deleted or substituted character."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    if len(a) == len(b):
        return a[i + 1 :] == b[i + 1 :]
    return a[i:] == b[i + 1 :]


def _person_brief(person: Person) -> InviteCheckPerson:
    return InviteCheckPerson(
        id=int(person.id),
        name=f"{person.first_name or ''} {person.last_name or ''}".strip(),
        employee_number=person.employee_number,
        employee_id=person.employee_id,
        status=str(person.status),
        termination_date=person.termination_date.isoformat() if person.termination_date else None,
    )


async def _similar_email(db: AsyncSession, tenant_id: int, em: str) -> InviteCheckSuggestion | None:
    """An existing person, login or application email exactly one typo away from ``em`` (None when there is none)."""
    if len(em) < 6:
        return None
    sources = (
        ("person", select(func.lower(func.trim(Person.email))).where(Person.tenant_id == tenant_id)),
        ("login", select(TenantUser.email_norm).where(TenantUser.tenant_id == tenant_id)),
        (
            "application",
            select(func.lower(func.trim(PersonApplication.intake_payload["email"].astext))).where(
                PersonApplication.tenant_id == tenant_id
            ),
        ),
    )
    for source, stmt in sources:
        for (cand,) in (await db.execute(stmt.limit(5000))).all():
            if cand and _within_one_edit(em, str(cand)):
                return InviteCheckSuggestion(email=str(cand), source=source)
    return None


async def _invite_lookup(db: AsyncSession, tenant_id: int, email: str | None) -> InviteCheckResponse:
    """Who or what already uses this email. Phone is a contact field only and never identifies a duplicate."""
    em = normalize_auth_email(email) if (email or "").strip() else None
    if not em:
        return InviteCheckResponse(result="clear")

    person = await db.scalar(
        select(Person)
        .where(Person.tenant_id == tenant_id, func.lower(func.trim(Person.email)) == em)
        .order_by(Person.id.asc())
        .limit(1)
    )
    if person is not None:
        st = str(person.status)
        p = InviteCheckPerson(
            id=int(person.id),
            name=f"{person.first_name or ''} {person.last_name or ''}".strip(),
            employee_number=person.employee_number,
            employee_id=person.employee_id,
            status=st,
            termination_date=person.termination_date.isoformat() if person.termination_date else None,
        )
        if st in (PEOPLE_STATUS_ACTIVE, PEOPLE_STATUS_SUSPENDED):
            # Also report the person's own open application, so the warning is not hiding it.
            own_app_match = [PersonApplication.person_id == int(person.id)]
            own_app_match.append(func.lower(func.trim(PersonApplication.intake_payload["email"].astext)) == em)
            person_open_app = await db.scalar(
                select(PersonApplication)
                .where(
                    PersonApplication.tenant_id == tenant_id,
                    PersonApplication.status.in_(("DRAFT", "SUBMITTED")),
                    or_(*own_app_match),
                )
                .order_by(PersonApplication.id.desc())
                .limit(1)
            )
            return InviteCheckResponse(
                result="active_person",
                person=p,
                application=_app_brief(person_open_app) if person_open_app is not None else None,
            )
        if st == PEOPLE_STATUS_DISABLED:
            open_rehire = await db.scalar(
                select(PersonApplication)
                .where(
                    PersonApplication.tenant_id == tenant_id,
                    PersonApplication.status.in_(("DRAFT", "SUBMITTED")),
                    PersonApplication.intake_payload["rehire_person_id"].astext == str(person.id),
                )
                .order_by(PersonApplication.id.desc())
                .limit(1)
            )
            if open_rehire is not None:
                return InviteCheckResponse(
                    result="open_application", person=p, application=_app_brief(open_rehire)
                )
            return InviteCheckResponse(result="former_person", person=p)

    # A login account whose email differs from the person's own email (every login belongs to a person).
    login_person = await db.scalar(
        select(Person)
        .join(TenantUser, TenantUser.person_id == Person.id)
        .where(TenantUser.tenant_id == tenant_id, TenantUser.email_norm == em)
        .limit(1)
    )
    if login_person is not None:
        return InviteCheckResponse(result="login_exists", person=_person_brief(login_person))

    base = select(PersonApplication).where(
        PersonApplication.tenant_id == tenant_id,
        func.lower(func.trim(PersonApplication.intake_payload["email"].astext)) == em,
    )

    open_app = await db.scalar(
        base.where(PersonApplication.status.in_(("DRAFT", "SUBMITTED")))
        .order_by(PersonApplication.id.desc())
        .limit(1)
    )
    if open_app is not None:
        return InviteCheckResponse(result="open_application", application=_app_brief(open_app))

    rejected = await db.scalar(
        base.where(PersonApplication.status == "REJECTED")
        .order_by(PersonApplication.reviewed_at.desc().nullslast(), PersonApplication.id.desc())
        .limit(1)
    )
    if rejected is not None:
        return InviteCheckResponse(result="rejected_application", application=_app_brief(rejected))

    return InviteCheckResponse(result="clear", suggestion=await _similar_email(db, tenant_id, em))


@router.post("/invite-check", response_model=InviteCheckResponse)
async def invite_check(
    body: InviteCheckRequest,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    return await _invite_lookup(db, tenant_id, body.email)


def owner_operator_invites_enabled_for(tenant_slug: str | None) -> bool:
    """Release control: Owner-Operator invitations stay on the controlled demo workspace until the owner accepts the
    feature for production. Set OWNER_OPERATOR_INVITE_TENANT_SLUGS (comma list, or *) to widen it deliberately."""
    allowed = {s.strip().lower() for s in os.environ.get("OWNER_OPERATOR_INVITE_TENANT_SLUGS", "demo").split(",") if s.strip()}
    return "*" in allowed or (tenant_slug or "").strip().lower() in allowed


class InviteLinkRequest(BaseModel):
    """Invites go by email only; phone is optional and stored as contact. application_type controls form/workflow."""
    email: str
    phone: str | None = None
    application_type: str = "DRIVER"

    @field_validator("email")
    @classmethod
    def validate_email_present(cls, v: str) -> str:
        v = (v or "").strip()
        if not v:
            raise ValueError("Email is required: invites are sent by email only.")
        return v

    @field_validator("application_type")
    @classmethod
    def validate_application_type(cls, v: str) -> str:
        val = (v or "DRIVER").strip().upper()
        if val not in APPLICATION_ROLE_FIELDS:
            raise ValueError(
                f"application_type must be one of: {', '.join(sorted(APPLICATION_ROLE_FIELDS))}"
            )
        return val


class InviteLinkResponse(BaseModel):
    application_id: int
    token: str
    link: str
    email_sent: bool = False
    email_error: str | None = None


async def _issue_invite_link(
    request: Request,
    db: AsyncSession,
    platform_db: AsyncSession,
    tenant_id: int,
    app: PersonApplication,
    email: str | None,
) -> InviteLinkResponse:
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    expires_at = datetime.now(timezone.utc) + timedelta(days=60)
    access = ApplicationAccessToken(
        tenant_id=tenant_id,
        application_id=app.id,
        token=None,
        token_hash=token_hash,
        expires_at=expires_at,
        revoked_at=None,
        purpose="invite",
    )
    db.add(access)
    await db.commit()
    await db.refresh(access)

    logger.info(
        "Invite token created: application_id=%s tenant_id=%s token_present=%s token_hash_present=%s expires_at=%s revoked_at=%s",
        app.id,
        tenant_id,
        access.token is not None,
        access.token_hash is not None,
        access.expires_at,
        access.revoked_at,
    )

    platform_db.add(
        OnboardingTokenLookup(
            token=token_hash,
            tenant_id=tenant_id,
            application_id=app.id,
            expires_at=expires_at,
        )
    )
    await platform_db.commit()

    base = str(request.base_url).rstrip("/")
    link = f"{base}/onboarding?token={token}"

    email_sent = False
    email_error: str | None = None
    if (email or "").strip():
        try:
            queued = await queue_department_email(
                tenant_id=int(tenant_id), module="onboarding", template_key="onboarding_invite", to=email.strip(), params={}, link_url=link,
                event="onboarding_invite", source_type="person_application", source_id=app.id, actor_system="onboarding_invite", event_unique=unique())
            email_sent = queued.accepted_for_sending
            email_error = queued.message
        except Exception as exc:
            logger.exception("Invite link email could not be queued: %s", type(exc).__name__)
            email_error = "Could not queue the email. See Email needing action in Company Email Settings."

    return InviteLinkResponse(
        application_id=app.id,
        token=token,
        link=link,
        email_sent=email_sent,
        email_error=email_error,
    )


@router.post("/invite-link", response_model=InviteLinkResponse)
async def create_invite_link(
    request: Request,
    body: InviteLinkRequest,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")

    found = await _invite_lookup(db, tenant_id, body.email)
    if found.result in ("active_person", "login_exists", "open_application", "rejected_application"):
        raise HTTPException(status_code=409, detail=found.model_dump())
    rehire_person_id = found.person.id if found.result == "former_person" and found.person else None

    tenant = await platform_db.scalar(select(PlatformTenant).where(PlatformTenant.id == tenant_id))
    if body.application_type == "OWNER_OPERATOR" and not owner_operator_invites_enabled_for(getattr(tenant, "slug", None)):
        raise HTTPException(status_code=403, detail="Owner-Operator invitations are not enabled for this company yet.")
    company = await get_company_profile_row(db, tenant_id)  # the company's own database
    tenant_country = (
        (company.address_country if company else None)
        or (tenant.country_code if tenant else None)
        or "US"
    )
    tenant_region = (company.address_region if company else None) or None

    application_type = body.application_type
    # The picked type is the picked role, only when the type is also a job role (OWNER_OPERATOR is a workflow, not a
    # role). Nothing picked: no role (the form still has its own default).
    requested_role_code = (
        application_type
        if "application_type" in body.model_fields_set and application_type in JOB_ROLE_CODES
        else None
    )
    if application_type == "OWNER_OPERATOR":
        requested_role_code = "DRIVER"  # owner 2026-12-07: Owner-Operator track requests the DRIVER role

    invite_intake: dict[str, object] = {
        "step": "dl_upload",
        "form_country_default": tenant_country,
        "form_region_default": tenant_region,
    }
    if application_type == "OWNER_OPERATOR":
        invite_intake["driver_pay_type"] = "oo"  # the applicant's pick is the invitation track
    if (body.email or "").strip():
        invite_intake["email"] = (body.email or "").strip()
    if (body.phone or "").strip():
        invite_intake["phone"] = (body.phone or "").strip()
    if rehire_person_id is not None:
        invite_intake["rehire_person_id"] = rehire_person_id

    app = PersonApplication(
        tenant_id=tenant_id,
        application_type=application_type,
        requested_role_code=requested_role_code,
        status=ApplicationOnboardingStatus.DRAFT.value,
        current_workflow_lane=WORKFLOW_LANE_PROCESSING,
        source="invite_link",
        intake_payload=invite_intake,
    )
    db.add(app)
    await db.flush()

    return await _issue_invite_link(request, db, platform_db, tenant_id, app, body.email)


@router.post("/applications/{application_id}/resend-link", response_model=InviteLinkResponse)
async def resend_invite_link(
    application_id: int,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await db.scalar(
        select(PersonApplication)
        .where(PersonApplication.tenant_id == tenant_id, PersonApplication.id == application_id)
        .with_for_update()
    )
    if app is None:
        raise HTTPException(status_code=404, detail="Application not found")
    st = str(app.status)
    if st not in ("DRAFT", "REJECTED"):
        raise HTTPException(status_code=409, detail="Only a draft or rejected application can get a new link.")

    now = datetime.now(timezone.utc)
    await db.execute(
        update(ApplicationAccessToken)
        .where(
            ApplicationAccessToken.tenant_id == tenant_id,
            ApplicationAccessToken.application_id == app.id,
            ApplicationAccessToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )

    if st == "REJECTED":
        app.intake_review_audit = [
            *list(app.intake_review_audit or []),
            {
                "at": now.isoformat(),
                "by_user_id": current_user.member_id,
                "event": "reopened_after_rejection",
                "previous_rejection_reason": app.rejection_reason,
                "previous_reviewed_at": app.reviewed_at.isoformat() if app.reviewed_at else None,
            },
        ]
        intake = dict(app.intake_payload or {})
        intake["reopened_from_rejection_at"] = now.isoformat()
        app.intake_payload = intake
        app.status = "DRAFT"
        app.current_workflow_lane = WORKFLOW_LANE_PROCESSING
        app.setup_status = "pending"
        app.submitted_at = None

    email = (app.intake_payload or {}).get("email")
    email_str = email if isinstance(email, str) else None
    await db.flush()
    return await _issue_invite_link(request, db, platform_db, tenant_id, app, email_str)


class RejectAgainRequest(BaseModel):
    rejection_reason: str

    @field_validator("rejection_reason")
    @classmethod
    def _need_reason(cls, v: str) -> str:
        v = (v or "").strip()
        if not v:
            raise ValueError("A reason is required.")
        return v


@router.post("/applications/{application_id}/reject-again")
async def reject_again(
    application_id: int,
    body: RejectAgainRequest,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await db.scalar(
        select(PersonApplication)
        .where(PersonApplication.tenant_id == tenant_id, PersonApplication.id == application_id)
        .with_for_update()
    )
    if app is None:
        raise HTTPException(status_code=404, detail="Application not found")
    if str(app.status) != "REJECTED":
        raise HTTPException(status_code=409, detail="Application is not rejected.")
    now = datetime.now(timezone.utc)
    app.intake_review_audit = [
        *list(app.intake_review_audit or []),
        {
            "at": now.isoformat(),
            "by_user_id": current_user.member_id,
            "event": "rejected_again",
            "previous_rejection_reason": app.rejection_reason,
            "rejection_reason": body.rejection_reason,
        },
    ]
    app.rejection_reason = body.rejection_reason
    app.reviewed_at = now
    app.reviewed_by_user_id = current_user.member_id
    await db.commit()
    return {
        "application_id": int(app.id),
        "status": "REJECTED",
        "rejection_reason": app.rejection_reason,
    }
