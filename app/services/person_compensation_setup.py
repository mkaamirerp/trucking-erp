"""Person payee (payees.person_id) + compensation_profiles for combined-mode onboarding (no person_work_details writes)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.person_work_details import PersonWorkDetails
from app.models.enums import GrossCalcType, PayeeType, WorkerType
from app.models.payee import CompensationProfile, Payee
from app.models.person import PEOPLE_STATUS_ACTIVE, Person, PersonRole
from app.models.person_application import PersonApplication
from app.schemas.person_compensation_setup import PersonCompensationSetupOut, PersonCompensationSetupWrite
from app.services.operational_driver_display import operational_driver_payee_display_name


COMPENSATION_CONFLICT_DETAILS: dict[str, str] = {
    "compensation_effective_from_in_past": "Compensation changes cannot start before today; earlier pay periods keep their rates.",
    "compensation_future_version_exists": "A later compensation change is already scheduled; edit that version's date instead.",
    "compensation_storage_unavailable": "Compensation cannot be saved yet: it needs the payroll tables, which are not built.",
    "driver_classification_unknown": "Driver classification must be company driver or owner-operator before compensation can be saved.",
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
        return WorkerType.OWNER_OPERATOR_LEASED_ON
    if ert == "company_driver":
        return WorkerType.EMPLOYEE_DRIVER
    raise ValueError("driver_classification_unknown")


def _profile_covers(p: CompensationProfile, work_date: date) -> bool:
    """effective_to is the inclusive last day of a version."""
    if p.effective_from > work_date:
        return False
    return p.effective_to is None or p.effective_to >= work_date


async def _get_operational_driver_for_person(
    db: AsyncSession, *, tenant_id: int, person_id: int, include_provisional: bool = False
) -> Person | None:
    """The person when they are a working driver (the ``drivers`` table is retired): ACTIVE, not terminated,
    with an active DRIVER role. ``include_provisional`` (application-scoped callers, combined-mode setup before
    approval) only requires a non-terminated person who holds the DRIVER role, active or not."""
    person = await db.scalar(select(Person).where(Person.tenant_id == tenant_id, Person.id == person_id))
    if person is None or person.termination_date is not None:
        return None
    role_stmt = select(PersonRole.id).where(
        PersonRole.tenant_id == tenant_id,
        PersonRole.person_id == person_id,
        func.upper(PersonRole.role_code) == "DRIVER",
    )
    if include_provisional:
        return person if await db.scalar(role_stmt.limit(1)) is not None else None
    if person.status != PEOPLE_STATUS_ACTIVE:
        return None
    return person if await db.scalar(role_stmt.where(PersonRole.is_active.is_(True)).limit(1)) is not None else None


def _person_display_name(person: Person) -> str:
    return f"{person.first_name} {person.last_name}".strip()


def _norm_name(value: str | None) -> str:
    return " ".join((value or "").split()).casefold()


async def _get_payee_for_person(
    db: AsyncSession, *, tenant_id: int, person_id: int, op_driver: Person | None = None
) -> Payee | None:
    """Role-neutral payee lookup by payees.person_id."""
    return await db.scalar(select(Payee).where(Payee.tenant_id == tenant_id, Payee.person_id == person_id))


async def _find_or_create_payee_for_person(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    op_driver: Person,
    worker_type: WorkerType | None,
) -> Payee:
    """Find the person's payee (or create it) and keep payees.person_id and the label current."""
    person = op_driver if int(op_driver.tenant_id) == tenant_id and int(op_driver.id) == person_id else None
    payee = await _get_payee_for_person(db, tenant_id=tenant_id, person_id=person_id)
    if payee is None:
        if worker_type is None:
            raise ValueError("driver_classification_required_for_payee")
        payee = Payee(
            tenant_id=tenant_id,
            payee_type=PayeeType.DRIVER,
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
    include_provisional: bool = False,
) -> PersonCompensationSetupOut:
    ext = await _get_driver_extension(db, tenant_id=tenant_id, person_id=person_id)
    employment = ext.employment_relationship_type if ext else None

    if not await compensation_storage_available(db):
        return PersonCompensationSetupOut(employment_relationship_type=employment)

    op_driver = await _get_operational_driver_for_person(
        db, tenant_id=tenant_id, person_id=person_id, include_provisional=include_provisional
    )
    payee = await _get_payee_for_person(db, tenant_id=tenant_id, person_id=person_id, op_driver=op_driver)
    if payee is None:
        return PersonCompensationSetupOut(employment_relationship_type=employment)

    prof = await _select_current_profile_for_payee(db, tenant_id=tenant_id, payee_id=payee.id)
    scheduled = await _next_scheduled_effective_from(db, tenant_id=tenant_id, payee_id=payee.id)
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
        percent_rate=prof.percent_rate,
        cpm_loaded=prof.cpm_loaded,
        cpm_empty=prof.cpm_empty,
        hourly_rate=prof.hourly_rate,
        salary_amount=prof.salary_amount,
        flat_amount=prof.flat_amount,
        settlement_frequency=prof.settlement_frequency.value,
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
    include_provisional: bool = False,
) -> PersonCompensationSetupOut:
    if not await compensation_storage_available(db):
        raise ValueError("compensation_storage_unavailable")
    ext = await _get_driver_extension(db, tenant_id=tenant_id, person_id=person_id)
    if ext is None:
        raise ValueError("person_work_details_required")
    worker_type = worker_type_for_employment_relationship(ext.employment_relationship_type)

    op_driver = await _get_operational_driver_for_person(
        db, tenant_id=tenant_id, person_id=person_id, include_provisional=include_provisional
    )
    if not op_driver:
        raise ValueError("operational_driver_missing")

    payee = await _find_or_create_payee_for_person(
        db, tenant_id=tenant_id, person_id=person_id, op_driver=op_driver, worker_type=worker_type
    )

    await _apply_person_compensation_write(db, tenant_id=tenant_id, payee=payee, payload=payload)
    return await get_person_compensation_setup(
        db, tenant_id=tenant_id, person_id=person_id, include_provisional=include_provisional
    )


