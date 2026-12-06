"""Record miles, hours and POD reviews; build draft pay runs from source records. No payments are made."""

from __future__ import annotations

from datetime import date, datetime, time, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.fuel import FuelSourceBatch, FuelTransaction
from app.models.load import Load, LoadStop
from app.models.load_custody_event import LoadCustodyEvent
from app.models.load_pod_evidence import LoadPodEvidence
from app.models.pay import LoadPodReview, PayRun, PayStatement, PayStatementLine, TripMiles, WorkHours
from app.models.payee import CompensationProfile, Payee
from app.models.person import Person
from app.models.toll import TollTransaction
from app.models.trip import Trip, TripLoad
from app.models.trailer import Trailer
from app.models.truck import Truck
from app.models.truck_history import TruckOwnershipHistory, TruckUnitNumberHistory
from app.services import pay_calc, pay_schedule
from app.services.audit_events import write_audit_event
from app.services.person_oo_fuel_pricing import get_current_oo_fuel_pricing


def _refuse(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"detail": message, "code": code})


def _utc_date(value: datetime) -> date:
    return value.astimezone(timezone.utc).date()


def _value(v) -> str:
    return str(getattr(v, "value", v))


async def _audit(db: AsyncSession, tenant_id: int, *, entity_type: str, entity_id: int, action: str, actor: int | None,
                 actor_label: str | None, context: dict | None = None, changed: dict | None = None,
                 entity_label: str | None = None) -> None:
    """One audit_events row in the same transaction as the change (the central writer; a failed audit rolls the change back).

    Amounts are not copied here: the pay tables keep them and are never rewritten (a void keeps the rows).
    """
    await write_audit_event(
        db, tenant_id=tenant_id, module="payroll", entity_type=entity_type, entity_id=entity_id, entity_label=entity_label,
        action=action, source="api", actor_user_id=actor, actor_label=actor_label, context_json=context,
        changed_fields=changed, visibility="finance_sensitive", best_effort=False)


async def _trip(db: AsyncSession, tenant_id: int, trip_id: int) -> Trip:
    trip = await db.scalar(select(Trip).where(Trip.tenant_id == tenant_id, Trip.id == trip_id))
    if trip is None:
        raise _refuse(404, "TRIP_NOT_FOUND", "Trip not found")
    return trip


async def trip_work(db: AsyncSession, tenant_id: int, trip_id: int) -> dict:
    trip = await _trip(db, tenant_id, trip_id)
    miles = (await db.scalars(
        select(TripMiles).where(TripMiles.tenant_id == tenant_id, TripMiles.trip_id == trip_id, TripMiles.voided_at.is_(None))
        .order_by(TripMiles.id))).all()
    hours = (await db.scalars(
        select(WorkHours).where(WorkHours.tenant_id == tenant_id, WorkHours.trip_id == trip_id, WorkHours.voided_at.is_(None))
        .order_by(WorkHours.id))).all()
    loads = (await db.execute(
        select(Load.id, Load.load_number).join(TripLoad, (TripLoad.load_id == Load.id) & (TripLoad.tenant_id == Load.tenant_id))
        .where(TripLoad.tenant_id == tenant_id, TripLoad.trip_id == trip_id).distinct().order_by(Load.id))).all()
    return {
        "trip_id": trip.id,
        "trip_number": trip.trip_number,
        "loads": [{"id": i, "load_number": n} for i, n in loads],
        "miles": [
            {"id": m.id, "load_id": m.load_id, "movement": m.movement, "miles": m.miles, "origin": m.origin,
             "destination": m.destination, "source": m.source, "provenance": m.provenance}
            for m in miles
        ],
        "hours": [
            {"id": h.id, "started_at": h.started_at, "ended_at": h.ended_at, "source": h.source,
             "provenance": h.provenance}
            for h in hours
        ],
    }


async def add_miles(db: AsyncSession, tenant_id: int, trip_id: int, *, load_id: int | None, movement: str,
                    miles: Decimal, origin: str, destination: str, provenance: str,
                    actor: int | None, actor_label: str | None = None) -> None:
    trip = await _trip(db, tenant_id, trip_id)
    if movement == "loaded" and load_id is None:
        raise _refuse(422, "LOAD_REQUIRED", "Loaded miles need the Load")
    if load_id is not None:
        member = await db.scalar(select(TripLoad.id).where(
            TripLoad.tenant_id == tenant_id, TripLoad.trip_id == trip_id, TripLoad.load_id == load_id).limit(1))
        if member is None:
            raise _refuse(422, "LOAD_NOT_ON_TRIP", "That Load was never on this Trip")
    row = TripMiles(
        tenant_id=tenant_id, trip_id=trip_id, load_id=load_id, movement=movement, miles=miles, origin=origin,
        destination=destination, source="manual", provenance=provenance, recorded_by=actor)
    db.add(row)
    await db.flush()
    await _audit(db, tenant_id, entity_type="trip_miles", entity_id=row.id, action="trip_miles_recorded", actor=actor,
                 actor_label=actor_label, entity_label=str(trip.trip_number),
                 context={"trip_id": trip_id, "load_id": load_id, "movement": movement, "miles": str(miles),
                          "origin": origin, "destination": destination, "provenance": provenance})


