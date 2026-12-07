"""People directory service: read models (split from people_workspace.py, row 8)."""

from __future__ import annotations

import logging
from datetime import timezone
from decimal import Decimal
from typing import Any
from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.person_work_details import PersonWorkDetails
from app.models.person import PEOPLE_STATUS_ACTIVE, PEOPLE_STATUS_SUSPENDED, PEOPLE_STATUSES, Person, PersonRole
from app.models.tenant_auth import TenantUser
from app.schemas.people_directory import CompensationSummary, PersonWorkDetailsSummary, LinkedPersonApplicationSummary, OperationalDriverSummary, PeopleDetailOut, PeopleListItemOut, PersonCredentialOut, PersonRoleSummary
from app.models.person_credential import CREDENTIAL_TYPE_CDL, CREDENTIAL_TYPE_DOT_MEDICAL
from app.services.person_credentials import cdl_state_from_credential, current_credential, dot_medical_expiry_from_credential, list_credentials_for_person
from app.services.people_directory.approval import _digits_only
from app.services.people_directory.documents import batch_latest_hire_packets_for_people, hire_packet_linked_application_summary, load_people_hire_packet_for_person


logger = logging.getLogger(__name__)


def person_primary_phone_for_display(person: Person) -> str | None:
    """Dispatch/People list hint: prefer ``mobile_phone``, then home/work, then legacy ``phone``."""
    for attr in ("mobile_phone", "home_phone", "work_phone", "phone"):
        raw = getattr(person, attr, None)
        if isinstance(raw, str) and raw.strip():
            return raw.strip()
    return None


OPERATIONAL_DRIVER_ROLE_CODE = "DRIVER"


def dispatch_roster_stmt(*, tenant_id: int, include_inactive: bool):
    """Dispatch roster: people holding the DRIVER role. Default: ACTIVE people with an active DRIVER role.

    The roster id is the Person id (``drivers`` table retired); assignment uses it directly.
    """
    has_driver_role = exists(
        select(1)
        .select_from(PersonRole)
        .where(
            PersonRole.tenant_id == Person.tenant_id,
            PersonRole.person_id == Person.id,
            func.upper(PersonRole.role_code) == OPERATIONAL_DRIVER_ROLE_CODE,
            *([] if include_inactive else [PersonRole.is_active.is_(True)]),
        )
    )
    stmt = select(Person).where(Person.tenant_id == tenant_id, has_driver_role)
    if not include_inactive:
        stmt = stmt.where(Person.status == PEOPLE_STATUS_ACTIVE, Person.termination_date.is_(None))
    return stmt.order_by(Person.id.desc())


def person_to_roster_row(person: Person, cdl: object | None = None):
    """Roster list row for a Person (``DriverListOut`` shape; id == person_id)."""
    from types import SimpleNamespace

    from app.schemas.driver import driver_row_to_list_out

    stub = SimpleNamespace(
        id=int(person.id),
        person_id=int(person.id),
        hire_date=person.hire_date,
        termination_date=person.termination_date,
        is_active=person.status == PEOPLE_STATUS_ACTIVE,
    )
    return driver_row_to_list_out(stub, person=person, cdl=cdl)


def trip_driver_display_name(first_name: str | None, last_name: str | None) -> str | None:
    """Read-model label for a Trip's driver. Does not write Load assignment columns."""
    name = " ".join(part for part in ((first_name or "").strip(), (last_name or "").strip()) if part)
    return name or None


def trip_driver_display_name_from_join(
    *,
    driver_person_id: int | None,
    driver_first: str | None,
    driver_last: str | None,
    person_first: str | None,
    person_last: str | None,
) -> str | None:
    """Prefer ``people`` name when the operational driver row is People-linked."""
    if driver_person_id is not None and person_first is not None:
        return trip_driver_display_name(person_first, person_last)
    return trip_driver_display_name(driver_first, driver_last)


