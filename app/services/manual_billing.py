"""Manual billing (owner 2026-12-15): the owner activates a company by hand, sets its price (catalogue or custom), gives a discount, extends a
trial, issues invoices and records money actually received. No Stripe yet; the same tables and rules carry over when Stripe comes.

Rules
  * Amounts are integer cents, CAD. Invoices and payments are never edited or deleted: an invoice is voided (with a reason), a payment is
    reversed (a linked row). Every action writes a billing audit event with who and why.
  * Terms are append-only; the newest row is the current agreement. An invoice freezes its own lines and amounts.
  * Access: subscription.access_through is the date full access is guaranteed until. Activation sets it to the first invoice's due date;
    paying an invoice sets it to that invoice's period end; an open invoice keeps access to its due date if that is later. After access_through + GRACE_DAYS an ACTIVE company becomes PAYMENT_OVERDUE
    (restricted to the owner and the recovery area). Internal grants are never restricted.
  * A payment is allocated to the oldest open invoices first; anything left is credit on the account (shown, applied by the next payment).
"""
from __future__ import annotations

import calendar
import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform import (
    BillingAuditEvent, BillingNotice, BillingSeller, BillingSettings, CreditNote, Invoice, Payment, PaymentAllocation, PlatformOwnerProfile,
    PlatformSubscription, PlatformTenant, SubscriptionPlan, SubscriptionStatus, SubscriptionTerms,
)
from app.services import billing_catalogue as bc
from app.services.account_number import account_number

GRACE_DAYS = 7                 # after access_through, an unpaid ACTIVE company keeps full access this long
MAX_TRIAL_EXTENSION_DAYS = 90  # one extension at most this long; several extensions are allowed, each audited
METHODS = ("ETRANSFER", "BANK", "CASH", "CHEQUE", "OTHER")
INTERVALS = ("MONTHLY", "ANNUAL")
CURRENCY = "CAD"


def _bad(msg: str, code: int = status.HTTP_400_BAD_REQUEST) -> HTTPException:
    return HTTPException(status_code=code, detail=msg)


def add_months(d: date, months: int) -> date:
    m0 = d.month - 1 + months
    y, m = d.year + m0 // 12, m0 % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def period_end(start: date, interval: str) -> date:
    """Exclusive end of a period starting `start`: the next period starts on this date."""
    return add_months(start, 1 if interval == "MONTHLY" else 12)


# ---- amounts -----------------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Amounts:
    base_cents: int
    discount_cents: int
    net_cents: int
    tax_cents: int
    total_cents: int


def amounts(base_cents: int, discount_bps: int, discount_cents: int, tax_rate_bps: int) -> Amounts:
    """Percent discount first, then the fixed discount, never below zero; tax on the discounted price, rounded half up to the cent."""
    pct = (base_cents * discount_bps + 5000) // 10000
    disc = min(base_cents, pct + discount_cents)
    net = base_cents - disc
    tax = (net * tax_rate_bps + 5000) // 10000
    return Amounts(base_cents, disc, net, tax, net + tax)


async def catalogue_price(db: AsyncSession, package: str, interval: str, units: int, seats: int) -> tuple[int, int | None]:
    """Price from the PUBLISHED catalogue: base for the interval plus extra trucks/seats beyond what the package includes.
    Returns (cents, catalogue_version_id). Raises 400 when the package has no catalogue price (use a custom price)."""
    v = await bc.current_version(db)
    if v is None:
        raise _bad("No price list is published. Publish one under Prices and trial, or enter a custom price.")
    line = next((r for r in await bc.version_lines(db, v.id) if r.package_code == package), None)
    if line is None or not line.offered:
        raise _bad(f"{package} is not offered in the published price list. Enter a custom price.")
    base = line.monthly_cents if interval == "MONTHLY" else line.annual_cents
    if base is None:
        raise _bad(f"{package} has no {interval.lower()} price in the price list. Enter a custom price.")
    mult = 1 if interval == "MONTHLY" else 12          # extras are listed per month
    extra_u, extra_s = max(0, units - line.included_units), max(0, seats - line.included_seats)
    if extra_u and line.extra_unit_cents is None or extra_s and line.extra_seat_cents is None:
        raise _bad("The price list has no price for the extra trucks or seats. Enter a custom price.")
    total = base + mult * (extra_u * (line.extra_unit_cents or 0) + extra_s * (line.extra_seat_cents or 0))
    return total, v.id


