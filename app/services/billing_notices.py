"""Customer billing emails (owner 2026-12-15). One row per attempt in platform_billing_notices; dedupe_key is unique so a reminder goes out once.
The wording is plain on purpose: what is owed, by when, how to pay, and exactly what happens if it is not paid."""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform import BillingNotice, Invoice, PlatformTenant
from app.services import manual_billing as mb
from app.services.billing_pdf import invoice_pdf, money

logger = logging.getLogger("trucking_erp.billing_notices")
RETRY_AFTER = timedelta(hours=1)


async def invoice_pdf_bytes(db: AsyncSession, inv: Invoice) -> bytes:
    t = await db.get(PlatformTenant, inv.tenant_id)
    seller = await mb.get_seller(db)
    credited = (await mb._credited_by_invoice(db, inv.tenant_id)).get(inv.id, 0)
    return invoice_pdf(invoice=inv, company_name=t.name, account_no=mb.account_number(t.id), seller=seller,
                       paid_cents=await mb.invoice_paid_cents(db, inv.id), credited_cents=credited)


def _d(x: date | datetime | None) -> str:
    return x.strftime("%B %d, %Y").replace(" 0", " ") if x else ""


async def _how_to_pay(db: AsyncSession) -> str:
    s = await mb.get_seller(db)
    return (s.payment_instructions or "Reply to this email and we will send payment details.").strip()


async def _owed(db: AsyncSession, inv: Invoice) -> int:
    return mb.invoice_out(inv, await mb.invoice_paid_cents(db, inv.id), (await mb._credited_by_invoice(db, inv.tenant_id)).get(inv.id, 0))["due_cents"]


async def send_notice(db: AsyncSession, tenant_id: int, *, kind: str, dedupe_key: str, subject: str, body: str, invoice_id: int | None = None,
                      attachments: list | None = None, force: bool = False) -> str:
    """Returns sent | failed | skipped | no_contact. Never raises: an email problem must not stop billing."""
    from app.utils.email import send_email
    now = datetime.now(timezone.utc)
    row = await db.scalar(select(BillingNotice).where(BillingNotice.dedupe_key == dedupe_key))
    if row is not None and row.status == "SENT":
        return "skipped"
    if row is not None and not force and now - row.created_at < RETRY_AFTER:
        return "skipped"
    contact = await mb.billing_contact(db, tenant_id)
    if contact is None or not contact.get("email"):
        return "no_contact"
    if row is None:
        row = BillingNotice(tenant_id=tenant_id, invoice_id=invoice_id, kind=kind, dedupe_key=dedupe_key, sent_to=contact["email"], subject=subject,
                            status="FAILED", created_at=now)
        db.add(row)
    row.sent_to, row.subject, row.created_at = contact["email"], subject, now
    try:
        await send_email(contact["email"], subject, f"Hello {contact['name'] or 'there'},\n\n{body}\n", category="operational", attachments=attachments)
        row.status, row.error = "SENT", None
        result = "sent"
    except Exception as exc:  # noqa: BLE001
        row.status, row.error = "FAILED", str(exc)[:300]
        logger.warning("billing email %s to tenant %s failed: %s", kind, tenant_id, exc)
        result = "failed"
    await db.flush()
    return result


async def notify_invoice(db: AsyncSession, inv: Invoice, *, force: bool = False, tag: str = "") -> str:
    t = await db.get(PlatformTenant, inv.tenant_id)
    due = await _owed(db, inv)
    pdf = await invoice_pdf_bytes(db, inv)
    body = (f"Your TruckERP invoice {inv.invoice_no} for {t.name} is attached.\n\n"
            f"  Period:  {_d(inv.period_start)} to {_d(inv.period_end - timedelta(days=1))}\n  Amount:  {money(inv.total_cents)}\n"
            f"  Due:     {_d(inv.due_on)}\n  Balance: {money(due)}\n\nHow to pay\n{await _how_to_pay(db)}\nPlease quote {inv.invoice_no}.\n")
    return await send_notice(db, inv.tenant_id, kind="invoice", dedupe_key=f"invoice:{inv.id}{tag}", subject=f"Invoice {inv.invoice_no} from TruckERP: {money(inv.total_cents)} due {_d(inv.due_on)}",
                             body=body, invoice_id=inv.id, attachments=[(f"{inv.invoice_no}.pdf", pdf, "application/pdf")], force=force)