async def overlay_nested_drivers_on_load_responses(
    db: AsyncSession,
    tenant_id: int,
    items: list,
) -> list:
    """Fill ``LoadResponse.driver`` (nested assigned Person) from People when the legacy snapshot has a person_id."""
    from app.schemas.load import LoadResponse
    from app.services.trips import _nd_from_person

    if not items:
        return items
    person_ids: set[int] = set()
    for item in items:
        if isinstance(item, LoadResponse) and item.person_id is not None:
            person_ids.add(int(item.person_id))
    if not person_ids:
        return items
    people_by_id = {
        int(p.id): p
        for p in (
            await db.scalars(select(Person).where(Person.tenant_id == tenant_id, Person.id.in_(person_ids)))
        ).all()
    }
    out: list = []
    for item in items:
        if not isinstance(item, LoadResponse) or item.person_id is None:
            out.append(item)
            continue
        person = people_by_id.get(int(item.person_id))
        if person is None:
            out.append(item)
            continue
        out.append(item.model_copy(update={"driver": _nd_from_person(person)}))
    return out


def _dec_str(v: Decimal | None) -> str | None:
    if v is None:
        return None
    return format(v, "f").rstrip("0").rstrip(".") if "." in format(v, "f") else str(v)


PEOPLE_PATCH_NON_NULL_BOOLEAN_FIELDS: frozenset[str] = frozenset(
    {
        "is_team_driver",
        "provides_own_truck",
        "provides_own_trailer",
        "insurance_commercial_approved",
        "agree_info_accurate",
        "agree_background_check",
        "agree_dot_compliance",
    }
)


def validate_people_core_patch_field_value(key: str, new_val: object) -> None:
    """Map invalid PATCH payloads to stable ValueError codes (router → HTTP 422)."""
    if key in ("first_name", "last_name"):
        if new_val is None or (isinstance(new_val, str) and not str(new_val).strip()):
            raise ValueError(f"{key}_cannot_be_empty")
    if key in PEOPLE_PATCH_NON_NULL_BOOLEAN_FIELDS and new_val is None:
        raise ValueError(f"{key}_cannot_be_null")
    if key == "tax_id_last4" and new_val is not None:
        digits = _digits_only(str(new_val))
        if len(digits) != 4:
            raise ValueError("tax_id_last4_invalid")
    if key == "tax_id_type" and new_val is not None:
        norm = str(new_val).strip().upper()
        if norm and norm not in {"SSN", "SIN"}:
            raise ValueError("tax_id_type_invalid")


async def person_has_driver_role(db: AsyncSession, *, tenant_id: int, person_id: int) -> bool:
    """True when the person holds (or held) the DRIVER role, active or not."""
    row = await db.scalar(
        select(PersonRole.id)
        .where(
            PersonRole.tenant_id == tenant_id,
            PersonRole.person_id == person_id,
            func.upper(PersonRole.role_code) == "DRIVER",
        )
        .limit(1)
    )
    return row is not None


async def person_has_active_driver_role(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
) -> bool:
    row = await db.scalar(
        select(PersonRole.id).where(
            PersonRole.tenant_id == tenant_id,
            PersonRole.person_id == person_id,
            PersonRole.is_active.is_(True),
            func.upper(PersonRole.role_code) == "DRIVER",
        )
    )
    return row is not None


def summarize_active_person_roles(active_rows: list[PersonRole]) -> tuple[list[str], str | None]:
    """List-oriented active roles: primary first, then newest attach, then role_code, id (stable).

    Caller passes **active** `PersonRole` rows only (``is_active`` is True).
    """
    if not active_rows:
        return [], None

    def _key(r: PersonRole) -> tuple[bool, float, str, int]:
        ca = r.created_at
        if ca is None:
            ts = 0.0
        elif ca.tzinfo is None:
            ts = ca.replace(tzinfo=timezone.utc).timestamp()
        else:
            ts = ca.timestamp()
        return (bool(r.is_primary), ts, r.role_code, int(r.id))

    ordered = sorted(active_rows, key=_key, reverse=True)
    codes = [r.role_code for r in ordered]
    primary = next((r.role_code for r in ordered if r.is_primary), None)
    return codes, primary


