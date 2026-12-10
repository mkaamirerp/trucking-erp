"""Charges Payroll adds to a Person (lost phone, cash advance, deductible, ...) and their balances (Payroll MASTER 3G-1).

Paid and balance are calculated from pay statement lines that are not voided; nothing is typed or stored twice.
A charge is never deleted: it is cancelled with a reason.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.pay import PayCharge, PayChargeType, PayRun, PayStatement, PayStatementLine
from app.models.person import Person
from app.services import pay_calc
from app.services.audit_events import write_audit_event

ZERO = Decimal("0.00")


class ChargeError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def instalment(total: Decimal, per_pay: Decimal, paid: Decimal, available: Decimal) -> Decimal:
    """What one pay takes: the agreed amount, never more than what is left or what the pay can cover."""
    return pay_calc.money(max(min(per_pay, total - paid, available), ZERO))


def status_of(total: Decimal, paid: Decimal, cancelled: bool) -> str:
    if cancelled:
        return "cancelled"
    return "paid" if paid >= total else "open"


async def _audit(db, tenant_id, *, entity_id, action, actor, actor_label, context):
    await write_audit_event(
        db, tenant_id=tenant_id, module="payroll", entity_type="pay_charge", entity_id=entity_id, entity_label=None,
        action=action, source="api", actor_user_id=actor, actor_label=actor_label, context_json=context,
        changed_fields=None, visibility="finance_sensitive", best_effort=False)


async def paid_by_charge(db: AsyncSession, tenant_id: int) -> dict[int, Decimal]:
    rows = (await db.execute(
        select(PayStatementLine.charge_id, func.sum(PayStatementLine.amount))
        .where(PayStatementLine.tenant_id == tenant_id, PayStatementLine.charge_id.is_not(None),
               PayStatementLine.voided_at.is_(None))
        .group_by(PayStatementLine.charge_id))).all()
    return dict(rows)


async def list_types(db: AsyncSession, tenant_id: int) -> list[str]:
    return list((await db.scalars(select(PayChargeType.name).where(PayChargeType.tenant_id == tenant_id)
                                  .order_by(func.lower(PayChargeType.name)))).all())


async def list_charges(db: AsyncSession, tenant_id: int) -> list[dict]:
    rows = (await db.execute(
        select(PayCharge, PayChargeType.name, Person.first_name, Person.last_name)
        .join(PayChargeType, (PayChargeType.id == PayCharge.charge_type_id) & (PayChargeType.tenant_id == PayCharge.tenant_id))
        .join(Person, (Person.id == PayCharge.person_id) & (Person.tenant_id == PayCharge.tenant_id))
        .where(PayCharge.tenant_id == tenant_id).order_by(PayCharge.id.desc()))).all()
    taken = (await db.execute(
        select(PayStatementLine.charge_id, PayStatementLine.amount, PayRun.id, PayRun.period_start, PayRun.period_end)
        .join(PayStatement, (PayStatement.id == PayStatementLine.statement_id) & (PayStatement.tenant_id == PayStatementLine.tenant_id))
        .join(PayRun, (PayRun.id == PayStatement.pay_run_id) & (PayRun.tenant_id == PayStatement.tenant_id))
        .where(PayStatementLine.tenant_id == tenant_id, PayStatementLine.charge_id.is_not(None),
               PayStatementLine.voided_at.is_(None))
        .order_by(PayRun.id))).all()
    history: dict[int, list[dict]] = {}
    for charge_id, amount, run_id, start, end in taken:
        history.setdefault(charge_id, []).append(
            {"pay_run_id": run_id, "period_start": start, "period_end": end, "amount": amount})
    out = []
    for c, type_name, first_name, last_name in rows:
        paid = sum((h["amount"] for h in history.get(c.id, [])), ZERO)
        out.append({
            "id": c.id, "person_id": c.person_id, "person_name": f"{first_name} {last_name}", "type": type_name,
            "reason": c.reason, "total": c.total, "per_pay": c.per_pay, "currency": c.currency,
            "start_date": c.start_date, "paid": paid, "left": max(c.total - paid, ZERO),
            "status": status_of(c.total, paid, c.cancelled_at is not None), "cancel_reason": c.cancel_reason,
            "history": history.get(c.id, []),
        })
    return out


async def add_charge(db: AsyncSession, tenant_id: int, *, person_id: int, type_name: str, reason: str, total: Decimal,
                     per_pay: Decimal, currency: str, start_date: date, actor: int | None,
                     actor_label: str | None = None) -> int:
    if per_pay > total:
        raise ChargeError(422, "PER_PAY_TOO_BIG", "The amount per pay is more than the total")
    person = await db.scalar(select(Person.id).where(Person.tenant_id == tenant_id, Person.id == person_id))
    if person is None:
        raise ChargeError(404, "PERSON_NOT_FOUND", "Person not found")
    name = " ".join(type_name.split())
    kind = await db.scalar(select(PayChargeType).where(
        PayChargeType.tenant_id == tenant_id, func.lower(PayChargeType.name) == name.lower()))
    if kind is None:  # "+ New type": a new kind of charge is just a new row
        kind = PayChargeType(tenant_id=tenant_id, name=name, created_by=actor)
        db.add(kind)
        await db.flush()
    row = PayCharge(tenant_id=tenant_id, person_id=person_id, charge_type_id=kind.id, reason=reason, total=total,
                    per_pay=per_pay, currency=currency, start_date=start_date, created_by=actor)
    db.add(row)
    await db.flush()
    await _audit(db, tenant_id, entity_id=row.id, action="pay_charge_added", actor=actor, actor_label=actor_label,
                 context={"person_id": person_id, "type": kind.name, "reason": reason})
    return row.id


async def cancel_charge(db: AsyncSession, tenant_id: int, charge_id: int, *, reason: str, actor: int | None,
                        actor_label: str | None = None) -> None:
    """Stops further instalments. Amounts already taken stay as history."""
    row = await db.scalar(select(PayCharge).where(
        PayCharge.tenant_id == tenant_id, PayCharge.id == charge_id).with_for_update())
    if row is None:
        raise ChargeError(404, "CHARGE_NOT_FOUND", "Charge not found")
    if row.cancelled_at is not None:
        return
    row.cancelled_at, row.cancelled_by, row.cancel_reason = datetime.now(timezone.utc), actor, reason
    await db.flush()
    await _audit(db, tenant_id, entity_id=row.id, action="pay_charge_cancelled", actor=actor, actor_label=actor_label,
                 context={"person_id": row.person_id, "reason": reason})


async def charge_lines(db: AsyncSession, tenant_id: int, person_id: int, run_id: int, on: date,
                       lines: list[pay_calc.Line], bank_rate: Decimal | None,
                       notes: list[str]) -> list[tuple[int, pay_calc.Line]]:
    """The instalments this pay takes, oldest charge first, from what is left of the pay in the charge's currency.

    ``on`` is the pay date (the period end when the agreement has no pay schedule). What a pay cannot cover stays
    owing on the charge; it never becomes a negative pay or a carried-forward shortfall.
    """
    charges = (await db.execute(
        select(PayCharge, PayChargeType.name)
        .join(PayChargeType, (PayChargeType.id == PayCharge.charge_type_id) & (PayChargeType.tenant_id == PayCharge.tenant_id))
        .where(PayCharge.tenant_id == tenant_id, PayCharge.person_id == person_id, PayCharge.cancelled_at.is_(None),
               PayCharge.start_date <= on)
        .order_by(PayCharge.start_date, PayCharge.id).with_for_update(of=PayCharge))).all()
    if not charges:
        return []
    paid = await paid_by_charge(db, tenant_id)
    room = pay_calc.settle([(x.kind, x.currency, x.amount) for x in lines], bank_rate)["payout"]
    out: list[tuple[int, pay_calc.Line]] = []
    for c, type_name in charges:
        before = paid.get(c.id, ZERO)
        wanted = min(c.per_pay, c.total - before)
        if wanted <= 0:
            continue
        take = instalment(c.total, c.per_pay, before, room.get(c.currency, ZERO))
        if take < wanted:
            notes.append(f"{type_name}: {c.currency} {pay_calc.money(wanted - take)} not taken, "
                         "not enough pay; it stays owing.")
        if take <= 0:
            continue
        room[c.currency] -= take
        left = pay_calc.money(c.total - before - take)
        out.append((c.id, pay_calc.Line(
            "deduction", "charge", c.id * 10**9 + run_id,
            f"{type_name}: {c.reason} (total {pay_calc.money(c.total)}, left {left})",
            None, None, take, c.currency)))
    return out