async def add_hours(db: AsyncSession, tenant_id: int, trip_id: int, *, started_at: datetime, ended_at: datetime,
                    provenance: str, actor: int | None, actor_label: str | None = None) -> None:
    trip = await _trip(db, tenant_id, trip_id)
    if trip.person_id is None:
        raise _refuse(422, "TRIP_HAS_NO_PERSON", "Nobody is assigned to this Trip")
    if ended_at <= started_at:
        raise _refuse(422, "BAD_TIME_RANGE", "End must be after start")
    overlap = await db.scalar(select(WorkHours.id).where(
        WorkHours.tenant_id == tenant_id, WorkHours.person_id == trip.person_id, WorkHours.voided_at.is_(None),
        WorkHours.started_at < ended_at, WorkHours.ended_at > started_at).limit(1))
    if overlap is not None:
        raise _refuse(409, "HOURS_OVERLAP", "These hours overlap hours already recorded for this Person")
    row = WorkHours(
        tenant_id=tenant_id, person_id=trip.person_id, trip_id=trip_id, started_at=started_at, ended_at=ended_at,
        source="manual", provenance=provenance, recorded_by=actor)
    db.add(row)
    await db.flush()
    await _audit(db, tenant_id, entity_type="work_hours", entity_id=row.id, action="work_hours_recorded", actor=actor,
                 actor_label=actor_label, entity_label=str(trip.trip_number),
                 context={"trip_id": trip_id, "person_id": trip.person_id, "started_at": started_at.isoformat(),
                          "ended_at": ended_at.isoformat(), "provenance": provenance})


async def void_work(db: AsyncSession, tenant_id: int, model: type[TripMiles] | type[WorkHours], row_id: int, *,
                    actor: int | None = None, actor_label: str | None = None) -> None:
    """Take a wrong miles/hours entry out of use. Refused while a statement uses it."""
    row = await db.scalar(select(model).where(model.tenant_id == tenant_id, model.id == row_id))
    if row is None:
        raise _refuse(404, "RECORD_NOT_FOUND", "Record not found")
    module = "trip_miles" if model is TripMiles else "work_hours"
    used = await db.scalar(select(PayStatementLine.id).where(
        PayStatementLine.tenant_id == tenant_id, PayStatementLine.source_module == module,
        PayStatementLine.source_id == row_id, PayStatementLine.voided_at.is_(None)).limit(1))
    if used is not None:
        raise _refuse(409, "RECORD_ON_STATEMENT", "A pay statement uses this record; void the pay run first")
    if row.voided_at is not None:
        return
    row.voided_at = datetime.now(timezone.utc)
    await db.flush()
    await _audit(db, tenant_id, entity_type=module, entity_id=row_id, action=f"{module}_voided", actor=actor,
                 actor_label=actor_label, changed={"voided_at": {"before": None, "after": row.voided_at.isoformat()}},
                 context={"trip_id": row.trip_id})


async def pod_reviews(db: AsyncSession, tenant_id: int, load_id: int) -> list[dict]:
    rows = (await db.scalars(select(LoadPodReview).where(
        LoadPodReview.tenant_id == tenant_id, LoadPodReview.load_id == load_id).order_by(LoadPodReview.id))).all()
    return [{"id": r.id, "pod_evidence_id": r.pod_evidence_id, "decision": r.decision, "note": r.note,
             "reviewed_at": r.reviewed_at} for r in rows]


async def add_pod_review(db: AsyncSession, tenant_id: int, load_id: int, pod_id: int, *, decision: str,
                         note: str | None, actor: int | None, actor_label: str | None = None) -> None:
    evidence = await db.scalar(select(LoadPodEvidence.id).where(
        LoadPodEvidence.tenant_id == tenant_id, LoadPodEvidence.load_id == load_id, LoadPodEvidence.id == pod_id))
    if evidence is None:
        raise _refuse(404, "POD_NOT_FOUND", "POD evidence not found")
    review = LoadPodReview(
        tenant_id=tenant_id, load_id=load_id, pod_evidence_id=pod_id, decision=decision, note=note, reviewed_by=actor)
    db.add(review)
    await db.flush()
    await _audit(db, tenant_id, entity_type="pod_review", entity_id=review.id, action="pod_reviewed", actor=actor,
                 actor_label=actor_label, context={"load_id": load_id, "pod_evidence_id": pod_id, "decision": decision,
                                                   "has_note": bool(note)})


async def _pod_cleared_loads(db: AsyncSession, tenant_id: int) -> set[int]:
    """A Load is cleared when the latest decision on any of its POD files is 'cleared'."""
    rows = (await db.execute(select(LoadPodReview.load_id, LoadPodReview.pod_evidence_id, LoadPodReview.decision)
                             .where(LoadPodReview.tenant_id == tenant_id).order_by(LoadPodReview.id))).all()
    latest = {(load_id, pod_id): decision for load_id, pod_id, decision in rows}
    return {load_id for (load_id, _), decision in latest.items() if decision == "cleared"}


def _covers(row, at: datetime) -> bool:
    return row.effective_from <= at and (row.effective_to is None or at < row.effective_to)


def _trucks_with_unit(units, unit: str | None, on: date) -> set[int]:
    start = datetime.combine(on, time.min, tzinfo=timezone.utc)
    end = datetime.combine(on, time.max, tzinfo=timezone.utc)
    wanted = (unit or "").strip().upper()
    return {
        u.truck_id for u in units
        if u.unit_number.strip().upper() == wanted and u.effective_from <= end
        and (u.effective_to is None or u.effective_to > start)
    }