# ---- terms -------------------------------------------------------------------------------------------------------------------------
async def current_terms(db: AsyncSession, tenant_id: int) -> SubscriptionTerms | None:
    return await db.scalar(select(SubscriptionTerms).where(SubscriptionTerms.tenant_id == int(tenant_id))
                           .order_by(SubscriptionTerms.id.desc()).limit(1))


async def _lock_tenant(db: AsyncSession, tenant_id: int) -> PlatformTenant:
    t = await db.scalar(select(PlatformTenant).where(PlatformTenant.id == int(tenant_id)).with_for_update())
    if t is None:
        raise HTTPException(status_code=404, detail="Company not found")
    return t


async def _subscription(db: AsyncSession, tenant_id: int) -> PlatformSubscription:
    from app.services.subscription_state import current_subscription_query
    sub = await db.scalar(current_subscription_query(tenant_id).with_for_update())
    if sub is None:
        raise _bad("This company has no subscription record.", 409)
    return sub


def _need_reason(reason: str, what: str) -> str:
    r = (reason or "").strip()
    if len(r) < 5:
        raise _bad(f"Give a reason for {what} (at least 5 characters)")
    return r


async def set_terms(db: AsyncSession, tenant_id: int, *, package: str, interval: str, units: int, seats: int, custom_price_cents: int | None,
                    discount_bps: int, discount_cents: int, tax_rate_bps: int, note: str | None, reason: str, actor: str,
                    tax_label: str | None = None) -> SubscriptionTerms:
    package = (package or "").strip().upper()
    if package not in {"BASIC", "PRO", "ENTERPRISE"}:
        raise _bad("Unknown package")
    if interval not in INTERVALS:
        raise _bad("Billing interval must be MONTHLY or ANNUAL")
    if min(units, seats, discount_bps, discount_cents, tax_rate_bps) < 0 or discount_bps > 10000 or tax_rate_bps > 3000:
        raise _bad("Discount percent must be 0 to 100 and tax rate 0 to 30")
    reason = _need_reason(reason, "this price or package change")
    t = await _lock_tenant(db, tenant_id)
    if custom_price_cents is not None:
        if custom_price_cents < 0:
            raise _bad("Price cannot be negative")
        base, version_id, source = int(custom_price_cents), None, "CUSTOM"
    else:
        base, version_id = await catalogue_price(db, package, interval, units, seats)
        source = "CATALOGUE"
    if discount_cents > base:
        raise _bad("The fixed discount is larger than the price")
    row = SubscriptionTerms(tenant_id=t.id, package_code=package, billing_interval=interval, base_cents=base, price_source=source, units=units,
                            seats=seats, discount_bps=discount_bps, discount_cents=discount_cents, tax_rate_bps=tax_rate_bps,
                            catalogue_version_id=version_id, tax_label=((tax_label or "").strip()[:40] or None), note=(note or None), reason=reason, created_by=actor,
                            created_at=datetime.now(timezone.utc))
    db.add(row)
    await db.flush()
    await bc.audit(db, "terms.set", "terms", row.id, actor, tenant_id=t.id,
                   detail={"package": package, "interval": interval, "base_cents": base, "source": source, "units": units, "seats": seats,
                           "discount_bps": discount_bps, "discount_cents": discount_cents, "tax_rate_bps": tax_rate_bps, "reason": reason})
    return row


# ---- trial -------------------------------------------------------------------------------------------------------------------------
async def extend_trial(db: AsyncSession, tenant_id: int, *, days: int, reason: str, actor: str) -> PlatformSubscription:
    if not 1 <= days <= MAX_TRIAL_EXTENSION_DAYS:
        raise _bad(f"Extend by 1 to {MAX_TRIAL_EXTENSION_DAYS} days")
    reason = _need_reason(reason, "extending the trial")
    t = await _lock_tenant(db, tenant_id)
    sub = await _subscription(db, t.id)
    if sub.status != SubscriptionStatus.TRIAL_ACTIVE.value:
        raise _bad("Only a company on a trial can have its trial extended.", 409)
    now = datetime.now(timezone.utc)
    old = sub.trial_ends_at
    old_aware = old if old is None or old.tzinfo else old.replace(tzinfo=timezone.utc)
    base = old_aware if old_aware is not None and old_aware > now else now          # an ended trial restarts from today
    sub.trial_ends_at = base + timedelta(days=days)
    sub.updated_at = now
    await bc.audit(db, "trial.extended", "subscription", sub.id, actor, tenant_id=t.id,
                   detail={"days": days, "old_ends_at": old_aware.isoformat() if old_aware else None, "new_ends_at": sub.trial_ends_at.isoformat(), "reason": reason})
    await db.flush()
    return sub


