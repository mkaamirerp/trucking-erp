# ACTIVE_ONBOARDING_2026Q1
# Canonical onboarding pipeline:
#   PersonApplication -> applicant submit -> admin review -> admin approve/reject
#
# Tenant policy (enforced in TenantContextMiddleware before handlers):
#   - Platform tenant must be status ACTIVE and db_status READY, or all routes get 403 "Tenant not ready".
#   - Applicant invite-token routes (/applicant/*) skip JWT/membership; auth is the token query param.
#   - Applicant routes also require TRIAL_ACTIVE/ACTIVE subscription (require_tenant_subscription_active).
#   - Authenticated routes here require membership + JWT like other tenant APIs (middleware).
#   - Router does not use Depends(require_active_tenant) because middleware already blocks non-ACTIVE tenants.

from __future__ import annotations

import asyncio
import copy
import hashlib
import logging
import re
import secrets
from typing import Literal
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import or_, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.storage import (
    readable_path,
    save_applicant_dl_upload,
    save_applicant_doc_upload,
    serve_file,
)

from app.deps.auth import CurrentUser, get_current_user
from app.deps.tenant import require_tenant, require_tenant_slug
from app.deps.tenant_db import get_tenant_db, open_tenant_session_by_id
from app.models.application_access_token import ApplicationAccessToken
from app.models.platform import PlatformTenant
from app.models.person import Person, PersonRole
from app.constants.application_role_fields import (
    PHOTO_ID_DOC_SLOTS,
    allowed_document_slots,
    missing_for_submit as role_missing_for_submit,
    public_config as role_public_config,
    role_config,
    uses_full_application,
)
from app.models.person_application import APPLICATION_TYPES, DRIVING_APPLICATION_TYPES, PersonApplication
from app.schemas.application_onboarding import (
    ApproveCheckItem,
    ApproveCheckOut,
    PersonApplicationApproveRequest,
    ApplicantApplicationOut,
    ApplicantIntakeRequest,
    ApplicantApplicationUpdate,
    DlCaptureLinkResponse,
    DlCaptureSessionOut,
    PersonApplicationDocumentAcceptBody,
    PersonApplicationDocumentRequest,
    PersonApplicationDocumentRequestResponse,
    PersonApplicationReviewPatch,
    ApplicationOnboardingStatus,
    PersonApplicationRejectRequest,
    PersonApplicationListItem,
)
from app.deps.admin import is_tenant_admin
from app.deps.entitlements import require_tenant_subscription_active
from app.services import text_normalize
from app.services import hiring_terms
from app.services import offer as offer_service
from app.services.applicant_dl_pdf417 import (
    apply_stored_cdl_back_pdf417,
    clear_pdf417_extract_from_intake,
    pdf417_enabled_for_doc_type,
)
from app.services import owner_operator_intake
from app.utils.rate_limit import SlidingWindowLimiter
from app.constants.equipment_documents import APPLICANT_EQUIPMENT_DOC_SLOTS
from app.constants.person_application_workflow import (
    WORKFLOW_LANE_COMPLETE,
    WORKFLOW_LANE_HR_PAYROLL,
    normalize_workflow_lane,
)
from app.constants.person_onboarding import (
    PERSON_SETUP_UI_COMBINED,
    PERSON_SETUP_UI_SEGMENTED,
    SETUP_STATUS_COMPLETE,
    normalize_person_setup_ui_mode,
)
from app.schemas.person_compensation_setup import PersonCompensationSetupOut, PersonCompensationSetupWrite
from app.schemas.person_employment_setup import PersonEmploymentSetup
from app.schemas.person_work_details import PersonWorkDetailsWrite
from app.services.load_numbering import company_timezone_for_tenant
from app.services.approve_check import auto_ignored_pre_8b, open_items, run_approve_check
from app.services.person_application_setup import (
    SETUP_COMPENSATION_KEY,
    SETUP_EMPLOYMENT_KEY,
    SETUP_WORK_DETAILS_KEY,
    apply_setup_to_person,
    copy_work_details_into_intake,
    read_setup_json,
    write_setup_json,
)
from app.services.person_compensation_setup import (
    COMPENSATION_CONFLICT_DETAILS,
    assert_combined_application_onboarding_ready,
    get_person_compensation_setup,
)
from app.services.person_application_onboarding import (
    apply_rejection_setup_state,
    ensure_processing_lane_if_submitted_admin_engaged,
    finalize_person_application_onboarding,
    get_person_setup_ui_mode,
    is_driver_driver_person_application,
    reconcile_person_application_lanes_for_tenant_ui_mode,
    set_rejected_lane,
    set_submitted_lane_on_applicant_submit,
)
from app.services.person_credentials import apply_credentials_from_intake
from app.services.people_directory.approval import OnboardingDocumentPromotionError, assign_employee_number_on_first_approve, intake_for_directory_promotion, intake_payload_scalar, normalize_occupational_role_code, APPLICANT_INTAKE_EMAIL_IN_USE_MESSAGE, assert_applicant_intake_email_available_for_application, promote_person_directory_from_application, person_already_linked_before_materialization, resolve_person_for_application_materialization, should_promote_intake_from_application_on_approve, workflow_intake_dict
from app.services.audit_events import write_audit_event
from app.services.people_directory.audit import write_people_patch_audit
from app.services.people_directory.documents import build_people_hire_packet_json, delete_written_durable_files, insert_people_hire_packet_on_approve, promote_people_documents_from_application
from app.services.people_directory.read_models import set_person_status
from app.utils.email import send_dl_capture_link_email, send_onboarding_document_request_email

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/application-onboarding", tags=["application-onboarding"])


class CombinedDriverApproveReadinessOut(BaseModel):
    """Admin-only: whether combined-mode DRIVER+DRIVER approve is blocked by missing in-page setup."""

    applies: bool = Field(description="True when tenant is combined and this is a driver/driver application in SUBMITTED status.")
    ready: bool
    blocking_code: str | None = None
    detail: str | None = None


def _combined_approve_guard_http_detail(code: str) -> str:
    return {
        "onboarding_employment_type_missing": "Choose the employment type (company driver, Driver Inc. or owner-operator) before approving.",
        "onboarding_person_missing": "Driver Setup is not saved yet. Fill and save the Driver Setup card (kept on the application until you approve), then approve.",
        "onboarding_driver_configuration_incomplete": "Driver configuration is incomplete. Save the Driver setup card before approving.",
        "onboarding_compensation_incomplete": "Compensation setup is incomplete. Save the Compensation card before approving.",
        "onboarding_payee_identity_mismatch": "The payee does not match this person's ID and name. Save the Compensation card again, then approve.",
    }.get(code, code)


TOKEN_PURPOSE_INVITE = "invite"
TOKEN_PURPOSE_DOCUMENT_RESUME = "document_resume"
TOKEN_PURPOSE_DL_CAPTURE = "dl_capture"
# dl_capture tokens authenticate only /applicant/dl-capture/{token} routes.
_GENERAL_APPLICANT_TOKEN_PURPOSES = (TOKEN_PURPOSE_INVITE, TOKEN_PURPOSE_DOCUMENT_RESUME)
_DRAFT_EDIT_TOKEN_PURPOSES = (TOKEN_PURPOSE_INVITE,)

# Capture-link lifetime for purpose=dl_capture (not schema-bound).
DL_CAPTURE_TOKEN_TTL = timedelta(hours=24)

_DL_CAPTURE_INVALID = "Invalid or expired capture link"
_NO_APPLICANT_EMAIL = "No applicant email is available for this application."

# Applicant may upload / resubmit documents only while SUBMITTED (not after approval).
_POST_SUBMIT_DOC_RESUME_STATUSES = frozenset(
    {
        ApplicationOnboardingStatus.SUBMITTED.value,
    }
)

# Token-based applicant flows: subscription gate matches admin invite (no JWT on these routes).
_APPLICANT_SUBSCRIPTION = [Depends(require_tenant_subscription_active)]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _public_request_base_url(request: Request) -> str:
    """Public HTTPS base for applicant-facing links (respects reverse-proxy forwarded headers)."""
    forwarded_proto = request.headers.get("x-forwarded-proto")
    scheme = forwarded_proto.split(",")[0].strip() if forwarded_proto else request.url.scheme
    host_header = request.headers.get("x-forwarded-host") or request.headers.get("host")
    host = host_header.split(",")[0].strip() if host_header else request.url.netloc
    return f"{scheme}://{host}".rstrip("/")




# Upload handlers write these. Applicant JSON must not create or replace them.
_SERVER_OWNED_INTAKE_KEYS = frozenset(
    {"files", "documents", "setup_terms", "setup_employment", "setup_compensation", "setup_work_details"}
)


def _merge_applicant_intake_payload(existing: dict | None, incoming: dict) -> dict:
    """Merge saved intake with incoming keys; skip blank strings so empty form fields do not erase PDF417 data.

    ``files`` and ``documents`` stay as already stored. Applicant intake cannot point them at another file.
    """
    base = dict(existing or {})
    for key, value in (incoming or {}).items():
        if key in _SERVER_OWNED_INTAKE_KEYS:
            continue
        if isinstance(value, str) and value.strip() == "":
            continue
        base[key] = value
    return base


# Intake keys allowed for non-DRIVER workflows (shared foundation only; Phase 1).
_NON_DRIVER_INTAKE_ALLOWED_KEYS: frozenset[str] = frozenset(
    {
        "step",
        "form_country_default",
        "form_region_default",
        "first_name",
        "last_name",
        "phone",
        "email",
        "address_street",
        "address_line",
        "address_city",
        "address_region",
        "address_postal",
        "zip_code",
        "address_country",
        "notes",
    }
)


def _application_workflow_type(app: PersonApplication) -> str:
    return (app.application_type or "DRIVER").strip().upper()


def _is_driver_workflow_application(app: PersonApplication) -> bool:
    """The driving application (licence parser, driver documents, driver checks): DRIVER and OWNER_OPERATOR."""
    return _application_workflow_type(app) in DRIVING_APPLICATION_TYPES


def _uses_full_application(app: PersonApplication) -> bool:
    """The ONE applicant application (4 steps): the role config says which application types use it (DRIVER,
    OWNER_OPERATOR, DISPATCHER). Driver-only things (driver checks, driver extension) keep using
    ``_is_driver_workflow_application``."""
    return uses_full_application(_application_workflow_type(app))


def _rehire_person_id(app: PersonApplication) -> int | None:
    raw = (app.intake_payload or {}).get("rehire_person_id")
    try:
        return int(raw) if raw is not None else None
    except (TypeError, ValueError):
        return None


APPLICATION_LOCKED_DETAIL = "application_locked"
APPLICATION_CLOSED_MESSAGE = "This application is closed."
# Approved = the applicant did submit it and the company has processed it: say that, never ask for a new invitation.
APPLICATION_PROCESSED_MESSAGE = "Your application was submitted and has already been processed. No further action is needed from you."
APPLICATION_SUBMITTED_MESSAGE = "Your application was submitted. The company will contact you."
_CLOSED_APPLICATION_STATUSES = frozenset(
    {
        ApplicationOnboardingStatus.APPROVED.value,
        ApplicationOnboardingStatus.REJECTED.value,
    }
)


def _require_unlocked_application_for_mutation(app: PersonApplication) -> None:
    """Approved applications are permanently locked; only SUBMITTED allows hiring mutations."""
    if app.status == ApplicationOnboardingStatus.APPROVED.value:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=APPLICATION_LOCKED_DETAIL)
    if app.status != ApplicationOnboardingStatus.SUBMITTED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Application intake can only be edited while status is SUBMITTED.",
        )


def _require_submitted_for_intake_mutation(app: PersonApplication) -> None:
    _require_unlocked_application_for_mutation(app)


def _require_driver_workflow(app: PersonApplication) -> None:
    """Full-application actions (licence/ID upload, step-4 documents, review fields): see ``_uses_full_application``."""
    if not _uses_full_application(app):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This action is only available for driver onboarding applications.",
        )


def _sanitize_intake_for_workflow(app: PersonApplication, intake: dict | None) -> dict | None:
    """Drop driver-only intake keys for non-DRIVER workflows; ensure a sensible default step."""
    if intake is None:
        return None
    base = dict(intake)
    if _uses_full_application(app):
        return base
    out = {k: v for k, v in base.items() if k in _NON_DRIVER_INTAKE_ALLOWED_KEYS}
    if "step" not in out:
        out["step"] = "common"
    return out


def _finalize_intake_payload(app: PersonApplication, intake: dict) -> dict:
    """Encrypt tax PII on the application row; scrub plain tax numbers from stored intake JSON."""
    from app.services.person_application_tax_pii import persist_tax_on_application_from_intake
    from app.utils.pii_encryption import PiiEncryptionKeyMissingError

    try:
        persisted = persist_tax_on_application_from_intake(app, dict(intake))
    except PiiEncryptionKeyMissingError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    # Values this role always has (e.g. DISPATCHER is always company payroll): set here so they are never asked.
    for forced_key, forced_value in role_config(_application_workflow_type(app))["forced"].items():
        persisted[forced_key] = forced_value
    return _sanitize_intake_for_workflow(app, persisted) or {}


async def _guard_applicant_intake_email(
    db: AsyncSession,
    app: PersonApplication,
    intake: dict,
) -> None:
    email = intake_payload_scalar(intake, "email")
    if not (email or "").strip():
        return
    try:
        await assert_applicant_intake_email_available_for_application(
            db,
            tenant_id=int(app.tenant_id),
            application_id=int(app.id),
            email=email,
            linked_person_id=app.person_id or _rehire_person_id(app),
        )
    except ValueError as exc:
        if str(exc) != "applicant_email_in_use":
            raise
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "applicant_email_in_use",
                "message": APPLICANT_INTAKE_EMAIL_IN_USE_MESSAGE,
            },
        ) from exc


async def _maybe_backfill_application_tax_pii(
    db: AsyncSession,
    app: PersonApplication,
) -> None:
    from app.services.person_application_tax_pii import backfill_person_application_tax_pii

    if backfill_person_application_tax_pii(app):
        await db.commit()
        await db.refresh(app)


async def _get_person_application_admin_or_404(
    db: AsyncSession, tenant_id: int, application_id: int
) -> PersonApplication:
    application = await db.scalar(
        select(PersonApplication).where(
            PersonApplication.id == application_id,
            PersonApplication.tenant_id == tenant_id,
        )
    )
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    return application


async def _get_person_application_admin_for_update_or_404(
    db: AsyncSession, tenant_id: int, application_id: int
) -> PersonApplication:
    application = await db.scalar(
        select(PersonApplication)
        .where(
            PersonApplication.id == application_id,
            PersonApplication.tenant_id == tenant_id,
        )
        .with_for_update()
    )
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    return application


def _payload_to_people_fields(data: dict) -> dict:
    """Map submission payload to people fields. tenant_id set by caller; status lives on submission."""
    return {
        "first_name": data["first_name"],
        "last_name": data["last_name"],
        "phone": data.get("phone"),
        "email": data.get("email"),
        "street_address": data.get("address_street"),
        "city": data.get("address_city"),
        "region": data.get("address_region"),
        "postal_code": data.get("address_postal"),
        "zip_code": data.get("zip_code"),
        "country": data.get("address_country"),
        "notes": data.get("notes"),
    }


def _clean_text(value) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _normalize_postal_zip_for_country(
    country: str | None, address_postal: str | None, zip_code: str | None
) -> tuple[str | None, str | None]:
    """Fill the sibling field for display/promotion when only one is stored (US ↔ ZIP, CA ↔ postal)."""
    c = (country or "").strip().upper()
    p = address_postal
    z = zip_code
    if c == "US" and z is None and p is not None:
        z = p
    if c == "CA" and p is None and z is not None:
        p = z
    return p, z


def _coerce_optional_date(value) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            return None
    return None