async def _owned_truck_matcher(db: AsyncSession, tenant_id: int, person_id: int):
    """Resolve a source row's unit or plate to a truck this Person owned on that date (Fleet history only)."""
    units = (await db.scalars(select(TruckUnitNumberHistory).where(TruckUnitNumberHistory.tenant_id == tenant_id))).all()
    owners = (await db.scalars(select(TruckOwnershipHistory).where(TruckOwnershipHistory.tenant_id == tenant_id))).all()
    trucks = (await db.scalars(select(Truck).where(Truck.tenant_id == tenant_id))).all()

    def owned(truck_id: int, on: date) -> bool:
        at = datetime.combine(on, time.max, tzinfo=timezone.utc)
        return any(o.truck_id == truck_id and o.owner_person_id == person_id and _covers(o, at) for o in owners)

    def by_unit(unit: str | None, on: date) -> bool:
        held = _trucks_with_unit(units, unit, on)
        return len(held) == 1 and owned(next(iter(held)), on)

    def by_plate(truck_id: int | None, plate: str | None, on: date) -> bool:
        if truck_id is not None:
            return owned(truck_id, on)
        wanted = (plate or "").strip().upper()
        return bool(wanted) and any((t.plate_number or "").strip().upper() == wanted and owned(t.id, on) for t in trucks)

    return by_unit, by_plate


def _agreed_deductions(profile: CompensationProfile) -> dict[str, dict]:
    """The agreement's deduction lines by key (who pays, amount, period), from the hiring terms."""
    lines = (profile.agreed_terms or {}).get("deductions") or []
    return {x.get("key"): x for x in lines if isinstance(x, dict)}


def _schedule_of(profile: CompensationProfile) -> pay_schedule.Schedule | None:
    """The Person's pay schedule from the agreement (Payroll MASTER 3D); None while the start date is missing."""
    t = profile.agreed_terms or {}
    start = t.get("start_date")
    frequency = _value(profile.settlement_frequency) or t.get("frequency")
    if not frequency:
        return None
    try:
        begin = date.fromisoformat(start) if start else profile.effective_from.date() if hasattr(profile.effective_from, "date") else profile.effective_from
        weekday = int(t["payday"]) if t.get("payday") else None
        hold = int(t["hold_weeks"]) if t.get("hold_weeks") is not None else 1
    except (ValueError, TypeError):
        return None
    return pay_schedule.Schedule(frequency, begin, weekday, hold, t.get("payday_first"), t.get("payday_second"))


_RECURRING = (("park", "Parking"), ("eld", "ELD"), ("escrow", "Escrow"), ("insurance", "Insurance"))


async def _escrow_held(db: AsyncSession, tenant_id: int, person_id: int) -> Decimal:
    rows = await db.scalars(select(PayStatementLine.amount).join(
        PayStatement, (PayStatement.id == PayStatementLine.statement_id) & (PayStatement.tenant_id == PayStatementLine.tenant_id))
        .where(PayStatement.tenant_id == tenant_id, PayStatement.person_id == person_id,
               PayStatementLine.source_module == "escrow", PayStatementLine.voided_at.is_(None)))
    return sum(rows.all(), Decimal("0"))


async def _recurring_lines(db: AsyncSession, tenant_id: int, person_id: int, profile: CompensationProfile,
                           payday: date | None, schedule: pay_schedule.Schedule | None, country: str | None,
                           currency: str | None, notes: list[str]) -> list[pay_calc.Line]:
    """Agreed recurring charges the Person pays, timed by the pay date (Payroll MASTER 3B rows 4, 5, 9, 11 and 3C).

    Monthly bills: equal parts by the standard pays per month, in pay-date order, cents on the last part. Insurance:
    the whole month on the last pay on or before the due day (or split), a yearly premium over every pay of the year.
    Quarterly and yearly bills: once, on the first pay on or after the due date. Escrow: monthly parts until the total.
    Only pays inside the agreement take a part. The line carries its own currency, else the company currency.
    """
    out: list[pay_calc.Line] = []
    lines = _agreed_deductions(profile)
    wanted = [(k, v) for k, v in lines.items() if v.get("payer") == "oo" and v.get("amount")]
    escrow_on = (profile.agreed_terms or {}).get("escrow") == "yes"
    if not wanted and not escrow_on:
        return out
    if payday is None or schedule is None:
        notes.append("Recurring charges (parking, ELD, insurance, escrow) are not taken: the pay schedule (payday weekday or dates) is not complete in the agreement.")
        return out
    freq = schedule.frequency
    start = profile.effective_from.date() if hasattr(profile.effective_from, "date") else profile.effective_from
    end = profile.effective_to.date() if profile.effective_to is not None and hasattr(profile.effective_to, "date") else profile.effective_to
    inside = lambda d: d >= start and (end is None or d <= end)  # noqa: E731
    if not inside(payday):
        return out
    m_first, m_last = pay_schedule.month_range(payday.year, payday.month)
    month_days = sorted({d for d in pay_schedule.paydays(schedule, m_first, m_last, country) if inside(d)} | {payday})
    ordinal = month_days.index(payday)
    year_days = sorted({d for d in pay_schedule.paydays(schedule, date(payday.year, 1, 1), date(payday.year, 12, 31), country) if inside(d)} | {payday})

    def add(number: int, label: str, amount: Decimal, text: str, module: str = "agreement", key_date: date | None = None, cur=None):
        if amount > 0:
            out.append(pay_calc.Line("deduction", module, profile.id * 10**10 + number * 10**8 + int((key_date or payday).strftime("%Y%m%d")),
                                     f"{label} {text}", None, None, pay_calc.money(amount), cur or currency))

    items = list(wanted)
    if escrow_on and (profile.agreed_terms or {}).get("escrow_amount"):
        t = profile.agreed_terms
        items.append(("escrow", {"amount": t["escrow_amount"], "per": t.get("escrow_per") or "per month", "payer": "oo", "total": t.get("escrow_total")}))
    for number, (key, line) in enumerate(items, start=1):
        label = next((lab for k, lab in _RECURRING if key.startswith(k)), None)
        if label is None:
            notes.append(f"Expense type '{key}' is on the agreement but has no calculation yet; not taken.")
            continue
        amount, per, cur = Decimal(str(line["amount"])), line.get("per"), line.get("currency") or currency
        if key.startswith("insurance"):
            if per == "per year":
                part = pay_schedule.yearly_part(amount, freq, year_days.index(payday), len(year_days))
                add(number, label, part, f"{amount} per year, pay {year_days.index(payday) + 1} of {len(year_days)}", cur=cur)
            elif line.get("mode") == "split":
                add(number, label, pay_calc.monthly_part(amount, freq, ordinal), f"{amount} per month, part {ordinal + 1} of {pay_calc.PAYS_PER_MONTH[freq]}", cur=cur)
            else:
                due = int(line.get("due_day") or 0)
                if not due:
                    notes.append(f"{label}: the due day is not on the agreement; not taken.")
                    continue
                eligible = [d for d in month_days if d.day <= due] or month_days[:1]
                if payday == eligible[-1]:
                    add(number, label, amount, f"{amount} per month, taken once (due day {due})", cur=cur)
            continue
        if per in ("per quarter", "per year"):
            due_text = line.get("due_date")
            try:
                due = date.fromisoformat(due_text)
            except (TypeError, ValueError):
                notes.append(f"{label}: the due date is not on the agreement; not taken.")
                continue
            if payday >= due:
                add(number, label, amount, f"{amount} {per}, due {due.isoformat()}", key_date=due, cur=cur)
            continue
        if per != "per month":
            continue
        part = pay_calc.monthly_part(amount, freq, ordinal)
        text = f"{amount} per month, part {ordinal + 1} of {pay_calc.PAYS_PER_MONTH[freq]}"
        if key == "escrow":
            total = Decimal(str(line["total"])) if line.get("total") else None
            held = await _escrow_held(db, tenant_id, person_id)
            if total is not None:
                part = min(part, max(total - held, Decimal("0")))
            add(number, label, part, text, module="escrow", cur=currency)
        else:
            add(number, label, part, text, cur=cur)
    return out