# ---- invoices ----------------------------------------------------------------------------------------------------------------------
def _lines_for(terms: SubscriptionTerms, start: date, end: date) -> list[dict]:
    label = {"MONTHLY": "monthly", "ANNUAL": "annual"}[terms.billing_interval]
    lines = [{"description": f"TruckERP {terms.package_code.title()} plan, {label} ({start.isoformat()} to {(end - timedelta(days=1)).isoformat()})",
              "detail": f"{terms.units} trucks, {terms.seats} office seats" + (" · custom price" if terms.price_source == "CUSTOM" else ""),
              "qty": 1, "unit_cents": terms.base_cents, "amount_cents": terms.base_cents}]
    a = amounts(terms.base_cents, terms.discount_bps, terms.discount_cents, terms.tax_rate_bps)
    if a.discount_cents:
        lines.append({"description": "Discount", "detail": None, "qty": 1, "unit_cents": -a.discount_cents, "amount_cents": -a.discount_cents})
    return lines


async def issue_invoice(db: AsyncSession, tenant_id: int, *, period_start: date | None, due_days: int, actor: str) -> Invoice:
    if not 0 <= due_days <= 60:
        raise _bad("Payment is due in 0 to 60 days")
    t = await _lock_tenant(db, tenant_id)
    terms = await current_terms(db, t.id)
    if terms is None:
        raise _bad("Set the company's price and package first.", 409)
    sub = await _subscription(db, t.id)
    if sub.status == SubscriptionStatus.CANCELLED.value:
        raise _bad("This subscription is cancelled.", 409)
    if period_start is None:                                   # default: the period after the last non-void invoice, else today
        last = await db.scalar(select(func.max(Invoice.period_end)).where(Invoice.tenant_id == t.id, Invoice.status != "VOID"))
        period_start = last or datetime.now(timezone.utc).date()
    if await db.scalar(select(Invoice.id).where(Invoice.tenant_id == t.id, Invoice.period_start == period_start, Invoice.status != "VOID")):
        raise _bad("An invoice for that period already exists.", 409)
    end = period_end(period_start, terms.billing_interval)
    a = amounts(terms.base_cents, terms.discount_bps, terms.discount_cents, terms.tax_rate_bps)
    seq = int(await db.scalar(text("select nextval('platform_invoice_no_seq')")))
    now = datetime.now(timezone.utc)
    inv = Invoice(invoice_no=f"INV-{now.year}-{seq:06d}", tenant_id=t.id, terms_id=terms.id, period_start=period_start, period_end=end,
                  lines=json.dumps(_lines_for(terms, period_start, end)), subtotal_cents=a.base_cents, discount_cents=a.discount_cents,
                  tax_cents=a.tax_cents, total_cents=a.total_cents, tax_label=terms.tax_label, currency=CURRENCY, status="PAID" if a.total_cents == 0 else "ISSUED",
                  issued_at=now, due_on=now.date() + timedelta(days=due_days), issued_by=actor)
    db.add(inv)
    await db.flush()
    await bc.audit(db, "invoice.issued", "invoice", inv.id, actor, tenant_id=t.id,
                   detail={"no": inv.invoice_no, "period": [period_start.isoformat(), end.isoformat()], "total_cents": a.total_cents, "due_on": inv.due_on.isoformat()})
    await apply_credit(db, t.id)
    await recompute_access(db, t.id)
    await db.refresh(inv)
    return inv


async def void_invoice(db: AsyncSession, invoice_id: int, *, reason: str, actor: str) -> Invoice:
    reason = _need_reason(reason, "voiding an invoice")
    inv = await db.scalar(select(Invoice).where(Invoice.id == int(invoice_id)).with_for_update())
    if inv is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    await _lock_tenant(db, inv.tenant_id)
    if inv.status == "VOID":
        raise _bad("Invoice is already void.", 409)
    if await invoice_paid_cents(db, inv.id) != 0:
        raise _bad("This invoice has payments on it. Reverse the payment first.", 409)
    inv.status, inv.voided_at, inv.voided_by, inv.void_reason = "VOID", datetime.now(timezone.utc), actor, reason
    await bc.audit(db, "invoice.voided", "invoice", inv.id, actor, tenant_id=inv.tenant_id, detail={"no": inv.invoice_no, "reason": reason})
    await db.flush()
    await recompute_access(db, inv.tenant_id)
    return inv


async def invoice_paid_cents(db: AsyncSession, invoice_id: int) -> int:
    return int(await db.scalar(select(func.coalesce(func.sum(PaymentAllocation.amount_cents), 0)).where(PaymentAllocation.invoice_id == invoice_id)))


