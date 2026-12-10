"""Person payee (payees.person_id) + compensation_profiles for combined-mode onboarding (no person_work_details writes)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.person_work_details import PersonWorkDetails
from app.models.enums import GrossCalcType, PayeeType, WorkerType
from app.models.payee import CompensationProfile, Payee
from app.models.person import Person
from app.models.person_application import PersonApplication
from app.schemas.person_compensation_setup import PersonCompensationSetupOut, PersonCompensationSetupWrite
from app.services.operational_driver_display import operational_driver_payee_display_name


COMPENSATION_CONFLICT_DETAILS: dict[str, str] = {
    "compensation_effective_from_in_past": "Compensation changes cannot start before today; earlier pay periods keep their rates.",
    "compensation_future_version_exists": "A later compensation change is already scheduled; edit that version's date instead.",
    "compensation_storage_unavailable": "Compensation cannot be saved yet: it needs the payroll tables, which are not built.",
    "driver_classification_unknown": "The employment type must be company driver, Driver Inc. or owner-operator before compensation can be saved.",
    "employment_type_required": "Choose the employment type (company driver, Driver Inc. or owner-operator) before saving compensation.",
    "person_not_found_for_compensation": "This person cannot receive compensation (not found or employment ended).",
}


async def compensation_storage_available(db: AsyncSession) -> bool:
    """True when the compensation tables exist in this tenant DB.

    Compensation is one model that needs the Payroll tables first (docs/payroll_settlements/MASTER.md §3A);
    until they exist every read returns empty and every write is refused with a clear 409, never a server error.
    """
    return bool(
        await db.scalar(
            text("SELECT to_regclass('payees') IS NOT NULL AND to_regclass('compensation_profiles') IS NOT NULL")
        )
    )


def _utc_today() -> date:
    return datetime.now(timezone.utc).date()


def worker_type_for_employment_relationship(employment_relationship_type: str | None) -> WorkerType:
    ert = (employment_relationship_type or "").strip().lower()
    if ert == "owner_operator":
        return WorkerType.OWNER_OPERATOR
    if ert == "employee":
        return WorkerType.EMPLOYEE
    if ert == "driver_inc":
        return WorkerType.DRIVER_INC
    raise ValueError("driver_classification_unknown")


def _profile_covers(p: CompensationProfile, work_date: date) -> bool:
    """effective_to is the inclusive last day of a version."""
    if p.effective_from > work_date:
        return False
    return p.effective_to is None or p.effective_to >= work_date


async def _get_person_for_compensation(db: AsyncSession, *, tenant_id: int, person_id: int) -> Person | None:
    """The person compensation is stored for: any job role, not terminated (Payroll MASTER §3A: one model for every
    Person, no Driver-row prerequisite)."""
    person = await db.scalar(select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id))
    if person is None or person.termination_date is not None:
        return None
    return person


async def get_payee_id_for_person(db: AsyncSession, *, tenant_id: int, person_id: int) -> int | None:
    payee = await _get_payee_for_person(db, tenant_id=tenant_id, person_id=person_id)
    return int(payee.id) if payee is not None else None


async def _employment_type_for_person(db: AsyncSession, *, tenant_id: int, person: Person) -> str | None:
    """The employment type on people; the old Driver Setup row is only a fallback for people hired before this."""
    ert = (person.employment_relationship_type or "").strip()
    if ert:
        return ert
    ext = await _get_driver_extension(db, tenant_id=tenant_id, person_id=int(person.id))
    return ext.employment_relationship_type if ext else None


def _person_display_name(person: Person) -> str:
    return f"{person.first_name} {person.last_name}".strip()


def _norm_name(value: str | None) -> str:
    return " ".join((value or "").split()).casefold()


async def _get_payee_for_person(db: AsyncSession, *, tenant_id: int, person_id: int) -> Payee | None:
    """Role-neutral payee lookup by payees.person_id."""
    return await db.scalar(select(Payee).where(Payee.tenant_id == tenant_id, Payee.person_id == person_id))


async def _find_or_create_payee_for_person(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    person: Person,
    worker_type: WorkerType | None,
) -> Payee:
    """Find the person's payee (or create it) and keep payees.person_id and the label current."""
    payee = await _get_payee_for_person(db, tenant_id=tenant_id, person_id=person_id)
    if payee is None:
        if worker_type is None:
            raise ValueError("employment_type_required")
        payee = Payee(
            tenant_id=tenant_id,
            payee_type=PayeeType.INDIVIDUAL,
            worker_type=worker_type,
            display_name=operational_driver_payee_display_name(person, person_id),
            person_id=person_id,
            is_active=True,
        )
        db.add(payee)
        await db.flush()
    else:
        if worker_type is not None:
            payee.worker_type = worker_type
        if payee.person_id is None:
            payee.person_id = person_id
        if person is not None:
            label = _person_display_name(person)
            if label and payee.display_name != label:
                payee.display_name = label
    await db.flush()
    return payee


