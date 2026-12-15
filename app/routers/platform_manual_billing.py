"""Manual billing console routes (owner 2026-12-15): set a company's price/package/discount, activate it, extend a trial, issue and void
invoices, record and reverse payments, edit the seller details. All money changes need the Platform owner (super admin) with a sign-in
under 15 minutes old, and write a billing audit event. Reads need any Platform admin. Rules live in app/services/manual_billing.py."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.platform import Invoice, PlatformTenant
from app.models.platform_admin import PlatformAdmin
from app.routers.platform_billing import platform_admin, platform_owner
from app.services import billing_notices as bn
from app.services import billing_overview as bo
from app.services import manual_billing as mb

router = APIRouter(prefix="/api/v1/platform/billing", tags=["platform-manual-billing"])


class TermsIn(BaseModel):
    package_code: str
    billing_interval: str = Field(pattern="^(MONTHLY|ANNUAL)$")
    units: int = Field(ge=0, le=10000)
    seats: int = Field(ge=0, le=10000)
    custom_price_cents: int | None = Field(default=None, ge=0, le=100_000_000)
    discount_percent: float = Field(default=0, ge=0, le=100)
    discount_cents: int = Field(default=0, ge=0, le=100_000_000)
    tax_rate_percent: float = Field(default=0, ge=0, le=30)
    tax_label: str | None = Field(default=None, max_length=40)
    note: str | None = Field(default=None, max_length=2000)
    reason: str = Field(min_length=5, max_length=2000)


class ActivateIn(BaseModel):
    start: date | None = None
    due_days: int = Field(default=7, ge=0, le=60)
    reason: str = Field(min_length=5, max_length=2000)


class ExtendIn(BaseModel):
    days: int = Field(ge=1, le=mb.MAX_TRIAL_EXTENSION_DAYS)
    reason: str = Field(min_length=5, max_length=2000)


class InvoiceIn(BaseModel):
    period_start: date | None = None
    due_days: int = Field(default=7, ge=0, le=60)


class ReasonIn(BaseModel):
    reason: str = Field(min_length=5, max_length=2000)


class PaymentIn(BaseModel):
    method: str = Field(pattern="^(ETRANSFER|BANK|CASH|CHEQUE|OTHER)$")
    amount_cents: int = Field(gt=0, le=100_000_000)
    received_on: date
    payer: str | None = Field(default=None, max_length=255)
    reference: str | None = Field(default=None, max_length=120)
    note: str | None = Field(default=None, max_length=2000)
    idempotency_key: str = Field(min_length=8, max_length=80)
    email_receipt: bool = False


class SellerIn(BaseModel):
    legal_name: str | None = Field(default=None, max_length=200)
    address: str | None = Field(default=None, max_length=1000)
    tax_number: str | None = Field(default=None, max_length=60)
    payment_instructions: str | None = Field(default=None, max_length=2000)
    invoice_footer: str | None = Field(default=None, max_length=2000)


def _bps(percent: float) -> int:
    return int(round(percent * 100))


async def _tenant_or_404(db: AsyncSession, tenant_id: int) -> PlatformTenant:
    t = await db.get(PlatformTenant, tenant_id)
    if t is None:
        raise HTTPException(status_code=404, detail="Company not found")
    return t


@router.get("/tenants/{tenant_id}/account")
async def account(tenant_id: int, db: AsyncSession = Depends(get_db), _: PlatformAdmin = Depends(platform_admin)):
    from app.services.subscription_state import view_for_tenant
    out = await mb.account_detail(db, tenant_id)
    out["subscription"] = await view_for_tenant(db, tenant_id)
    return out


@router.post("/tenants/{tenant_id}/quote")
async def quote(tenant_id: int, body: TermsIn, db: AsyncSession = Depends(get_db), _: PlatformAdmin = Depends(platform_admin)):
    """What the terms would cost, before saving anything."""
    await _tenant_or_404(db, tenant_id)
    if body.custom_price_cents is not None:
        base, source = body.custom_price_cents, "CUSTOM"
    else:
        base, _v = await mb.catalogue_price(db, body.package_code.upper(), body.billing_interval, body.units, body.seats)
        source = "CATALOGUE"
    a = mb.amounts(base, _bps(body.discount_percent), body.discount_cents, _bps(body.tax_rate_percent))
    return {"price_source": source, "base_cents": a.base_cents, "discount_cents": a.discount_cents, "net_cents": a.net_cents,
            "tax_cents": a.tax_cents, "total_cents": a.total_cents}


@router.post("/tenants/{tenant_id}/terms", status_code=201)
async def set_terms(tenant_id: int, body: TermsIn, db: AsyncSession = Depends(get_db), admin: PlatformAdmin = Depends(platform_owner)):
    row = await mb.set_terms(db, tenant_id, package=body.package_code, interval=body.billing_interval, units=body.units, seats=body.seats,
                             custom_price_cents=body.custom_price_cents, discount_bps=_bps(body.discount_percent), discount_cents=body.discount_cents,
                             tax_rate_bps=_bps(body.tax_rate_percent), note=body.note, reason=body.reason, actor=admin.email, tax_label=body.tax_label)
    out = mb.terms_out(row)
    await db.commit()
    return out


@router.post("/tenants/{tenant_id}/activate")
async def activate(tenant_id: int, body: ActivateIn, db: AsyncSession = Depends(get_db), admin: PlatformAdmin = Depends(platform_owner)):
    _sub, inv = await mb.activate(db, tenant_id, start=body.start, due_days=body.due_days, reason=body.reason, actor=admin.email)
    out = mb.invoice_out(inv, await mb.invoice_paid_cents(db, inv.id))
    await db.commit()
    return {"ok": True, "first_invoice": out}


@router.post("/tenants/{tenant_id}/extend-trial")
async def extend_trial(tenant_id: int, body: ExtendIn, db: AsyncSession = Depends(get_db), admin: PlatformAdmin = Depends(platform_owner)):
    sub = await mb.extend_trial(db, tenant_id, days=body.days, reason=body.reason, actor=admin.email)
    out = {"ok": True, "trial_ends_at": sub.trial_ends_at}
    await db.commit()
    return out


@router.post("/tenants/{tenant_id}/invoices", status_code=201)
async def issue_invoice(tenant_id: int, body: InvoiceIn, db: AsyncSession = Depends(get_db), admin: PlatformAdmin = Depends(platform_owner)):
    inv = await mb.issue_invoice(db, tenant_id, period_start=body.period_start, due_days=body.due_days, actor=admin.email)
    out = mb.invoice_out(inv, await mb.invoice_paid_cents(db, inv.id))
    await db.commit()
    return out


@router.get("/invoices/{invoice_id}")
async def get_invoice(invoice_id: int, db: AsyncSession = Depends(get_db), _: PlatformAdmin = Depends(platform_admin)):
    inv = await db.get(Invoice, invoice_id)
    if inv is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    t = await db.get(PlatformTenant, inv.tenant_id)
    seller = await mb.get_seller(db)
    out = {"invoice": mb.invoice_out(inv, await mb.invoice_paid_cents(db, inv.id), (await mb._credited_by_invoice(db, inv.tenant_id)).get(inv.id, 0)), "company": {"name": t.name, "slug": t.slug, "account_no": mb.account_number(t.id)},
           "seller": {"legal_name": seller.legal_name, "address": seller.address, "tax_number": seller.tax_number,
                      "payment_instructions": seller.payment_instructions, "invoice_footer": seller.invoice_footer}}
    await db.commit()          # get_seller may create the single seller row
    return out


@router.post("/invoices/{invoice_id}/void")
async def void_invoice(invoice_id: int, body: ReasonIn, db: AsyncSession = Depends(get_db), admin: PlatformAdmin = Depends(platform_owner)):
    inv = await mb.void_invoice(db, invoice_id, reason=body.reason, actor=admin.email)
    out = mb.invoice_out(inv, 0)
    await db.commit()
    return out


@router.post("/tenants/{tenant_id}/payments", status_code=201)
async def record_payment(tenant_id: int, body: PaymentIn, db: AsyncSession = Depends(get_db), admin: PlatformAdmin = Depends(platform_owner)):
    pay, info = await mb.record_payment(db, tenant_id, method=body.method, amount_cents=body.amount_cents, received_on=body.received_on, payer=body.payer,
                                        reference=body.reference, note=body.note, idempotency_key=body.idempotency_key, actor=admin.email)
    out = {"payment": mb.payment_out(pay), **info}
    await db.commit()
    if body.email_receipt and not info.get("duplicate_submit"):
        out["receipt_email"] = await bn.notify_receipt(db, pay)
        await db.commit()
    return out


@router.post("/payments/{payment_id}/reverse")
async def reverse_payment(payment_id: int, body: ReasonIn, db: AsyncSession = Depends(get_db), admin: PlatformAdmin = Depends(platform_owner)):
    rev = await mb.reverse_payment(db, payment_id, reason=body.reason, actor=admin.email)
    out = mb.payment_out(rev)
    await db.commit()
    return out


@router.get("/seller")
async def get_seller(db: AsyncSession = Depends(get_db), _: PlatformAdmin = Depends(platform_admin)):
    s = await mb.get_seller(db)
    out = {"legal_name": s.legal_name, "address": s.address, "tax_number": s.tax_number, "payment_instructions": s.payment_instructions,
           "invoice_footer": s.invoice_footer, "updated_by": s.updated_by, "updated_at": s.updated_at}
    await db.commit()
    return out


@router.put("/seller")
async def put_seller(body: SellerIn, db: AsyncSession = Depends(get_db), admin: PlatformAdmin = Depends(platform_owner)):
    s = await mb.set_seller(db, actor=admin.email, **body.model_dump())
    out = {"legal_name": s.legal_name, "address": s.address, "tax_number": s.tax_number, "payment_instructions": s.payment_instructions,
           "invoice_footer": s.invoice_footer, "updated_by": s.updated_by, "updated_at": s.updated_at}
    await db.commit()
    return out


class CancelIn(BaseModel):
    cancel_on: date | None = None
    reason: str = Field(default="", max_length=2000)


class CreditNoteIn(BaseModel):
    amount_cents: int = Field(gt=0, le=100_000_000)
    reason: str = Field(min_length=5, max_length=2000)


class SettingsIn(BaseModel):
    auto_invoice: bool
    invoice_lead_days: int = Field(ge=0, le=30)
    default_due_days: int = Field(ge=0, le=60)
    emails_enabled: bool


@router.get("/overview")
async def overview(db: AsyncSession = Depends(get_db), _: PlatformAdmin = Depends(platform_admin)):
    out = await bo.build(db)
    await db.commit()          # the settings row is created on first read
    return out


@router.get("/settings")
async def get_settings(db: AsyncSession = Depends(get_db), _: PlatformAdmin = Depends(platform_admin)):
    out = mb.settings_out(await mb.get_settings(db))
    await db.commit()
    return out


@router.put("/settings")
async def put_settings(body: SettingsIn, db: AsyncSession = Depends(get_db), admin: PlatformAdmin = Depends(platform_owner)):
    out = mb.settings_out(await mb.set_settings(db, actor=admin.email, **body.model_dump()))
    await db.commit()
    return out


@router.post("/tenants/{tenant_id}/cancel")
async def cancel(tenant_id: int, body: CancelIn, db: AsyncSession = Depends(get_db), admin: PlatformAdmin = Depends(platform_owner)):
    sub = await mb.schedule_cancel(db, tenant_id, cancel_on=body.cancel_on, reason=body.reason, actor=admin.email)
    out = {"ok": True, "cancel_at": sub.cancel_at}
    await db.commit()
    return out


@router.post("/invoices/{invoice_id}/credit-note", status_code=201)
async def credit_note(invoice_id: int, body: CreditNoteIn, db: AsyncSession = Depends(get_db), admin: PlatformAdmin = Depends(platform_owner)):
    cn = await mb.issue_credit_note(db, invoice_id, amount_cents=body.amount_cents, reason=body.reason, actor=admin.email)
    out = {"credit_no": cn.credit_no, "amount_cents": cn.amount_cents}
    await db.commit()
    return out


@router.post("/invoices/{invoice_id}/send")
async def send_invoice(invoice_id: int, db: AsyncSession = Depends(get_db), admin: PlatformAdmin = Depends(platform_owner)):
    """Email (or re-email) the invoice with its PDF to the company's owner contact right now. Works even when automatic emails are off."""
    import uuid
    inv = await db.get(Invoice, invoice_id)
    if inv is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if inv.status == "VOID":
        raise HTTPException(status_code=409, detail="A void invoice cannot be sent.")
    result = await bn.notify_invoice(db, inv, force=True, tag=f":manual:{uuid.uuid4().hex[:12]}")
    contact = await mb.billing_contact(db, inv.tenant_id)
    await mb_audit(db, inv, admin.email, result)
    await db.commit()
    if result == "no_contact":
        raise HTTPException(status_code=409, detail="This company has no owner email on file.")
    return {"result": result, "sent_to": contact["email"] if contact else None}


async def mb_audit(db, inv, actor, result):
    from app.services import billing_catalogue as bc
    await bc.audit(db, "invoice.emailed", "invoice", inv.id, actor, tenant_id=inv.tenant_id, detail={"no": inv.invoice_no, "result": result})


@router.get("/invoices/{invoice_id}/pdf")
async def invoice_pdf(invoice_id: int, db: AsyncSession = Depends(get_db), _: PlatformAdmin = Depends(platform_admin)):
    inv = await db.get(Invoice, invoice_id)
    if inv is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    data = await bn.invoice_pdf_bytes(db, inv)
    await db.commit()
    return Response(content=data, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{inv.invoice_no}.pdf"'})