async def _paid_by_invoice(db: AsyncSession, tenant_id: int) -> dict[int, int]:
    rows = (await db.execute(select(PaymentAllocation.invoice_id, func.sum(PaymentAllocation.amount_cents))
                             .join(Invoice, Invoice.id == PaymentAllocation.invoice_id).where(Invoice.tenant_id == tenant_id)
                             .group_by(PaymentAllocation.invoice_id))).all()
    return {int(i): int(s) for i, s in rows}


async def _credited_by_invoice(db: AsyncSession, tenant_id: int) -> dict[int, int]:
    rows = (await db.execute(select(CreditNote.invoice_id, func.sum(CreditNote.amount_cents)).where(CreditNote.tenant_id == tenant_id)
                             .group_by(CreditNote.invoice_id))).all()
    return {int(i): int(a) for i, a in rows}


def _settled(inv: Invoice, paid: int, credited: int) -> bool:
    return paid + credited >= inv.total_cents


# ---- activation --------------------------------------------------------------------------------------------------------------------
async def activate(db: AsyncSession, tenant_id: int, *, start: date | None, due_days: int, reason: str, actor: str) -> tuple[PlatformSubscription, Invoice]:
    """Turn a trial company into a paying one by hand: needs agreed terms; issues the first invoice; access is guaranteed to its due date."""
    reason = _need_reason(reason, "activating the subscription")
    t = await _lock_tenant(db, tenant_id)
    if await bc.active_grant(db, t.id) is not None:
        raise _bad("This company has an internal non-billable grant. Revoke it before billing the company.", 409)
    sub = await _subscription(db, t.id)
    if sub.status != SubscriptionStatus.TRIAL_ACTIVE.value:
        raise _bad("Only a company on a trial can be activated.", 409)
    terms = await current_terms(db, t.id)
    if terms is None:
        raise _bad("Set the company's price and package first.", 409)
    now = datetime.now(timezone.utc)
    sub.status, sub.plan, sub.activated_at, sub.package_code, sub.updated_at = (
        SubscriptionStatus.ACTIVE.value, SubscriptionPlan.PAID.value, now, terms.package_code, now)
    await db.flush()
    inv = await issue_invoice(db, t.id, period_start=start or now.date(), due_days=due_days, actor=actor)
    await bc.audit(db, "subscription.activated", "subscription", sub.id, actor, tenant_id=t.id,
                   detail={"package": terms.package_code, "interval": terms.billing_interval, "first_invoice": inv.invoice_no, "reason": reason})
    return sub, inv


# ---- access date -------------------------------------------------------------------------------------------------------------------
async def recompute_access(db: AsyncSession, tenant_id: int) -> date | None:
    """access_through = the later of the end of the latest PAID period and the earliest open invoice's due date (payment terms, then grace)."""
    sub = await _subscription(db, tenant_id)
    paid_end = await db.scalar(select(func.max(Invoice.period_end)).where(Invoice.tenant_id == tenant_id, Invoice.status == "PAID"))
    open_due = await db.scalar(select(func.min(Invoice.due_on)).where(Invoice.tenant_id == tenant_id, Invoice.status == "ISSUED"))
    # Payment terms are honoured: an open invoice keeps full access to its due date, and the grace period counts from there.
    through = max(paid_end, open_due) if paid_end is not None and open_due is not None else (paid_end if paid_end is not None else open_due)
    if sub.activated_at is not None:
        sub.access_through = through
        sub.updated_at = datetime.now(timezone.utc)
    await db.flush()
    return through


# ---- payments ----------------------------------------------------------------------------------------------------------------------
async def credit_cents(db: AsyncSession, tenant_id: int) -> int:
    """Money received (net of reversals) not yet allocated to an invoice."""
    received = int(await db.scalar(select(func.coalesce(func.sum(Payment.amount_cents), 0)).where(Payment.tenant_id == tenant_id, Payment.kind == "PAYMENT")))
    reversed_ = int(await db.scalar(select(func.coalesce(func.sum(Payment.amount_cents), 0)).where(Payment.tenant_id == tenant_id, Payment.kind == "REVERSAL")))
    allocated = int(await db.scalar(select(func.coalesce(func.sum(PaymentAllocation.amount_cents), 0)).join(Invoice, Invoice.id == PaymentAllocation.invoice_id)
                                    .where(Invoice.tenant_id == tenant_id)))
    return received - reversed_ - allocated