def _require_email_to_submit(app: PersonApplication) -> None:
    """Drafts may be saved without an email; a submitted application must have one (prefilled from the invite)."""
    if not intake_payload_scalar(workflow_intake_dict(app), "email"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email is required to submit the application.")
    intake = workflow_intake_dict(app)
    if intake_payload_scalar(intake, "driver_pay_type") == "inc" and not (
        intake_payload_scalar(intake, "corporation_legal_name") and intake_payload_scalar(intake, "business_number")
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Driver Inc. needs the corporation legal name and business number.",
        )
    if _application_workflow_type(app) == "OWNER_OPERATOR":
        problem = owner_operator_intake.missing_for_submit(intake)
        if problem:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=problem)
    role_problem = role_missing_for_submit(_application_workflow_type(app), intake)  # same config as the page
    if role_problem:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=role_problem)


def _merge_applicant_common_into_intake(intake: dict, data: dict) -> dict:
    """Persist applicant common fields in workflow JSON only (no denormalized columns)."""
    out = dict(intake)
    pairs = (
        ("first_name", "first_name"),
        ("last_name", "last_name"),
        ("phone", "phone"),
        ("email", "email"),
        ("address_street", "address_street"),
        ("address_city", "address_city"),
        ("address_region", "address_region"),
        ("address_postal", "address_postal"),
        ("zip_code", "zip_code"),
        ("address_country", "address_country"),
        ("notes", "notes"),
    )
    for intake_key, data_key in pairs:
        if data_key not in data:
            continue
        val = data[data_key]
        if val is None or (isinstance(val, str) and not str(val).strip()):
            out.pop(intake_key, None)
        else:
            out[intake_key] = val
    return out


def _person_application_canonical_data(app: PersonApplication) -> dict:
    """Extract canonical data for Person promotion. Shared fields + driver-only when DRIVER."""
    intake = workflow_intake_dict(app)
    data = {
        "first_name": _clean_text(intake_payload_scalar(intake, "first_name")),
        "last_name": _clean_text(intake_payload_scalar(intake, "last_name")),
        "phone": _clean_text(intake_payload_scalar(intake, "phone")),
        "email": _clean_text(intake_payload_scalar(intake, "email")),
        "address_street": _clean_text(intake_payload_scalar(intake, "address_street", "address_line")),
        "address_city": _clean_text(intake_payload_scalar(intake, "address_city")),
        "address_region": _clean_text(intake_payload_scalar(intake, "address_region")),
        "address_postal": _clean_text(intake_payload_scalar(intake, "address_postal")),
        "zip_code": _clean_text(intake_payload_scalar(intake, "zip_code")),
        "address_country": _clean_text(intake_payload_scalar(intake, "address_country")),
        "notes": _clean_text(intake_payload_scalar(intake, "notes")),
        "driver_license_number": _clean_text(intake.get("driver_license_number")) or _clean_text(intake.get("license_number")),
        "license_region": _clean_text(intake.get("license_region")) or _clean_text(intake.get("license_state")),
        "license_expiry": _coerce_optional_date(intake.get("license_expiry")),
    }
    p, z = _normalize_postal_zip_for_country(
        data.get("address_country"), data.get("address_postal"), data.get("zip_code")
    )
    data["address_postal"] = p
    data["zip_code"] = z
    missing = [field for field in ("first_name", "last_name") if not data.get(field)]
    if missing:
        raise HTTPException(
            status_code=409,
            detail=f"Application is missing required applicant fields for approval: {', '.join(missing)}",
        )
    return data


async def _upsert_operational_driver_for_person(
    db: AsyncSession,
    tenant_id: int,
    person: Person,
    *,
    activate: bool,
) -> None:
    """Guard only: the ``drivers`` roster table is retired (row 1); the dispatch roster is people with the
    DRIVER role, so approval writes no roster row. A terminated person is refused: rehire is a separate workflow."""
    if person.termination_date is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This person is terminated. Rehire is a separate workflow; approval will not reactivate them.",
        )


async def _ensure_person_entities_for_application(
    db: AsyncSession,
    app: PersonApplication,
    *,
    activate: bool,
    actor_user_id: int | None = None,
    tenant_slug: str | None = None,
    promote_intake_on_approve: bool = True,
) -> Person:
    """Create/update Person, PersonRole(requested_role_code).

    The operational ``drivers`` row is created only when both the **workflow**
    (``application_type``) and the **approval role** (``requested_role_code``) are DRIVER—so
    non-driver invite workflows never materialize driver entities even if columns were inconsistent.

    ``activate=True`` only on SUBMITTED -> APPROVED. Pre-approval setup (``activate=False``) does not
    reactivate an existing Person and leaves the operational driver row inactive (not dispatchable).

    On approval (``activate=True``), copy intake onto ``people`` on the **first** SUBMITTED → APPROVED
    transition (``should_promote_intake_from_application_on_approve``), including combined-mode early
    ``person_id``. Re-approve must not clobber People workspace edits. Intake document slots copy to
    ``people_documents`` on the same gate; intake stays frozen.

    When approval activates a linked person who was SUSPENDED or DISABLED, status returns to ACTIVE
    via ``set_person_status`` and a required ``people_reactivate`` audit row (same contract as the
    People workspace lifecycle endpoints).
    """
    data = _person_application_canonical_data(app)
    people_fields = _payload_to_people_fields(data)
    try:
        role_code = normalize_occupational_role_code(app.requested_role_code)
    except ValueError as exc:
        detail = str(exc)
        if detail.startswith("role_code_not_occupational:"):
            forbidden = detail.split(":", 1)[-1]
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Requested role {forbidden!r} is workspace authority, not an occupational role. "
                    "Use membership/RBAC for Root Admin; assign DRIVER, DISPATCHER, etc. on approval."
                ),
            ) from exc
        raise
    workflow_type = _application_workflow_type(app)
    materialize_driver_extension = role_code == "DRIVER" and workflow_type in DRIVING_APPLICATION_TYPES

    person_already_linked = person_already_linked_before_materialization(app)

    try:
        person = await resolve_person_for_application_materialization(
            db, app, people_fields=people_fields
        )
    except ValueError as exc:
        if str(exc) == "application_person_missing":
            raise HTTPException(
                status_code=409,
                detail="Application is linked to a missing tenant person record",
            ) from exc
        if str(exc) == "people_email_duplicate":
            conflict_email = _clean_text(people_fields.get("email")) or "(none on file)"
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "people_email_duplicate",
                    "message": (
                        f"Another person in this company already uses {conflict_email}. "
                        "Open Admin · Review corrections, set a unique email, click Save corrections, then approve."
                    ),
                    "intake_email": conflict_email if conflict_email != "(none on file)" else None,
                },
            ) from exc
        raise

    if activate:
        from app.models.person import PEOPLE_STATUS_ACTIVE

        prior_status = str(person.status or PEOPLE_STATUS_ACTIVE)
        if prior_status != PEOPLE_STATUS_ACTIVE:
            reactivate_reason = f"Person application {int(app.id)} approved"
            status_changed = await set_person_status(
                db,
                person=person,
                new_status=PEOPLE_STATUS_ACTIVE,
                reason=reactivate_reason,
            )
            if status_changed:
                status_changed["person_application_id"] = {
                    "before": None,
                    "after": int(app.id),
                }
                if actor_user_id is None:
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail="Onboarding approval requires an authenticated admin actor.",
                    )
                await write_people_patch_audit(
                    db,
                    tenant_id=app.tenant_id,
                    person_id=int(person.id),
                    actor_user_id=actor_user_id,
                    changed=status_changed,
                    ip=None,
                    user_agent=None,
                    action="people_reactivate",
                    required=True,
                )

    if not person_already_linked:
        if actor_user_id is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Onboarding person creation requires an authenticated admin actor.",
            )
        created_snapshot = {
            field_name: {"before": None, "after": value}
            for field_name, value in people_fields.items()
            if value is not None
        }
        if created_snapshot:
            await write_people_patch_audit(
                db,
                tenant_id=app.tenant_id,
                person_id=int(person.id),
                actor_user_id=actor_user_id,
                changed=created_snapshot,
                ip=None,
                user_agent=None,
                action="people_onboarding_person_created",
                required=True,
            )
    # PersonRole: use requested_role_code (role assigned on approval). The DRIVER role is the dispatch roster
    # (drivers table retired, row 1), so it is granted only when the workflow is also DRIVER (MVP mismatch rule).
    if role_code != "DRIVER" or materialize_driver_extension:
        active_role = await db.scalar(
            select(PersonRole).where(
                PersonRole.tenant_id == app.tenant_id,
                PersonRole.person_id == person.id,
                PersonRole.role_code == role_code,
                PersonRole.is_active.is_(True),
            )
        )
        if active_role is None:
            any_role = await db.scalar(
                select(PersonRole).where(
                    PersonRole.tenant_id == app.tenant_id,
                    PersonRole.person_id == person.id,
                    PersonRole.role_code == role_code,
                )
            )
            # The DRIVER role is the dispatch roster: it turns on only at approval (activate=True), like the
            # provisional inactive drivers row it replaces. Other roles keep the old behaviour.
            role_on = bool(activate) or role_code != "DRIVER"
            if any_role is not None:
                if role_on:
                    any_role.is_active = True
            else:
                db.add(
                    PersonRole(
                        tenant_id=app.tenant_id,
                        person_id=person.id,
                        role_code=role_code,
                        is_active=role_on,
                    )
                )

    # DRIVER workflow + DRIVER approval role only (no roster row any more; guard only)
    if materialize_driver_extension:
        await db.flush()
        # PersonApplication is intake/review state only; `drivers` is the dispatch roster.
        await _upsert_operational_driver_for_person(
            db, app.tenant_id, person, activate=activate
        )

    if promote_intake_on_approve and should_promote_intake_from_application_on_approve(app, activate=activate):
        promote_person_directory_from_application(
            person,
            app,
            people_fields_base=people_fields,
        )
        await apply_credentials_from_intake(
            db,
            tenant_id=int(app.tenant_id),
            person_id=int(person.id),
            intake=intake_for_directory_promotion(app),
        )
        if tenant_slug and actor_user_id is not None:
            await promote_people_documents_from_application(
                db,
                tenant_id=int(app.tenant_id),
                tenant_slug=tenant_slug,
                person=person,
                app=app,
                actor_user_id=actor_user_id,
            )

    await db.flush()
    return person


def _token_sha256_hex(raw: str) -> str:
    return hashlib.sha256(raw.strip().encode("utf-8")).hexdigest()


def _raise_if_application_closed_for_applicant(app: PersonApplication) -> None:
    if str(app.status or "") in _CLOSED_APPLICATION_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail=(
                APPLICATION_PROCESSED_MESSAGE
                if str(app.status or "") == ApplicationOnboardingStatus.APPROVED.value
                else APPLICATION_CLOSED_MESSAGE
            ),
        )


async def _submitted_link_gone(db: AsyncSession, tenant_id: int, app: PersonApplication) -> HTTPException:
    """410 for an invite link of a submitted application: the message plus the facts the applicant needs to follow up."""
    from app.services.company_profile import get_company_profile_row

    company = await get_company_profile_row(db, tenant_id)
    intake = dict(app.intake_payload or {})
    name = " ".join(str(intake.get(k) or "").strip() for k in ("first_name", "last_name")).strip()
    return HTTPException(
        status_code=status.HTTP_410_GONE,
        detail={
            "code": "application_submitted",
            "message": APPLICATION_SUBMITTED_MESSAGE,
            "applicant_name": name or None,
            "application_number": int(app.id),
            "company_name": getattr(company, "legal_name", None),
            "company_email": getattr(company, "company_email", None),
            "company_phone": getattr(company, "company_phone", None),
        },
    )


async def _get_application_and_access_by_token(
    db: AsyncSession,
    tenant_id: int,
    token: str,
    *,
    purpose: str | tuple[str, ...] = _GENERAL_APPLICANT_TOKEN_PURPOSES,
    detail: str = "Invalid or expired invite link",
) -> tuple[PersonApplication, ApplicationAccessToken]:
    """Resolve token by SHA-256 hash (preferred) or legacy plaintext `token` column.

    Only tokens whose purpose is in ``purpose`` authenticate. A token with another
    purpose gets the same 404 as an unknown token.
    """
    if not token or not str(token).strip():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)
    raw = str(token).strip()
    now = _utcnow()
    th = _token_sha256_hex(raw)
    clauses = [
        ApplicationAccessToken.tenant_id == tenant_id,
        ApplicationAccessToken.expires_at > now,
        ApplicationAccessToken.revoked_at.is_(None),
        or_(ApplicationAccessToken.token_hash == th, ApplicationAccessToken.token == raw),
    ]
    purposes = (purpose,) if isinstance(purpose, str) else tuple(purpose)
    clauses.append(ApplicationAccessToken.purpose.in_(purposes))
    access = await db.scalar(select(ApplicationAccessToken).where(*clauses))
    if not access:
        revoked_clauses = [
            ApplicationAccessToken.tenant_id == tenant_id,
            or_(ApplicationAccessToken.token_hash == th, ApplicationAccessToken.token == raw),
            ApplicationAccessToken.revoked_at.isnot(None),
        ]
        revoked_clauses.append(ApplicationAccessToken.purpose.in_(purposes))
        revoked_access = await db.scalar(select(ApplicationAccessToken).where(*revoked_clauses).limit(1))
        if revoked_access is not None and revoked_access.application_id is not None:
            closed_app = await db.get(PersonApplication, revoked_access.application_id)
            if closed_app and closed_app.tenant_id == tenant_id:
                _raise_if_application_closed_for_applicant(closed_app)
                if (
                    (revoked_access.purpose or TOKEN_PURPOSE_INVITE) == TOKEN_PURPOSE_INVITE
                    and closed_app.status == ApplicationOnboardingStatus.SUBMITTED.value
                ):
                    raise await _submitted_link_gone(db, tenant_id, closed_app)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)
    app = await db.get(PersonApplication, access.application_id)
    if not app or app.tenant_id != tenant_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)
    _raise_if_application_closed_for_applicant(app)
    if (
        (access.purpose or TOKEN_PURPOSE_INVITE) == TOKEN_PURPOSE_INVITE
        and app.status == ApplicationOnboardingStatus.SUBMITTED.value
    ):
        raise await _submitted_link_gone(db, tenant_id, app)
    return app, access


async def _get_application_by_token(db: AsyncSession, tenant_id: int, token: str) -> PersonApplication:
    """Draft-editing routes (PUT, reset, DL upload/confirm): main invite link only."""
    app, _access = await _get_application_and_access_by_token(
        db, tenant_id, token, purpose=_DRAFT_EDIT_TOKEN_PURPOSES
    )
    return app


def _dl_side_status(intake: dict, side: str) -> str:
    meta = (intake.get("files") or {}).get(side)
    if not isinstance(meta, dict):
        return "MISSING"
    status_val = meta.get("dl_preprocess_status")
    if status_val == "PROCESSED":
        return "PROCESSED"
    if status_val == "FAILED":
        return "FAILED"
    return "MISSING"


def _dl_side_preview_file_id(intake: dict, side: str) -> str | None:
    meta = (intake.get("files") or {}).get(side)
    if not isinstance(meta, dict):
        return None
    return (
        meta.get("enh_file_id")
        or meta.get("file_id")
        or meta.get("storage_key")
    )


def _dl_processed_storage_key(intake: dict, side: str) -> str | None:
    """Processed/warped JPEG key used for preview and PDF417 (never the original upload)."""
    files = intake.get("files") or {}
    meta = files.get(side)
    processed_meta = files.get(f"{side}_PROCESSED")
    for candidate in (
        meta.get("enh_file_id") if isinstance(meta, dict) else None,
        processed_meta.get("storage_key") if isinstance(processed_meta, dict) else None,
        processed_meta.get("file_id") if isinstance(processed_meta, dict) else None,
        processed_meta.get("enh_file_id") if isinstance(processed_meta, dict) else None,
    ):
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return None


def _dl_side_staging_keys(intake: dict, side: str) -> set[str]:
    """All current and retained retake blobs for one license side."""
    files = intake.get("files") or {}
    if not isinstance(files, dict):
        return set()
    keys: set[str] = set()
    for name in (side, f"{side}_PROCESSED"):
        meta = files.get(name)
        if not isinstance(meta, dict):
            continue
        for field in ("storage_key", "file_id", "enh_file_id"):
            key = meta.get(field)
            if isinstance(key, str) and key.strip():
                keys.add(key.strip())
        pending = meta.get("dl_pending_cleanup_keys")
        if isinstance(pending, list):
            keys.update(k.strip() for k in pending if isinstance(k, str) and k.strip())
    return keys


