# ACTIVE_ONBOARDING_2026Q1
# This module is the current source-of-truth for driver onboarding and review work.

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.validators import normalize_optional_phone
from app.core.validators import normalize_phone_number as normalize_phone


class ApplicationOnboardingStatus(str, Enum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


# ---- PersonApplication (invite-link) schemas ----

class ApplicantApplicationUpdate(BaseModel):
    """Update person application by invite token.

    CDL/license fields are persisted only for DRIVER workflow applications.
    """
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    address_street: Optional[str] = None
    address_city: Optional[str] = None
    address_region: Optional[str] = None
    address_postal: Optional[str] = None
    zip_code: Optional[str] = None
    address_country: Optional[str] = None
    driver_license_number: Optional[str] = None
    license_region: Optional[str] = None
    license_expiry: Optional[date] = None
    notes: Optional[str] = None
    submit: bool = False

    @field_validator("phone")
    @classmethod
    def v_phone(cls, v: Optional[str]) -> Optional[str]:
        return normalize_optional_phone(v)


class ApplicantIntakeRequest(BaseModel):
    """Save or submit intake payload by invite token."""
    intake_payload: dict[str, Any] = Field(default_factory=dict)
    submit: bool = False


class PersonApplicationReviewPatch(BaseModel):
    """Admin corrections during review (SUBMITTED/APPROVED). Does not replace files or agreement flags."""

    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    phone: Optional[str] = None
    email: Optional[str] = Field(None, max_length=255)
    address_street: Optional[str] = None
    address_city: Optional[str] = Field(None, max_length=100)
    address_region: Optional[str] = Field(None, max_length=100)
    address_postal: Optional[str] = Field(None, max_length=20)
    zip_code: Optional[str] = Field(None, max_length=20)
    address_country: Optional[str] = Field(None, max_length=10)
    notes: Optional[str] = None
    driver_license_number: Optional[str] = Field(None, max_length=100)
    license_region: Optional[str] = Field(None, max_length=100)
    #: Licence issuing country (US/CA), stored in intake_payload.license_issuing_country; independent of address_country.
    license_issuing_country: Optional[str] = Field(None, max_length=10)
    license_expiry: Optional[date] = None
    middle_name: Optional[str] = Field(None, max_length=100)
    date_of_birth: Optional[date] = None
    license_issue_date: Optional[date] = None
    cdl_class: Optional[str] = Field(None, max_length=20)
    endorsements: Optional[str] = None
    restrictions: Optional[str] = None
    conditions: Optional[str] = None

    model_config = ConfigDict(extra="forbid")

    @field_validator("phone")
    @classmethod
    def v_phone(cls, v: Optional[str]) -> Optional[str]:
        return normalize_optional_phone(v)


class ApplicantApplicationOut(BaseModel):
    """Person application as returned to applicant/admin."""
    id: int
    tenant_id: int
    person_id: Optional[int] = None
    status: str
    source: Optional[str] = None
    application_type: str = Field(
        default="DRIVER",
        description="Workflow key: which applicant form/steps run (e.g. DRIVER vs DISPATCHER).",
    )
    requested_role_code: Optional[str] = Field(
        default=None,
        description="Role assigned on admin approval (distinct from application_type). None until someone chooses it.",
    )
    role_config: Optional[dict[str, Any]] = Field(
        default=None,
        description="Resolved APPLICATION_ROLE_FIELDS config for this application's type (the page and the review page read it).",
    )
    reviewed_at: Optional[datetime] = None
    reviewed_by_user_id: Optional[int] = None
    approved_at: Optional[datetime] = None
    approved_by_user_id: Optional[int] = None
    onboarded_at: Optional[datetime] = None
    onboarded_by_user_id: Optional[int] = None
    setup_status: str = Field(
        default="pending",
        description="People-level setup lifecycle: pending | pending_downstream | complete (distinct from application status).",
    )
    current_workflow_lane: str = Field(
        default="processing",
        description="Queue routing: submitted | processing | hr_payroll | complete | rejected (distinct from status/setup_status).",
    )
    rejection_reason: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address_street: Optional[str] = None
    address_city: Optional[str] = None
    address_region: Optional[str] = None
    address_postal: Optional[str] = None
    zip_code: Optional[str] = None
    address_country: Optional[str] = None
    driver_license_number: Optional[str] = None
    license_region: Optional[str] = None
    license_expiry: Optional[date] = None
    notes: Optional[str] = None
    submitted_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    tax_id_last4: Optional[str] = Field(
        None,
        description="Last four digits of SSN/SIN for display only (never the full number).",
    )
    tax_id_type: Optional[str] = Field(None, description="SSN or SIN when known.")
    tax_id_country: Optional[str] = Field(None, description="Tax id country context when known.")
    tax_id_on_file: bool = Field(
        default=False,
        description="True only when tax_id_encrypted is set on the application (last4 alone is not on file).",
    )
    intake_payload: Optional[dict[str, Any]] = None
    #: Admin-only: frozen applicant intake at submit (omit on applicant-facing responses if unset).
    intake_submitted_snapshot: Optional[dict[str, Any]] = None
    #: Admin-only: audit entries for review edits.
    intake_review_audit: Optional[list[dict[str, Any]]] = None
    #: True when the applicant request used a document-resume token (post-submit uploads).
    document_resume_active: bool = False
    #: Admin-only: former employee being rehired via invite.
    rehire_person_id: Optional[int] = None
    #: Admin-only: set when a rejected application was reopened for resubmission.
    reopened_from_rejection_at: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class PersonApplicationDocumentRequest(BaseModel):
    doc_types: list[str] = Field(..., min_length=1, description="Keys matching step-4 document types")
    subject: str = Field(..., min_length=1, max_length=500)
    body: str = Field(..., min_length=1, max_length=16000)


class PersonApplicationDocumentRequestResponse(BaseModel):
    email_sent: bool
    email_error: str | None = None


class DlCaptureSessionOut(BaseModel):
    """Public DL capture resume state. Progress derived from application files only."""

    step: str = Field(description="FRONT | BACK | COMPLETE")
    front_status: str = Field(description="MISSING | FAILED | PROCESSED")
    back_status: str = Field(description="MISSING | FAILED | PROCESSED")
    front_preview_file_id: str | None = None
    back_preview_file_id: str | None = None
    front_confirmed: bool = False
    back_confirmed: bool = False
    message: str | None = None


class DlCaptureLinkResponse(BaseModel):
    application_id: int
    token: str
    link: str
    expires_at: datetime
    emailed: bool = False
    email_error: str | None = None


class PersonApplicationDocumentAcceptBody(BaseModel):
    doc_type: str = Field(..., min_length=1, max_length=64)
    accepted: bool = Field(..., description="True = admin accepted; False = clear acceptance")


class PersonApplicationListItem(BaseModel):
    """Summary row for person application list."""
    id: int
    tenant_id: int
    status: str
    setup_status: str = Field(
        default="pending",
        description="People-level onboarding setup state (pending | pending_downstream | complete).",
    )
    current_workflow_lane: str = Field(
        default="processing",
        description="Admin queue bucket key: submitted | processing | hr_payroll | complete | rejected.",
    )
    application_type: str = Field(default="DRIVER", description="Applicant workflow (form) key.")
    requested_role_code: Optional[str] = Field(default=None, description="Role to assign when approved.")
    person_id: Optional[int] = Field(
        default=None,
        description="Linked workforce Person when materialized before approve.",
    )
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    submitted_at: Optional[datetime] = None
    source: Optional[str] = None
    created_at: datetime
    reviewed_at: Optional[datetime] = Field(
        default=None,
        description="First admin engagement (detail open / review started). Used to split Submitted vs Processing on the admin queue.",
    )
    rehire_person_id: Optional[int] = Field(
        default=None,
        description="Set when invite targets a DISABLED former employee (rehire tag).",
    )

    model_config = ConfigDict(from_attributes=True)


class ApproveCheckItem(BaseModel):
    code: str
    field: str
    level: str  # MUST_FIX | IGNORABLE | REQUESTABLE
    message: str


class ApproveCheckOut(BaseModel):
    ready: bool
    items: list[ApproveCheckItem] = Field(default_factory=list)


class PersonApplicationApproveRequest(BaseModel):
    """Codes from the approve check that the approver chooses to approve without."""

    ignored_codes: list[str] = Field(default_factory=list)

    model_config = ConfigDict(extra="forbid")


class PersonApplicationRejectRequest(BaseModel):
    """Payload for rejecting a person application."""
    rejection_reason: str = Field(..., min_length=1)