async def _get_driver_extension(
    db: AsyncSession, *, tenant_id: int, person_id: int
) -> PersonWorkDetails | None:
    return await db.scalar(
        select(PersonWorkDetails).where(
            PersonWorkDetails.tenant_id == tenant_id,
            PersonWorkDetails.person_id == person_id,
        )
    )


async def select_compensation_profile_for_work_date(
    db: AsyncSession, *, tenant_id: int, payee_id: int, work_date: date
) -> CompensationProfile | None:
    """The single compensation version covering ``work_date`` (versions never overlap)."""
    return await db.scalar(
        select(CompensationProfile)
        .where(
            CompensationProfile.tenant_id == tenant_id,
            CompensationProfile.payee_id == payee_id,
            CompensationProfile.effective_from <= work_date,
            or_(CompensationProfile.effective_to.is_(None), CompensationProfile.effective_to >= work_date),
        )
        .order_by(CompensationProfile.effective_from.desc(), CompensationProfile.id.desc())
        .limit(1)
    )


async def _select_current_profile_for_payee(
    db: AsyncSession, *, tenant_id: int, payee_id: int
) -> CompensationProfile | None:
    return await select_compensation_profile_for_work_date(
        db, tenant_id=tenant_id, payee_id=payee_id, work_date=_utc_today()
    )


async def _next_scheduled_effective_from(
    db: AsyncSession, *, tenant_id: int, payee_id: int
) -> date | None:
    return await db.scalar(
        select(func.min(CompensationProfile.effective_from)).where(
            CompensationProfile.tenant_id == tenant_id,
            CompensationProfile.payee_id == payee_id,
            CompensationProfile.effective_from > _utc_today(),
        )
    )


async def _apply_person_compensation_write(
    db: AsyncSession,
    *,
    tenant_id: int,
    payee: Payee,
    payload: PersonCompensationSetupWrite,
) -> None:
    """Write an effective-dated compensation version for ``payee``.

    * ``effective_from`` defaults to today; past dates are rejected so history used by earlier
      pay periods is never rewritten.
    * Unchanged values on the covering version: no-op.
    * Version starting on the same date: corrected in place.
    * Otherwise the covering version is closed the day before and a new version starts.
    * A version starting after ``effective_from`` already exists: rejected (no overlap, no reorder).
    """
    gross = GrossCalcType(payload.gross_calc_type.value)
    cpm_empty = payload.cpm_empty
    if gross == GrossCalcType.CPM and cpm_empty is None:
        cpm_empty = payload.cpm_loaded

    today = _utc_today()
    start = payload.effective_from or today
    if start < today:
        raise ValueError("compensation_effective_from_in_past")

    values: dict[str, Any] = {
        "worker_type_snapshot": payee.worker_type,
        "gross_calc_type": gross,
        "percent_rate": payload.percent_rate,
        "cpm_loaded": payload.cpm_loaded,
        "cpm_empty": cpm_empty,
        "hourly_rate": payload.hourly_rate,
        "salary_amount": payload.salary_amount,
        "flat_amount": payload.flat_amount,
        "dispatch_fee_enabled": payload.dispatch_fee_enabled,
        "dispatch_fee_rate": payload.dispatch_fee_rate,
        "dispatch_fee_basis": (payload.dispatch_fee_basis or "GROSS").strip() or "GROSS",
        "settlement_frequency": payload.settlement_frequency,
        "participates_in_fuel_discount_program": payload.participates_in_fuel_discount_program,
    }

    versions = list(
        (
            await db.scalars(
                select(CompensationProfile)
                .where(
                    CompensationProfile.tenant_id == tenant_id,
                    CompensationProfile.payee_id == payee.id,
                )
                .order_by(CompensationProfile.effective_from.asc(), CompensationProfile.id.asc())
                .with_for_update()
            )
        ).all()
    )
    if any(v.effective_from > start for v in versions):
        raise ValueError("compensation_future_version_exists")
    covering = next((v for v in versions if _profile_covers(v, start)), None)

    values["currency"] = payload.currency or (covering.currency if covering is not None else None)
    # What was agreed at hiring (pay schedule, deductions) stays with a new version; Payroll reads it from there.
    agreed = covering.agreed_terms if covering is not None else None
    if payload.pay_weeks_behind is not None:
        agreed = {**(agreed or {}), "hold_weeks": payload.pay_weeks_behind}
    values["agreed_terms"] = agreed

    if covering is not None and all(getattr(covering, k) == v for k, v in values.items()):
        return
    if covering is not None and covering.effective_from == start:
        for k, v in values.items():
            setattr(covering, k, v)
        await db.flush()
        return

    new_effective_to = None
    if covering is not None:
        new_effective_to = covering.effective_to
        covering.effective_to = start - timedelta(days=1)
        await db.flush()
    db.add(
        CompensationProfile(
            tenant_id=tenant_id,
            payee_id=payee.id,
            effective_from=start,
            effective_to=new_effective_to,
            **values,
        )
    )
    await db.flush()


