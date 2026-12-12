"""Person payee (payees.person_id) + compensation_profiles for combined-mode onboarding (no person_work_details writes)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.person_work_details import PersonWorkDetails
from app.models.enums import GrossCalcType, PayeeType, WorkerType
from app.models.agreement import CompensationAgreement
from app.models.pay import PayStatement
from app.models.payee import CompensationProfile, Payee
from app.models.person import Person
from app.models.person_application import PersonApplication
from app.schemas.person_compensation_setup import PersonCompensationSetupOut, PersonCompensationSetupWrite
from app.services.operational_driver_display import operational_driver_payee_display_name


COMPENSATION_CONFLICT_DETAILS: dict[str, str] = {
    "compensation_effective_from_in_past": "Compensation changes cannot start before today; earlier pay periods keep their rates.",
    "compensation_version_in_use": "This pay version is part of a signed agreement or an earlier pay statement and cannot be changed. Choose a later effective date.",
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


class CompensationRefused(ValueError):
    """A change the person's pay history cannot take; ``detail`` is the sentence shown to the admin (HTTP 409)."""

    def __init__(self, code: str, detail: str):
        super().__init__(code)
        self.detail = detail


async def _company_today(tenant_id: int) -> date:
    """Today's date at the company (its timezone), the date effective dates are checked against."""
    from app.services.load_numbering import company_timezone_for_tenant

    return datetime.now(await company_timezone_for_tenant(tenant_id)).date()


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
        db, tenant_id=tenant_id, payee_id=payee_id, work_date=await _company_today(tenant_id)
    )


async def _next_scheduled_effective_from(
    db: AsyncSession, *, tenant_id: int, payee_id: int
) -> date | None:
    return await db.scalar(
        select(func.min(CompensationProfile.effective_from)).where(
            CompensationProfile.tenant_id == tenant_id,
            CompensationProfile.payee_id == payee_id,
            CompensationProfile.effective_from > await _company_today(tenant_id),
        )
    )


@dataclass(frozen=True)
class CompensationChange:
    """A pay version that now applies from ``effective_from`` with a different rate; the person is told about it."""

    previous_rate: str
    new_rate: str
    effective_from: date


def _money_text(value: Any, places: int = 2) -> str:
    text_value = f"{Decimal(str(value)):,.4f}".rstrip("0")
    whole, _, cents = text_value.partition(".")
    return f"${whole}.{cents.ljust(places, '0')}"


def rate_text(get: Any) -> str:
    """The rate as the person reads it ("$0.65 per mile"). ``get(name)`` returns a rate column of one version."""
    calc = GrossCalcType(get("gross_calc_type").value if hasattr(get("gross_calc_type"), "value") else get("gross_calc_type"))
    if calc == GrossCalcType.CPM:
        return f"{_money_text(get('cpm_loaded'))} per mile"
    if calc == GrossCalcType.HOURLY:
        return f"{_money_text(get('hourly_rate'))} per hour"
    if calc == GrossCalcType.SALARY:
        return f"{_money_text(get('salary_amount'))} per year"
    if calc == GrossCalcType.PERCENT_REVENUE:
        return f"{(Decimal(str(get('percent_rate'))) * 100).normalize():f}% of the load pay"
    return f"{_money_text(get('flat_amount'))} flat"


_RATE_KEYS = ("rate_per_mile", "empty_miles", "empty_rate", "hourly_rate", "salary", "commission_pct", "detention_rate", "stop_pay")


def _synced_agreed_terms(agreed: dict | None, values: dict[str, Any]) -> dict | None:
    """A new version's agreed terms with the pay keys of the new rate. The version it replaces is never touched, and
    the schedule, deductions and escrow keys Payroll reads are kept as agreed."""
    if not agreed:
        return agreed
    from pydantic import ValidationError

    from app.services.hiring_terms import HiringTerms

    try:
        terms = HiringTerms(**agreed).model_dump(mode="json")
    except ValidationError:
        return agreed  # not hiring-terms shaped: leave it as it is
    for key in _RATE_KEYS:
        terms[key] = None
    calc = GrossCalcType(getattr(values["gross_calc_type"], "value", values["gross_calc_type"]))
    if calc == GrossCalcType.CPM:
        empty = values.get("cpm_empty")
        terms.update(method="mile", rate_per_mile=values["cpm_loaded"], empty_miles="paid" if empty and empty > 0 else "no",
                     empty_rate=empty if empty and empty > 0 else None, detention_rate=agreed.get("detention_rate"),
                     stop_pay=agreed.get("stop_pay"))
    elif calc == GrossCalcType.HOURLY:
        terms.update(method="hour", hourly_rate=values["hourly_rate"])
    elif calc == GrossCalcType.SALARY:
        terms.update(method="salary", salary=values["salary_amount"])
    elif calc == GrossCalcType.PERCENT_REVENUE:  # stored value is the share paid; the terms hold what the company keeps
        terms.update(method="comm", commission_pct=((Decimal("100") - Decimal(str(values["percent_rate"])) * 100)).quantize(Decimal("0.01")))
    else:
        terms["method"] = None
    if values.get("currency"):
        terms["currency"] = values["currency"]
    terms["frequency"] = getattr(values["settlement_frequency"], "value", values["settlement_frequency"])
    return HiringTerms(**terms).model_dump(mode="json")


