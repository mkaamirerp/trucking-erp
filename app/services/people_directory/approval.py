"""People directory service: approval (split from people_workspace.py, row 8)."""

from __future__ import annotations

import copy
from datetime import date, datetime
from typing import Any
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.utils.auth_identity import normalize_auth_email
from app.models.person import Person
from app.models.person_application import PersonApplication
from app.services.people_directory.audit import write_people_patch_audit


# People SoT Checkpoint 1B — occupational roles only; never workspace Root Admin strings here.
FORBIDDEN_OCCUPATIONAL_ROLE_CODES: frozenset[str] = frozenset(
    {
        "OWNER",
        "ADMIN",
        "TENANT_ADMIN",
        "TENANT_OWNER",
        "TENANT_ROOT_ADMIN",
    }
)


def normalize_occupational_role_code(
    raw: str | None,
    *,
    allowed: frozenset[str] | None = None,
) -> str:
    """Return an allowed occupational role_code or OTHER. Raises ValueError for no role or a workspace role."""
    from app.models.person_application import JOB_ROLE_CODES

    code = (raw or "").strip().upper()
    if not code:
        raise ValueError("role_required")
    if code in FORBIDDEN_OCCUPATIONAL_ROLE_CODES:
        raise ValueError(f"role_code_not_occupational:{code}")
    catalog = allowed if allowed is not None else JOB_ROLE_CODES
    if code not in catalog:
        return "OTHER"
    return code


def person_already_linked_before_materialization(app: PersonApplication) -> bool:
    """True when application already references a Person row (intake must not overwrite People)."""
    return app.person_id is not None


class OnboardingDocumentPromotionError(Exception):
    """Raised when approval cannot copy every intake file to People storage."""

    def __init__(self, failures: list[dict[str, str]]):
        self.failures = failures
        super().__init__(f"onboarding_document_promotion_failed:{len(failures)}")


_INTAKE_TAX_SECRET_KEYS = frozenset(
    {
        "ssn",
        "sin",
        "tax_id",
        "tax_id_number",
        "tax_id_sin",
        "tax_id_encrypted",
    }
)


def should_promote_intake_from_application_on_approve(
    app: PersonApplication,
    *,
    activate: bool,
) -> bool:
    """True on the SUBMITTED → APPROVED transition (including combined-mode early ``person_id``).

    Combined setup materializes ``person_id`` before approve; promotion must still run once on approve.
    Re-approve is blocked earlier in the router when ``app.status`` is already APPROVED.
    """
    if not activate:
        return False
    return str(app.status or "") != "APPROVED"




def application_qualifies_for_employee_number(app: PersonApplication, person: Person) -> bool:
    """Every application type gets an Employee ID once, at the final approval (Onboarding MASTER §1.5).

    Temporary-access people never come through here. The employment type does not decide eligibility.
    """
    return True


# Employment types paid through an O-series ID (owner 2026-12-05). Everyone else is E; no Contractor series yet.
O_SERIES_EMPLOYMENT_TYPES = ("owner_operator", "driver_inc")


def employee_id_series_for(employment_relationship_type: str | None) -> str:
    return "O" if (employment_relationship_type or "").strip().lower() in O_SERIES_EMPLOYMENT_TYPES else "E"


async def assign_employee_number_on_first_approve(
    db: AsyncSession,
    *,
    tenant_id: int,
    person: Person,
    app: PersonApplication,
    actor_user_id: int,
) -> int | None:
    """Mint from ``people_employee_number_seq`` once; idempotent when already set."""
    if person.employee_number is not None:
        return int(person.employee_number)
    if not application_qualifies_for_employee_number(app, person):
        return None
    locked = await db.scalar(
        select(Person)
        .where(Person.tenant_id == tenant_id, Person.id == person.id)
        .with_for_update()
    )
    if locked is None:
        raise ValueError("person_missing_for_employee_number")
    if locked.employee_number is not None:
        person.employee_number = locked.employee_number
        return int(locked.employee_number)
    next_val = int((await db.execute(text("SELECT nextval('people_employee_number_seq')"))).scalar_one())
    series = employee_id_series_for(person.employment_relationship_type)
    locked.employee_number = next_val
    person.employee_number = next_val
    locked.employee_id_series = series
    person.employee_id_series = series
    await write_people_patch_audit(
        db,
        tenant_id=tenant_id,
        person_id=int(locked.id),
        actor_user_id=actor_user_id,
        changed={"employee_number": {"before": None, "after": next_val},
                 "employee_id_series": {"before": None, "after": series}},
        ip=None,
        user_agent=None,
        action="people_employee_number_mint",
        required=True,
    )
    return next_val