async def _carried_forward(db: AsyncSession, tenant_id: int, person_id: int, run: PayRun) -> list[pay_calc.Line]:
    """An unpaid shortfall of the Person's latest earlier statement, carried in its original currency (MASTER 2, 3H.5)."""
    prior = await db.scalar(select(PayStatement).join(
        PayRun, (PayRun.id == PayStatement.pay_run_id) & (PayRun.tenant_id == PayStatement.tenant_id))
        .where(PayStatement.tenant_id == tenant_id, PayStatement.person_id == person_id, PayRun.voided_at.is_(None),
               PayRun.id < run.id).order_by(PayStatement.id.desc()).limit(1))
    if prior is None:
        return []
    rows = (await db.scalars(select(PayStatementLine).where(
        PayStatementLine.tenant_id == tenant_id, PayStatementLine.statement_id == prior.id,
        PayStatementLine.voided_at.is_(None)))).all()
    prior_run = await db.get(PayRun, prior.pay_run_id)
    short = pay_calc.settle([(x.kind, x.currency, Decimal(x.amount)) for x in rows], prior_run.bank_rate_usd_cad)["shortfall"]
    if not short:
        return []
    taken = await db.scalar(select(func.count(PayStatementLine.id)).where(
        PayStatementLine.tenant_id == tenant_id, PayStatementLine.source_module == "carry_forward",
        PayStatementLine.source_id == prior.id, PayStatementLine.voided_at.is_(None)))
    if taken:
        return []
    return [pay_calc.Line("deduction", "carry_forward", prior.id * 10 + i, f"Balance carried forward from pay statement ST-{prior.id:04d}",
                          None, None, amount, cur) for i, (cur, amount) in enumerate(sorted(short.items()))]