async def apply_credit(db: AsyncSession, tenant_id: int) -> int:
    """Spend every payment's unallocated money on the oldest open invoices (a reversed payment is skipped). Returns cents allocated.
    Called after a payment is recorded and after an invoice is issued, so credit always pays the next invoice by itself."""
    open_inv = (await db.execute(select(Invoice).where(Invoice.tenant_id == tenant_id, Invoice.status == "ISSUED")
                                 .order_by(Invoice.period_start, Invoice.id).with_for_update())).scalars().all()
    if not open_inv:
        return 0
    reversed_ids = set((await db.execute(select(Payment.reverses_payment_id).where(Payment.tenant_id == tenant_id, Payment.kind == "REVERSAL"))).scalars().all())
    pays = [p for p in (await db.execute(select(Payment).where(Payment.tenant_id == tenant_id, Payment.kind == "PAYMENT").order_by(Payment.id))).scalars().all()
            if p.id not in reversed_ids]
    if not pays:
        return 0
    by_pay = {int(i): int(a) for i, a in (await db.execute(select(PaymentAllocation.payment_id, func.sum(PaymentAllocation.amount_cents))
                                                          .where(PaymentAllocation.payment_id.in_([p.id for p in pays]))
                                                          .group_by(PaymentAllocation.payment_id))).all()}
    paid = await _paid_by_invoice(db, tenant_id)
    credited = await _credited_by_invoice(db, tenant_id)
    now, total = datetime.now(timezone.utc), 0
    for p in pays:
        remaining = p.amount_cents - by_pay.get(p.id, 0)
        for inv in open_inv:
            if remaining <= 0:
                break
            if inv.status != "ISSUED":
                continue
            due = inv.total_cents - paid.get(inv.id, 0) - credited.get(inv.id, 0)
            take = min(due, remaining)
            if take <= 0:
                continue
            db.add(PaymentAllocation(payment_id=p.id, invoice_id=inv.id, amount_cents=take, created_at=now))
            paid[inv.id] = paid.get(inv.id, 0) + take
            remaining -= take
            total += take
            if take == due:
                inv.status = "PAID"
    await db.flush()
    return total


async def record_payment(db: AsyncSession, tenant_id: int, *, method: str, amount_cents: int, received_on: date, payer: str | None, reference: str | None,
                         note: str | None, idempotency_key: str, actor: str) -> tuple[Payment, dict]:
    if method not in METHODS:
        raise _bad("Unknown payment method")
    if amount_cents <= 0:
        raise _bad("The amount must be more than zero")
    if received_on > datetime.now(timezone.utc).date() + timedelta(days=1):
        raise _bad("The received date cannot be in the future")
    key = (idempotency_key or "").strip()
    if not 8 <= len(key) <= 80:
        raise _bad("Missing request key (reload the page and try again)")
    t = await _lock_tenant(db, tenant_id)
    existing = await db.scalar(select(Payment).where(Payment.idempotency_key == key))
    if existing is not None:                                   # the same submit twice: return the first result, record nothing
        if existing.tenant_id != t.id:
            raise _bad("That request key belongs to another company.", 409)
        return existing, {"duplicate_submit": True}
    ref = (reference or "").strip() or None
    dup_ref = bool(ref) and bool(await db.scalar(select(Payment.id).where(Payment.tenant_id == t.id, Payment.kind == "PAYMENT", Payment.reference == ref)))
    pay = Payment(tenant_id=t.id, kind="PAYMENT", method=method, amount_cents=amount_cents, received_on=received_on, payer=(payer or "").strip() or None,
                  reference=ref, note=(note or "").strip() or None, recorded_by=actor, created_at=datetime.now(timezone.utc), idempotency_key=key)
    db.add(pay)
    await db.flush()
    allocated = await apply_credit(db, t.id)
    await bc.audit(db, "payment.recorded", "payment", pay.id, actor, tenant_id=t.id,
                   detail={"method": method, "amount_cents": amount_cents, "received_on": received_on.isoformat(), "reference": ref, "allocated_cents": allocated})
    await recompute_access(db, t.id)
    return pay, {"duplicate_submit": False, "duplicate_reference": dup_ref, "allocated_cents": allocated, "credit_cents": await credit_cents(db, t.id)}