async def build_people_list_items_out(
    db: AsyncSession,
    *,
    tenant_id: int,
    people: list[Person],
    owner_person_ids: set[int] | None = None,
) -> list[PeopleListItemOut]:
    """Batch-load active roles for list rows (no N+1)."""
    if not people:
        return []
    ids = [int(p.id) for p in people]
    role_result = await db.scalars(
        select(PersonRole).where(
            PersonRole.tenant_id == tenant_id,
            PersonRole.person_id.in_(ids),
            PersonRole.is_active.is_(True),
        )
    )
    by_pid: dict[int, list[PersonRole]] = {}
    for pr in role_result.all():
        by_pid.setdefault(int(pr.person_id), []).append(pr)

    packets_by_pid = await batch_latest_hire_packets_for_people(db, tenant_id=tenant_id, person_ids=ids)

    out: list[PeopleListItemOut] = []
    for p in people:
        pid = int(p.id)
        codes, primary = summarize_active_person_roles(by_pid.get(pid, []))
        is_owner = bool(owner_person_ids and pid in owner_person_ids)
        packet_row = packets_by_pid.get(pid)
        latest_app_summary = hire_packet_linked_application_summary(packet_row) if packet_row is not None else None
        base = PeopleListItemOut.model_validate(p)
        out.append(
            base.model_copy(
                update={
                    "phone": person_primary_phone_for_display(p),
                    "active_role_codes": codes,
                    "primary_role_code": primary,
                    "latest_application": latest_app_summary,
                    "is_owner": is_owner,
                }
            )
        )
    return out


