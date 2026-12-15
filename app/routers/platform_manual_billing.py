"""Manual billing console routes (owner 2026-12-15): set a company's price/package/discount, activate it, extend a trial, issue and void
invoices, record and reverse payments, edit the seller details. All money changes need the Platform owner (super admin) with a sign-in
under 15 minutes old, and write a billing audit event. Reads need any Platform admin. Rules live in app/services/manual_billing.py."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.platform import Invoice, PlatformTenant
from app.models.platform_admin import PlatformAdmin
from app.routers.platform_billing import platform_admin, platform_owner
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
                             tax_rate_bps=_bps(body.tax_rate_percent), note=body.note, reason=body.reason, actor=admin.email)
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
    out = {"invoice": mb.invoice_out(inv, await mb.invoice_paid_cents(db, inv.id)), "company": {"name": t.name, "slug": t.slug, "account_no": mb.account_number(t.id)},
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