async def reverse_payment(db: AsyncSession, payment_id: int, *, reason: str, actor: str) -> Payment:
    reason = _need_reason(reason, "reversing a payment")
    pay = await db.scalar(select(Payment).where(Payment.id == int(payment_id)).with_for_update())
    if pay is None or pay.kind != "PAYMENT":
        raise HTTPException(status_code=404, detail="Payment not found")
    await _lock_tenant(db, pay.tenant_id)
    if await db.scalar(select(Payment.id).where(Payment.reverses_payment_id == pay.id)):
        raise _bad("This payment was already reversed.", 409)
    now = datetime.now(timezone.utc)
    rev = Payment(tenant_id=pay.tenant_id, kind="REVERSAL", method=pay.method, amount_cents=pay.amount_cents, received_on=now.date(), payer=pay.payer,
                  reference=pay.reference, note=None, recorded_by=actor, created_at=now, reverses_payment_id=pay.id, reverse_reason=reason)
    db.add(rev)
    await db.flush()
    allocs = (await db.execute(select(PaymentAllocation).where(PaymentAllocation.payment_id == pay.id))).scalars().all()
    for a in allocs:
        db.add(PaymentAllocation(payment_id=rev.id, invoice_id=a.invoice_id, amount_cents=-a.amount_cents, created_at=now))
        inv = await db.get(Invoice, a.invoice_id)
        if inv is not None and inv.status == "PAID":
            await db.flush()
            cr = (await _credited_by_invoice(db, pay.tenant_id)).get(inv.id, 0)
            if not _settled(inv, await invoice_paid_cents(db, inv.id), cr):
                inv.status = "ISSUED"
    await db.flush()
    await bc.audit(db, "payment.reversed", "payment", pay.id, actor, tenant_id=pay.tenant_id,
                   detail={"reversal_id": rev.id, "amount_cents": pay.amount_cents, "reason": reason})
    await recompute_access(db, pay.tenant_id)
    return rev


# ---- seller ------------------------------------------------------------------------------------------------------------------------
async def get_seller(db: AsyncSession) -> BillingSeller:
    s = await db.get(BillingSeller, 1)
    if s is None:
        s = BillingSeller(id=1)
        db.add(s)
        await db.flush()
    return s


async def set_seller(db: AsyncSession, *, legal_name: str | None, address: str | None, tax_number: str | None, payment_instructions: str | None,
                     invoice_footer: str | None, actor: str) -> BillingSeller:
    s = await get_seller(db)
    s.legal_name, s.address, s.tax_number = (legal_name or None), (address or None), (tax_number or None)
    s.payment_instructions, s.invoice_footer = (payment_instructions or None), (invoice_footer or None)
    s.updated_by, s.updated_at = actor, datetime.now(timezone.utc)
    await bc.audit(db, "seller.updated", "seller", 1, actor, detail={"legal_name": legal_name, "tax_number": tax_number})
    await db.flush()
    return s


# ---- read model --------------------------------------------------------------------------------------------------------------------
def terms_out(t: SubscriptionTerms | None) -> dict | None:
    if t is None:
        return None
    a = amounts(t.base_cents, t.discount_bps, t.discount_cents, t.tax_rate_bps)
    return {"id": t.id, "package_code": t.package_code, "billing_interval": t.billing_interval, "base_cents": t.base_cents, "price_source": t.price_source,
            "units": t.units, "seats": t.seats, "discount_bps": t.discount_bps, "discount_cents": t.discount_cents, "tax_rate_bps": t.tax_rate_bps,
            "tax_label": t.tax_label, "note": t.note, "reason": t.reason, "created_by": t.created_by, "created_at": t.created_at,
            "discount_total_cents": a.discount_cents, "net_cents": a.net_cents, "tax_cents": a.tax_cents, "total_cents": a.total_cents}


def invoice_out(i: Invoice, paid_cents: int = 0, credited_cents: int = 0) -> dict:
    return {"id": i.id, "invoice_no": i.invoice_no, "period_start": i.period_start, "period_end": i.period_end, "lines": json.loads(i.lines),
            "subtotal_cents": i.subtotal_cents, "discount_cents": i.discount_cents, "tax_cents": i.tax_cents, "total_cents": i.total_cents,
            "paid_cents": paid_cents, "credited_cents": credited_cents, "tax_label": i.tax_label,
            "due_cents": max(0, i.total_cents - paid_cents - credited_cents) if i.status != "VOID" else 0, "currency": i.currency,
            "status": i.status, "issued_at": i.issued_at, "due_on": i.due_on, "issued_by": i.issued_by, "voided_at": i.voided_at,
            "voided_by": i.voided_by, "void_reason": i.void_reason}


