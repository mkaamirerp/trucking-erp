"""A Person's pay periods from the first week: what was earned, what comes off and the date it is paid.

Pay runs behind (one or two weeks, Payroll MASTER 3D), so a period is earned before it is paid. Periods with a saved pay
run show that statement. The others are calculated with the same code as a pay run inside a savepoint that is always
rolled back: nothing is saved and no money moves.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.pay import PayRun, PayStatement, PayStatementLine
from app.models.payee import CompensationProfile, Payee
from app.services import pay_calc, pay_runs, pay_schedule

MAX_PERIODS = 26


def period_bounds(frequency: str, day: date, start: date) -> tuple[date, date]:
    """The pay period containing ``day``. Weekly and biweekly count Monday-Sunday weeks from the start date's week;
    semi-monthly is the 1st-15th and the 16th to month end; monthly is the calendar month."""
    if frequency in ("WEEKLY", "BIWEEKLY"):
        length = 7 if frequency == "WEEKLY" else 14
        first = start - timedelta(days=start.weekday())
        begin = first + timedelta(days=(day - first).days // length * length)
        return begin, begin + timedelta(days=length - 1)
    month_first, month_last = pay_schedule.month_range(day.year, day.month)
    if frequency == "SEMI_MONTHLY":
        return (month_first, day.replace(day=15)) if day.day <= 15 else (day.replace(day=16), month_last)
    return month_first, month_last


def periods_from_start(frequency: str, start: date, today: date) -> list[tuple[date, date]]:
    """Every period from the first one up to the one containing today (the first one if work has not started)."""
    out = [period_bounds(frequency, start, start)]
    while out[-1][1] < today:
        out.append(period_bounds(frequency, out[-1][1] + timedelta(days=1), start))
    return out[-MAX_PERIODS:]


def status_of(period_start: date, period_end: date, payday: date | None, today: date) -> str:
    if today < period_start:
        return "not_started"
    if today <= period_end:
        return "in_progress"
    if payday is None or payday >= today:
        return "upcoming"
    return "pay_date_passed"  # no payment records yet, so never "paid"


async def _statement(db: AsyncSession, tenant_id: int, statement: PayStatement, run: PayRun, saved: bool,
                     today: date) -> dict:
    lines = (await db.scalars(select(PayStatementLine).where(
        PayStatementLine.tenant_id == tenant_id, PayStatementLine.statement_id == statement.id,
        PayStatementLine.voided_at.is_(None)).order_by(PayStatementLine.kind.desc(), PayStatementLine.id))).all()
    money = [(x.kind, x.currency, Decimal(x.amount)) for x in lines]
    settled = pay_calc.settle(money, run.bank_rate_usd_cad)
    payday = (statement.terms or {}).get("payday")
    payday = date.fromisoformat(payday) if payday else None
    return {
        "period_start": run.period_start, "period_end": run.period_end, "payday": payday,
        "status": status_of(run.period_start, run.period_end, payday, today), "saved": saved,
        "lines": [{"kind": x.kind, "description": x.description, "amount": x.amount, "currency": x.currency}
                  for x in lines],
        "totals": pay_calc.totals_by_currency(money),
        "net": settled["payout"], "shortfall": settled["shortfall"],
        "notes": list(statement.blockers or []),
    }


async def person_pay_periods(db: AsyncSession, tenant_id: int, person_id: int, *, company_country: str | None,
                             today: date) -> dict:
    payee = await db.scalar(select(Payee).where(Payee.tenant_id == tenant_id, Payee.person_id == person_id))
    versions = [] if payee is None else (await db.scalars(select(CompensationProfile).where(
        CompensationProfile.tenant_id == tenant_id, CompensationProfile.payee_id == payee.id)
        .order_by(CompensationProfile.effective_from, CompensationProfile.id))).all()
    if not versions:
        return {"periods": [], "message": "No pay terms saved yet."}
    started = [v for v in versions if v.effective_from <= today]
    first, current = pay_runs._schedule_of(versions[0]), pay_runs._schedule_of(started[-1] if started else versions[0])
    if first is None or current is None:
        return {"periods": [], "message": "The pay frequency is not set in the pay terms."}

    out: list[dict] = []
    saved = (await db.execute(select(PayStatement, PayRun).join(
        PayRun, (PayRun.id == PayStatement.pay_run_id) & (PayRun.tenant_id == PayStatement.tenant_id))
        .where(PayStatement.tenant_id == tenant_id, PayStatement.person_id == person_id, PayRun.voided_at.is_(None))
        .order_by(PayRun.period_start))).all()
    for statement, run in saved:
        out.append(await _statement(db, tenant_id, statement, run, True, today))
    taken = [(p["period_start"], p["period_end"]) for p in out]

    preview = await db.begin_nested()
    try:
        for begin, end in periods_from_start(current.frequency, first.start, today):
            if any(begin <= b and a <= end for a, b in taken):
                continue
            one = await db.begin_nested()  # kept until the end so later periods see escrow and carried balances
            try:
                run_id = await pay_runs.create_pay_run(
                    db, tenant_id, period_start=begin, period_end=end, actor=None, actor_label="upcoming pay preview",
                    company_country=company_country, only_person_id=person_id)
                run = await db.scalar(select(PayRun).where(PayRun.id == run_id))
                statement = await db.scalar(select(PayStatement).where(PayStatement.pay_run_id == run_id))
                out.append(await _statement(db, tenant_id, statement, run, False, today))
                await one.commit()
            except HTTPException as exc:
                await one.rollback()
                detail = exc.detail.get("detail") if isinstance(exc.detail, dict) else str(exc.detail)
                out.append({"period_start": begin, "period_end": end, "payday": None,
                            "status": status_of(begin, end, None, today), "saved": False, "lines": [], "totals": [],
                            "net": {}, "shortfall": {}, "notes": [detail]})
    finally:
        await preview.rollback()
    out.sort(key=lambda p: p["period_start"])
    return {"periods": out, "message": None}