def _require_pay_period_start(agreed: dict | None, values: dict[str, Any], start: date) -> None:
    """Payroll refuses a pay statement whose work falls under two pay versions, so a change must start on the first
    day of a pay period of this person's schedule (when the schedule is known)."""
    from types import SimpleNamespace

    from app.services import pay_runs, pay_schedule

    schedule = pay_runs._schedule_of(SimpleNamespace(
        agreed_terms=agreed, settlement_frequency=values["settlement_frequency"], effective_from=start))
    if schedule is None or not schedule.complete() or pay_schedule.starts_a_period(schedule, start):
        return
    options, day = [], start
    for _ in range(3):
        day = pay_schedule.period_start_on_or_after(schedule, day)
        options.append(f"{day:%B} {day.day}, {day.year}")
        day += timedelta(days=1)
    raise CompensationRefused(
        "compensation_not_on_pay_period_start",
        "A pay change must start on the first day of a pay period, or Payroll cannot calculate that period. "
        f"The next period starts are {', '.join(options)}.")


async def _version_in_use(db: AsyncSession, tenant_id: int, version: CompensationProfile) -> bool:
    """A signed agreement was applied to it, or a pay statement was calculated from it."""
    signed = await db.scalar(select(CompensationAgreement.id).where(
        CompensationAgreement.tenant_id == tenant_id, CompensationAgreement.applied_profile_id == version.id).limit(1))
    if signed is not None:
        return True
    return await db.scalar(select(PayStatement.id).where(
        PayStatement.tenant_id == tenant_id, PayStatement.compensation_profile_id == version.id).limit(1)) is not None


async def _apply_person_compensation_write(
    db: AsyncSession,
    *,
    tenant_id: int,
    payee: Payee,
    payload: PersonCompensationSetupWrite,
) -> CompensationChange | None:
    """Write an effective-dated compensation version for ``payee``. Returns the rate change to tell the person about,
    or None when nothing changed or the rate itself did not.

    * ``effective_from`` defaults to today; past dates are rejected so history used by earlier
      pay periods is never rewritten.
    * Unchanged values on the covering version: no-op.
    * Version starting on the same date: corrected in place, unless a signed agreement or a pay statement uses it
      (then the change is refused: choose a later date).
    * Otherwise the covering version is closed the day before and a new version starts.
    * A version starting after ``effective_from`` already exists: rejected (no overlap, no reorder).
    """
    gross = GrossCalcType(payload.gross_calc_type.value)
    cpm_empty = payload.cpm_empty
    if gross == GrossCalcType.CPM and cpm_empty is None:
        cpm_empty = payload.cpm_loaded

    today = await _company_today(tenant_id)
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
        return None
    if covering is not None and covering.effective_from != start:
        _require_pay_period_start(agreed, values, start)
    values["agreed_terms"] = _synced_agreed_terms(agreed, values)
    previous_rate = rate_text(lambda name: getattr(covering, name)) if covering is not None else None
    new_rate = rate_text(lambda name: values.get(name))

    def change() -> CompensationChange | None:
        return CompensationChange(previous_rate, new_rate, start) if previous_rate and previous_rate != new_rate else None

    if covering is not None and covering.effective_from == start:
        if await _version_in_use(db, tenant_id, covering):
            raise ValueError("compensation_version_in_use")
        notice = change()
        for k, v in values.items():
            setattr(covering, k, v)
        await db.flush()
        return notice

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
    return change()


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
) -> CompensationChange | None:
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

    return await _apply_person_compensation_write(db, tenant_id=tenant_id, payee=payee, payload=payload)


async def send_rate_change_notice(
    db: AsyncSession, *, person: Person, change: CompensationChange, actor_user_id: int | None
) -> None:
    """After the change is committed: tell the person the new rate and date (owner 2026-12-12). A failed email never
    undoes the change; it goes from the company's own mailbox, never the system sender; the outcome is one audit row, so the admin can see it was or was not sent."""
    import logging

    from app.services.audit_events import write_audit_event
    from app.services.tenant_email import EmailActor
    from app.utils.email import CompanyMailNotConfigured, send_company_email

    recipient = (person.email or "").strip()
    if not recipient:
        outcome = "no_email_on_file"
    else:
        body = "\n".join([
            f"Hi {(person.first_name or '').strip() or 'there'},",
            "",
            "Please be advised that your compensation rate has been updated.",
            "",
            f"Previous rate: {change.previous_rate}",
            f"New rate: {change.new_rate}",
            f"Effective date: {change.effective_from:%B} {change.effective_from.day}, {change.effective_from.year}",
            "",
            "Your new rate will automatically apply to eligible work performed from the effective date.",
            "",
            "Thank you.",
        ])
        try:
            await send_company_email(
                to=recipient, subject="Your compensation rate has been updated", body=body, tenant_id=int(person.tenant_id),
                purpose="hr", event="compensation_rate_notice",
                actor=EmailActor.system("compensation_service", initiated_by_user_id=str(actor_user_id) if actor_user_id is not None else None))
            outcome = "sent"
        except CompanyMailNotConfigured:
            outcome = "company_email_not_configured"
        except Exception as exc:  # recorded below
            logging.getLogger(__name__).exception("compensation_notice_failed person_id=%s", person.id)
            outcome = f"failed:{type(exc).__name__}"
    await write_audit_event(
        db, tenant_id=int(person.tenant_id), module="people", entity_type="person", entity_id=int(person.id),
        action="compensation_change_notice", source="api", actor_user_id=actor_user_id,
        context_json={"email": outcome, "effective_from": change.effective_from.isoformat()},
        visibility="finance_sensitive", best_effort=True,
    )
    await db.commit()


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