def payment_out(p: Payment, reversed_by: int | None = None) -> dict:
    return {"id": p.id, "kind": p.kind, "method": p.method, "amount_cents": p.amount_cents, "received_on": p.received_on, "payer": p.payer,
            "reference": p.reference, "note": p.note, "recorded_by": p.recorded_by, "created_at": p.created_at,
            "reverses_payment_id": p.reverses_payment_id, "reverse_reason": p.reverse_reason, "reversed_by_id": reversed_by}


# ---- credit notes ------------------------------------------------------------------------------------------------------------------
async def issue_credit_note(db: AsyncSession, invoice_id: int, *, amount_cents: int, reason: str, actor: str) -> CreditNote:
    """A concession on one open invoice (service credit, waived late fee). Never edited. Fully covering the invoice settles it."""
    reason = _need_reason(reason, "a credit note")
    inv = await db.scalar(select(Invoice).where(Invoice.id == int(invoice_id)).with_for_update())
    if inv is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    await _lock_tenant(db, inv.tenant_id)
    if inv.status != "ISSUED":
        raise _bad("Only an open invoice can be credited. For a paid invoice reverse the payment.", 409)
    due = inv.total_cents - await invoice_paid_cents(db, inv.id) - (await _credited_by_invoice(db, inv.tenant_id)).get(inv.id, 0)
    if not 0 < amount_cents <= due:
        raise _bad(f"The credit must be more than zero and no more than the amount still due ({due / 100:.2f}).")
    now = datetime.now(timezone.utc)
    seq = int(await db.scalar(text("select nextval('platform_credit_note_no_seq')")))
    cn = CreditNote(credit_no=f"CN-{now.year}-{seq:06d}", tenant_id=inv.tenant_id, invoice_id=inv.id, amount_cents=amount_cents, reason=reason,
                    created_by=actor, created_at=now)
    db.add(cn)
    await db.flush()
    if amount_cents == due:
        inv.status = "PAID"
    await bc.audit(db, "credit_note.issued", "credit_note", cn.id, actor, tenant_id=inv.tenant_id,
                   detail={"no": cn.credit_no, "invoice": inv.invoice_no, "amount_cents": amount_cents, "reason": reason})
    await recompute_access(db, inv.tenant_id)
    return cn


# ---- cancel at the end of the paid period ------------------------------------------------------------------------------------------
async def schedule_cancel(db: AsyncSession, tenant_id: int, *, cancel_on: date | None, reason: str, actor: str) -> PlatformSubscription:
    """cancel_on = the day access ends (the company keeps what it paid for). None clears a scheduled cancellation."""
    t = await _lock_tenant(db, tenant_id)
    sub = await _subscription(db, t.id)
    if sub.status != SubscriptionStatus.ACTIVE.value:
        raise _bad("Only a paying company can be set to cancel. A trial simply ends.", 409)
    if cancel_on is None:
        if sub.cancel_at is None:
            raise _bad("No cancellation is scheduled.", 409)
        sub.cancel_at = None
        await bc.audit(db, "cancel.withdrawn", "subscription", sub.id, actor, tenant_id=t.id, detail={"reason": (reason or "").strip() or None})
    else:
        reason = _need_reason(reason, "cancelling")
        if cancel_on < datetime.now(timezone.utc).date():
            raise _bad("The cancellation date cannot be in the past.")
        sub.cancel_at = cancel_on
        await bc.audit(db, "cancel.scheduled", "subscription", sub.id, actor, tenant_id=t.id, detail={"cancel_on": cancel_on.isoformat(), "reason": reason})
    sub.updated_at = datetime.now(timezone.utc)
    await db.flush()
    return sub


# ---- settings ----------------------------------------------------------------------------------------------------------------------
async def get_settings(db: AsyncSession) -> BillingSettings:
    s = await db.get(BillingSettings, 1)
    if s is None:
        s = BillingSettings(id=1, auto_invoice=False, invoice_lead_days=7, default_due_days=7, emails_enabled=False)
        db.add(s)
        await db.flush()
    return s


async def set_settings(db: AsyncSession, *, auto_invoice: bool, invoice_lead_days: int, default_due_days: int, emails_enabled: bool, actor: str) -> BillingSettings:
    if not 0 <= invoice_lead_days <= 30 or not 0 <= default_due_days <= 60:
        raise _bad("Invoice lead time is 0 to 30 days and payment terms 0 to 60 days")
    s = await get_settings(db)
    s.auto_invoice, s.invoice_lead_days, s.default_due_days, s.emails_enabled = auto_invoice, invoice_lead_days, default_due_days, emails_enabled
    s.updated_by, s.updated_at = actor, datetime.now(timezone.utc)
    await bc.audit(db, "settings.updated", "settings", 1, actor, detail={"auto_invoice": auto_invoice, "lead_days": invoice_lead_days,
                                                                          "due_days": default_due_days, "emails_enabled": emails_enabled})
    await db.flush()
    return s