def workflow_intake_dict(app: PersonApplication) -> dict:
    raw = app.intake_payload
    return dict(raw) if isinstance(raw, dict) else {}


def intake_payload_scalar(intake: dict, *keys: str) -> str | None:
    for key in keys:
        raw = intake.get(key)
        if raw is None:
            continue
        text = str(raw).strip()
        if text:
            return text
    return None


def person_application_admin_list_contact(
    app: PersonApplication,
    person: Person | None,
) -> dict[str, str | None]:
    """Admin application queue: show canonical People contact when ``person_id`` is linked."""
    intake = workflow_intake_dict(app)

    def _from_intake(*keys: str) -> str | None:
        return intake_payload_scalar(intake, *keys)

    if app.person_id is None or person is None:
        return {
            "first_name": _from_intake("first_name"),
            "last_name": _from_intake("last_name"),
            "email": _from_intake("email"),
            "phone": _from_intake("phone"),
        }

    def _from_person(field: str) -> str | None:
        raw = getattr(person, field, None)
        if raw is None:
            return None
        text = str(raw).strip()
        return text if text else None

    from app.schemas.driver import _person_primary_phone_for_overlay

    return {
        "first_name": _from_person("first_name"),
        "last_name": _from_person("last_name"),
        "email": _from_person("email"),
        "phone": _person_primary_phone_for_overlay(person),
    }


APPLICANT_INTAKE_EMAIL_IN_USE_MESSAGE = (
    "This email is already in use. If you have already applied, please contact us for help."
)


async def assert_applicant_intake_email_available_for_application(
    db: AsyncSession,
    *,
    tenant_id: int,
    application_id: int,
    email: str | None,
    linked_person_id: int | None = None,
) -> None:
    """Block applicant save when email belongs to another person or open application (People SoT)."""
    norm = normalize_auth_email(email)
    if not norm:
        return

    person_stmt = select(Person.id).where(
        Person.tenant_id == tenant_id,
        func.lower(func.trim(Person.email)) == norm,
    )
    if linked_person_id is not None:
        person_stmt = person_stmt.where(Person.id != linked_person_id)
    if await db.scalar(person_stmt.limit(1)) is not None:
        raise ValueError("applicant_email_in_use")

    intake_email_norm = func.lower(func.trim(PersonApplication.intake_payload["email"].astext))
    app_stmt = (
        select(PersonApplication.id)
        .where(
            PersonApplication.tenant_id == tenant_id,
            PersonApplication.id != application_id,
            PersonApplication.status.in_(("DRAFT", "SUBMITTED")),
            intake_email_norm == norm,
        )
        .limit(1)
    )
    if await db.scalar(app_stmt) is not None:
        raise ValueError("applicant_email_in_use")


async def assert_people_email_unique_within_tenant(
    db: AsyncSession,
    *,
    tenant_id: int,
    email: str | None,
    exclude_person_id: int | None = None,
) -> None:
    """Ensure no other Person in this tenant has the same normalized email.

    Empty or whitespace-only email is skipped (NULL / no email is allowed on multiple rows).
    Raises ValueError(``people_email_duplicate``) on conflict.
    """
    norm = normalize_auth_email(email)
    if not norm:
        return
    stmt = select(Person.id).where(
        Person.tenant_id == tenant_id,
        func.lower(func.trim(Person.email)) == norm,
    )
    if exclude_person_id is not None:
        stmt = stmt.where(Person.id != exclude_person_id)
    existing = await db.scalar(stmt.limit(1))
    if existing is not None:
        raise ValueError("people_email_duplicate")


async def resolve_person_for_application_materialization(
    db: AsyncSession,
    app: PersonApplication,
    *,
    people_fields: dict[str, Any],
) -> Person:
    """Load linked Person or create a new row. Never match or merge by contact email (People SoT §3)."""
    if app.person_id is not None:
        person = await db.scalar(
            select(Person).where(
                Person.id == app.person_id,
                Person.tenant_id == app.tenant_id,
            )
        )
        if person is None:
            raise ValueError("application_person_missing")
        return person

    await assert_people_email_unique_within_tenant(
        db,
        tenant_id=app.tenant_id,
        email=people_fields.get("email"),
        exclude_person_id=None,
    )

    person = Person(tenant_id=app.tenant_id, **people_fields)
    db.add(person)
    try:
        await db.flush()
    except IntegrityError as exc:
        if "uq_people_tenant_email_norm" in str(exc.orig or exc):
            raise ValueError("people_email_duplicate") from exc
        raise
    app.person_id = person.id
    return person


