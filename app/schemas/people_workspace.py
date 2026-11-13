"""Admin People workspace: list/detail/patch maintained `people` rows (tenant DB)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.validators import normalize_optional_phone
from app.core.validators import normalize_phone_number as normalize_phone

PEOPLE_EMPLOYMENT_HISTORY_MAX_ENTRIES = 5
PEOPLE_PERSONAL_REFERENCES_MAX_ENTRIES = 10


def _strip_optional_text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


class PeopleEmploymentHistoryEntry(BaseModel):
    company_name: Optional[str] = Field(None, max_length=200)
    position_title: Optional[str] = Field(None, max_length=200)
    start_date: Optional[str] = Field(None, max_length=20)
    end_date: Optional[str] = Field(None, max_length=20)
    reason_for_leaving: Optional[str] = Field(None, max_length=500)
    supervisor_name: Optional[str] = Field(None, max_length=200)
    supervisor_phone: Optional[str] = None
    equipment_operated: Optional[str] = Field(None, max_length=200)
    city_state: Optional[str] = Field(None, max_length=100)
    subject_to_fmcsa: Optional[str] = Field(None, max_length=20)

    model_config = {"extra": "ignore"}

    @field_validator(
        "company_name",
        "position_title",
        "start_date",
        "end_date",
        "reason_for_leaving",
        "supervisor_name",
        "equipment_operated",
        "city_state",
        "subject_to_fmcsa",
        mode="before",
    )
    @classmethod
    def v_strip(cls, v: object) -> Optional[str]:
        return _strip_optional_text(v)

    @field_validator("supervisor_phone")
    @classmethod
    def v_supervisor_phone(cls, v: Optional[str]) -> Optional[str]:
        return normalize_optional_phone(v)


class PeoplePersonalReferenceEntry(BaseModel):
    full_name: Optional[str] = Field(None, max_length=200)
    relationship: Optional[str] = Field(None, max_length=100)
    company: Optional[str] = Field(None, max_length=200)
    phone: Optional[str] = None
    email: Optional[str] = Field(None, max_length=255)
    known_duration: Optional[str] = Field(None, max_length=100)

    model_config = {"extra": "ignore"}

    @field_validator("full_name", "relationship", "company", "email", "known_duration", mode="before")
    @classmethod
    def v_strip(cls, v: object) -> Optional[str]:
        return _strip_optional_text(v)

    @field_validator("phone")
    @classmethod
    def v_phone(cls, v: Optional[str]) -> Optional[str]:
        return normalize_optional_phone(v)


def employment_history_entry_has_content(entry: PeopleEmploymentHistoryEntry) -> bool:
    return bool(
        entry.company_name
        or entry.position_title
        or entry.start_date
        or entry.end_date
        or entry.reason_for_leaving
        or entry.supervisor_name
        or entry.supervisor_phone
        or entry.equipment_operated
        or entry.city_state
        or entry.subject_to_fmcsa
    )


def personal_reference_entry_has_content(entry: PeoplePersonalReferenceEntry) -> bool:
    return bool(
        entry.full_name
        or entry.relationship
        or entry.company
        or entry.phone
        or entry.email
        or entry.known_duration
    )


def normalize_employment_history_for_storage(
    entries: list[PeopleEmploymentHistoryEntry] | None,
) -> list[dict[str, Any]] | None:
    if entries is None:
        return None
    kept = [e.model_dump(mode="json") for e in entries if employment_history_entry_has_content(e)]
    return kept or None


def normalize_personal_references_for_storage(
    entries: list[PeoplePersonalReferenceEntry] | None,
) -> list[dict[str, Any]] | None:
    if entries is None:
        return None
    kept = [e.model_dump(mode="json") for e in entries if personal_reference_entry_has_content(e)]
    return kept or None


class PersonRoleSummary(BaseModel):
    id: int
    role_code: str
    is_primary: bool
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None


class DriverProfileSummary(BaseModel):
    license_number: Optional[str] = None
    license_region: Optional[str] = None
    license_expiry: Optional[date] = None
    is_active: bool = True


class DriverPersonExtensionSummary(BaseModel):
    employment_relationship_type: str
    driver_operating_subtype: str
    is_team_driver: bool
    provides_own_truck: bool
    provides_own_trailer: bool
    equipment_contribution_type: str
    insurance_commercial_approved: bool


class OperationalDriverSummary(BaseModel):
    driver_id: int
    is_active: bool
    first_name: str
    last_name: str
    payee_id: Optional[int] = None


class CompensationSummary(BaseModel):
    payee_id: Optional[int] = None
    worker_type: Optional[str] = None
    gross_calc_type: Optional[str] = None
    hourly_rate: Optional[str] = None
    cpm_loaded: Optional[str] = None
    cpm_empty: Optional[str] = None
    percent_rate: Optional[str] = None
    salary_amount: Optional[str] = None
    flat_amount: Optional[str] = None
    settlement_frequency: Optional[str] = None
    participates_in_fuel_discount_program: Optional[bool] = None
    dispatch_fee_enabled: Optional[bool] = None
    dispatch_fee_rate: Optional[str] = None
    dispatch_fee_basis: Optional[str] = None
    effective_from: Optional[date] = None
    scheduled_change_effective_from: Optional[date] = None


class LinkedPersonApplicationSummary(BaseModel):
    """Most recent application linked to this person (for deep links to onboarding workspace)."""

    id: int
    status: str
    setup_status: Optional[str] = None
    #: Raw ``person_applications.current_workflow_lane`` (queue / ownership hint).
    current_workflow_lane: Optional[str] = None


class PeopleHirePacketOut(BaseModel):
    """Read-only hire packet from ``people_hire_packets`` (People workspace — no onboarding reads)."""

    id: int
    source_application_id: int
    application_type: str | None = None
    requested_role_code: str | None = None
    submitted_at: datetime | None = None
    approved_at: datetime | None = None
    approved_by_user_id: int | None = None
    packet: dict = Field(default_factory=dict)
    locked: bool = True


class PeoplePersonDocumentRequest(BaseModel):
    doc_types: list[str] = Field(..., min_length=1)
    subject: str = Field(..., min_length=1, max_length=200)
    body: str = Field(..., min_length=1, max_length=8000)


class PeoplePersonDocumentRequestResponse(BaseModel):
    documents_touched: list[int] = Field(default_factory=list)
    upload_link: str | None = None
    email_sent: bool = False
    email_error: str | None = None


class PeopleListItemOut(BaseModel):
    id: int
    tenant_id: int
    user_id: str
    employee_number: Optional[int] = None
    first_name: str
    last_name: str
    phone: Optional[str] = None
    email: Optional[str] = None
    city: Optional[str] = None
    region: Optional[str] = None
    status: str = "ACTIVE"
    created_at: datetime
    updated_at: datetime
    #: Active `person_roles` only; read-only list hint (detail uses full `roles`).
    active_role_codes: list[str] = Field(default_factory=list)
    primary_role_code: Optional[str] = None
    is_owner: bool = False
    #: Hire packet summary (`people_hire_packets` only — not live onboarding state).
    latest_application: Optional[LinkedPersonApplicationSummary] = None

    model_config = {"from_attributes": True}


class PersonCredentialOut(BaseModel):
    id: int
    tenant_id: int
    person_id: int
    credential_type: str
    number: Optional[str] = None
    class_: Optional[str] = Field(None, validation_alias="class_", serialization_alias="class")
    region: Optional[str] = None
    country: Optional[str] = None
    endorsements: Optional[str] = None
    restrictions: Optional[str] = None
    conditions: Optional[str] = None
    issue_date: Optional[date] = None
    expiry_date: Optional[date] = None
    is_current: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class PeopleDetailOut(PeopleListItemOut):
    middle_name: Optional[str] = None
    date_of_birth: Optional[date] = None
    sex: Optional[str] = None
    height: Optional[str] = None
    mobile_phone: Optional[str] = None
    home_phone: Optional[str] = None
    work_phone: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_relationship: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    nationality: Optional[str] = None
    tax_id_last4: Optional[str] = None
    tax_id_type: Optional[str] = None
    tax_id_country: Optional[str] = None
    driver_license_number: Optional[str] = None
    license_region: Optional[str] = None
    license_issuing_country: Optional[str] = None
    license_issue_date: Optional[date] = None
    license_expiry: Optional[date] = None
    cdl_class: Optional[str] = None
    endorsements: Optional[str] = None
    restrictions: Optional[str] = None
    conditions: Optional[str] = None
    dot_medical_card_expiry: Optional[date] = None
    years_experience: Optional[str] = None
    total_miles: Optional[str] = None
    equipment_types: Optional[str] = None
    accidents_last_3_years: Optional[str] = None
    violations_last_3_years: Optional[str] = None
    employment_relationship_type: Optional[str] = None
    driver_operating_subtype: Optional[str] = None
    is_team_driver: Optional[bool] = None
    team_role_type: Optional[str] = None
    provides_own_truck: Optional[bool] = None
    provides_own_trailer: Optional[bool] = None
    equipment_contribution_type: Optional[str] = None
    insurance_commercial_approved: Optional[bool] = None
    hire_date: Optional[date] = None
    termination_date: Optional[date] = None
    agree_info_accurate: Optional[bool] = None
    agree_background_check: Optional[bool] = None
    agree_dot_compliance: Optional[bool] = None
    application_compliance_acknowledged_at: Optional[datetime] = None
    employment_history: Optional[list] = None
    personal_references: Optional[list] = None
    street_address: Optional[str] = None
    postal_code: Optional[str] = None
    zip_code: Optional[str] = None
    country: Optional[str] = None
    notes: Optional[str] = None
    platform_user_id: Optional[str] = None
    #: id of this person's workspace login in the company database (None = no sign-in)
    tenant_user_id: Optional[int] = None

    roles: list[PersonRoleSummary] = Field(default_factory=list)
    driver_profile: Optional[DriverProfileSummary] = None
    driver_person_extension: Optional[DriverPersonExtensionSummary] = None
    operational_drivers: list[OperationalDriverSummary] = Field(default_factory=list)
    compensation: CompensationSummary
    credentials: list[PersonCredentialOut] = Field(default_factory=list)


class PeopleCorePatch(BaseModel):
    """PATCH body: only set fields are applied to `people`.

    Lifecycle status is not patchable here — use Suspend / Disable / Reactivate.
    """

    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    middle_name: Optional[str] = Field(None, max_length=100)
    date_of_birth: Optional[date] = None
    sex: Optional[str] = Field(None, max_length=20)
    height: Optional[str] = Field(None, max_length=20)
    phone: Optional[str] = None
    mobile_phone: Optional[str] = None
    home_phone: Optional[str] = None
    work_phone: Optional[str] = None
    emergency_contact_name: Optional[str] = Field(None, max_length=200)
    emergency_contact_relationship: Optional[str] = Field(None, max_length=50)
    emergency_contact_phone: Optional[str] = None
    nationality: Optional[str] = Field(None, max_length=100)
    email: Optional[EmailStr] = None
    street_address: Optional[str] = None
    city: Optional[str] = Field(None, max_length=100)
    region: Optional[str] = Field(None, max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)
    zip_code: Optional[str] = Field(None, max_length=20)
    country: Optional[str] = Field(None, max_length=10)
    driver_license_number: Optional[str] = Field(None, max_length=100)
    license_region: Optional[str] = Field(None, max_length=100)
    license_issuing_country: Optional[str] = Field(None, max_length=10)
    license_issue_date: Optional[date] = None
    license_expiry: Optional[date] = None
    cdl_class: Optional[str] = Field(None, max_length=50)
    endorsements: Optional[str] = None
    restrictions: Optional[str] = None
    conditions: Optional[str] = None
    dot_medical_card_expiry: Optional[date] = None
    years_experience: Optional[str] = Field(None, max_length=50)
    total_miles: Optional[str] = Field(None, max_length=50)
    equipment_types: Optional[str] = None
    accidents_last_3_years: Optional[str] = Field(None, max_length=50)
    violations_last_3_years: Optional[str] = Field(None, max_length=50)
    employment_relationship_type: Optional[str] = Field(None, max_length=50)
    driver_operating_subtype: Optional[str] = Field(None, max_length=50)
    is_team_driver: Optional[bool] = None
    team_role_type: Optional[str] = Field(None, max_length=50)
    provides_own_truck: Optional[bool] = None
    provides_own_trailer: Optional[bool] = None
    equipment_contribution_type: Optional[str] = Field(None, max_length=50)
    insurance_commercial_approved: Optional[bool] = None
    hire_date: Optional[date] = None
    termination_date: Optional[date] = None
    agree_info_accurate: Optional[bool] = None
    agree_background_check: Optional[bool] = None
    agree_dot_compliance: Optional[bool] = None
    tax_id_last4: Optional[str] = Field(None, max_length=4)
    tax_id_type: Optional[str] = Field(None, max_length=10)
    tax_id_country: Optional[str] = Field(None, max_length=10)
    employment_history: Optional[list[PeopleEmploymentHistoryEntry]] = None
    personal_references: Optional[list[PeoplePersonalReferenceEntry]] = None
    notes: Optional[str] = None

    @field_validator("first_name", "last_name", mode="before")
    @classmethod
    def v_required_names(cls, v: object) -> Optional[str]:
        if v is None:
            return None
        text = str(v).strip()
        if not text:
            raise ValueError("cannot be empty")
        return text

    @field_validator("phone", "mobile_phone", "home_phone", "work_phone", "emergency_contact_phone")
    @classmethod
    def v_phone(cls, v: Optional[str]) -> Optional[str]:
        return normalize_optional_phone(v)

    @field_validator(
        "middle_name",
        "sex",
        "height",
        "emergency_contact_name",
        "emergency_contact_relationship",
        "nationality",
        "driver_license_number",
        "license_region",
        "license_issuing_country",
        "cdl_class",
        "years_experience",
        "total_miles",
        "accidents_last_3_years",
        "violations_last_3_years",
        "employment_relationship_type",
        "driver_operating_subtype",
        "team_role_type",
        "equipment_contribution_type",
        "tax_id_country",
        mode="before",
    )
    @classmethod
    def v_optional_text(cls, v: object) -> Optional[str]:
        if v is None:
            return None
        text = str(v).strip()
        return text or None

    @field_validator("equipment_types", mode="before")
    @classmethod
    def v_equipment_types(cls, v: object) -> Optional[str]:
        if v is None:
            return None
        text = str(v).strip()
        return text or None

    @field_validator("endorsements", "restrictions", "conditions", mode="before")
    @classmethod
    def v_optional_long_text(cls, v: object) -> Optional[str]:
        if v is None:
            return None
        text = str(v).strip()
        return text or None

    @field_validator("tax_id_last4", mode="before")
    @classmethod
    def v_tax_id_last4(cls, v: object) -> Optional[str]:
        if v is None:
            return None
        text = str(v).strip()
        if not text:
            return None
        digits = "".join(ch for ch in text if ch.isdigit())
        if len(digits) != 4:
            raise ValueError("tax_id_last4 must be exactly 4 digits")
        return digits

    @field_validator("tax_id_type", mode="before")
    @classmethod
    def v_tax_id_type(cls, v: object) -> Optional[str]:
        if v is None:
            return None
        text = str(v).strip().upper()
        if not text:
            return None
        if text not in {"SSN", "SIN"}:
            raise ValueError("tax_id_type must be SSN or SIN")
        return text

    @field_validator("employment_history", mode="before")
    @classmethod
    def v_employment_history(cls, v: object) -> Optional[list]:
        if v is None:
            return None
        if not isinstance(v, list):
            raise ValueError("employment_history must be a list")
        if len(v) > PEOPLE_EMPLOYMENT_HISTORY_MAX_ENTRIES:
            raise ValueError(f"employment_history allows at most {PEOPLE_EMPLOYMENT_HISTORY_MAX_ENTRIES} entries")
        return v

    @field_validator("personal_references", mode="before")
    @classmethod
    def v_personal_references(cls, v: object) -> Optional[list]:
        if v is None:
            return None
        if not isinstance(v, list):
            raise ValueError("personal_references must be a list")
        if len(v) > PEOPLE_PERSONAL_REFERENCES_MAX_ENTRIES:
            raise ValueError(
                f"personal_references allows at most {PEOPLE_PERSONAL_REFERENCES_MAX_ENTRIES} entries"
            )
        return v

    model_config = {"extra": "forbid"}


PEOPLE_LICENSE_FIELDS_SYNCED_TO_DRIVER_PROFILE = frozenset(
    {"driver_license_number", "license_region", "license_expiry"}
)


class PeopleSuspendRequest(BaseModel):
    """Suspend a person (→ SUSPENDED). Reason is required for audit."""

    reason: str = Field(..., min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, v: str) -> str:
        t = (v or "").strip()
        if not t:
            raise ValueError("reason is required")
        return t

    model_config = {"extra": "forbid"}


class PeopleDisableRequest(BaseModel):
    """Disable a person (→ DISABLED). Reason is required for audit."""

    reason: str = Field(..., min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, v: str) -> str:
        t = (v or "").strip()
        if not t:
            raise ValueError("reason is required")
        return t

    model_config = {"extra": "forbid"}


class PeopleReactivateRequest(BaseModel):
    """Reactivate a person (SUSPENDED|DISABLED → ACTIVE). Optional reason for audit."""

    reason: Optional[str] = Field(None, max_length=500)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        t = v.strip()
        return t or None

    model_config = {"extra": "forbid"}


class PeoplePatchResultOut(BaseModel):
    person: PeopleDetailOut
    linked_operational_driver_ids: list[int] = Field(
        default_factory=list,
        description=(
            "Active operational drivers.id rows linked to this person in scope for the patch. "
            "Driver-profile updates may still copy license fields onto drivers; People core patch "
            "does not copy contact onto drivers (D1)."
        ),
    )


class DriverProfilePatch(BaseModel):
    """PATCH `driver_profiles` for a person (People workspace; not onboarding workflow)."""

    license_number: Optional[str] = Field(None, max_length=100)
    license_region: Optional[str] = Field(None, max_length=100)
    license_expiry: Optional[date] = None
    is_active: Optional[bool] = None

    model_config = {"extra": "forbid"}

    @field_validator("license_number", "license_region")
    @classmethod
    def strip_empty(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        t = v.strip()
        return t or None


class PeopleAuditLogEntryOut(BaseModel):
    """One tenant audit row for People workspace maintenance actions (read-only)."""

    id: int
    action: str
    created_at: datetime
    actor_user_id: Optional[int] = None
    actor_email: Optional[str] = None
    ip: Optional[str] = None
    user_agent: Optional[str] = None
    changed_keys: list[str] = Field(default_factory=list)
    snapshot: dict[str, Any] = Field(default_factory=dict)