def _confirmed_dl_key(intake: dict, side: str) -> str | None:
    """Return only a confirmed processed image with all three pointers identical."""
    if not _dl_side_user_confirmed(intake, side):
        return None
    slot = (intake.get("files") or {}).get(side)
    if not isinstance(slot, dict):
        return None
    keys = [slot.get(f) for f in ("storage_key", "file_id", "enh_file_id")]
    if not all(isinstance(k, str) and k.strip() for k in keys):
        return None
    unique = {k.strip() for k in keys}
    return next(iter(unique)) if len(unique) == 1 else None


def _point_dl_side_at_confirmed_image(intake: dict, side: str, key: str) -> dict:
    """Keep metadata aliases for readers, but only one physical processed JPEG."""
    result = dict(intake)
    files = dict(result.get("files") or {})
    slot = dict(files.get(side) or {})
    slot.update({
        "storage_key": key, "file_id": key, "enh_file_id": key,
        "dl_preprocess_status": "PROCESSED", "dl_user_confirmed": True,
        "upload_status": "READY",
    })
    slot.pop("dl_pending_cleanup_keys", None)
    files[side] = slot
    alias = f"{side}_PROCESSED"
    proc = dict(files.get(alias) or {})
    proc.update({
        "storage_key": key, "file_id": key, "enh_file_id": key,
        "dl_preprocess_status": "PROCESSED", "dl_user_confirmed": True,
        "upload_status": "READY",
    })
    files[alias] = proc
    result["files"] = files
    return result


_ALLOWED_MANUAL_ROTATE_CW = frozenset({0, 90, 180, 270})


def _parse_manual_rotate_cw(rotate_cw_deg: int) -> int:
    deg = int(rotate_cw_deg) % 360
    if deg not in _ALLOWED_MANUAL_ROTATE_CW:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="rotate_cw_deg must be 0, 90, 180, or 270",
        )
    return deg


def _replace_processed_file_meta(
    intake: dict,
    side: str,
    *,
    storage_key: str,
    original_filename: str | None,
    rotate_cw_deg: int,
    final_dimensions: dict | None = None,
) -> dict:
    """Point FRONT/BACK processed keys at a new JPEG. Does not change original upload."""
    intake = dict(intake)
    files = dict(intake.get("files") or {})
    side_meta = dict(files.get(side) or {})
    side_meta["enh_file_id"] = storage_key
    side_meta["dl_manual_rotate_cw_deg"] = int(rotate_cw_deg)
    if final_dimensions:  # a 90/270 turn swaps landscape <-> portrait: keep the recorded size true
        side_meta["final_processed_dimensions"] = dict(final_dimensions)
        side_meta["final_orientation"] = "portrait" if final_dimensions["height"] > final_dimensions["width"] else "landscape"
        debug_meta = side_meta.get("dl_preprocess_debug")
        if isinstance(debug_meta, dict):
            side_meta["dl_preprocess_debug"] = {
                **debug_meta,
                "final_processed_dimensions": dict(final_dimensions),
                "final_orientation": side_meta["final_orientation"],
            }
    files[side] = side_meta
    processed_key = f"{side}_PROCESSED"
    processed_meta = dict(files.get(processed_key) or {})
    processed_meta["storage_key"] = storage_key
    processed_meta["file_id"] = storage_key
    processed_meta["enh_file_id"] = storage_key
    if original_filename:
        processed_meta["original_filename"] = original_filename
    processed_meta["dl_manual_rotate_cw_deg"] = int(rotate_cw_deg)
    if final_dimensions:
        processed_meta["final_processed_dimensions"] = dict(final_dimensions)
    files[processed_key] = processed_meta
    intake["files"] = files
    return intake


async def _bake_manual_rotate_into_processed(
    intake: dict,
    *,
    tenant_slug: str,
    application_id: int,
    doc_type: str,
    rotate_cw_deg: int,
) -> dict:
    """Rotate stored processed crop pixels only. Never re-runs OpenCV geometry."""
    if rotate_cw_deg == 0:
        return intake
    processed_key = _dl_processed_storage_key(intake, doc_type)
    if not processed_key:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Processed image is required before confirming this side",
        )
    from app.core.storage import read_applicant_bytes, save_applicant_dl_processed_bytes
    from app.services.applicant_dl_preprocess import rotate_processed_dl_jpeg_bytes

    raw = read_applicant_bytes(processed_key, "applicant_dl", tenant_slug)
    try:
        rotated = await asyncio.to_thread(
            rotate_processed_dl_jpeg_bytes, raw, rotate_cw_deg
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not rotate the processed photo",
        ) from exc
    stored = await save_applicant_dl_processed_bytes(
        tenant_slug,
        application_id,
        rotated,
        original_storage_key=processed_key,
    )
    from PIL import Image as _PilImage
    import io as _io

    with _PilImage.open(_io.BytesIO(rotated)) as _img:
        dims = {"width": int(_img.width), "height": int(_img.height)}
    return _replace_processed_file_meta(
        intake,
        doc_type,
        storage_key=stored.storage_key,
        original_filename=stored.original_filename,
        rotate_cw_deg=rotate_cw_deg,
        final_dimensions=dims,
    )


def _pdf417_confirm_message(intake: dict) -> str | None:
    status = intake.get("license_extract_status")
    if status == "FAILED":
        return (
            "We could not read the barcode on the back of this licence. "
            "The photo is saved — upload again or try Use This Photo once more."
        )
    if status == "NO_FIELDS_FOUND":
        return (
            "We could not read licence details from this photo. "
            "The photo is saved — you can upload a clearer back photo or enter details manually."
        )
    return None


def _dl_capture_step(front_status: str, back_status: str) -> str:
    """Preprocess-only step (PROCESSED advances). Phone capture uses _dl_capture_phone_step."""
    if front_status != "PROCESSED":
        return "FRONT"
    if back_status != "PROCESSED":
        return "BACK"
    return "COMPLETE"


def _dl_side_user_confirmed(intake: dict, side: str) -> bool:
    """True only when this side is PROCESSED and the applicant accepted it (Use This Photo)."""
    if _dl_side_status(intake, side) != "PROCESSED":
        return False
    meta = (intake.get("files") or {}).get(side)
    return isinstance(meta, dict) and meta.get("dl_user_confirmed") is True


def _dl_capture_phone_step(intake: dict) -> str:
    """Phone UI step: stay on a side until the user confirms the processed image."""
    if not _dl_side_user_confirmed(intake, "CDL_FRONT"):
        return "FRONT"
    if not _dl_side_user_confirmed(intake, "CDL_BACK"):
        return "BACK"
    return "COMPLETE"


def _mark_dl_side_user_confirmed(intake: dict, side: str) -> dict:
    intake = dict(intake)
    files = dict(intake.get("files") or {})
    meta = files.get(side)
    if not isinstance(meta, dict):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{side} is not available to confirm",
        )
    meta = dict(meta)
    meta["dl_user_confirmed"] = True
    files[side] = meta
    intake["files"] = files
    return intake


async def _enqueue_dl_domain_events(
    db: AsyncSession,
    *,
    tenant_id: int,
    application_id: int,
    events: list[tuple[str, dict]],
) -> None:
    if not events:
        return
    from app.services.domain_event_outbox import (
        AGGREGATE_TYPE_PERSON_APPLICATION,
        enqueue_domain_event,
    )

    for event_type, payload in events:
        await enqueue_domain_event(
            db,
            tenant_id=tenant_id,
            aggregate_type=AGGREGATE_TYPE_PERSON_APPLICATION,
            aggregate_id=str(application_id),
            event_type=event_type,
            payload=payload,
        )


async def _confirm_applicant_dl_side(
    *,
    db: AsyncSession,
    app: PersonApplication,
    tenant_slug: str,
    doc_type: str,
    rotate_cw_deg: int = 0,
) -> PersonApplication:
    """Confirm the processed image and prune obsolete staging only after commit."""
    text_normalize.system_write(db)  # barcode / OCR values: converted when possible, never refused
    intake = dict(app.intake_payload or {})
    if _dl_side_status(intake, doc_type) != "PROCESSED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Processed image is required before confirming this side",
        )

    obsolete_keys = _dl_side_staging_keys(intake, doc_type)
    already_confirmed = _dl_side_user_confirmed(intake, doc_type)
    if not already_confirmed or rotate_cw_deg != 0:
        intake = await _bake_manual_rotate_into_processed(
            intake, tenant_slug=tenant_slug, application_id=app.id,
            doc_type=doc_type, rotate_cw_deg=rotate_cw_deg,
        )
        obsolete_keys |= _dl_side_staging_keys(intake, doc_type)
    confirmed_key = _dl_processed_storage_key(intake, doc_type)
    if not isinstance(confirmed_key, str) or not confirmed_key.strip():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{doc_type} is missing a processed image to confirm",
        )
    confirmed_key = confirmed_key.strip()
    intake = _point_dl_side_at_confirmed_image(intake, doc_type, confirmed_key)

    extract_status: str | None = None
    if pdf417_enabled_for_doc_type(doc_type):
        prior_status = intake.get("license_extract_status")
        if (not already_confirmed) or prior_status in (None, "FAILED", "NO_FIELDS_FOUND"):
            # Same confirmed JPEG for PDF417. Raw camera image is not a fallback.
            intake = await apply_stored_cdl_back_pdf417(
                intake, confirmed_key, tenant_slug, original_storage_key=confirmed_key,
            )
        extract_status = intake.get("license_extract_status")

    app.intake_payload = _finalize_intake_payload(app, intake)
    from app.services.domain_event_outbox import build_dl_confirm_domain_events

    both_confirmed = _dl_side_user_confirmed(intake, "CDL_FRONT") and _dl_side_user_confirmed(
        intake, "CDL_BACK"
    )
    await _enqueue_dl_domain_events(
        db, tenant_id=app.tenant_id, application_id=app.id,
        events=build_dl_confirm_domain_events(
            doc_type=doc_type, both_confirmed=both_confirmed,
            extract_status=extract_status if isinstance(extract_status, str) else None,
        ),
    )
    await db.commit()
    await db.refresh(app)

    other_side = "CDL_BACK" if doc_type == "CDL_FRONT" else "CDL_FRONT"
    other_keys = _dl_side_staging_keys(intake, other_side)
    from app.core.storage import delete_applicant_staging_blob
    for obsolete in sorted(obsolete_keys - {confirmed_key} - other_keys):
        if _storage_key_bound_to_application(
            obsolete, tenant_slug=tenant_slug,
            application_id=int(app.id), module="applicant_dl",
        ) is None:
            logger.warning("dl_confirm_skipped_unowned_staging_key application_id=%s", app.id)
            continue
        try:
            delete_applicant_staging_blob(obsolete, "applicant_dl", tenant_slug)
        except OSError:
            logger.exception(
                "dl_confirm_staging_cleanup_failed application_id=%s side=%s", app.id, doc_type
            )

    from app.services.domain_event_delivery import get_domain_event_dispatcher
    get_domain_event_dispatcher().wake(app.tenant_id)
    return app

async def _maybe_complete_dl_capture_token(
    db: AsyncSession,
    access: ApplicationAccessToken,
    intake: dict,
) -> None:
    """Set completed_at when both licence sides are PROCESSED and user-confirmed."""
    if access.completed_at is not None:
        return
    if _dl_side_user_confirmed(intake, "CDL_FRONT") and _dl_side_user_confirmed(intake, "CDL_BACK"):
        access.completed_at = _utcnow()


def _dl_capture_session_out(
    access: ApplicationAccessToken,
    intake: dict,
    *,
    message: str | None = None,
) -> DlCaptureSessionOut:
    front_status = _dl_side_status(intake, "CDL_FRONT")
    back_status = _dl_side_status(intake, "CDL_BACK")
    step = _dl_capture_phone_step(intake)
    if access.completed_at is not None:
        step = "COMPLETE"
    return DlCaptureSessionOut(
        step=step,
        front_status=front_status,
        back_status=back_status,
        front_preview_file_id=_dl_side_preview_file_id(intake, "CDL_FRONT"),
        back_preview_file_id=_dl_side_preview_file_id(intake, "CDL_BACK"),
        front_confirmed=_dl_side_user_confirmed(intake, "CDL_FRONT"),
        back_confirmed=_dl_side_user_confirmed(intake, "CDL_BACK"),
        message=message,
    )


async def _apply_applicant_dl_upload(
    *,
    db: AsyncSession,
    app: PersonApplication,
    tenant_slug: str,
    doc_type: str,
    file: UploadFile,
) -> PersonApplication:
    """Shared DL storage + OpenCV path used by invite upload and dl-capture upload."""
    intake_before = dict(app.intake_payload or {})
    old_front = _dl_side_status(intake_before, "CDL_FRONT")
    old_back = _dl_side_status(intake_before, "CDL_BACK")
    previous_side_keys = _dl_side_staging_keys(intake_before, doc_type)

    stored = await save_applicant_dl_upload(tenant_slug, app.id, file)
    intake = dict(app.intake_payload or {})
    files = dict(intake.get("files") or {})

    from app.core.storage import save_applicant_dl_processed_bytes
    from app.services.applicant_dl_preprocess import run_applicant_dl_opencv

    import asyncio

    with readable_path(stored.storage_key, "applicant_dl", tenant_slug) as image_path:
        processed = await asyncio.to_thread(run_applicant_dl_opencv, str(image_path), doc_type)

    preprocess_debug = processed.debug
    preprocess_status = "FAILED"
    ocr_storage_key: str | None = None
    files.pop(f"{doc_type}_PROCESSED", None)

    if processed.success and processed.jpeg_bytes:
        stored_processed = await save_applicant_dl_processed_bytes(
            tenant_slug,
            app.id,
            processed.jpeg_bytes,
            original_storage_key=stored.storage_key,
        )
        ocr_storage_key = stored_processed.storage_key
        preprocess_status = "PROCESSED"
        files[f"{doc_type}_PROCESSED"] = {
            "storage_key": stored_processed.storage_key,
            "file_id": stored_processed.storage_key,
            "enh_file_id": stored_processed.storage_key,
            "original_filename": stored_processed.original_filename,
            "upload_status": "READY",
            "dl_preprocess_status": preprocess_status,
        }

    files[doc_type] = {
        "storage_key": stored.storage_key,
        "file_id": stored.storage_key,
        "original_filename": stored.original_filename,
        "upload_status": "READY" if preprocess_status == "PROCESSED" else "FAILED",
        "dl_preprocess_status": preprocess_status,
        "dl_preprocess_debug": preprocess_debug,
    }
    if ocr_storage_key:
        files[doc_type]["enh_file_id"] = ocr_storage_key
    if previous_side_keys:
        # On retake, retain prior staging references until next Use This Photo.
        files[doc_type]["dl_pending_cleanup_keys"] = sorted(previous_side_keys)

    intake["files"] = files
    if pdf417_enabled_for_doc_type(doc_type):
        intake = clear_pdf417_extract_from_intake(intake)
    app.intake_payload = _finalize_intake_payload(app, intake)

    new_front = _dl_side_status(intake, "CDL_FRONT")
    new_back = _dl_side_status(intake, "CDL_BACK")
    from app.services.domain_event_outbox import (
        AGGREGATE_TYPE_PERSON_APPLICATION,
        build_dl_licence_domain_events,
        enqueue_domain_event,
    )

    for event_type, payload in build_dl_licence_domain_events(
        old_front=old_front,
        old_back=old_back,
        new_front=new_front,
        new_back=new_back,
        doc_type=doc_type,
        upload_failed=preprocess_status == "FAILED",
    ):
        await enqueue_domain_event(
            db,
            tenant_id=app.tenant_id,
            aggregate_type=AGGREGATE_TYPE_PERSON_APPLICATION,
            aggregate_id=str(app.id),
            event_type=event_type,
            payload=payload,
        )

    await db.commit()
    await db.refresh(app)

    from app.services.domain_event_delivery import get_domain_event_dispatcher

    get_domain_event_dispatcher().wake(app.tenant_id)
    return app