def intake_for_directory_promotion(app: PersonApplication) -> dict[str, Any]:
    """Prefer submitted snapshot; fall back to live intake. Onboarding rows are not mutated."""
    snap = getattr(app, "intake_submitted_snapshot", None)
    if isinstance(snap, dict) and snap:
        return dict(snap)
    return dict(app.intake_payload or {})


def _coerce_optional_date(value: Any) -> date | None:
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


def _clean_person_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _digits_only(value: str) -> str:
    return "".join(ch for ch in value if ch.isdigit())


_US_STATES = frozenset(
    {
        "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS",
        "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY",
        "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV",
        "WI", "WY", "DC",
    }
)


_CA_PROVINCES = frozenset(
    {"AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"}
)


def derive_license_issuing_country_from_intake(intake: dict[str, Any]) -> str | None:
    explicit = _clean_person_text(intake.get("license_issuing_country")) or _clean_person_text(
        intake.get("issuing_country")
    )
    if explicit:
        return explicit[:10]
    region = _clean_person_text(intake.get("license_region")) or _clean_person_text(
        intake.get("license_state")
    )
    if not region:
        return None
    code = region.strip().upper()
    if code in _US_STATES:
        return "US"
    if code in _CA_PROVINCES:
        return "CA"
    return None


def _infer_tax_id_type(
    *,
    explicit: str | None,
    country: str | None,
    used_sin: bool,
) -> str | None:
    if explicit:
        norm = explicit.strip().upper()
        if norm in {"SSN", "SIN"}:
            return norm
    if used_sin:
        return "SIN"
    cc = (country or "").strip().upper()
    if cc in {"CA", "CAN", "CANADA"}:
        return "SIN"
    if cc in {"US", "USA", "UNITED STATES"}:
        return "SSN"
    return None


def apply_person_tax_metadata_from_intake(
    person: Person,
    intake: dict[str, Any],
    *,
    app: PersonApplication | None = None,
    fallback_country: str | None = None,
) -> None:
    """Copy tax display metadata from intake JSON onto ``people`` when not already on person."""
    if person.tax_id_encrypted is not None:
        return
    if app is not None:
        if getattr(app, "tax_id_last4", None):
            person.tax_id_last4 = app.tax_id_last4
        if getattr(app, "tax_id_type", None):
            person.tax_id_type = app.tax_id_type
        if getattr(app, "tax_id_country", None):
            person.tax_id_country = app.tax_id_country

    raw_type = _clean_person_text(intake.get("tax_id_type")) or (
        person.tax_id_type if person.tax_id_type else None
    )
    raw_country = _clean_person_text(intake.get("tax_id_country")) or _clean_person_text(
        intake.get("country")
    )
    if not raw_country:
        raw_country = _clean_person_text(fallback_country)
    if not raw_country and person.tax_id_country:
        raw_country = person.tax_id_country

    last4 = _clean_person_text(intake.get("tax_id_last4"))
    if last4:
        digits = _digits_only(last4)
        if len(digits) >= 4 and not person.tax_id_last4:
            person.tax_id_last4 = digits[-4:]

    used_sin = (person.tax_id_type or raw_type or "").upper() == "SIN"
    tax_type = _infer_tax_id_type(explicit=raw_type, country=raw_country, used_sin=used_sin)
    if tax_type and not person.tax_id_type:
        person.tax_id_type = tax_type
    if raw_country and not person.tax_id_country:
        person.tax_id_country = raw_country[:10]