def settings_out(s: BillingSettings) -> dict:
    return {"auto_invoice": s.auto_invoice, "invoice_lead_days": s.invoice_lead_days, "default_due_days": s.default_due_days,
            "emails_enabled": s.emails_enabled, "updated_by": s.updated_by, "updated_at": s.updated_at}


# ---- who gets the email ------------------------------------------------------------------------------------------------------------
async def billing_contact(db: AsyncSession, tenant_id: int) -> dict | None:
    t = await db.get(PlatformTenant, tenant_id)
    if t is None or not t.owner_profile_id:
        return None
    o = await db.get(PlatformOwnerProfile, t.owner_profile_id)
    if o is None:
        return None
    addr = ", ".join(x for x in (o.address_street, o.address_city, o.address_region, o.address_postal_code) if x)
    return {"name": f"{o.first_name} {o.last_name}".strip(), "email": o.email, "email_verified": o.email_verified_at is not None, "phone": o.phone,
            "address": addr or None}


async def account_detail(db: AsyncSession, tenant_id: int) -> dict:
    tenant = await db.get(PlatformTenant, tenant_id)
    if tenant is None:
        raise HTTPException(status_code=404, detail="Company not found")
    terms = await current_terms(db, tenant_id)
    history = (await db.execute(select(SubscriptionTerms).where(SubscriptionTerms.tenant_id == tenant_id).order_by(SubscriptionTerms.id.desc()))).scalars().all()
    paid = await _paid_by_invoice(db, tenant_id)
    invoices = (await db.execute(select(Invoice).where(Invoice.tenant_id == tenant_id).order_by(Invoice.period_start.desc(), Invoice.id.desc()))).scalars().all()
    pays = (await db.execute(select(Payment).where(Payment.tenant_id == tenant_id).order_by(Payment.id.desc()))).scalars().all()
    reversed_ids = {p.reverses_payment_id: p.id for p in pays if p.reverses_payment_id}
    credited = await _credited_by_invoice(db, tenant_id)
    open_due = sum(max(0, i.total_cents - paid.get(i.id, 0) - credited.get(i.id, 0)) for i in invoices if i.status == "ISSUED")
    notes = (await db.execute(select(CreditNote).where(CreditNote.tenant_id == tenant_id).order_by(CreditNote.id.desc()))).scalars().all()
    inv_no = {i.id: i.invoice_no for i in invoices}
    events = (await db.execute(select(BillingAuditEvent).where(BillingAuditEvent.tenant_id == tenant_id)
                               .order_by(BillingAuditEvent.id.desc()).limit(40))).scalars().all()
    notices = (await db.execute(select(BillingNotice).where(BillingNotice.tenant_id == tenant_id).order_by(BillingNotice.id.desc()).limit(20))).scalars().all()
    sub = await db.scalar(__import__("app.services.subscription_state", fromlist=["x"]).current_subscription_query(tenant_id))
    last_pay = next((p for p in pays if p.kind == "PAYMENT" and p.id not in reversed_ids), None)
    return {"tenant_id": tenant_id, "account_no": account_number(tenant_id), "name": tenant.name, "slug": tenant.slug, "terms": terms_out(terms), "terms_history": [terms_out(h) for h in history],
            "invoices": [invoice_out(i, paid.get(i.id, 0), credited.get(i.id, 0)) for i in invoices], "payments": [payment_out(p, reversed_ids.get(p.id)) for p in pays],
            "balance_due_cents": open_due, "credit_cents": await credit_cents(db, tenant_id), "grace_days": GRACE_DAYS,
            "credit_notes": [{"id": c.id, "credit_no": c.credit_no, "invoice_no": inv_no.get(c.invoice_id), "amount_cents": c.amount_cents, "reason": c.reason,
                              "created_by": c.created_by, "created_at": c.created_at} for c in notes],
            "cancel_at": sub.cancel_at if sub else None, "activated_at": sub.activated_at if sub else None,
            "customer_since": tenant.created_at, "last_method": last_pay.method if last_pay else None,
            "contact": await billing_contact(db, tenant_id),
            "history": [{"at": h.created_at, "action": h.action, "actor": h.actor, "detail": json.loads(h.detail) if h.detail else None} for h in events],
            "notices": [{"at": n.created_at, "kind": n.kind, "to": n.sent_to, "subject": n.subject, "status": n.status, "error": n.error} for n in notices]}