async def apply_people_workspace_compensation_correction(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    payload: PersonCompensationSetupWrite,
) -> None:
    """
    People workspace: correct payee + open compensation profile for the person's active operational driver.

    * Requires the person to be an active driver (ACTIVE, active DRIVER role).
    * If the person has no payee, creates one only when `person_work_details` exists (worker type).
    * If payee exists and extension exists, refreshes `payees.worker_type` from extension; if extension is missing,
      leaves `payees.worker_type` unchanged (correction-only path).
    """
    if not await compensation_storage_available(db):
        raise ValueError("compensation_storage_unavailable")
    op_driver = await _get_operational_driver_for_person(db, tenant_id=tenant_id, person_id=person_id)
    if not op_driver:
        raise ValueError("operational_driver_missing")

    ext = await _get_driver_extension(db, tenant_id=tenant_id, person_id=person_id)

    worker_type = worker_type_for_employment_relationship(ext.employment_relationship_type) if ext is not None else None
    payee = await _find_or_create_payee_for_person(
        db, tenant_id=tenant_id, person_id=person_id, op_driver=op_driver, worker_type=worker_type
    )

    await _apply_person_compensation_write(db, tenant_id=tenant_id, payee=payee, payload=payload)


def compensation_setup_audit_diff(
    before: PersonCompensationSetupOut,
    after: PersonCompensationSetupOut,
) -> dict[str, dict[str, Any]]:
    """Field-level before/after for tenant audit (JSON-serializable)."""
    keys = (
        "payee_id",
        "worker_type",
        "gross_calc_type",
        "percent_rate",
        "cpm_loaded",
        "cpm_empty",
        "hourly_rate",
        "salary_amount",
        "flat_amount",
        "settlement_frequency",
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
    """Raise ValueError with stable code if DRIVER+combined mandatory blocks are incomplete.

    Before approval there is no Person (Onboarding MASTER §1.0): the setup cards are read from the application JSON.
    """
    if not app.person_id:
        from pydantic import ValidationError

        from app.services.person_application_setup import parse_compensation, parse_work_details

        try:
            wd = parse_work_details(app)
        except ValidationError:
            wd = None
        if wd is None:
            raise ValueError("onboarding_driver_configuration_incomplete")
        if not await compensation_storage_available(db):
            return  # no compensation tables yet: nothing to require (Onboarding MASTER §1.8)
        try:
            comp = parse_compensation(app)
        except ValidationError:
            comp = None
        if comp is None:
            raise ValueError("onboarding_compensation_incomplete")
        return

    ext = await _get_driver_extension(db, tenant_id=tenant_id, person_id=int(app.person_id))
    if ext is None:
        raise ValueError("onboarding_driver_configuration_incomplete")

    op_driver = await _get_operational_driver_for_person(
        db, tenant_id=tenant_id, person_id=int(app.person_id), include_provisional=True
    )
    if not op_driver:
        raise ValueError("onboarding_operational_driver_missing")

    if not await compensation_storage_available(db):
        # No compensation tables yet (payroll not built): nothing to require, so approval must not be blocked.
        return

    person_id = int(app.person_id)
    payee = await _get_payee_for_person(db, tenant_id=tenant_id, person_id=person_id, op_driver=op_driver)
    if payee is None:
        raise ValueError("onboarding_compensation_incomplete")

    # Identity check: the payee must belong to this application's person (UUID = people.user_id) and carry that
    # person's name. Employee number is not checked: it is only assigned at approval, after this guard.
    person = await db.get(Person, person_id)
    payee_person = await db.get(Person, payee.person_id) if payee.person_id is not None else None
    if (
        person is None
        or int(person.tenant_id) != tenant_id
        or payee_person is None
        or not person.user_id
        or payee_person.user_id != person.user_id
        or _norm_name(payee.display_name) != _norm_name(_person_display_name(person))
    ):
        raise ValueError("onboarding_payee_identity_mismatch")

    prof = await _select_current_profile_for_payee(db, tenant_id=tenant_id, payee_id=int(payee.id))
    if prof is None or not compensation_profile_meets_onboarding_minimum(prof):
        raise ValueError("onboarding_compensation_incomplete")