def apply_person_directory_fields_from_application(
    person: Person,
    app: PersonApplication,
    *,
    people_fields_base: dict[str, Any],
) -> None:
    """Copy scalar onboarding facts onto ``people`` (onboarding JSON/columns unchanged)."""
    intake = intake_for_directory_promotion(app)
    for field_name, value in people_fields_base.items():
        if value is not None and hasattr(person, field_name):
            setattr(person, field_name, value)

    optional_strings = {
        "middle_name": _clean_person_text(intake.get("middle_name")),
        "sex": _clean_person_text(intake.get("sex")),
        "height": _clean_person_text(intake.get("height")),
        "mobile_phone": _clean_person_text(intake.get("mobile_phone"))
        or _clean_person_text(intake.get("phone")),
        "home_phone": _clean_person_text(intake.get("home_phone")),
        "work_phone": _clean_person_text(intake.get("work_phone")),
        "phone": _clean_person_text(intake.get("whatsapp_phone")),
        "nationality": _clean_person_text(intake.get("nationality")),
        "emergency_contact_name": _clean_person_text(intake.get("emergency_contact_name")),
        "emergency_contact_relationship": _clean_person_text(
            intake.get("emergency_contact_relationship")
        ),
        "emergency_contact_phone": _clean_person_text(intake.get("emergency_contact_phone")),
        "years_experience": _clean_person_text(intake.get("years_experience")),
        "total_miles": _clean_person_text(intake.get("total_miles")),
        "equipment_types": _clean_person_text(intake.get("equipment_types")),
        "accidents_last_3_years": _clean_person_text(intake.get("accidents_last_3_years")),
        "violations_last_3_years": _clean_person_text(intake.get("violations_last_3_years")),
        "employment_relationship_type": _clean_person_text(intake.get("employment_relationship_type"))
        or _clean_person_text(intake.get("employment_type")),
        "driver_operating_subtype": _clean_person_text(intake.get("driver_operating_subtype")),
        "team_role_type": _clean_person_text(intake.get("team_role_type")),
        "equipment_contribution_type": _clean_person_text(intake.get("equipment_contribution_type")),
    }
    for field_name, value in optional_strings.items():
        if value is not None and hasattr(person, field_name):
            setattr(person, field_name, value)

    for field_name, raw in (
        ("date_of_birth", intake.get("date_of_birth")),
        ("hire_date", intake.get("hire_date")),
        ("termination_date", intake.get("termination_date")),
    ):
        parsed = _coerce_optional_date(raw)
        if parsed is not None and hasattr(person, field_name):
            setattr(person, field_name, parsed)

    from app.schemas.people_directory import (
        PeopleEmploymentHistoryEntry,
        PeoplePersonalReferenceEntry,
        normalize_employment_history_for_storage,
        normalize_personal_references_for_storage,
    )

    jobs = intake.get("jobs")
    if isinstance(jobs, list) and jobs:
        parsed_jobs = [
            PeopleEmploymentHistoryEntry.model_validate(row) for row in jobs if isinstance(row, dict)
        ]
        person.employment_history = normalize_employment_history_for_storage(parsed_jobs)
    refs = intake.get("refs")
    if isinstance(refs, list) and refs:
        parsed_refs = [
            PeoplePersonalReferenceEntry.model_validate(row) for row in refs if isinstance(row, dict)
        ]
        person.personal_references = normalize_personal_references_for_storage(parsed_refs)

    for bool_field, intake_key in (
        ("is_team_driver", "is_team_driver"),
        ("provides_own_truck", "provides_own_truck"),
        ("provides_own_trailer", "provides_own_trailer"),
        ("insurance_commercial_approved", "insurance_commercial_approved"),
        ("agree_info_accurate", "agree_info_accurate"),
        ("agree_background_check", "agree_background_check"),
        ("agree_dot_compliance", "agree_dot_compliance"),
    ):
        raw = intake.get(intake_key)
        if raw is None:
            continue
        if isinstance(raw, bool):
            setattr(person, bool_field, raw)
        elif isinstance(raw, str) and raw.strip().lower() in {"true", "1", "yes"}:
            setattr(person, bool_field, True)
        elif isinstance(raw, str) and raw.strip().lower() in {"false", "0", "no"}:
            setattr(person, bool_field, False)

    if (
        person.agree_info_accurate
        and person.agree_background_check
        and person.agree_dot_compliance
        and app.submitted_at is not None
    ):
        person.application_compliance_acknowledged_at = app.submitted_at

    apply_person_tax_metadata_from_intake(
        person,
        intake,
        app=app,
        fallback_country=intake_payload_scalar(intake, "address_country")
        or _clean_person_text(person.country),
    )


def promote_person_directory_from_application(
    person: Person,
    app: PersonApplication,
    *,
    people_fields_base: dict[str, Any],
) -> None:
    """Copy scalars + jobs/refs JSON onto ``people`` on first approve only.

    Caller must gate with ``person_already_linked_before_materialization`` — re-approve must not clobber
    People workspace edits (People SoT 3735bea).
    """
    from app.services.person_application_tax_pii import transfer_application_tax_to_person_on_approve

    apply_person_directory_fields_from_application(person, app, people_fields_base=people_fields_base)
    transfer_application_tax_to_person_on_approve(
        person,
        app,
        intake=dict(app.intake_payload or {}) if isinstance(app.intake_payload, dict) else {},
    )