async def build_people_detail_out(
    db: AsyncSession,
    *,
    tenant_id: int,
    person: Person,
) -> PeopleDetailOut:
    login_tenant_user_id = await db.scalar(
        select(TenantUser.id).where(TenantUser.tenant_id == tenant_id, TenantUser.person_id == person.id)
    )
    roles_result = await db.scalars(
        select(PersonRole).where(
            PersonRole.tenant_id == tenant_id,
            PersonRole.person_id == person.id,
        )
    )
    role_rows = list(roles_result.all())
    # Stable ordering: active first, primary first, newest attached first, then id desc.

    def _role_sort_key(r: PersonRole) -> tuple[bool, bool, float, int]:
        ca = r.created_at
        if ca is None:
            ts = 0.0
        else:
            if ca.tzinfo is None:
                ca = ca.replace(tzinfo=timezone.utc)
            ts = ca.timestamp()
        return (bool(r.is_active), bool(r.is_primary), ts, int(r.id))

    role_rows.sort(key=_role_sort_key, reverse=True)
    roles = [
        PersonRoleSummary(
            id=int(r.id),
            role_code=r.role_code,
            is_primary=bool(r.is_primary),
            is_active=bool(r.is_active),
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in role_rows
    ]

    active_rows = [r for r in role_rows if r.is_active]
    active_role_codes, primary_role_code = summarize_active_person_roles(active_rows)

    ext = await db.scalar(
        select(PersonWorkDetails).where(
            PersonWorkDetails.tenant_id == tenant_id,
            PersonWorkDetails.person_id == person.id,
        )
    )
    driver_ext: PersonWorkDetailsSummary | None = None
    if ext:
        driver_ext = PersonWorkDetailsSummary(
            employment_relationship_type=ext.employment_relationship_type,
            driver_operating_subtype=ext.driver_operating_subtype,
            is_team_driver=bool(ext.is_team_driver),
            provides_own_truck=bool(ext.provides_own_truck),
            provides_own_trailer=bool(ext.provides_own_trailer),
            equipment_contribution_type=ext.equipment_contribution_type,
            insurance_commercial_approved=bool(ext.insurance_commercial_approved),
        )

    operational: list[OperationalDriverSummary] = []
    if await person_has_driver_role(db, tenant_id=tenant_id, person_id=int(person.id)):
        from app.models.payee import Payee
        from app.services.person_compensation_setup import compensation_storage_available

        payee_id = (
            await db.scalar(
                select(Payee.id).where(Payee.tenant_id == tenant_id, Payee.person_id == person.id).limit(1)
            )
            if await compensation_storage_available(db)
            else None
        )
        operational.append(
            OperationalDriverSummary(
                driver_id=int(person.id),
                is_active=person.status == PEOPLE_STATUS_ACTIVE and person.termination_date is None,
                first_name=person.first_name,
                last_name=person.last_name,
                payee_id=int(payee_id) if payee_id is not None else None,
            )
        )

    from app.services.person_compensation_setup import get_person_compensation_setup

    comp_raw = await get_person_compensation_setup(db, tenant_id=tenant_id, person_id=int(person.id))
    compensation = CompensationSummary(
        payee_id=comp_raw.payee_id,
        worker_type=comp_raw.worker_type,
        gross_calc_type=comp_raw.gross_calc_type,
        hourly_rate=_dec_str(comp_raw.hourly_rate) if comp_raw.hourly_rate is not None else None,
        cpm_loaded=_dec_str(comp_raw.cpm_loaded) if comp_raw.cpm_loaded is not None else None,
        cpm_empty=_dec_str(comp_raw.cpm_empty) if comp_raw.cpm_empty is not None else None,
        percent_rate=_dec_str(comp_raw.percent_rate) if comp_raw.percent_rate is not None else None,
        salary_amount=_dec_str(comp_raw.salary_amount) if comp_raw.salary_amount is not None else None,
        flat_amount=_dec_str(comp_raw.flat_amount) if comp_raw.flat_amount is not None else None,
        settlement_frequency=comp_raw.settlement_frequency,
        participates_in_fuel_discount_program=comp_raw.participates_in_fuel_discount_program,
        dispatch_fee_enabled=comp_raw.dispatch_fee_enabled,
        dispatch_fee_rate=_dec_str(comp_raw.dispatch_fee_rate),
        dispatch_fee_basis=comp_raw.dispatch_fee_basis,
        effective_from=comp_raw.effective_from,
        scheduled_change_effective_from=comp_raw.scheduled_change_effective_from,
    )

    hire_packet = await load_people_hire_packet_for_person(
        db, tenant_id=tenant_id, person_id=int(person.id)
    )
    latest_application: LinkedPersonApplicationSummary | None = None
    if hire_packet is not None:
        latest_application = hire_packet_linked_application_summary(hire_packet)

    cred_rows = await list_credentials_for_person(db, tenant_id=tenant_id, person_id=int(person.id))
    cdl = await current_credential(
        db, tenant_id=tenant_id, person_id=int(person.id), credential_type=CREDENTIAL_TYPE_CDL
    )
    dot = await current_credential(
        db, tenant_id=tenant_id, person_id=int(person.id), credential_type=CREDENTIAL_TYPE_DOT_MEDICAL
    )
    cdl_fields = cdl_state_from_credential(cdl)
    dot_expiry = dot_medical_expiry_from_credential(dot)
    credentials_out = [PersonCredentialOut.model_validate(row) for row in cred_rows]
    from app.services.person_credentials import CREDENTIAL_TYPE_CDL_TEMPORARY, temporary_verification_state

    for row, out in zip(cred_rows, credentials_out):
        if row.credential_type == CREDENTIAL_TYPE_CDL_TEMPORARY and row.is_current:
            out.verification_state = await temporary_verification_state(db, tenant_id, int(person.id), row)

    return PeopleDetailOut(
        id=int(person.id),
        tenant_id=int(person.tenant_id),
        user_id=str(person.user_id),
        employee_number=person.employee_number,
        employee_id=person.employee_id,
        first_name=person.first_name,
        last_name=person.last_name,
        middle_name=person.middle_name,
        date_of_birth=person.date_of_birth,
        sex=person.sex,
        height=person.height,
        phone=person_primary_phone_for_display(person),
        mobile_phone=person.mobile_phone,
        home_phone=person.home_phone,
        work_phone=person.work_phone,
        emergency_contact_name=person.emergency_contact_name,
        emergency_contact_relationship=person.emergency_contact_relationship,
        emergency_contact_phone=person.emergency_contact_phone,
        nationality=person.nationality,
        tax_id_last4=person.tax_id_last4,
        tax_id_type=person.tax_id_type,
        tax_id_country=person.tax_id_country,
        driver_license_number=cdl_fields["driver_license_number"],
        license_region=cdl_fields["license_region"],
        license_issuing_country=cdl_fields["license_issuing_country"],
        license_issue_date=cdl_fields["license_issue_date"],
        license_expiry=cdl_fields["license_expiry"],
        cdl_class=cdl_fields["cdl_class"],
        endorsements=cdl_fields["endorsements"],
        restrictions=cdl_fields["restrictions"],
        conditions=cdl_fields["conditions"],
        dot_medical_card_expiry=dot_expiry,
        years_experience=person.years_experience,
        total_miles=person.total_miles,
        equipment_types=person.equipment_types,
        accidents_last_3_years=person.accidents_last_3_years,
        violations_last_3_years=person.violations_last_3_years,
        employment_relationship_type=person.employment_relationship_type,
        driver_operating_subtype=person.driver_operating_subtype,
        is_team_driver=person.is_team_driver,
        team_role_type=person.team_role_type,
        provides_own_truck=person.provides_own_truck,
        provides_own_trailer=person.provides_own_trailer,
        equipment_contribution_type=person.equipment_contribution_type,
        insurance_commercial_approved=person.insurance_commercial_approved,
        hire_date=person.hire_date,
        termination_date=person.termination_date,
        agree_info_accurate=person.agree_info_accurate,
        agree_background_check=person.agree_background_check,
        agree_dot_compliance=person.agree_dot_compliance,
        application_compliance_acknowledged_at=person.application_compliance_acknowledged_at,
        employment_history=person.employment_history,
        personal_references=person.personal_references,
        email=person.email,
        city=person.city,
        region=person.region,
        status=str(person.status or PEOPLE_STATUS_ACTIVE),
        created_at=person.created_at,
        updated_at=person.updated_at,
        active_role_codes=active_role_codes,
        primary_role_code=primary_role_code,
        street_address=person.street_address,
        postal_code=person.postal_code,
        zip_code=person.zip_code,
        country=person.country,
        notes=person.notes,
        platform_user_id=person.platform_user_id,
        tenant_user_id=login_tenant_user_id,
        roles=roles,
        person_work_details=driver_ext,
        operational_drivers=operational,
        compensation=compensation,
        latest_application=latest_application,
        credentials=credentials_out,
    )


def normalize_user_id_search_term(term: str) -> str | None:
    """Exact-match user_id search: optional truckerp| prefix, 24 hex (case-insensitive)."""
    raw = term.strip()
    if raw.lower().startswith("truckerp|"):
        raw = raw.split("|", 1)[1].strip()
    if len(raw) != 24:
        return None
    lowered = raw.lower()
    if not all(c in "0123456789abcdef" for c in lowered):
        return None
    return lowered


def people_search_filter(stmt: Any, *, q: str) -> Any:
    """Apply case-insensitive search on name / email / phone; exact match on employee_number and user_id."""
    term = q.strip()
    pattern = f"%{term}%"
    clauses = [
        Person.first_name.ilike(pattern),
        Person.last_name.ilike(pattern),
        Person.middle_name.ilike(pattern),
        Person.email.ilike(pattern),
        Person.phone.ilike(pattern),
        Person.mobile_phone.ilike(pattern),
        Person.home_phone.ilike(pattern),
        Person.work_phone.ilike(pattern),
    ]
    if term.isdigit():
        clauses.append(Person.employee_number == int(term))
    elif term[:1].upper() in ("E", "O") and term[1:].isdigit():  # Employee ID with its series letter
        clauses.append(
            and_(Person.employee_id_series == term[:1].upper(), Person.employee_number == int(term[1:]))
        )
    user_id_term = normalize_user_id_search_term(term)
    if user_id_term is not None:
        clauses.append(Person.user_id == user_id_term)
    return stmt.where(or_(*clauses))


def people_default_list_filter(stmt: Any) -> Any:
    """Default People list: ACTIVE + SUSPENDED (excludes DISABLED)."""
    return stmt.where(
        Person.status.in_((PEOPLE_STATUS_ACTIVE, PEOPLE_STATUS_SUSPENDED))
    )


def people_active_only_filter(stmt: Any) -> Any:
    """Backward-compatible alias — default list excludes DISABLED only."""
    return people_default_list_filter(stmt)


def person_is_active(person: Person) -> bool:
    return str(person.status or "") == PEOPLE_STATUS_ACTIVE


def assert_person_active_for_ordinary_use(person: Person) -> None:
    """Raise ValueError when person is not ACTIVE (callers map to HTTP 409).

    New operational assignments require ACTIVE. SUSPENDED and DISABLED are rejected.
    Login LOCKED remains a separate account concern.
    """
    if not person_is_active(person):
        raise ValueError("person_not_active")


async def set_person_status(
    db: AsyncSession,
    *,
    person: Person,
    new_status: str,
    reason: str | None,
) -> dict[str, Any]:
    """Apply ACTIVE/SUSPENDED/DISABLED transition; return audit changed snapshot."""
    if new_status not in PEOPLE_STATUSES:
        raise ValueError("invalid_people_status")
    old = str(person.status or PEOPLE_STATUS_ACTIVE)
    if old == new_status:
        return {}
    person.status = new_status
    changed: dict[str, Any] = {
        "status": {"before": old, "after": new_status},
    }
    if reason is not None:
        changed["reason"] = {"before": None, "after": reason}
    return changed