async def get_person_compensation_setup(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    include_provisional: bool = False,  # kept for callers; no Person exists before approval any more
) -> PersonCompensationSetupOut:
    person = await db.scalar(select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id))
    employment = await _employment_type_for_person(db, tenant_id=tenant_id, person=person) if person else None

    if not await compensation_storage_available(db):
        return PersonCompensationSetupOut(employment_relationship_type=employment)

    payee = await _get_payee_for_person(db, tenant_id=tenant_id, person_id=person_id)
    if payee is None:
        return PersonCompensationSetupOut(employment_relationship_type=employment)

    prof = await _select_current_profile_for_payee(db, tenant_id=tenant_id, payee_id=payee.id)
    scheduled = await _next_scheduled_effective_from(db, tenant_id=tenant_id, payee_id=payee.id)
    if not prof and scheduled:
        # Nothing in force yet (new hire): show the terms that start later, with their start date (owner 2026-12-10).
        prof = await db.scalar(select(CompensationProfile).where(
            CompensationProfile.tenant_id == tenant_id, CompensationProfile.payee_id == payee.id,
            CompensationProfile.effective_from == scheduled).order_by(CompensationProfile.id.desc()).limit(1))
    if not prof:
        return PersonCompensationSetupOut(
            payee_id=payee.id,
            worker_type=payee.worker_type.value,
            employment_relationship_type=employment,
            scheduled_change_effective_from=scheduled,
        )

    return PersonCompensationSetupOut(
        payee_id=payee.id,
        worker_type=payee.worker_type.value,
        gross_calc_type=prof.gross_calc_type.value,
        currency=prof.currency,
        percent_rate=prof.percent_rate,
        cpm_loaded=prof.cpm_loaded,
        cpm_empty=prof.cpm_empty,
        hourly_rate=prof.hourly_rate,
        salary_amount=prof.salary_amount,
        flat_amount=prof.flat_amount,
        settlement_frequency=prof.settlement_frequency.value,
        pay_weeks_behind=(prof.agreed_terms or {}).get("hold_weeks"),
        participates_in_fuel_discount_program=bool(
            getattr(prof, "participates_in_fuel_discount_program", False)
        ),
        dispatch_fee_enabled=prof.dispatch_fee_enabled,
        dispatch_fee_rate=prof.dispatch_fee_rate,
        dispatch_fee_basis=prof.dispatch_fee_basis,
        employment_relationship_type=employment,
        effective_from=prof.effective_from,
        scheduled_change_effective_from=scheduled,
    )


async def upsert_person_compensation_setup(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    payload: PersonCompensationSetupWrite,
    include_provisional: bool = False,  # kept for callers; ignored
) -> PersonCompensationSetupOut:
    if not await compensation_storage_available(db):
        raise ValueError("compensation_storage_unavailable")
    person = await _get_person_for_compensation(db, tenant_id=tenant_id, person_id=person_id)
    if person is None:
        raise ValueError("person_not_found_for_compensation")
    ert = await _employment_type_for_person(db, tenant_id=tenant_id, person=person)
    if not ert:
        raise ValueError("employment_type_required")
    worker_type = worker_type_for_employment_relationship(ert)

    payee = await _find_or_create_payee_for_person(
        db, tenant_id=tenant_id, person_id=person_id, person=person, worker_type=worker_type
    )

    await _apply_person_compensation_write(db, tenant_id=tenant_id, payee=payee, payload=payload)
    return await get_person_compensation_setup(db, tenant_id=tenant_id, person_id=person_id)