def _person_application_to_out(
    app: PersonApplication,
    *,
    include_review_meta: bool = False,
    document_resume_active: bool = False,
) -> ApplicantApplicationOut:
    from app.services.person_application_tax_pii import sanitize_intake_tax_for_api

    from app.services.person_application_tax_pii import application_tax_last4_for_display

    base_intake = _sanitize_intake_for_workflow(app, dict(app.intake_payload or {})) or {}
    intake = sanitize_intake_tax_for_api(base_intake) or {}
    tax_last4 = application_tax_last4_for_display(app, base_intake)
    first_name = intake_payload_scalar(intake, "first_name")
    last_name = intake_payload_scalar(intake, "last_name")
    phone = intake_payload_scalar(intake, "phone")
    email = intake_payload_scalar(intake, "email")
    address_street = intake_payload_scalar(intake, "address_street", "address_line")
    address_city = intake_payload_scalar(intake, "address_city")
    address_region = intake_payload_scalar(intake, "address_region")
    address_postal = intake_payload_scalar(intake, "address_postal")
    zip_code = intake_payload_scalar(intake, "zip_code")
    address_country = intake_payload_scalar(intake, "address_country")
    notes = intake_payload_scalar(intake, "notes")
    ap_norm, z_norm = _normalize_postal_zip_for_country(address_country, address_postal, zip_code)
    address_postal, zip_code = ap_norm, z_norm
    if (_clean_text(address_country) or "").upper() == "CA":
        zip_code = None
    # Avoid passing empty string to date field (Pydantic validation error)
    raw_expiry = intake.get("license_expiry")
    license_expiry = raw_expiry if (raw_expiry and str(raw_expiry).strip()) else None
    out = ApplicantApplicationOut(
        id=app.id,
        tenant_id=app.tenant_id,
        person_id=app.person_id,
        status=app.status,
        source=app.source,
        application_type=app.application_type or "DRIVER",
        requested_role_code=app.requested_role_code,
        reviewed_at=app.reviewed_at,
        reviewed_by_user_id=app.reviewed_by_user_id,
        approved_at=app.approved_at,
        approved_by_user_id=app.approved_by_user_id,
        onboarded_at=app.onboarded_at,
        onboarded_by_user_id=app.onboarded_by_user_id,
        setup_status=getattr(app, "setup_status", None) or "pending",
        current_workflow_lane=normalize_workflow_lane(getattr(app, "current_workflow_lane", None)),
        rejection_reason=app.rejection_reason,
        first_name=first_name,
        last_name=last_name,
        phone=phone,
        email=email,
        address_street=address_street,
        address_city=address_city,
        address_region=address_region,
        address_postal=address_postal,
        zip_code=zip_code,
        address_country=address_country,
        driver_license_number=intake.get("driver_license_number") or intake.get("license_number"),
        license_region=intake.get("license_region") or intake.get("license_state"),
        license_expiry=license_expiry,
        notes=notes,
        submitted_at=app.submitted_at,
        created_at=app.created_at,
        updated_at=app.updated_at,
        intake_payload=intake,
        tax_id_last4=tax_last4,
        tax_id_type=getattr(app, "tax_id_type", None),
        tax_id_country=getattr(app, "tax_id_country", None),
        tax_id_on_file=bool(getattr(app, "tax_id_encrypted", None)),
        document_resume_active=document_resume_active,
        role_config=role_public_config(app.application_type),
    )
    if include_review_meta:
        snap = getattr(app, "intake_submitted_snapshot", None)
        aud = getattr(app, "intake_review_audit", None)
        intake_raw = dict(app.intake_payload or {})
        return out.model_copy(
            update={
                "intake_submitted_snapshot": sanitize_intake_tax_for_api(dict(snap))
                if isinstance(snap, dict)
                else None,
                "intake_review_audit": list(aud) if isinstance(aud, list) else [],
                "rehire_person_id": _rehire_person_id(app),
                "reopened_from_rejection_at": intake_raw.get("reopened_from_rejection_at"),
            }
        )
    return out


@router.get("/applicant/application", response_model=ApplicantApplicationOut, dependencies=_APPLICANT_SUBSCRIPTION)
async def get_applicant_application(
    token: str = Query(..., description="Invite link token"),
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Get person application by invite token (no session required)."""
    app, access = await _get_application_and_access_by_token(db, tenant_id, token)
    await _maybe_backfill_application_tax_pii(db, app)
    purpose = getattr(access, "purpose", None) or TOKEN_PURPOSE_INVITE
    intake = dict(app.intake_payload or {})
    followup_done = bool(intake.get("document_followup_completed_at"))
    resume_active = (
        purpose == TOKEN_PURPOSE_DOCUMENT_RESUME
        and not followup_done
        and app.status in _POST_SUBMIT_DOC_RESUME_STATUSES
    )
    return _person_application_to_out(app, document_resume_active=resume_active)


@router.get("/applicant/application/events", dependencies=_APPLICANT_SUBSCRIPTION)
async def stream_applicant_application_events(
    token: str = Query(..., description="Invite link token"),
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
):
    """SSE: signal-only stream for invite-token application changes (DB remains authoritative)."""
    app, access = await _get_application_and_access_by_token(db, tenant_id, token)
    purpose = getattr(access, "purpose", None) or TOKEN_PURPOSE_INVITE
    if purpose != TOKEN_PURPOSE_INVITE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the main application invite link can subscribe to application events",
        )

    from app.services.domain_event_delivery import format_sse_application_changed, get_domain_event_dispatcher

    dispatcher = get_domain_event_dispatcher()
    queue: asyncio.Queue[dict[str, str]] = asyncio.Queue(maxsize=32)
    await dispatcher.registry.subscribe(tenant_id, app.id, queue)

    async def event_generator():
        try:
            yield ": connected\n\n"
            while True:
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=25.0)
                    yield format_sse_application_changed(message["event_id"], message["event_type"])
                except asyncio.TimeoutError:
                    yield ": heartbeat\n\n"
        finally:
            await dispatcher.registry.unsubscribe(tenant_id, app.id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.put("/applicant/application", response_model=ApplicantApplicationOut, dependencies=_APPLICANT_SUBSCRIPTION)
async def update_applicant_application(
    payload: ApplicantApplicationUpdate,
    token: str = Query(..., description="Invite link token"),
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Update and optionally submit person application by invite token (no session required)."""
    app = await _get_application_by_token(db, tenant_id, token)
    if app.status != ApplicationOnboardingStatus.DRAFT.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Application already submitted",
        )
    data = payload.model_dump(exclude={"submit"})
    submit = payload.submit
    intake = _merge_applicant_common_into_intake(dict(app.intake_payload or {}), data)
    if _uses_full_application(app):
        if data.get("driver_license_number") is not None:
            intake["driver_license_number"] = data["driver_license_number"]
        if data.get("license_region") is not None:
            intake["license_region"] = data["license_region"]
        if data.get("license_expiry") is not None:
            intake["license_expiry"] = data["license_expiry"].isoformat()  # JSONB: a date object is a 500
    if data.get("zip_code") is not None:
        intake["zip_code"] = data["zip_code"]
    await _guard_applicant_intake_email(db, app, intake)
    app.intake_payload = _finalize_intake_payload(app, intake)
    if submit:
        _require_email_to_submit(app)
        from app.services.person_application_tax_pii import (
            assert_application_has_stored_tax_for_submit,
            freeze_intake_submitted_snapshot,
        )

        try:
            assert_application_has_stored_tax_for_submit(app)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        app.status = ApplicationOnboardingStatus.SUBMITTED.value
        app.submitted_at = _utcnow()
        set_submitted_lane_on_applicant_submit(app)
        freeze_intake_submitted_snapshot(app)
        await _revoke_active_access_tokens_for_application(
            db, tenant_id, int(app.id), purpose=TOKEN_PURPOSE_INVITE
        )
    await db.commit()
    await db.refresh(app)
    return _person_application_to_out(app)


@router.post("/applicant/application/intake", response_model=ApplicantApplicationOut, dependencies=_APPLICANT_SUBSCRIPTION)
async def save_applicant_intake(
    payload: ApplicantIntakeRequest,
    token: str = Query(..., description="Invite link token"),
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Save or submit applicant intake payload by invite token (no session required)."""
    app, access = await _get_application_and_access_by_token(db, tenant_id, token)
    purpose = getattr(access, "purpose", None) or TOKEN_PURPOSE_INVITE
    incoming = dict(payload.intake_payload or {})

    if app.status == ApplicationOnboardingStatus.APPROVED.value:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=APPLICATION_LOCKED_DETAIL)

    if app.status == ApplicationOnboardingStatus.DRAFT.value:
        merged = _merge_applicant_intake_payload(app.intake_payload, incoming)
        await _guard_applicant_intake_email(db, app, merged)
        app.intake_payload = _finalize_intake_payload(app, merged)
        if payload.submit:
            _require_email_to_submit(app)
            from app.services.person_application_tax_pii import (
                assert_application_has_stored_tax_for_submit,
                freeze_intake_submitted_snapshot,
            )

            try:
                assert_application_has_stored_tax_for_submit(app)
            except ValueError as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
            app.status = ApplicationOnboardingStatus.SUBMITTED.value
            app.submitted_at = _utcnow()
            set_submitted_lane_on_applicant_submit(app)
            freeze_intake_submitted_snapshot(app)
            await _revoke_active_access_tokens_for_application(
                db, tenant_id, int(app.id), purpose=TOKEN_PURPOSE_INVITE
            )
    elif (
        app.status in _POST_SUBMIT_DOC_RESUME_STATUSES
        and purpose == TOKEN_PURPOSE_DOCUMENT_RESUME
        and _uses_full_application(app)
    ):
        merged = dict(app.intake_payload or {})
        for k in ("agree_info_accurate", "agree_background_check", "agree_dot_compliance", "onboarding_step"):
            if k in incoming:
                merged[k] = incoming[k]
        if payload.submit:
            if not (
                bool(merged.get("agree_info_accurate"))
                and bool(merged.get("agree_background_check"))
                and bool(merged.get("agree_dot_compliance"))
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="All agreements must be confirmed before resubmitting.",
                )
            merged["document_followup_completed_at"] = _utcnow().isoformat()
            app.submitted_at = _utcnow()
        app.intake_payload = _finalize_intake_payload(app, merged)
    else:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This application cannot be edited with this link. If you were asked to upload documents, use the latest link from that email.",
        )

    await db.commit()
    await db.refresh(app)
    intake_after = dict(app.intake_payload or {})
    followup_done = bool(intake_after.get("document_followup_completed_at"))
    resume_active = (
        purpose == TOKEN_PURPOSE_DOCUMENT_RESUME
        and not followup_done
        and app.status in _POST_SUBMIT_DOC_RESUME_STATUSES
    )
    return _person_application_to_out(app, document_resume_active=resume_active)


@router.post("/applicant/application/reset", response_model=ApplicantApplicationOut, dependencies=_APPLICANT_SUBSCRIPTION)
async def reset_applicant_application(
    token: str = Query(..., description="Invite link token"),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Clear saved draft onboarding data for the current invite token."""
    app = await _get_application_by_token(db, tenant_id, token)
    if app.status != ApplicationOnboardingStatus.DRAFT.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Application already submitted",
        )

    preserved_intake = {}
    for key in ("step", "form_country_default", "form_region_default"):
        value = (app.intake_payload or {}).get(key)
        if value not in (None, ""):
            preserved_intake[key] = value
    if "step" not in preserved_intake:
        preserved_intake["step"] = "dl_upload" if _uses_full_application(app) else "common"

    from app.services.person_application_tax_pii import wipe_application_tax_secrets

    wipe_application_tax_secrets(app, keep_last4_in_intake=False)
    app.intake_payload = _sanitize_intake_for_workflow(app, preserved_intake) or {}
    app.intake_submitted_snapshot = None

    await db.commit()
    await db.refresh(app)

    # Files go only after their references are cleared. A failed purge leaves unreferenced files
    # under this application's own prefixes; the next reset of the still-DRAFT draft removes them.
    from app.core.storage import purge_applicant_dl_application

    for module in ("applicant_dl", "applicant_docs"):
        try:
            purge_applicant_dl_application(tenant_slug, int(app.id), module)
        except Exception:
            logger.exception(
                "applicant_reset_purge_failed tenant_id=%s application_id=%s module=%s",
                tenant_id,
                app.id,
                module,
            )
    return _person_application_to_out(app)


@router.post("/applicant/application/dl-upload", response_model=ApplicantApplicationOut, dependencies=_APPLICANT_SUBSCRIPTION)
async def upload_applicant_dl(
    token: str = Query(..., description="Invite link token"),
    doc_type: str = Form(..., description="CDL_FRONT or CDL_BACK"),
    file: UploadFile = File(...),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Upload driver license front or back for applicant (token auth). Stores file and updates intake_payload.files."""
    text_normalize.system_write(db)
    if doc_type not in ("CDL_FRONT", "CDL_BACK"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="doc_type must be CDL_FRONT or CDL_BACK")
    app = await _get_application_by_token(db, tenant_id, token)
    _require_driver_workflow(app)
    if app.status != ApplicationOnboardingStatus.DRAFT.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Application already submitted",
        )
    app = await _apply_applicant_dl_upload(
        db=db,
        app=app,
        tenant_slug=tenant_slug,
        doc_type=doc_type,
        file=file,
    )
    return _person_application_to_out(app)


@router.post(
    "/applicant/application/dl-confirm",
    response_model=ApplicantApplicationOut,
    dependencies=_APPLICANT_SUBSCRIPTION,
)
async def confirm_applicant_dl(
    token: str = Query(..., description="Invite link token"),
    doc_type: str = Form(..., description="CDL_FRONT or CDL_BACK"),
    rotate_cw_deg: int = Form(0, description="Manual clockwise rotation of the processed crop (0/90/180/270)"),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Applicant accepts the processed preview (Use This Photo). PDF417 runs on confirmed CDL_BACK."""
    if doc_type not in ("CDL_FRONT", "CDL_BACK"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="doc_type must be CDL_FRONT or CDL_BACK")
    rotate_cw_deg = _parse_manual_rotate_cw(rotate_cw_deg)
    app = await _get_application_by_token(db, tenant_id, token)
    _require_driver_workflow(app)
    if app.status != ApplicationOnboardingStatus.DRAFT.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Application already submitted",
        )
    app = await _confirm_applicant_dl_side(
        db=db,
        app=app,
        tenant_slug=tenant_slug,
        doc_type=doc_type,
        rotate_cw_deg=rotate_cw_deg,
    )
    return _person_application_to_out(app)


@router.get(
    "/applicant/dl-capture/{token}",
    response_model=DlCaptureSessionOut,
    dependencies=_APPLICANT_SUBSCRIPTION,
)
async def get_dl_capture_session(
    token: str,
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Resume DL capture: phone step is PROCESSED + user-confirmed, not OpenCV alone."""
    app, access = await _get_application_and_access_by_token(
        db,
        tenant_id,
        token,
        purpose=TOKEN_PURPOSE_DL_CAPTURE,
        detail=_DL_CAPTURE_INVALID,
    )
    _require_driver_workflow(app)
    intake = dict(app.intake_payload or {})
    before_completed = access.completed_at
    await _maybe_complete_dl_capture_token(db, access, intake)
    if access.completed_at is not None and before_completed is None:
        await db.commit()
        await db.refresh(access)
    return _dl_capture_session_out(access, intake)


@router.post(
    "/applicant/dl-capture/{token}/upload",
    response_model=DlCaptureSessionOut,
    dependencies=_APPLICANT_SUBSCRIPTION,
)
async def upload_dl_capture_side(
    token: str,
    doc_type: str = Form(..., description="CDL_FRONT or CDL_BACK"),
    file: UploadFile = File(...),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Upload one DL side via capture token; same OpenCV path as applicant dl-upload."""
    if doc_type not in ("CDL_FRONT", "CDL_BACK"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="doc_type must be CDL_FRONT or CDL_BACK")

    app, access = await _get_application_and_access_by_token(
        db,
        tenant_id,
        token,
        purpose=TOKEN_PURPOSE_DL_CAPTURE,
        detail=_DL_CAPTURE_INVALID,
    )
    _require_driver_workflow(app)

    if access.completed_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Driver licence capture is already complete",
        )
    if app.status != ApplicationOnboardingStatus.DRAFT.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Application already submitted",
        )

    intake_before = dict(app.intake_payload or {})
    step = _dl_capture_phone_step(intake_before)
    if step == "COMPLETE":
        await _maybe_complete_dl_capture_token(db, access, intake_before)
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Driver licence capture is already complete",
        )
    expected = "CDL_FRONT" if step == "FRONT" else "CDL_BACK"
    if doc_type != expected:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Expected {expected} for current capture step",
        )

    app = await _apply_applicant_dl_upload(
        db=db,
        app=app,
        tenant_slug=tenant_slug,
        doc_type=doc_type,
        file=file,
    )
    intake = dict(app.intake_payload or {})
    # Re-load access after commit (session may expire identity); refresh by id.
    access = await db.get(ApplicationAccessToken, access.id)
    assert access is not None
    await _maybe_complete_dl_capture_token(db, access, intake)
    await db.commit()
    await db.refresh(access)
    await db.refresh(app)

    side_status = _dl_side_status(intake, doc_type)
    message = None
    if side_status == "FAILED":
        message = "We couldn't clearly detect all four edges."
    return _dl_capture_session_out(access, intake, message=message)