async def create_pay_run(db: AsyncSession, tenant_id: int, *, period_start: date, period_end: date,
                         actor: int | None, actor_label: str | None = None,
                         bank_rate_usd_cad: Decimal | None = None, company_country: str | None = None) -> int:
    if period_end < period_start:
        raise _refuse(422, "BAD_PERIOD", "Period end is before period start")
    first = datetime.combine(period_start, time.min, tzinfo=timezone.utc)
    last = datetime.combine(period_end, time.max, tzinfo=timezone.utc)

    trips = (await db.scalars(select(Trip).where(
        Trip.tenant_id == tenant_id, func.lower(Trip.status) == "completed", Trip.person_id.is_not(None),
        Trip.completed_at >= first, Trip.completed_at <= last).order_by(Trip.id))).all()
    if not trips:
        raise _refuse(422, "NOTHING_TO_PAY", "No completed Trips in this period")

    applied = set((await db.execute(select(PayStatementLine.source_module, PayStatementLine.source_id).where(
        PayStatementLine.tenant_id == tenant_id, PayStatementLine.voided_at.is_(None)))).all())
    cleared = await _pod_cleared_loads(db, tenant_id)
    load_numbers = dict((await db.execute(select(Load.id, Load.load_number).where(Load.tenant_id == tenant_id))).all())

    run = PayRun(tenant_id=tenant_id, period_start=period_start, period_end=period_end, created_by=actor,
                 bank_rate_usd_cad=bank_rate_usd_cad)
    db.add(run)
    await db.flush()
    names = {
        i: f"{first_name} {last_name}" for i, first_name, last_name in (await db.execute(
            select(Person.id, Person.first_name, Person.last_name).where(Person.tenant_id == tenant_id))).all()
    }

    # A refusal below raises, so the request's transaction keeps no partial run.
    for person_id in sorted({t.person_id for t in trips}):
        who = f"{names.get(person_id, 'Person')} (Person {person_id})"
        mine = [t for t in trips if t.person_id == person_id]
        payee = await db.scalar(select(Payee).where(Payee.tenant_id == tenant_id, Payee.person_id == person_id))
        versions = [] if payee is None else (await db.scalars(select(CompensationProfile).where(
            CompensationProfile.tenant_id == tenant_id, CompensationProfile.payee_id == payee.id))).all()
        if not versions:
            raise _refuse(422, "NO_AGREEMENT", f"No draft: {who} completed a Trip but has no pay agreement")
        number = {t.id: t.trip_number for t in mine}

        miles_rows = (await db.scalars(select(TripMiles).where(
            TripMiles.tenant_id == tenant_id, TripMiles.trip_id.in_(number), TripMiles.voided_at.is_(None))
            .order_by(TripMiles.id))).all()
        hours_rows = (await db.scalars(select(WorkHours).where(
            WorkHours.tenant_id == tenant_id, WorkHours.person_id == person_id, WorkHours.voided_at.is_(None),
            WorkHours.ended_at >= first, WorkHours.ended_at <= last).order_by(WorkHours.started_at))).all()

        # Work dates (UTC). Miles carry no date of their own, so their Trip's assignment and completion bound them.
        work: list[tuple[str, date]] = []
        for t in mine:
            if t.assigned_at is None:
                raise _refuse(422, "WORK_DATE_UNKNOWN", f"No draft: {who}, Trip {t.trip_number} has no assignment time")
            work += [(f"Trip {t.trip_number}", _utc_date(at)) for at in (t.assigned_at, t.completed_at)]
        for h in hours_rows:
            work += [(f"work hours #{h.id}", _utc_date(at)) for at in (h.started_at, h.ended_at)]
        try:
            agreement = pay_calc.agreement_for_work_dates(
                [pay_calc.Agreement(v.id, v.effective_from, v.effective_to) for v in versions], work)
        except ValueError as exc:
            raise _refuse(422, "AGREEMENT_NOT_APPLICABLE", f"No draft: {who}, {exc}") from exc
        profile = next(v for v in versions if v.id == agreement.id)
        worker_type, method = _value(profile.worker_type_snapshot), _value(profile.gross_calc_type)
        # Pay currency: the agreement's, else the company currency (its country's). Never guessed beyond that.
        pay_currency = pay_calc.company_currency(company_country)  # earnings currency is never read from the agreement
        terms = pay_calc.Terms(
            worker_type=worker_type, method=method, cpm_loaded=profile.cpm_loaded, cpm_empty=profile.cpm_empty,
            hourly_rate=profile.hourly_rate, currency=pay_currency,
            percent_paid=profile.percent_rate if method == "PERCENT_REVENUE" else None,
            tolls_payer=(_agreed_deductions(profile).get("tolls") or {}).get("payer"))

        fuel: list[pay_calc.Charge] = []
        tolls: list[pay_calc.Charge] = []
        unlinked: list[str] = []
        if worker_type == pay_calc.OWNER_OPERATOR:
            by_unit, by_plate = await _owned_truck_matcher(db, tenant_id, person_id)
            # Today's Fleet record is only used to report a row that dated history does not link; it never deducts.
            current = (await db.scalars(select(Truck).where(
                Truck.tenant_id == tenant_id, Truck.owner_person_id == person_id))).all()
            units = {(t.unit_number or "").strip().upper() for t in current}
            plates = {(t.plate_number or "").strip().upper() for t in current} - {""}
            for f in (await db.scalars(select(FuelTransaction).where(
                    FuelTransaction.tenant_id == tenant_id, FuelTransaction.parsed_row_role == "TRANSACTION",
                    FuelTransaction.review_status == "CONFIRMED", FuelTransaction.transaction_date >= period_start,
                    FuelTransaction.transaction_date <= period_end).order_by(FuelTransaction.id))).all():
                if f.total_amount is None or not pay_calc.is_fuel_product(f.source_vendor, f.product):
                    continue
                if ("fuel_transaction", f.id) in applied:
                    continue
                if by_unit(f.unit_number_snapshot, f.transaction_date):
                    pricing = await get_current_oo_fuel_pricing(
                        db, tenant_id=tenant_id, payee_id=payee.id,
                        at=datetime.combine(f.transaction_date, time.max, tzinfo=timezone.utc))
                    amount, basis = pay_calc.pump_amount(f.total_amount, f.retail_amount, f.quantity)
                    fuel.append(pay_calc.Charge(
                        f.id, f"{f.product} {f.transaction_date} unit {f.unit_number_snapshot} ({basis})", amount, f.currency,
                        pricing[0].pricing_mode if pricing else None))
                elif (f.unit_number_snapshot or "").strip().upper() in units:
                    unlinked.append(f"Fuel record #{f.id}: Fleet history does not show ownership on that date; not deducted.")
            for t in (await db.scalars(select(TollTransaction).where(
                    TollTransaction.tenant_id == tenant_id, TollTransaction.transaction_date >= period_start,
                    TollTransaction.transaction_date <= period_end).order_by(TollTransaction.id))).all():
                if by_plate(t.truck_id, t.plate_number, t.transaction_date):
                    tolls.append(pay_calc.Charge(
                        t.id, f"Toll {t.transaction_date} {t.toll_agency_name or t.toll_agency_code or ''}".strip(),
                        t.amount, t.currency))
                elif (t.plate_number or "").strip().upper() in plates:
                    unlinked.append(f"Toll record #{t.id}: Fleet history does not show ownership on that date; not deducted.")

        if worker_type == pay_calc.DRIVER_INC:
            # Company trucks the Person drove: fuel and tolls on that truck within each Trip's dates (pump price; no OO pricing).
            spans = []
            for t in mine:
                truck = await db.get(Truck, t.truck_id) if t.truck_id else None
                if truck is not None and t.assigned_at is not None and t.completed_at is not None:
                    spans.append(((truck.unit_number or "").strip().upper(), (truck.plate_number or "").strip().upper(),
                                  _utc_date(t.assigned_at), _utc_date(t.completed_at)))
            for f in (await db.scalars(select(FuelTransaction).where(
                    FuelTransaction.tenant_id == tenant_id, FuelTransaction.parsed_row_role == "TRANSACTION",
                    FuelTransaction.review_status == "CONFIRMED", FuelTransaction.transaction_date >= period_start,
                    FuelTransaction.transaction_date <= period_end).order_by(FuelTransaction.id))).all():
                if f.total_amount is None or not pay_calc.is_fuel_product(f.source_vendor, f.product) or ("fuel_transaction", f.id) in applied:
                    continue
                if any(u and (f.unit_number_snapshot or "").strip().upper() == u and a <= f.transaction_date <= b for u, _p, a, b in spans):
                    amount, basis = pay_calc.pump_amount(f.total_amount, f.retail_amount, f.quantity)
                    fuel.append(pay_calc.Charge(
                        f.id, f"{f.product} {f.transaction_date} unit {f.unit_number_snapshot} ({basis})", amount, f.currency,
                        pay_calc.PUMP_PRICE_MODE))
            for t in (await db.scalars(select(TollTransaction).where(
                    TollTransaction.tenant_id == tenant_id, TollTransaction.transaction_date >= period_start,
                    TollTransaction.transaction_date <= period_end).order_by(TollTransaction.id))).all():
                if ("toll_transaction", t.id) in applied:
                    continue
                if any((u and (t.unit_number_snapshot or "").strip().upper() == u) or (pl and (t.plate_number or "").strip().upper() == pl)
                       for u, pl, a, b in spans if a <= t.transaction_date <= b):
                    tolls.append(pay_calc.Charge(
                        t.id, f"Toll {t.transaction_date} {t.toll_agency_name or t.toll_agency_code or ''}".strip(),
                        t.amount, t.currency))

        commission_loads: list[pay_calc.CommissionLoad] = []
        recurring: list[pay_calc.Line] = []
        schedule = _schedule_of(profile)
        payday = pay_schedule.payday_for_period(schedule, period_end, company_country) if schedule else None
        if worker_type in (pay_calc.OWNER_OPERATOR, pay_calc.DRIVER_INC):
            recurring = await _recurring_lines(db, tenant_id, person_id, profile, payday, schedule, company_country,
                                               pay_currency, unlinked)
        if worker_type == pay_calc.OWNER_OPERATOR:
            recurring += await _carried_forward(db, tenant_id, person_id, run)
        if worker_type == pay_calc.OWNER_OPERATOR and method == "PERCENT_REVENUE":
            # A Load is paid to the Person whose Trip made its final delivery in this period, once.
            delivered = (await db.scalars(select(LoadCustodyEvent.load_id).where(
                LoadCustodyEvent.tenant_id == tenant_id, LoadCustodyEvent.event_type == "final_delivery",
                LoadCustodyEvent.trip_id.in_(number)).order_by(LoadCustodyEvent.id))).all()
            for load in (await db.scalars(select(Load).where(
                    Load.tenant_id == tenant_id, Load.id.in_(set(delivered))).order_by(Load.id))).all():
                if ("load_commission", load.id) not in applied:
                    commission_loads.append(pay_calc.CommissionLoad(
                        load.id, load.load_number, load.broker_load_reference, load.currency, load.customer_rate,
                        load.id in cleared))
        result = pay_calc.build_statement(
            terms,
            trip_numbers=[t.trip_number for t in mine],
            miles=[
                pay_calc.Miles(m.id, number[m.trip_id], load_numbers.get(m.load_id), m.movement, m.miles,
                               m.load_id in cleared)
                for m in miles_rows
            ],
            hours=[
                pay_calc.Hours(h.id, number.get(h.trip_id), h.started_at, h.ended_at)
                for h in hours_rows
            ],
            fuel=fuel,
            tolls=tolls,
            commission_loads=commission_loads,
            recurring=recurring,
            bank_rate=bank_rate_usd_cad,
        )
        statement = PayStatement(
            tenant_id=tenant_id, pay_run_id=run.id, person_id=person_id, payee_id=payee.id,
            compensation_profile_id=profile.id,
            terms={
                "worker_type": worker_type, "method": method, "currency": pay_currency,
                "currency_source": "company country" if pay_currency else None,
                "effective_from": profile.effective_from.isoformat(),
                "payday": None if payday is None else payday.isoformat(),
                "cpm_loaded": None if profile.cpm_loaded is None else str(profile.cpm_loaded),
                "cpm_empty": None if profile.cpm_empty is None else str(profile.cpm_empty),
                "hourly_rate": None if profile.hourly_rate is None else str(profile.hourly_rate),
                "effective_to": None if profile.effective_to is None else profile.effective_to.isoformat(),
                "percent_paid": None if terms.percent_paid is None else str(terms.percent_paid),
                "tolls_payer": terms.tolls_payer,
            },
            blockers=result.blockers + unlinked,
            settlement_status=result.settlement_status,
            settlement_reason=result.settlement_reason,
        )
        db.add(statement)
        await db.flush()
        for line in result.lines:
            if (line.source_module, line.source_id) in applied:
                continue  # already on another run that was not voided
            db.add(PayStatementLine(tenant_id=tenant_id, statement_id=statement.id, **vars(line)))
        await db.flush()

    statements = (await db.scalars(select(PayStatement).where(
        PayStatement.tenant_id == tenant_id, PayStatement.pay_run_id == run.id))).all()
    line_count = await db.scalar(select(func.count(PayStatementLine.id)).join(
        PayStatement, (PayStatement.id == PayStatementLine.statement_id) & (PayStatement.tenant_id == PayStatementLine.tenant_id))
        .where(PayStatement.tenant_id == tenant_id, PayStatement.pay_run_id == run.id))
    await _audit(db, tenant_id, entity_type="pay_run", entity_id=run.id, action="pay_run_created", actor=actor,
                 actor_label=actor_label,
                 context={"period_start": period_start.isoformat(), "period_end": period_end.isoformat(),
                          "person_ids": sorted(st.person_id for st in statements), "statements": len(statements),
                          "bank_rate_usd_cad": None if bank_rate_usd_cad is None else str(bank_rate_usd_cad),
                          "lines": int(line_count or 0)})
    return run.id