async def apply_people_workspace_compensation_correction(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    payload: PersonCompensationSetupWrite,
) -> None:
    """
    People workspace: correct payee + open compensation profile for any person (any job role).

    * The person must exist and not be terminated; no DRIVER role or Driver Setup is needed.
    * The payee's worker type follows ``people.employment_relationship_type`` (the approver's choice).
    """
    if not await compensation_storage_available(db):
        raise ValueError("compensation_storage_unavailable")
    person = await _get_person_for_compensation(db, tenant_id=tenant_id, person_id=person_id)
    if person is None:
        raise ValueError("person_not_found_for_compensation")
    ert = await _employment_type_for_person(db, tenant_id=tenant_id, person=person)
    worker_type = worker_type_for_employment_relationship(ert) if ert else None
    payee = await _find_or_create_payee_for_person(
        db, tenant_id=tenant_id, person_id=person_id, person=person, worker_type=worker_type
    )

    await _apply_person_compensation_write(db, tenant_id=tenant_id, payee=payee, payload=payload)


_PAY_AMOUNT_AUDIT_FIELDS = frozenset(
    {"percent_rate", "cpm_loaded", "cpm_empty", "hourly_rate", "salary_amount", "flat_amount", "dispatch_fee_rate"}
)


def fuel_option_audit_value(choice: Any | None) -> dict[str, Any] | None:
    """Fuel option for tenant audit: the mode is kept, discount values are never stored (as for pay amounts)."""
    if choice is None:
        return None
    return {
        k: ("not recorded" if k != "pricing_mode" and v is not None else v)
        for k, v in choice.model_dump(mode="json").items()
    }


def compensation_setup_audit_diff(
    before: PersonCompensationSetupOut,
    after: PersonCompensationSetupOut,
) -> dict[str, dict[str, Any]]:
    """Which fields changed, for tenant audit (JSON-serializable). Pay amounts are never stored: audit reads do not
    restrict finance_sensitive yet."""
    keys = (
        "payee_id",
        "worker_type",
        "gross_calc_type",
        "currency",
        "percent_rate",
        "cpm_loaded",
        "cpm_empty",
        "hourly_rate",
        "salary_amount",
        "flat_amount",
        "settlement_frequency",
        "pay_weeks_behind",
        "participates_in_fuel_discount_program",
        "dispatch_fee_enabled",
        "dispatch_fee_rate",
        "dispatch_fee_basis",
        "effective_from",
        "scheduled_change_effective_from",
    )
    bd = before.model_dump(mode="json")
    ad = after.model_dump(mode="json")
    changed: dict[str, dict[str, Any]] = {}
    for k in keys:
        if bd.get(k) != ad.get(k):
            if k in _PAY_AMOUNT_AUDIT_FIELDS:
                changed[k] = {"before": "not recorded", "after": "not recorded"}
            else:
                changed[k] = {"before": bd.get(k), "after": ad.get(k)}
    return changed


def compensation_profile_meets_onboarding_minimum(prof: CompensationProfile) -> bool:
    """True when gross model has the required primary rate fields populated."""
    g = prof.gross_calc_type
    if g == GrossCalcType.PERCENT_REVENUE:
        return prof.percent_rate is not None and 0 < prof.percent_rate <= 1
    if g == GrossCalcType.CPM:
        return prof.cpm_loaded is not None and prof.cpm_loaded > 0
    if g == GrossCalcType.HOURLY:
        return prof.hourly_rate is not None and prof.hourly_rate > 0
    if g == GrossCalcType.SALARY:
        return prof.salary_amount is not None and prof.salary_amount > 0
    if g == GrossCalcType.FLAT_PER_LOAD:
        return prof.flat_amount is not None and prof.flat_amount > 0
    return False


async def assert_combined_application_onboarding_ready(
    db: AsyncSession,
    *,
    tenant_id: int,
    app: PersonApplication,
) -> None:
    """Raise ValueError with a stable code when what the final approver must pick is incomplete.

    Applies to every application type (Onboarding MASTER §1.9). Before approval there is no Person (§1.0), so the
    saved answers are read from the application JSON: the employment type; Driver Setup only for the Driver form;
    compensation once the compensation tables exist (§1.8).
    """
    from pydantic import ValidationError

    from app.services.person_application_setup import parse_compensation, parse_employment

    try:
        emp = parse_employment(app)
    except ValidationError:
        emp = None
    if emp is None:
        raise ValueError("onboarding_employment_type_missing")

    if not await compensation_storage_available(db):
        return  # no compensation tables yet: nothing to require (Onboarding MASTER §1.8)
    try:
        comp = parse_compensation(app)
    except ValidationError:
        comp = None
    if comp is None:
        raise ValueError("onboarding_compensation_incomplete")