@router.post(
    "/applicant/dl-capture/{token}/confirm",
    response_model=DlCaptureSessionOut,
    dependencies=_APPLICANT_SUBSCRIPTION,
)
async def confirm_dl_capture_side(
    token: str,
    doc_type: str = Form(..., description="CDL_FRONT or CDL_BACK"),
    rotate_cw_deg: int = Form(0, description="Manual clockwise rotation of the processed crop (0/90/180/270)"),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Applicant accepts the processed preview (Use This Photo). PDF417 runs on confirmed CDL_BACK."""
    if doc_type not in ("CDL_FRONT", "CDL_BACK"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="doc_type must be CDL_FRONT or CDL_BACK")

    app, access = await _get_application_and_access_by_token(
        db,
        tenant_id,
        token,
        purpose=TOKEN_PURPOSE_DL_CAPTURE,
        detail=_DL_CAPTURE_INVALID,
    )
    _require_driver_workflow(app)

    intake = dict(app.intake_payload or {})
    if access.completed_at is not None:
        return _dl_capture_session_out(access, intake, message=_pdf417_confirm_message(intake))

    if app.status != ApplicationOnboardingStatus.DRAFT.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Application already submitted",
        )

    step = _dl_capture_phone_step(intake)
    if step == "COMPLETE":
        await _maybe_complete_dl_capture_token(db, access, intake)
        await db.commit()
        await db.refresh(access)
        return _dl_capture_session_out(access, intake, message=_pdf417_confirm_message(intake))

    expected = "CDL_FRONT" if step == "FRONT" else "CDL_BACK"
    if doc_type != expected:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Expected {expected} for current capture step",
        )

    rotate_cw_deg = _parse_manual_rotate_cw(rotate_cw_deg)
    app = await _confirm_applicant_dl_side(
        db=db,
        app=app,
        tenant_slug=tenant_slug,
        doc_type=doc_type,
        rotate_cw_deg=rotate_cw_deg,
    )
    intake = dict(app.intake_payload or {})
    access = await db.get(ApplicationAccessToken, access.id)
    assert access is not None
    await _maybe_complete_dl_capture_token(db, access, intake)
    await db.commit()
    await db.refresh(access)
    await db.refresh(app)
    intake = dict(app.intake_payload or {})
    return _dl_capture_session_out(access, intake, message=_pdf417_confirm_message(intake))


@router.get("/applicant/dl-capture/{token}/file", dependencies=_APPLICANT_SUBSCRIPTION)
async def get_dl_capture_file(
    token: str,
    file_id: str = Query(..., description="Storage key / file id"),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Serve a DL file for the capture session (original or processed)."""
    app, _access = await _get_application_and_access_by_token(
        db,
        tenant_id,
        token,
        purpose=TOKEN_PURPOSE_DL_CAPTURE,
        detail=_DL_CAPTURE_INVALID,
    )
    if not _uses_full_application(app):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    response = await _serve_application_intake_file(
        app.intake_payload,
        file_id,
        db=db,
        tenant_id=tenant_id,
        tenant_slug=tenant_slug,
        application_id=app.id,
        include_documents=False,
    )
    if response is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    return response


async def _issue_dl_capture_link_for_application(
    db: AsyncSession,
    tenant_id: int,
    application_id: int,
    request: Request,
) -> DlCaptureLinkResponse:
    """Issue hash-only dl_capture token; revokes prior active dl_capture tokens for this application only."""
    await _revoke_active_access_tokens_for_application(
        db,
        tenant_id,
        application_id,
        purpose=TOKEN_PURPOSE_DL_CAPTURE,
    )
    raw = secrets.token_urlsafe(32)
    th = _token_sha256_hex(raw)
    now = _utcnow()
    expires_at = now + DL_CAPTURE_TOKEN_TTL
    db.add(
        ApplicationAccessToken(
            tenant_id=tenant_id,
            application_id=application_id,
            token=None,
            token_hash=th,
            expires_at=expires_at,
            revoked_at=None,
            completed_at=None,
            purpose=TOKEN_PURPOSE_DL_CAPTURE,
        )
    )
    await db.commit()

    base = _public_request_base_url(request)
    link = f"{base}/dl-capture/{raw}"
    return DlCaptureLinkResponse(
        application_id=application_id,
        token=raw,
        link=link,
        expires_at=expires_at,
        emailed=False,
        email_error=None,
    )


@router.post(
    "/applications/{application_id}/dl-capture-link",
    response_model=DlCaptureLinkResponse,
)
async def issue_dl_capture_link(
    application_id: int,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Admin: issue a resumable DL capture link (hash-only; revokes prior dl_capture tokens only)."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_or_404(db, tenant_id, application_id)
    _require_driver_workflow(app)
    return await _issue_dl_capture_link_for_application(db, tenant_id, application_id, request)


@router.post(
    "/applicant/application/dl-capture-link",
    response_model=DlCaptureLinkResponse,
    dependencies=_APPLICANT_SUBSCRIPTION,
)
async def issue_applicant_dl_capture_link(
    request: Request,
    token: str = Query(..., description="Invite link token"),
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Applicant: issue restricted phone DL capture link for the authenticated draft application."""
    app = await _require_applicant_may_issue_dl_capture(db, tenant_id, token)
    return await _issue_dl_capture_link_for_application(db, tenant_id, app.id, request)


def _applicant_email_for_capture(app: PersonApplication) -> str | None:
    intake = workflow_intake_dict(app)
    raw = (_clean_text(intake_payload_scalar(intake, "email")) or "").strip()
    return raw or None


async def _require_applicant_may_issue_dl_capture(
    db: AsyncSession,
    tenant_id: int,
    token: str,
) -> PersonApplication:
    app, access = await _get_application_and_access_by_token(db, tenant_id, token)
    purpose = getattr(access, "purpose", None) or TOKEN_PURPOSE_INVITE
    if purpose != TOKEN_PURPOSE_INVITE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the main application invite link can request a phone capture link",
        )
    if app.status != ApplicationOnboardingStatus.DRAFT.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Phone capture links are only available while the application is in draft",
        )
    _require_driver_workflow(app)
    return app


@router.post(
    "/applicant/application/dl-capture-link/email",
    response_model=DlCaptureLinkResponse,
    dependencies=_APPLICANT_SUBSCRIPTION,
)
async def email_applicant_dl_capture_link(
    request: Request,
    token: str = Query(..., description="Invite link token"),
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Issue one active restricted capture token and email it to the applicant address in intake_payload."""
    app = await _require_applicant_may_issue_dl_capture(db, tenant_id, token)
    applicant_email = _applicant_email_for_capture(app)
    if not applicant_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=_NO_APPLICANT_EMAIL,
        )

    issued = await _issue_dl_capture_link_for_application(db, tenant_id, app.id, request)
    emailed = False
    email_error: str | None = None
    try:
        await send_dl_capture_link_email(to=applicant_email, capture_link=issued.link)
        emailed = True
    except Exception:
        logger.exception(
            "dl_capture_email_failed application_id=%s tenant_id=%s",
            app.id,
            tenant_id,
        )
        email_error = "Could not send the capture link email. Try QR or copy link."

    return DlCaptureLinkResponse(
        application_id=issued.application_id,
        token=issued.token,
        link=issued.link,
        expires_at=issued.expires_at,
        emailed=emailed,
        email_error=email_error,
    )


@router.get("/applicant/application/file", dependencies=_APPLICANT_SUBSCRIPTION)
async def get_applicant_application_file(
    token: str = Query(..., description="Invite link token"),
    file_id: str = Query(..., description="Storage key / file id"),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Serve an uploaded applicant file (DL image or step-4 document) by token and file_id."""
    app, access = await _get_application_and_access_by_token(db, tenant_id, token)
    if not _uses_full_application(app):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found for this application")
    purpose = getattr(access, "purpose", None) or TOKEN_PURPOSE_INVITE
    if purpose not in (TOKEN_PURPOSE_INVITE, TOKEN_PURPOSE_DOCUMENT_RESUME):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found for this application")
    response = await _serve_application_intake_file(
        app.intake_payload,
        file_id,
        db=db,
        tenant_id=tenant_id,
        tenant_slug=tenant_slug,
        application_id=app.id,
        include_documents=True,
    )
    if response is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found for this application")
    return response


# Admin-side slots: every slot any role's config can have (applicants are limited to their own role's slots, see
# ``allowed_document_slots``). DRIVER's eight slots are unchanged.
_ALLOWED_DOC_TYPES = frozenset({
    "dot_medical", "mvr", "drug_test", "psp_report",
    "ss_card", "employment_verification", "certificates", "void_cheque",
    "resume", *PHOTO_ID_DOC_SLOTS,
})


def _merge_document_slot_after_upload(
    existing: dict | None,
    *,
    storage_key: str,
    original_filename: str,
    uploaded_by: str,
    uploaded_by_member_id: int | None = None,
) -> dict:
    base = dict(existing) if isinstance(existing, dict) else {}
    base.update(
        {
            "storage_key": storage_key,
            "file_id": storage_key,
            "original_filename": original_filename,
            "uploaded_at": _utcnow().isoformat(),
            "uploaded_by": uploaded_by,
            "workflow_status": "uploaded",
        }
    )
    if uploaded_by_member_id is not None:
        base["uploaded_by_member_id"] = uploaded_by_member_id
    else:
        base.pop("uploaded_by_member_id", None)
    base.pop("accepted_at", None)
    base.pop("accepted_by_member_id", None)
    return base


@router.post("/applicant/application/document-upload", response_model=ApplicantApplicationOut, dependencies=_APPLICANT_SUBSCRIPTION)
async def upload_applicant_document(
    token: str = Query(..., description="Invite link token"),
    doc_type: str = Form(..., description="Document type key (e.g. dot_medical, mvr)"),
    file: UploadFile = File(...),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Upload a step-4 document (DOT medical, MVR, etc.) for applicant. Persists to storage and intake_payload.documents."""
    app, access = await _get_application_and_access_by_token(db, tenant_id, token)
    allowed_types = set(allowed_document_slots(_application_workflow_type(app)))  # the role config's slots
    if _application_workflow_type(app) == "OWNER_OPERATOR":
        allowed_types |= set(APPLICANT_EQUIPMENT_DOC_SLOTS)  # controlled equipment document slots (optional)
    if doc_type not in allowed_types:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"doc_type must be one of {sorted(allowed_types)}")
    _require_driver_workflow(app)
    if app.status == ApplicationOnboardingStatus.APPROVED.value:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=APPLICATION_LOCKED_DETAIL)
    purpose = getattr(access, "purpose", None) or TOKEN_PURPOSE_INVITE
    if purpose not in (TOKEN_PURPOSE_INVITE, TOKEN_PURPOSE_DOCUMENT_RESUME):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid or expired invite link")
    allowed = app.status == ApplicationOnboardingStatus.DRAFT.value or (
        app.status in _POST_SUBMIT_DOC_RESUME_STATUSES and purpose == TOKEN_PURPOSE_DOCUMENT_RESUME
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Application already submitted",
        )
    stored = await save_applicant_doc_upload(tenant_slug, app.id, file)
    intake = dict(app.intake_payload or {})
    documents = dict(intake.get("documents") or {})
    documents[doc_type] = _merge_document_slot_after_upload(
        documents.get(doc_type),
        storage_key=stored.storage_key,
        original_filename=stored.original_filename,
        uploaded_by="applicant",
    )
    intake["documents"] = documents
    app.intake_payload = _finalize_intake_payload(app, intake)
    await db.commit()
    await db.refresh(app)
    intake_after = dict(app.intake_payload or {})
    followup_done = bool(intake_after.get("document_followup_completed_at"))
    resume_active = (
        purpose == TOKEN_PURPOSE_DOCUMENT_RESUME
        and not followup_done
        and app.status in _POST_SUBMIT_DOC_RESUME_STATUSES
    )
    return _person_application_to_out(app, document_resume_active=resume_active)


_OO_REGISTRATION_READ_PER_APPLICATION = SlidingWindowLimiter(max_requests=6, window_seconds=3600)


@router.post("/applicant/application/registration-read", dependencies=_APPLICANT_SUBSCRIPTION)
async def applicant_registration_read(
    token: str = Query(..., description="Invite link token"),
    kind: Literal["truck", "trailer"] = Form(...),
    file: UploadFile = File(...),
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Owner-Operator applicant: read a registration with the Asset AI reader. Suggestions only; nothing is saved
    and no Fleet record is touched. Scoped by the invite token, limited per application and per company."""
    from app.services import fleet_registration_http

    app, access = await _get_application_and_access_by_token(db, tenant_id, token)
    if _application_workflow_type(app) != "OWNER_OPERATOR":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Registration reading is only for owner-operator applications.")
    purpose = getattr(access, "purpose", None) or TOKEN_PURPOSE_INVITE
    if purpose != TOKEN_PURPOSE_INVITE or app.status != ApplicationOnboardingStatus.DRAFT.value:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This application can no longer be edited.")
    if not _OO_REGISTRATION_READ_PER_APPLICATION.allow(f"oo_registration_read:{tenant_id}:{app.id}"):
        raise HTTPException(status_code=429, detail="Too many registration uploads for this application. Please enter the details by hand.")
    return await fleet_registration_http.registration_read(file, tenant_id, kind)


def _file_meta_matches(meta: dict, file_id: str) -> bool:
    if not isinstance(meta, dict):
        return False
    return file_id in {
        meta.get("storage_key"),
        meta.get("file_id"),
        meta.get("enh_file_id"),
    }


def _resolve_applicant_dl_serve_key(meta: dict, file_id: str) -> str | None:
    """Return storage key to serve. When preprocess succeeded, always serve processed JPEG."""
    if not _file_meta_matches(meta, file_id):
        return None
    if meta.get("dl_preprocess_status") == "PROCESSED" and meta.get("enh_file_id"):
        return str(meta["enh_file_id"])
    return str(meta.get("storage_key") or meta.get("file_id") or file_id)


# Historical applicant uploads stored ``uuid.uuid4().hex`` plus an extension, with no
# tenant or application id in the key. A flat name is not owned by that shape alone.
_LEGACY_APPLICANT_FLAT_KEY = re.compile(r"^[0-9a-f]{32}\.[A-Za-z0-9]{1,8}$")


def _storage_key_bound_to_application(
    storage_key: object,
    *,
    tenant_slug: str,
    application_id: int,
    module: str,
) -> str | None:
    """Return a canonical key bound to this tenant application.

    The key must be ``{tenant_slug}/{module}/application/{application_id}/{filename}``.
    A flat filename is not owned by its shape. Another application, another tenant,
    or a path escape is refused.
    """
    if not isinstance(storage_key, str):
        return None
    key = storage_key.strip()
    if not key or "\x00" in key or "\\" in key or ":" in key or key.startswith("/"):
        return None
    parts = key.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return None
    if len(parts) != 5:
        return None
    if parts[:4] != [tenant_slug, module, "application", str(application_id)]:
        return None
    return key


async def _legacy_flat_key_sole_application(
    db: AsyncSession,
    *,
    tenant_id: int,
    application_id: int,
    storage_key: str,
    section: str,
) -> bool:
    """True when this application is the only intake record of a historical flat key.

    The lookup is limited to ``files`` or ``documents`` on this tenant. A shared name,
    a missing row, or a name that is not a historical UUID filename is not owned.
    """
    if section not in ("files", "documents"):
        return False
    if _LEGACY_APPLICANT_FLAT_KEY.fullmatch(storage_key) is None:
        return False
    result = await db.execute(
        text(
            """
            SELECT DISTINCT pa.id
            FROM person_applications pa
            CROSS JOIN LATERAL jsonb_each(
                CASE
                    WHEN jsonb_typeof(pa.intake_payload -> :section) = 'object'
                    THEN pa.intake_payload -> :section
                    ELSE '{}'::jsonb
                END
            ) AS slot(slot_key, meta)
            WHERE pa.tenant_id = :tenant_id
              AND (
                    meta->>'storage_key' = :storage_key
                 OR meta->>'file_id' = :storage_key
                 OR meta->>'enh_file_id' = :storage_key
              )
            """
        ),
        {
            "section": section,
            "tenant_id": tenant_id,
            "storage_key": storage_key,
        },
    )
    return {row[0] for row in result.all()} == {application_id}


async def _authorize_intake_storage_key(
    storage_key: object,
    *,
    db: AsyncSession,
    tenant_id: int,
    tenant_slug: str,
    application_id: int,
    module: str,
    section: str,
) -> str | None:
    structural = _storage_key_bound_to_application(
        storage_key,
        tenant_slug=tenant_slug,
        application_id=application_id,
        module=module,
    )
    if structural is not None:
        return structural
    if not isinstance(storage_key, str):
        return None
    key = storage_key.strip()
    if not await _legacy_flat_key_sole_application(
        db,
        tenant_id=tenant_id,
        application_id=application_id,
        storage_key=key,
        section=section,
    ):
        return None
    return key


def _download_filename(meta: dict) -> str | None:
    filename = meta.get("original_filename")
    if isinstance(filename, str) and filename.strip():
        return filename
    return None


async def _serve_application_intake_file(
    intake: dict | None,
    file_id: str,
    *,
    db: AsyncSession,
    tenant_id: int,
    tenant_slug: str,
    application_id: int,
    include_documents: bool,
):
    """Serve one intake file only when the key is recorded here and bound to this application."""
    data = intake or {}
    files = data.get("files") or {}
    if isinstance(files, dict):
        for meta in files.values():
            if not isinstance(meta, dict):
                continue
            owned = await _authorize_intake_storage_key(
                _resolve_applicant_dl_serve_key(meta, file_id),
                db=db,
                tenant_id=tenant_id,
                tenant_slug=tenant_slug,
                application_id=application_id,
                module="applicant_dl",
                section="files",
            )
            if owned:
                return serve_file(owned, "applicant_dl", tenant_slug, _download_filename(meta))
    if not include_documents:
        return None
    documents = data.get("documents") or {}
    if isinstance(documents, dict):
        for meta in documents.values():
            if not isinstance(meta, dict) or not _file_meta_matches(meta, file_id):
                continue
            owned = await _authorize_intake_storage_key(
                meta.get("storage_key") or file_id,
                db=db,
                tenant_id=tenant_id,
                tenant_slug=tenant_slug,
                application_id=application_id,
                module="applicant_docs",
                section="documents",
            )
            if owned:
                return serve_file(owned, "applicant_docs", tenant_slug, _download_filename(meta))
    return None


@router.get("/applications", response_model=list[PersonApplicationListItem])
async def list_person_applications(
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
    status: str | None = None,
    lane: str | None = None,
    include_complete: bool = False,
    limit: int = 50,
    offset: int = 0,
):
    """List person applications (invite-link submissions) for admin review.

    ``lane=hr_payroll&status=SUBMITTED`` is People -> New hire (screened, waiting for HR). ``include_complete`` adds
    finished applications, the Onboarding history."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    await reconcile_person_application_lanes_for_tenant_ui_mode(db, platform_db, tenant_id)
    await db.commit()
    stmt = select(PersonApplication).where(PersonApplication.tenant_id == tenant_id)
    # Post-submit queue only; unsubmitted invites stay in tenant DB but off this list.
    stmt = stmt.where(PersonApplication.status != ApplicationOnboardingStatus.DRAFT.value)
    if not include_complete:
        stmt = stmt.where(PersonApplication.current_workflow_lane != WORKFLOW_LANE_COMPLETE)
    if lane:
        stmt = stmt.where(PersonApplication.current_workflow_lane == normalize_workflow_lane(lane))
    if status:
        stmt = stmt.where(PersonApplication.status == status)
    stmt = stmt.order_by(PersonApplication.created_at.desc()).offset(offset).limit(limit)
    result = await db.execute(stmt)
    apps = list(result.scalars().all())
    person_ids = [int(a.person_id) for a in apps if a.person_id is not None]
    people_by_id: dict[int, Person] = {}
    if person_ids:
        rows = list(
            (
                await db.scalars(
                    select(Person).where(
                        Person.tenant_id == tenant_id,
                        Person.id.in_(person_ids),
                    )
                )
            ).all()
        )
        people_by_id = {int(p.id): p for p in rows}

    from app.services.people_directory.approval import person_application_admin_list_contact

    items: list[PersonApplicationListItem] = []
    for app in apps:
        person = people_by_id.get(int(app.person_id)) if app.person_id is not None else None
        contact = person_application_admin_list_contact(app, person)
        items.append(
            PersonApplicationListItem(
                id=app.id,
                tenant_id=app.tenant_id,
                status=app.status,
                setup_status=getattr(app, "setup_status", None) or "pending",
                current_workflow_lane=normalize_workflow_lane(getattr(app, "current_workflow_lane", None)),
                application_type=app.application_type or "DRIVER",
                requested_role_code=app.requested_role_code,
                person_id=int(app.person_id) if app.person_id is not None else None,
                first_name=contact["first_name"],
                last_name=contact["last_name"],
                email=contact["email"],
                phone=contact["phone"],
                submitted_at=app.submitted_at,
                source=app.source,
                created_at=app.created_at,
                reviewed_at=getattr(app, "reviewed_at", None),
                rehire_person_id=_rehire_person_id(app),
            )
        )
    return items


@router.post(
    "/applications/{application_id}/mark-admin-review-engaged",
    response_model=ApplicantApplicationOut,
)
async def mark_admin_review_engaged(
    application_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Record that an admin opened the review UI while SUBMITTED (idempotent).

    Primary trigger for moving ``current_workflow_lane`` from **submitted** → **processing**:
    sets ``reviewed_at`` / ``reviewed_by_user_id`` when still SUBMITTED and not yet set, then aligns lane.
    """
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_for_update_or_404(db, tenant_id, application_id)
    if app.status == ApplicationOnboardingStatus.SUBMITTED.value and app.reviewed_at is None:
        now = _utcnow()
        app.reviewed_at = now
        app.reviewed_by_user_id = current_user.member_id
    ensure_processing_lane_if_submitted_admin_engaged(app)
    await db.commit()
    await db.refresh(app)
    return _person_application_to_out(app, include_review_meta=True)


@router.get("/applications/{application_id}", response_model=ApplicantApplicationOut)
async def get_person_application_admin(
    application_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Get one canonical person application (invite-link) for admin review."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_or_404(db, tenant_id, application_id)
    await _maybe_backfill_application_tax_pii(db, app)
    return _person_application_to_out(app, include_review_meta=True)


def _date_to_intake(v: date | None) -> str | None:
    if v is None:
        return None
    return v.isoformat()


def _apply_person_application_review_patch(
    app: PersonApplication,
    payload: PersonApplicationReviewPatch,
    *,
    actor_member_id: int,
) -> list[str]:
    """Mutates app (columns + intake). Returns list of patch keys applied. Raises HTTPException if invalid."""
    patch = payload.model_dump(exclude_unset=True)
    if not patch:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")
    if getattr(app, "intake_submitted_snapshot", None) is None:
        app.intake_submitted_snapshot = copy.deepcopy(app.intake_payload or {})

    intake = dict(app.intake_payload or {})
    changed: list[str] = []

    def mark(key: str) -> None:
        if key not in changed:
            changed.append(key)

    # Contact/address SoT is intake_payload only (see PersonApplication model).
    intake_contact_keys = (
        "first_name",
        "last_name",
        "phone",
        "email",
        "address_street",
        "address_city",
        "address_region",
        "address_postal",
        "zip_code",
        "address_country",
        "notes",
    )
    for pk in intake_contact_keys:
        if pk not in patch:
            continue
        raw = patch[pk]
        if pk == "email":
            val = _clean_text(str(raw)) if raw is not None else None
        else:
            val = _clean_text(raw)
        if val:
            intake[pk] = val
        else:
            intake.pop(pk, None)
        mark(pk)

    if _uses_full_application(app):
        if "driver_license_number" in patch:
            v = _clean_text(patch["driver_license_number"])
            if v:
                intake["driver_license_number"] = v
            else:
                intake.pop("driver_license_number", None)
            mark("driver_license_number")
        if "license_region" in patch:
            v = _clean_text(patch["license_region"])
            if v:
                intake["license_region"] = v
                intake["license_state"] = v
            else:
                intake.pop("license_region", None)
                intake.pop("license_state", None)
            mark("license_region")
        if "license_expiry" in patch:
            intake["license_expiry"] = _date_to_intake(patch["license_expiry"])
            mark("license_expiry")
        if "license_issuing_country" in patch:
            v = _clean_text(patch["license_issuing_country"])
            if v:
                intake["license_issuing_country"] = v.upper()
            else:
                intake.pop("license_issuing_country", None)
            mark("license_issuing_country")

        for ik in ("middle_name", "cdl_class", "endorsements", "restrictions", "conditions"):
            if ik not in patch:
                continue
            v = _clean_text(patch[ik])
            if v:
                intake[ik] = v
            else:
                intake.pop(ik, None)
            mark(ik)
        if "date_of_birth" in patch:
            intake["date_of_birth"] = _date_to_intake(patch["date_of_birth"])
            mark("date_of_birth")
        if "license_issue_date" in patch:
            intake["license_issue_date"] = _date_to_intake(patch["license_issue_date"])
            mark("license_issue_date")

    mi = dict(intake)
    ap = _clean_text(mi.get("address_postal"))
    zc = _clean_text(mi.get("zip_code"))
    co = _clean_text(mi.get("address_country"))
    ap2, zc2 = _normalize_postal_zip_for_country(co, ap, zc)
    mi["address_postal"] = ap2
    mi["zip_code"] = zc2
    if (co or "").upper() == "CA":
        mi.pop("zip_code", None)
    app.intake_payload = _finalize_intake_payload(app, mi)

    if not changed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No applicable fields to update for this workflow")

    # Validate still promotable
    _person_application_canonical_data(app)

    audit = getattr(app, "intake_review_audit", None)
    if not isinstance(audit, list):
        audit = []
    audit = list(audit)
    audit.append(
        {
            "at": _utcnow().isoformat(),
            "by_user_id": actor_member_id,
            "changed_keys": changed,
        }
    )
    app.intake_review_audit = audit[-40:]
    return changed


@router.patch("/applications/{application_id}/review-fields", response_model=ApplicantApplicationOut)
async def patch_person_application_review_fields(
    application_id: int,
    payload: PersonApplicationReviewPatch,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    """Admin: correct structured applicant fields during review. Preserves original submission snapshot + audit trail."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_for_update_or_404(db, tenant_id, application_id)
    _require_submitted_for_intake_mutation(app)
    _apply_person_application_review_patch(app, payload, actor_member_id=current_user.member_id)
    await _guard_applicant_intake_email(db, app, workflow_intake_dict(app))
    ensure_processing_lane_if_submitted_admin_engaged(app)
    await db.commit()
    await db.refresh(app)
    return _person_application_to_out(app, include_review_meta=True)


async def _revoke_active_access_tokens_for_application(
    db: AsyncSession,
    tenant_id: int,
    application_id: int,
    *,
    purpose: str | None = None,
) -> None:
    """Revoke active tokens for an application. When purpose is set, only that purpose is revoked."""
    now = _utcnow()
    clauses = [
        ApplicationAccessToken.tenant_id == tenant_id,
        ApplicationAccessToken.application_id == application_id,
        ApplicationAccessToken.revoked_at.is_(None),
    ]
    if purpose is not None:
        clauses.append(ApplicationAccessToken.purpose == purpose)
    await db.execute(
        update(ApplicationAccessToken).where(*clauses).values(revoked_at=now)
    )


@router.post(
    "/applications/{application_id}/request-documents",
    response_model=PersonApplicationDocumentRequestResponse,
)
async def request_person_application_documents(
    application_id: int,
    payload: PersonApplicationDocumentRequest,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    """Admin: email applicant a combined document request; rotate resume token (hash-only)."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_for_update_or_404(db, tenant_id, application_id)
    _require_driver_workflow(app)
    _require_submitted_for_intake_mutation(app)

    for dt in payload.doc_types:
        if dt not in _ALLOWED_DOC_TYPES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown document type: {dt}")

    intake_mi = app.intake_payload or {}
    to_email = (intake_payload_scalar(intake_mi, "email") or "").strip()
    if not to_email:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Applicant has no email address on file")

    now = _utcnow()
    intake = dict(intake_mi)
    docs = dict(intake.get("documents") or {})
    for dt in payload.doc_types:
        prev = dict(docs.get(dt) or {}) if isinstance(docs.get(dt), dict) else {}
        prev["requested_at"] = now.isoformat()
        prev["requested_by_member_id"] = current_user.member_id
        if not (prev.get("storage_key") or prev.get("file_id")):
            prev["workflow_status"] = "requested"
        docs[dt] = prev
    intake["documents"] = docs
    intake.pop("document_followup_completed_at", None)
    app.intake_payload = _finalize_intake_payload(app, intake)
    ensure_processing_lane_if_submitted_admin_engaged(app)

    tenant_cfg = await platform_db.get(PlatformTenant, int(tenant_id))
    expiry_days = int(getattr(tenant_cfg, "doc_request_link_expiry_days", None) or 21)

    await _revoke_active_access_tokens_for_application(db, tenant_id, application_id)
    raw = secrets.token_urlsafe(32)
    th = _token_sha256_hex(raw)
    db.add(
        ApplicationAccessToken(
            tenant_id=tenant_id,
            application_id=application_id,
            token=None,
            token_hash=th,
            expires_at=now + timedelta(days=expiry_days),
            revoked_at=None,
            purpose=TOKEN_PURPOSE_DOCUMENT_RESUME,
        )
    )

    base = str(request.base_url).rstrip("/")
    link = f"{base}/onboarding?token={raw}"

    await db.commit()

    email_sent = False
    email_error: str | None = None
    body = payload.body.strip()
    if link not in body:
        body = f"{body.rstrip()}\n\n---\nOpen your application to upload requested documents:\n{link}\n"
    try:
        await send_onboarding_document_request_email(to=to_email, subject=payload.subject, body=body)
        email_sent = True
    except Exception as exc:
        logger.exception("Document request email failed: %s", exc)
        email_error = "Could not send email. Verify SMTP is configured. See server logs for details."

    return PersonApplicationDocumentRequestResponse(email_sent=email_sent, email_error=email_error)


@router.post("/applications/{application_id}/documents/accept", response_model=ApplicantApplicationOut)
async def set_person_application_document_acceptance(
    application_id: int,
    body: PersonApplicationDocumentAcceptBody,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_for_update_or_404(db, tenant_id, application_id)
    _require_driver_workflow(app)
    _require_submitted_for_intake_mutation(app)
    if body.doc_type not in _ALLOWED_DOC_TYPES:
        raise HTTPException(status_code=400, detail=f"doc_type must be one of {sorted(_ALLOWED_DOC_TYPES)}")

    intake = dict(app.intake_payload or {})
    docs = dict(intake.get("documents") or {})
    slot = dict(docs.get(body.doc_type) or {}) if isinstance(docs.get(body.doc_type), dict) else {}
    if body.accepted:
        if not (slot.get("storage_key") or slot.get("file_id")):
            raise HTTPException(status_code=400, detail="No file uploaded for this document type")
        slot["accepted_at"] = _utcnow().isoformat()
        slot["accepted_by_member_id"] = current_user.member_id
        slot["workflow_status"] = "accepted"
    else:
        slot.pop("accepted_at", None)
        slot.pop("accepted_by_member_id", None)
        if slot.get("storage_key") or slot.get("file_id"):
            slot["workflow_status"] = "uploaded"
        else:
            slot.pop("workflow_status", None)
    docs[body.doc_type] = slot
    intake["documents"] = docs
    app.intake_payload = _finalize_intake_payload(app, intake)
    ensure_processing_lane_if_submitted_admin_engaged(app)
    await db.commit()
    await db.refresh(app)
    return _person_application_to_out(app, include_review_meta=True)


@router.post("/applications/{application_id}/document-upload", response_model=ApplicantApplicationOut)
async def admin_upload_person_application_document(
    application_id: int,
    doc_type: str = Form(..., description="Document type key (e.g. dot_medical, mvr)"),
    file: UploadFile = File(...),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_for_update_or_404(db, tenant_id, application_id)
    _require_driver_workflow(app)
    if app.status == ApplicationOnboardingStatus.DRAFT.value:
        pass
    else:
        _require_submitted_for_intake_mutation(app)
    if doc_type not in _ALLOWED_DOC_TYPES:
        raise HTTPException(status_code=400, detail=f"doc_type must be one of {sorted(_ALLOWED_DOC_TYPES)}")

    stored = await save_applicant_doc_upload(tenant_slug, app.id, file)
    intake = dict(app.intake_payload or {})
    documents = dict(intake.get("documents") or {})
    documents[doc_type] = _merge_document_slot_after_upload(
        documents.get(doc_type),
        storage_key=stored.storage_key,
        original_filename=stored.original_filename,
        uploaded_by="admin",
        uploaded_by_member_id=current_user.member_id,
    )
    intake["documents"] = documents
    app.intake_payload = _finalize_intake_payload(app, intake)
    ensure_processing_lane_if_submitted_admin_engaged(app)
    await db.commit()
    await db.refresh(app)
    return _person_application_to_out(app, include_review_meta=True)


@router.get("/applications/{application_id}/file")
async def get_admin_application_file(
    application_id: int,
    file_id: str = Query(..., description="Storage key / file id"),
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Serve an uploaded file (DL image or step-4 document) for admin review. Requires tenant admin."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_or_404(db, tenant_id, application_id)
    if not _uses_full_application(app):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found for this application")
    response = await _serve_application_intake_file(
        app.intake_payload,
        file_id,
        db=db,
        tenant_id=tenant_id,
        tenant_slug=tenant_slug,
        application_id=app.id,
        include_documents=True,
    )
    if response is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found for this application")
    return response


@router.get(
    "/applications/{application_id}/combined-approve-readiness",
    response_model=CombinedDriverApproveReadinessOut,
)
async def get_combined_approve_readiness(
    application_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    """Admin: whether Approve is allowed for combined-mode DRIVER+DRIVER (in-page setup complete)."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_or_404(db, tenant_id, application_id)
    ui_mode = normalize_person_setup_ui_mode(await get_person_setup_ui_mode(platform_db, tenant_id))
    if ui_mode != PERSON_SETUP_UI_COMBINED:
        return CombinedDriverApproveReadinessOut(applies=False, ready=True)
    if app.status != ApplicationOnboardingStatus.SUBMITTED.value:
        return CombinedDriverApproveReadinessOut(applies=False, ready=True)
    try:
        await assert_combined_application_onboarding_ready(db, tenant_id=tenant_id, app=app)
    except ValueError as exc:
        code = str(exc)
        return CombinedDriverApproveReadinessOut(
            applies=True,
            ready=False,
            blocking_code=code,
            detail=_combined_approve_guard_http_detail(code),
        )
    return CombinedDriverApproveReadinessOut(applies=True, ready=True)


def _unconfirmed_license_sides(app: PersonApplication) -> list[str]:
    if not _is_driver_workflow_application(app):
        return []
    intake = dict(app.intake_payload or {})
    return [side for side in ("CDL_FRONT", "CDL_BACK") if _confirmed_dl_key(intake, side) is None]


async def _approve_check_items(db: AsyncSession, tenant_id: int, app: PersonApplication) -> list[ApproveCheckItem]:
    return await run_approve_check(
        db,
        tenant_id=tenant_id,
        app=app,
        unconfirmed_license_sides=_unconfirmed_license_sides(app),
        is_rehire=_rehire_person_id(app) is not None,
    )


@router.get("/applications/{application_id}/approve-check", response_model=ApproveCheckOut)
async def get_approve_check(
    application_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Admin: every problem that stands between this application and approval (any type, both modes)."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_or_404(db, tenant_id, application_id)
    if app.status == ApplicationOnboardingStatus.APPROVED.value:
        return ApproveCheckOut(ready=True)
    items = await _approve_check_items(db, tenant_id, app)
    return ApproveCheckOut(ready=not items and app.status == ApplicationOnboardingStatus.SUBMITTED.value, items=items)


APPROVAL_STAGE_HIRING = "hiring"  # the hiring admin's Approve (Onboarding page)
APPROVAL_STAGE_HR = "hr"  # HR's final Approve (People -> New hire), Segmented mode only


def _screened_for_hr(app: PersonApplication) -> bool:
    """Segmented: the hiring admin approved (screened) and the application now waits for HR. No Person exists yet."""
    return (
        app.status == ApplicationOnboardingStatus.SUBMITTED.value
        and normalize_workflow_lane(getattr(app, "current_workflow_lane", None)) == WORKFLOW_LANE_HR_PAYROLL
    )


@router.post("/applications/{application_id}/approve", response_model=ApplicantApplicationOut)
async def approve_person_application(
    application_id: int,
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
    body: PersonApplicationApproveRequest | None = None,
):
    """Hiring admin's Approve (Onboarding page).

    Combined mode: final. The Person is created ACTIVE with the assigned role and onboarding completes.
    Segmented mode: screening only. Nothing goes to People; the application moves to HR (People -> New hire).
    Owner hard rule 2026-11-20 (Onboarding MASTER section 1.0).
    """
    return await _approve_person_application_impl(
        application_id, tenant_id, tenant_slug, current_user, db, platform_db, APPROVAL_STAGE_HIRING,
        ignored_codes=set(body.ignored_codes) if body else set(),
    )


@router.post("/applications/{application_id}/hr-approve", response_model=ApplicantApplicationOut)
async def hr_approve_person_application(
    application_id: int,
    tenant_id: int = Depends(require_tenant),
    tenant_slug: str = Depends(require_tenant_slug),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
    body: PersonApplicationApproveRequest | None = None,
):
    """HR's final Approve from People -> New hire (Segmented mode). Creates the Person ACTIVE with the assigned role."""
    return await _approve_person_application_impl(
        application_id, tenant_id, tenant_slug, current_user, db, platform_db, APPROVAL_STAGE_HR,
        ignored_codes=set(body.ignored_codes) if body else set(),
    )


async def _approval_may_have_committed(tenant_id: int, application_id: int) -> bool:
    """After a failed commit: True when the application is APPROVED with its Person in the database, read on a new
    connection. Also True when that cannot be checked, so files that may be in use are never deleted."""
    try:
        async for fresh in open_tenant_session_by_id(tenant_id):
            found = await fresh.scalar(
                select(Person.id)
                .join(PersonApplication, PersonApplication.person_id == Person.id)
                .where(
                    PersonApplication.tenant_id == tenant_id,
                    PersonApplication.id == application_id,
                    PersonApplication.status == ApplicationOnboardingStatus.APPROVED.value,
                )
            )
            return found is not None
    except Exception:
        logger.exception("approval_commit_check_failed tenant_id=%s application_id=%s", tenant_id, application_id)
    return True


async def _approve_person_application_impl(
    application_id: int,
    tenant_id: int,
    tenant_slug: str,
    current_user: CurrentUser,
    db: AsyncSession,
    platform_db: AsyncSession,
    stage: str,
    *,
    ignored_codes: set[str],
):
    """Shared approval body. Approving DRIVER materializes the operational driver role; the application itself is
    never the dispatch roster."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_for_update_or_404(db, tenant_id, application_id)
    if _rehire_person_id(app) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This is a rehire of a former employee. Rehire approval is handled by HR and is not built yet.",
        )
    if app.status not in {
        ApplicationOnboardingStatus.SUBMITTED.value,
        ApplicationOnboardingStatus.APPROVED.value,
    }:
        raise HTTPException(status_code=409, detail="Application must be SUBMITTED or already APPROVED")

    if app.status == ApplicationOnboardingStatus.APPROVED.value:
        # Idempotent: no rematerialization, reactivation, or contact overwrite after approval.
        await db.rollback()
        await db.refresh(app)
        return _person_application_to_out(app, include_review_meta=True)

    now = _utcnow()
    ui_mode = normalize_person_setup_ui_mode(await get_person_setup_ui_mode(platform_db, tenant_id))
    if stage == APPROVAL_STAGE_HR:
        if ui_mode != PERSON_SETUP_UI_SEGMENTED:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="HR approval is only used in Segmented mode.")
        if not _screened_for_hr(app):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"code": "not_screened", "message": "The hiring admin has not approved this application yet."},
            )
    elif ui_mode == PERSON_SETUP_UI_SEGMENTED and _screened_for_hr(app):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "waiting_for_hr", "message": "Already approved by the hiring admin. HR gives the final approval in People."},
        )
    final_stage = ui_mode == PERSON_SETUP_UI_COMBINED or stage == APPROVAL_STAGE_HR
    if final_stage:
        blocked = await offer_service.approval_block(db, app)
        if blocked:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail={"code": "offer_not_signed", "message": blocked}
            )
    ignored: list[str] = []
    auto_ignored: list[str] = []
    if final_stage:
        # Every problem at once, before any Person, Employee ID or document copy.
        items = await _approve_check_items(db, tenant_id, app)
        blocking = open_items(items, ignored_codes)
        if blocking:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "approve_check_failed",
                    "message": "Cannot approve: " + " ".join(i.message for i in blocking),
                    "items": [i.model_dump() for i in items],
                },
            )
        ignored = sorted(i.code for i in items if i.code in ignored_codes)
        auto_ignored = sorted(i.code for i in items if i.code not in ignored_codes and auto_ignored_pre_8b(i))
    else:
        # Screening (Segmented hiring admin): unchanged, a role and confirmed licence images.
        if not (app.requested_role_code or "").strip():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"code": "role_required", "message": "Assign a role before approving."},
            )
        incomplete = _unconfirmed_license_sides(app)
        if incomplete:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "approval_document_copy_failed",
                    "message": "Upload and confirm the "
                    + " and ".join({"CDL_FRONT": "front", "CDL_BACK": "back"}[side] for side in incomplete)
                    + " of the driver's licence before continuing.",
                    "files": [
                        {"doc_type": side, "reason": "not_confirmed", "filename": side}
                        for side in incomplete
                    ],
                },
            )

    if not final_stage:
        # Segmented, hiring admin: screening only. NO Person, nothing in People. The application moves to HR.
        app.intake_review_audit = [
            *list(app.intake_review_audit or []),
            {"at": now.isoformat(), "by_user_id": current_user.member_id, "event": "screening_approved"},
        ]
        app.reviewed_at = now
        app.reviewed_by_user_id = current_user.member_id
        app.current_workflow_lane = WORKFLOW_LANE_HR_PAYROLL
        await _revoke_active_access_tokens_for_application(db, tenant_id, int(app.id))
        await db.commit()
        await db.refresh(app)
        return _person_application_to_out(app, include_review_meta=True)

    # Document files are written before the commit (their keys and hashes are part of the committed rows, and a copy
    # after the commit could not be retried). If the approval does not commit, the files written here are deleted.
    written_files: list[tuple[str, str, str]] = []
    commit_started = False
    try:
        # A signed agreement is the source of the pay terms: its snapshot replaces the editable setup first.
        signed_agreement = await offer_service.verified_signed_agreement(db, app, tenant_slug)
        if signed_agreement is not None:
            offer_service.apply_signed_terms(app, signed_agreement)
        copy_work_details_into_intake(app)  # saved Driver Setup feeds the people fields and the Employee ID rule
        person = await _ensure_person_entities_for_application(
            db,
            app,
            activate=True,
            actor_user_id=current_user.member_id,
            tenant_slug=tenant_slug,
            promote_intake_on_approve=False,
        )
        app.person_id = person.id
        try:
            await apply_setup_to_person(db, app, person, actor=str(current_user.member_id))
        except ValueError as exc:
            await db.rollback()
            code = str(exc)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=COMPENSATION_CONFLICT_DETAILS.get(code, code),
            ) from exc
        await offer_service.mark_applied(db, app, person)

        people_fields = _payload_to_people_fields(_person_application_canonical_data(app))
        if should_promote_intake_from_application_on_approve(app, activate=True):
            promote_person_directory_from_application(
                person,
                app,
                people_fields_base=people_fields,
            )
            # Licence and DOT medical go to person_credentials once, in this same transaction (this block runs only on
            # the SUBMITTED -> APPROVED transition). The helper keeps the one-current-CDL rule.
            await apply_credentials_from_intake(
                db,
                tenant_id=int(app.tenant_id),
                person_id=int(person.id),
                intake=workflow_intake_dict(app),  # HR's review corrections (the frozen snapshot keeps the original)
            )
            try:
                promo = await promote_people_documents_from_application(
                    db,
                    tenant_id=int(app.tenant_id),
                    tenant_slug=tenant_slug,
                    person=person,
                    app=app,
                    actor_user_id=current_user.member_id,
                    written=written_files,
                )
            except OnboardingDocumentPromotionError as exc:
                await db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={
                        "code": "approval_document_copy_failed",
                        "message": "Some of the applicant's documents could not be copied, so nothing was approved. "
                        "Check that the documents are uploaded and try again.",
                        "files": exc.failures,
                    },
                ) from exc
            # After every check and document copy, so a failed validation never uses up an Employee ID.
            await assign_employee_number_on_first_approve(
                db,
                tenant_id=int(app.tenant_id),
                person=person,
                app=app,
                actor_user_id=current_user.member_id,
            )
            storage_map = promo.get("people_storage_by_doc_type") or {}
            packet_json = build_people_hire_packet_json(app, person, people_storage_by_doc_type=storage_map)
            await insert_people_hire_packet_on_approve(
                db,
                tenant_id=int(app.tenant_id),
                person=person,
                app=app,
                packet=packet_json,
                approved_at=now,
                approved_by_user_id=current_user.member_id,
            )

        app.reviewed_at = now
        app.reviewed_by_user_id = current_user.member_id
        app.approved_at = now
        app.approved_by_user_id = current_user.member_id
        # Owner rule 2026-11-20 (Onboarding MASTER §1.0): Combined Approve and HR's Approve are final. No second click.
        # (Screening returned above, so this is always the final stage.)
        app.onboarded_at = now
        app.onboarded_by_user_id = current_user.member_id
        app.setup_status = SETUP_STATUS_COMPLETE
        app.current_workflow_lane = WORKFLOW_LANE_COMPLETE

        status_before_approval = app.status
        app.status = ApplicationOnboardingStatus.APPROVED.value
        app.rejection_reason = None

        await _revoke_active_access_tokens_for_application(db, tenant_id, int(app.id))
        await _write_application_audit(
            db,
            app,
            current_user,
            action="application_approved",
            changed_fields={"status": {"before": status_before_approval, "after": app.status}},
            context_json={"person_id": int(person.id), "approval_stage": stage, "ignored_codes": ignored, "auto_ignored_pre_8b": auto_ignored,
                          **({"agreement_id": int(signed_agreement.id)} if signed_agreement is not None else {})},
        )
        staging_cleanup: list[tuple[str, str, str | None]] = []
        if "promo" in locals():
            staging_cleanup = list(promo.get("staging_cleanup") or [])
        commit_started = True
        await db.commit()
    except BaseException:
        # A commit that raised may still have committed (lost connection): look before deleting.
        if written_files and not (commit_started and await _approval_may_have_committed(tenant_id, application_id)):
            delete_written_durable_files(written_files)
        raise
    if staging_cleanup:
        from app.core.storage import delete_applicant_staging_blobs

        delete_applicant_staging_blobs(staging_cleanup)
    await db.refresh(app)
    return _person_application_to_out(app, include_review_meta=True)


@router.post("/applications/{application_id}/reject", response_model=ApplicantApplicationOut)
async def reject_person_application(
    application_id: int,
    payload: PersonApplicationRejectRequest,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Canonical admin rejection path for PersonApplication invite-link onboarding."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_for_update_or_404(db, tenant_id, application_id)
    if app.status != ApplicationOnboardingStatus.SUBMITTED.value:
        raise HTTPException(status_code=409, detail="Application is not in SUBMITTED status")

    app.status = ApplicationOnboardingStatus.REJECTED.value
    app.reviewed_at = _utcnow()
    app.reviewed_by_user_id = current_user.member_id
    app.approved_at = None
    app.approved_by_user_id = None
    app.rejection_reason = payload.rejection_reason
    apply_rejection_setup_state(app)
    set_rejected_lane(app)

    from app.services.person_application_tax_pii import scrub_plain_tax_from_intake, wipe_application_tax_secrets

    wipe_application_tax_secrets(app, keep_last4_in_intake=True)
    intake = scrub_plain_tax_from_intake(dict(app.intake_payload or {}))
    if app.tax_id_last4:
        intake["tax_id_last4"] = app.tax_id_last4
    app.intake_payload = _sanitize_intake_for_workflow(app, intake)
    snap = getattr(app, "intake_submitted_snapshot", None)
    if isinstance(snap, dict):
        scrubbed = scrub_plain_tax_from_intake(copy.deepcopy(snap))
        if app.tax_id_last4:
            scrubbed["tax_id_last4"] = app.tax_id_last4
        app.intake_submitted_snapshot = scrubbed

    await _revoke_active_access_tokens_for_application(db, tenant_id, int(app.id))
    await db.commit()
    await db.refresh(app)
    return _person_application_to_out(app, include_review_meta=True)


def _require_combined_setup_open(app: PersonApplication) -> None:
    """The setup cards can be edited only before approval (no Person yet). Any application type."""
    if app.status != ApplicationOnboardingStatus.SUBMITTED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Setup can be edited only while the application is SUBMITTED; after approval use People.",
        )
    if app.person_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This application already has a person record; edit it in People.",
        )


async def _write_application_audit(
    db: AsyncSession,
    app: PersonApplication,
    current_user: CurrentUser,
    *,
    action: str,
    changed_fields: dict | None = None,
    context_json: dict | None = None,
    visibility: str = "normal",
) -> None:
    """Required audit row for a hiring write, in the caller's transaction (GR-5)."""
    await write_audit_event(
        db,
        tenant_id=int(app.tenant_id),
        module="onboarding",
        entity_type="person_application",
        entity_id=int(app.id),
        action=action,
        source="ui",
        actor_user_id=current_user.member_id,
        changed_fields=changed_fields,
        context_json=context_json,
        visibility=visibility,
        best_effort=False,
    )


async def _write_compensation_setup_audit(
    db: AsyncSession, app: PersonApplication, current_user: CurrentUser, body: PersonCompensationSetupWrite
) -> None:
    # Field names only: no pay amounts until audit reads restrict finance_sensitive.
    await _write_application_audit(
        db,
        app,
        current_user,
        action="compensation_setup_saved",
        context_json={"fields_saved": sorted(body.model_dump(exclude_none=True, exclude_unset=True))},
        visibility="finance_sensitive",
    )


async def _require_setup_cards_mode(
    platform_db: AsyncSession, tenant_id: int, app: PersonApplication, what: str
) -> None:
    """Setup cards (Driver Setup, Compensation) are open in Combined mode, and in Segmented mode for HR once the
    hiring admin has screened the application (People -> New hire)."""
    ui_mode = normalize_person_setup_ui_mode(await get_person_setup_ui_mode(platform_db, tenant_id))
    if ui_mode == PERSON_SETUP_UI_COMBINED or (ui_mode == PERSON_SETUP_UI_SEGMENTED and _screened_for_hr(app)):
        return
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"{what} is only available in combined mode, or for HR after the hiring admin approved (segmented mode).",
    )


@router.get(
    "/applications/{application_id}/setup-employment",
    response_model=PersonEmploymentSetup,
)
async def get_application_setup_employment(
    application_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    """The employment type (company driver / owner-operator) and, for an owner-operator, the fuel option picked for
    this hire. Kept on the application (JSON) until the final approval."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_or_404(db, tenant_id, application_id)
    await _require_setup_cards_mode(platform_db, tenant_id, app, "Employment setup")
    raw = read_setup_json(app, SETUP_EMPLOYMENT_KEY)
    if raw is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employment type not set")
    return PersonEmploymentSetup(**raw)


@router.put(
    "/applications/{application_id}/setup-employment",
    response_model=PersonEmploymentSetup,
)
async def put_application_setup_employment(
    application_id: int,
    body: PersonEmploymentSetup,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    """Pick the employment type for this hire. Combined: hiring admin. Segmented: HR, once the hiring admin approved."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_for_update_or_404(db, tenant_id, application_id)
    await _require_setup_cards_mode(platform_db, tenant_id, app, "Employment setup")
    _require_combined_setup_open(app)
    await offer_service.assert_terms_editable(db, tenant_id, application_id)
    before = read_setup_json(app, SETUP_EMPLOYMENT_KEY) or {}
    write_setup_json(app, SETUP_EMPLOYMENT_KEY, body.model_dump(mode="json"))
    ensure_processing_lane_if_submitted_admin_engaged(app)
    # Employment type only: the fuel option is a pay term and its values are not stored in audit rows.
    await _write_application_audit(
        db,
        app,
        current_user,
        action="application_setup_employment_saved",
        changed_fields={
            "employment_relationship_type": {
                "before": before.get("employment_relationship_type"),
                "after": body.model_dump(mode="json").get("employment_relationship_type"),
            }
        },
    )
    await db.commit()
    return body


@router.get(
    "/applications/{application_id}/setup-work-details",
    response_model=PersonWorkDetailsWrite,
)
async def get_application_setup_work_details(
    application_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    """Combined mode: the Driver Setup answers saved on the application (JSON). No Person exists before approval."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_or_404(db, tenant_id, application_id)
    await _require_setup_cards_mode(platform_db, tenant_id, app, "Driver setup")
    _require_driver_workflow(app)
    raw = read_setup_json(app, SETUP_WORK_DETAILS_KEY)
    if raw is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work details not found")
    return PersonWorkDetailsWrite(**raw)


@router.put(
    "/applications/{application_id}/setup-work-details",
    response_model=PersonWorkDetailsWrite,
)
async def put_application_setup_work_details(
    application_id: int,
    body: PersonWorkDetailsWrite,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    """Combined mode: save Driver Setup on the application (JSON); applied to the Person only at Approve."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_for_update_or_404(db, tenant_id, application_id)
    await _require_setup_cards_mode(platform_db, tenant_id, app, "Driver setup")
    _require_driver_workflow(app)
    _require_combined_setup_open(app)
    await offer_service.assert_terms_editable(db, tenant_id, application_id)
    before = read_setup_json(app, SETUP_WORK_DETAILS_KEY)
    write_setup_json(app, SETUP_WORK_DETAILS_KEY, body.model_dump(mode="json"))
    ensure_processing_lane_if_submitted_admin_engaged(app)
    await _write_application_audit(
        db,
        app,
        current_user,
        action="application_setup_work_details_saved",
        changed_fields={"setup_work_details": {"before": before, "after": body.model_dump(mode="json")}},
    )
    await db.commit()
    return body


@router.get(
    "/applications/{application_id}/compensation-setup",
    response_model=PersonCompensationSetupOut,
)
async def get_application_compensation_setup(
    application_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    """Combined mode only: read payee + current compensation profile for the person's operational driver (SUBMITTED or APPROVED)."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_or_404(db, tenant_id, application_id)
    await _require_setup_cards_mode(platform_db, tenant_id, app, "Compensation setup")
    if app.status not in (
        ApplicationOnboardingStatus.SUBMITTED.value,
        ApplicationOnboardingStatus.APPROVED.value,
    ):
        raise HTTPException(
            status_code=409,
            detail="Application must be submitted or approved to view compensation setup",
        )
    if not app.person_id:
        # No Person before approval: the saved terms live in the application JSON.
        raw = read_setup_json(app, SETUP_COMPENSATION_KEY) or {}
        emp = read_setup_json(app, SETUP_EMPLOYMENT_KEY) or {}
        return PersonCompensationSetupOut(
            **{**raw, "employment_relationship_type": emp.get("employment_relationship_type")}
        )
    return await get_person_compensation_setup(
        db, tenant_id=tenant_id, person_id=int(app.person_id), include_provisional=True
    )


@router.put(
    "/applications/{application_id}/compensation-setup",
    response_model=PersonCompensationSetupOut,
)
async def put_application_compensation_setup(
    application_id: int,
    body: PersonCompensationSetupWrite,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    """Save the pay terms on a SUBMITTED application (no Person yet). After approval, pay is changed in People."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_for_update_or_404(db, tenant_id, application_id)
    await _require_setup_cards_mode(platform_db, tenant_id, app, "Compensation setup")
    _require_combined_setup_open(app)
    await offer_service.assert_terms_editable(db, tenant_id, application_id)
    emp = read_setup_json(app, SETUP_EMPLOYMENT_KEY)
    if emp is None:
        raise HTTPException(status_code=400, detail=COMPENSATION_CONFLICT_DETAILS["employment_type_required"])
    data = body.model_dump(mode="json")
    write_setup_json(app, SETUP_COMPENSATION_KEY, data)
    ensure_processing_lane_if_submitted_admin_engaged(app)
    await _write_compensation_setup_audit(db, app, current_user, body)
    await db.commit()
    return PersonCompensationSetupOut(**{**data, "employment_relationship_type": emp.get("employment_relationship_type")})


async def _company_today(tenant_id: int) -> date:
    """Today's date at the company, the same business date the offer uses."""
    return datetime.now(await company_timezone_for_tenant(tenant_id)).date()


async def _hiring_out(db: AsyncSession, app: PersonApplication) -> dict:
    terms = hiring_terms.read_terms(app)
    intake = dict(app.intake_payload or {})
    hired = app.status == ApplicationOnboardingStatus.APPROVED.value
    sent_offer = await offer_service.summary(db, int(app.tenant_id), int(app.id))
    stage = hiring_terms.stage(app)
    if not hired and sent_offer and sent_offer["status"] in ("sent", "accepted"):
        stage = 5 if sent_offer["status"] == "sent" else 6
    return {
        "stage": stage,
        "offer": sent_offer,
        "approve_blocked": None if hired else await offer_service.approval_block(db, app),
        "terms": terms.model_dump(mode="json"),
        "applicant_pick": intake.get(hiring_terms.APPLICANT_PICK_KEY),
        "role": (app.requested_role_code or "").strip().upper() or None,
        "corporation": hiring_terms.corporation(app, terms),
        "applicant_name": " ".join(str(intake.get(k) or "").strip() for k in ("first_name", "last_name")).strip(),
        "missing": [] if hired else [m for _, m in hiring_terms.missing(app, terms, await _company_today(int(app.tenant_id)))],
    }


@router.get("/applications/{application_id}/hiring-terms")
async def get_application_hiring_terms(
    application_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Hiring stage and the compensation step of one application."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_or_404(db, tenant_id, application_id)
    return await _hiring_out(db, app)


@router.put("/applications/{application_id}/hiring-terms")
async def put_application_hiring_terms(
    application_id: int,
    body: hiring_terms.HiringTerms,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    """Save the compensation step. Blanks are allowed; it opens once the application is approved (stage 3)."""
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_for_update_or_404(db, tenant_id, application_id)
    await _require_setup_cards_mode(platform_db, tenant_id, app, "Compensation setup")
    _require_combined_setup_open(app)
    if hiring_terms.stage(app) < 3:
        raise HTTPException(status_code=409, detail="Compensation opens when the application is approved.")
    await offer_service.assert_terms_editable(db, tenant_id, application_id)
    hiring_terms.save_terms(app, body, await _company_today(tenant_id))
    ensure_processing_lane_if_submitted_admin_engaged(app)
    await _write_application_audit(
        db, app, current_user, action="compensation_setup_saved",
        context_json={"fields_saved": sorted(body.model_dump(exclude_none=True, exclude_unset=True))},
        visibility="finance_sensitive",
    )
    await db.commit()
    return await _hiring_out(db, app)


async def _advance_hiring_stage(
    application_id: int, tenant_id: int, current_user: CurrentUser, db: AsyncSession, *, from_stage: int, event: str
) -> dict:
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    app = await _get_person_application_admin_for_update_or_404(db, tenant_id, application_id)
    _require_combined_setup_open(app)
    if hiring_terms.stage(app) != from_stage:  # stages are passed in order
        raise HTTPException(status_code=409, detail="The application is not at that hiring stage.")
    if not (app.requested_role_code or "").strip():
        raise HTTPException(status_code=409, detail="Assign a role first.")
    app.intake_review_audit = [
        *list(app.intake_review_audit or []),
        {"at": _utcnow().isoformat(), "by_user_id": current_user.member_id, "event": event},
    ]
    ensure_processing_lane_if_submitted_admin_engaged(app)
    await _write_application_audit(db, app, current_user, action=event, context_json={"hiring_stage": from_stage + 1})
    await db.commit()
    return await _hiring_out(db, app)


@router.post("/applications/{application_id}/recommend")
async def recommend_application(
    application_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Stage 2, screening completed: a recommendation, not an approval."""
    return await _advance_hiring_stage(
        application_id, tenant_id, current_user, db, from_stage=1, event=hiring_terms.EVENT_RECOMMENDED)


@router.post("/applications/{application_id}/approve-application")
async def approve_application_as_draft(
    application_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    """Stage 3: the application is approved and still a draft (no Person); compensation opens."""
    if is_tenant_admin(current_user.role):
        app = await _get_person_application_admin_or_404(db, tenant_id, application_id)
        await _require_setup_cards_mode(platform_db, tenant_id, app, "Application approval")  # Segmented: HR
    return await _advance_hiring_stage(
        application_id, tenant_id, current_user, db, from_stage=2, event=hiring_terms.EVENT_APPLICATION_APPROVED)


@router.post("/applications/{application_id}/complete-onboarding", response_model=ApplicantApplicationOut)
async def complete_person_application_onboarding(
    application_id: int,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    """Mark person application onboarding fully complete (onboarded_* + setup_status=complete). Admin only.

    People/onboarding completion (not driver-only); this path lives under ``application-onboarding`` today because
    that router owns ``PersonApplication`` — acceptable for this slice; a future cleanup may relocate it.
    """
    if not is_tenant_admin(current_user.role):
        raise HTTPException(status_code=403, detail="Admin role required")
    ui_mode = await get_person_setup_ui_mode(platform_db, tenant_id)
    try:
        await finalize_person_application_onboarding(
            db,
            tenant_id=tenant_id,
            application_id=application_id,
            actor_member_id=current_user.member_id,
            person_setup_ui_mode=ui_mode,
        )
    except ValueError as exc:
        code = str(exc)
        if code == "application_not_found":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found") from exc
        if code == "application_not_approved":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Application must be APPROVED before onboarding can be completed",
            ) from exc
        if code in {
            "onboarding_compensation_incomplete",
            "onboarding_driver_configuration_incomplete",
            "onboarding_employment_type_missing",
        }:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=code,
            ) from exc
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=code) from exc

    await db.commit()
    app = await _get_person_application_admin_or_404(db, tenant_id, application_id)
    return _person_application_to_out(app, include_review_meta=True)