async def _load_detail(db: AsyncSession, tenant_id: int, load_id: int) -> dict:
    load = await db.scalar(select(Load).where(Load.tenant_id == tenant_id, Load.id == load_id))
    stops = (await db.scalars(select(LoadStop).where(LoadStop.tenant_id == tenant_id, LoadStop.load_id == load_id)
                              .order_by(LoadStop.sequence, LoadStop.id))).all()
    return {
        "id": load.id, "load_number": load.load_number, "broker_ref": load.broker_load_reference,
        "currency": load.currency, "customer_rate": load.customer_rate, "broker_rate": load.rate,
        "stops": [{"type": s.stop_type, "facility": s.facility_name, "city": s.city, "state": s.state_or_province,
                   "date": (s.departed_at or s.arrived_at or s.scheduled_at), "appointment": s.appointment_date}
                  for s in stops],
    }


async def _person_records(db: AsyncSession, tenant_id: int, person_id: int, run: PayRun) -> dict:
    """Trips, fuel and tolls of one Person in the run's period, including what the company pays."""
    first = datetime.combine(run.period_start, time.min, tzinfo=timezone.utc)
    last = datetime.combine(run.period_end, time.max, tzinfo=timezone.utc)
    trips = (await db.scalars(select(Trip).where(
        Trip.tenant_id == tenant_id, Trip.person_id == person_id, func.lower(Trip.status) == "completed",
        Trip.completed_at >= first, Trip.completed_at <= last).order_by(Trip.id))).all()
    trip_rows = []
    for t in trips:
        work = await trip_work(db, tenant_id, t.id)
        pods = (await db.scalars(select(LoadPodEvidence).where(
            LoadPodEvidence.tenant_id == tenant_id,
            LoadPodEvidence.load_id.in_([x["id"] for x in work["loads"]])).order_by(LoadPodEvidence.id))).all()
        trip_rows.append({
            "trip_number": t.trip_number,
            "loads": [x["load_number"] for x in work["loads"]],
            "loaded_miles": sum((m["miles"] for m in work["miles"] if m["movement"] == "loaded"), Decimal("0")),
            "empty_miles": sum((m["miles"] for m in work["miles"] if m["movement"] == "empty"), Decimal("0")),
            "hours": pay_calc.money(sum(
                (Decimal(int((h["ended_at"] - h["started_at"]).total_seconds())) / 3600 for h in work["hours"]),
                Decimal("0"))),
            "pods": [{"load_id": p.load_id, "pod_id": p.id, "name": p.original_filename} for p in pods],
            "truck_unit": (await db.scalar(select(Truck.unit_number).where(
                Truck.tenant_id == tenant_id, Truck.id == t.truck_id))) if t.truck_id else None,
            "trailer_id": t.trailer_id,
            "trailer_unit": (await db.scalar(select(Trailer.unit_number).where(
                Trailer.tenant_id == tenant_id, Trailer.id == t.trailer_id))) if t.trailer_id else None,
            "loads_detail": [await _load_detail(db, tenant_id, x["id"]) for x in work["loads"]],
            "miles_detail": [
                {"id": m["id"], "load_id": m["load_id"], "movement": m["movement"], "miles": m["miles"],
                 "origin": m["origin"], "destination": m["destination"]} for m in work["miles"]],
        })

    units = (await db.scalars(select(TruckUnitNumberHistory).where(TruckUnitNumberHistory.tenant_id == tenant_id))).all()
    trucks = (await db.scalars(select(Truck).where(Truck.tenant_id == tenant_id))).all()
    mine = {t.truck_id for t in trips if t.truck_id} | {t.id for t in trucks if t.owner_person_id == person_id}
    plates = {(t.plate_number or "").strip().upper() for t in trucks if t.id in mine} - {""}

    fuel = []
    for f, batch_ref, vendor in (await db.execute(
            select(FuelTransaction, FuelSourceBatch.source_import_ref, FuelSourceBatch.provider_code)
            .join(FuelSourceBatch, (FuelSourceBatch.id == FuelTransaction.batch_id)
                  & (FuelSourceBatch.tenant_id == FuelTransaction.tenant_id))
            .where(FuelTransaction.tenant_id == tenant_id, FuelTransaction.parsed_row_role == "TRANSACTION",
                   FuelTransaction.transaction_date >= run.period_start,
                   FuelTransaction.transaction_date <= run.period_end)
            .order_by(FuelTransaction.transaction_date, FuelTransaction.id))).all():
        if not (_trucks_with_unit(units, f.unit_number_snapshot, f.transaction_date) & mine):
            continue
        fuel.append({
            "id": f.id, "date": f.transaction_date, "unit": f.unit_number_snapshot, "product": f.product,
            "site": f.site_name, "quantity": f.quantity, "quantity_unit": f.quantity_unit, "amount": f.total_amount, "currency": f.currency,
            "bvd_import_id": batch_ref if vendor == "BVD" else None,
        })
    tolls = [
        {"id": t.id, "date": t.transaction_date, "agency": t.toll_agency_name or t.toll_agency_code,
         "plate": t.plate_number, "amount": t.amount, "currency": t.currency}
        for t in (await db.scalars(select(TollTransaction).where(
            TollTransaction.tenant_id == tenant_id, TollTransaction.transaction_date >= run.period_start,
            TollTransaction.transaction_date <= run.period_end)
            .order_by(TollTransaction.transaction_date, TollTransaction.id))).all()
        if (t.plate_number or "").strip().upper() in plates
    ]
    return {"trips": trip_rows, "fuel": fuel, "tolls": tolls}