async def notify_receipt(db: AsyncSession, pay, *, force: bool = False) -> str:
    t = await db.get(PlatformTenant, pay.tenant_id)
    credit = await mb.credit_cents(db, pay.tenant_id)
    body = (f"We received your payment of {money(pay.amount_cents)} on {_d(pay.received_on)} for {t.name}. Thank you.\n\n"
            + (f"{money(credit)} is held as credit and will be applied to your next invoice.\n" if credit > 0 else "")
            + "Your invoice and access are up to date.\n")
    return await send_notice(db, pay.tenant_id, kind="receipt", dedupe_key=f"receipt:{pay.id}", subject=f"Payment received: {money(pay.amount_cents)}, thank you",
                             body=body, force=force)


async def reminder(db: AsyncSession, inv: Invoice, kind: str, access_ends: date | None) -> str:
    """kind: due_soon | due_today | overdue | restrict_warning | restricted"""
    t = await db.get(PlatformTenant, inv.tenant_id)
    due = await _owed(db, inv)
    pay = await _how_to_pay(db)
    pdf = [(f"{inv.invoice_no}.pdf", await invoice_pdf_bytes(db, inv), "application/pdf")]
    tail = f"\nHow to pay\n{pay}\nPlease quote {inv.invoice_no}. If you have already paid, thank you; reply and we will check.\n"
    ends = _d(access_ends)
    texts = {
        "due_soon": (f"Invoice {inv.invoice_no} is due soon: {money(due)} by {_d(inv.due_on)}", f"A reminder that invoice {inv.invoice_no} ({money(due)}) for {t.name} is due on {_d(inv.due_on)}.\n" + tail),
        "due_today": (f"Invoice {inv.invoice_no} is due today: {money(due)}", f"Invoice {inv.invoice_no} ({money(due)}) for {t.name} is due today.\n" + tail),
        "overdue": (f"Invoice {inv.invoice_no} is past due: {money(due)}", f"Invoice {inv.invoice_no} ({money(due)}) for {t.name} was due on {_d(inv.due_on)} and is not paid yet. Your workspace keeps full access until {ends}.\n" + tail),
        "restrict_warning": (f"Action needed: your TruckERP workspace becomes read-only on {ends}", f"Invoice {inv.invoice_no} ({money(due)}) is still unpaid. If it is not paid by {ends}, your workspace becomes read-only: your data stays safe and the owner can still sign in, but no new work can be entered until payment is received.\n" + tail),
        "restricted": (f"Your TruckERP workspace is now read-only", f"Invoice {inv.invoice_no} ({money(due)}) was not paid by {ends}, so {t.name}'s workspace is read-only. Your data is safe. Once we record your payment, full access returns right away.\n" + tail),
    }
    subject, body = texts[kind]
    return await send_notice(db, inv.tenant_id, kind=kind, dedupe_key=f"{kind}:{inv.id}", subject=subject, body=body, invoice_id=inv.id, attachments=pdf)


async def trial_notice(db: AsyncSession, tenant_id: int, kind: str, sub_id: int, ends: date, grace_ends: date) -> str:
    """kind: trial_ending | trial_ended | trial_restrict_warning"""
    t = await db.get(PlatformTenant, tenant_id)
    texts = {
        "trial_ending": (f"Your TruckERP trial ends on {_d(ends)}", f"The free trial for {t.name} ends on {_d(ends)}. To keep going, reply to this email and we will set up your plan and send your first invoice. After the trial you still have 7 days of full access."),
        "trial_ended": (f"Your TruckERP trial has ended", f"The free trial for {t.name} ended on {_d(ends)}. Full access continues until {_d(grace_ends)}. Reply to this email to choose a plan and keep your workspace fully active."),
        "trial_restrict_warning": (f"Action needed: your TruckERP workspace becomes read-only on {_d(grace_ends)}", f"{t.name} has no plan yet. On {_d(grace_ends)} the workspace becomes read-only (your data stays safe and the owner can still sign in). Reply to this email today to avoid the interruption."),
    }
    subject, body = texts[kind]
    return await send_notice(db, tenant_id, kind=kind, dedupe_key=f"{kind}:{sub_id}:{ends.isoformat()}", subject=subject, body=body)