async def list_pay_runs(db: AsyncSession, tenant_id: int) -> list[dict]:
    runs = (await db.scalars(select(PayRun).where(PayRun.tenant_id == tenant_id).order_by(PayRun.id.desc()))).all()
    return [{"id": r.id, "period_start": r.period_start, "period_end": r.period_end, "voided": r.voided_at is not None}
            for r in runs]


async def get_pay_run(db: AsyncSession, tenant_id: int, run_id: int) -> dict:
    run = await db.scalar(select(PayRun).where(PayRun.tenant_id == tenant_id, PayRun.id == run_id))
    if run is None:
        raise _refuse(404, "PAY_RUN_NOT_FOUND", "Pay run not found")
    rows = (await db.execute(
        select(PayStatement, Person.first_name, Person.last_name)
        .join(Person, (Person.id == PayStatement.person_id) & (Person.tenant_id == PayStatement.tenant_id))
        .where(PayStatement.tenant_id == tenant_id, PayStatement.pay_run_id == run_id).order_by(PayStatement.id))).all()
    statements = []
    for statement, first_name, last_name in rows:
        lines = (await db.scalars(select(PayStatementLine).where(
            PayStatementLine.tenant_id == tenant_id, PayStatementLine.statement_id == statement.id)
            .order_by(PayStatementLine.kind.desc(), PayStatementLine.id))).all()
        statements.append({
            "id": statement.id,
            "person_id": statement.person_id,
            "name": f"{first_name} {last_name}",
            "terms": statement.terms,
            "settlement_status": statement.settlement_status,
            "settlement_reason": statement.settlement_reason,
            "blockers": statement.blockers,
            "lines": [
                {"kind": x.kind, "source_module": x.source_module, "source_id": x.source_id,
                 "description": x.description, "quantity": x.quantity, "rate": x.rate, "amount": x.amount,
                 "currency": x.currency}
                for x in lines
            ],
            "records": await _person_records(db, tenant_id, statement.person_id, run),
            "totals": pay_calc.totals_by_currency([(x.kind, x.currency, x.amount) for x in lines]),
        })
    for s in statements:  # payout by currency; converts only a shortfall, at the rate typed on this run (never recalculated)
        s["settlement"] = pay_calc.settle([(x["kind"], x["currency"], x["amount"]) for x in s["lines"]], run.bank_rate_usd_cad)
    return {"id": run.id, "period_start": run.period_start, "period_end": run.period_end,
            "voided": run.voided_at is not None, "status": "draft", "bank_rate_usd_cad": run.bank_rate_usd_cad,
            "statements": statements}


async def void_pay_run(db: AsyncSession, tenant_id: int, run_id: int, *, actor: int | None = None,
                       actor_label: str | None = None) -> None:
    """Keep the run and its lines as history; release the source records for a new run."""
    run = await db.scalar(select(PayRun).where(PayRun.tenant_id == tenant_id, PayRun.id == run_id).with_for_update())
    if run is None:
        raise _refuse(404, "PAY_RUN_NOT_FOUND", "Pay run not found")
    if run.voided_at is not None:
        return
    now = datetime.now(timezone.utc)
    run.voided_at = now
    lines = (await db.scalars(
        select(PayStatementLine).join(
            PayStatement, (PayStatement.id == PayStatementLine.statement_id)
            & (PayStatement.tenant_id == PayStatementLine.tenant_id))
        .where(PayStatement.tenant_id == tenant_id, PayStatement.pay_run_id == run_id))).all()
    for line in lines:
        line.voided_at = now
    await db.flush()
    await _audit(db, tenant_id, entity_type="pay_run", entity_id=run_id, action="pay_run_voided", actor=actor,
                 actor_label=actor_label, changed={"voided_at": {"before": None, "after": now.isoformat()}},
                 context={"lines_released": len(lines)})
