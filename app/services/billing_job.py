"""Daily billing job (owner 2026-12-15). Runs hourly on API start; safe to run twice and from several workers (unique invoice periods and email keys).

  1. cancellations     a company whose cancel_at has arrived becomes CANCELLED (the workspace then follows the existing closed rules)
  2. invoicing         only when the owner turned automatic invoicing ON in billing settings: issues the next period's invoice
                       `invoice_lead_days` before the paid period ends, never while an earlier invoice is still open
  3. customer emails   only when the owner turned emails ON: invoice, receipt, due-soon (3 days), due today, overdue (1 day), warning (2 days
                       before access ends), restricted, trial ending (3 days), trial ended, trial warning (2 days before grace ends)
Each email is sent once (unique dedupe key) and a failed one is retried after an hour. Everything here is also visible in the billing history.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform import Invoice, Payment, PlatformSubscription, PlatformTenant, SubscriptionStatus
from app.services import billing_catalogue as bc
from app.services import billing_notices as bn
from app.services import manual_billing as mb
from app.services.subscription_state import PAYMENT_GRACE_DAYS, TRIAL_GRACE_DAYS

logger = logging.getLogger("trucking_erp.billing_job")
INTERVAL_SECONDS = 3600
ADVISORY_LOCK_KEY = 7340120252
ACTOR = "system (daily billing job)"


async def _cancellations(db: AsyncSession, today) -> int:
    n = 0
    rows = (await db.execute(select(PlatformSubscription).where(PlatformSubscription.status == SubscriptionStatus.ACTIVE.value,
                                                                PlatformSubscription.cancel_at.is_not(None), PlatformSubscription.cancel_at <= today))).scalars().all()
    for sub in rows:
        sub.status, sub.updated_at = SubscriptionStatus.CANCELLED.value, datetime.now(timezone.utc)
        await bc.audit(db, "subscription.cancelled", "subscription", sub.id, ACTOR, tenant_id=sub.tenant_id, detail={"cancel_at": sub.cancel_at.isoformat()})
        n += 1
    await db.commit()
    return n


async def _invoicing(db: AsyncSession, today, settings) -> int:
    n = 0
    subs = (await db.execute(select(PlatformSubscription).where(PlatformSubscription.status == SubscriptionStatus.ACTIVE.value))).scalars().all()
    for sub in subs:
        try:
            if await bc.active_grant(db, sub.tenant_id) is not None or await mb.current_terms(db, sub.tenant_id) is None:
                continue
            if await db.scalar(select(Invoice.id).where(Invoice.tenant_id == sub.tenant_id, Invoice.status == "ISSUED")):
                continue                                          # never pile a new invoice on an unpaid one
            nxt = await db.scalar(select(func.max(Invoice.period_end)).where(Invoice.tenant_id == sub.tenant_id, Invoice.status != "VOID"))
            if nxt is None or today < nxt - timedelta(days=settings.invoice_lead_days):
                continue
            if sub.cancel_at is not None and nxt >= sub.cancel_at:
                continue
            await mb.issue_invoice(db, sub.tenant_id, period_start=nxt, due_days=settings.default_due_days, actor=ACTOR)
            await db.commit()
            n += 1
        except Exception:  # noqa: BLE001
            await db.rollback()
            logger.exception("automatic invoice failed for tenant %s", sub.tenant_id)
    return n


async def _emails(db: AsyncSession, today, settings) -> dict[str, int]:
    out: dict[str, int] = {}

    def bump(r: str):
        out[r] = out.get(r, 0) + 1

    invs = (await db.execute(select(Invoice).where(Invoice.status == "ISSUED"))).scalars().all()
    for inv in invs:
        try:
            sub = await db.scalar(__import__("app.services.subscription_state", fromlist=["x"]).current_subscription_query(inv.tenant_id))
            if sub is None or sub.status != SubscriptionStatus.ACTIVE.value or await bc.active_grant(db, inv.tenant_id) is not None:
                continue
            if inv.issued_at.date() >= today - timedelta(days=2):
                bump(await bn.notify_invoice(db, inv))
            days_to_due = (inv.due_on - today).days
            access_end = (sub.access_through or inv.due_on) + timedelta(days=PAYMENT_GRACE_DAYS)
            if days_to_due == 3:
                bump(await bn.reminder(db, inv, "due_soon", access_end))
            elif days_to_due == 0:
                bump(await bn.reminder(db, inv, "due_today", access_end))
            elif days_to_due <= -1 and today <= access_end - timedelta(days=2) - timedelta(days=0):
                bump(await bn.reminder(db, inv, "overdue", access_end))
            if today == access_end - timedelta(days=1) or today == access_end - timedelta(days=2):
                bump(await bn.reminder(db, inv, "restrict_warning", access_end))
            if today > access_end:
                bump(await bn.reminder(db, inv, "restricted", access_end))
            await db.commit()
        except Exception:  # noqa: BLE001
            await db.rollback()
            logger.exception("billing email failed for invoice %s", inv.id)
    for p in (await db.execute(select(Payment).where(Payment.kind == "PAYMENT", Payment.created_at > datetime.now(timezone.utc) - timedelta(days=3)))).scalars().all():
        try:
            if await db.scalar(select(Payment.id).where(Payment.reverses_payment_id == p.id)) is None:
                bump(await bn.notify_receipt(db, p))
                await db.commit()
        except Exception:  # noqa: BLE001
            await db.rollback()
            logger.exception("receipt email failed for payment %s", p.id)
    for sub in (await db.execute(select(PlatformSubscription).where(PlatformSubscription.status == SubscriptionStatus.TRIAL_ACTIVE.value,
                                                                    PlatformSubscription.trial_ends_at.is_not(None)))).scalars().all():
        try:
            if await bc.active_grant(db, sub.tenant_id) is not None:
                continue
            ends = sub.trial_ends_at.date()
            grace = ends + timedelta(days=TRIAL_GRACE_DAYS)
            if await db.scalar(select(Invoice.id).where(Invoice.tenant_id == sub.tenant_id)):
                continue
            if 0 <= (ends - today).days <= 3:
                bump(await bn.trial_notice(db, sub.tenant_id, "trial_ending", sub.id, ends, grace))
            elif ends < today <= grace - timedelta(days=3):
                bump(await bn.trial_notice(db, sub.tenant_id, "trial_ended", sub.id, ends, grace))
            elif today in (grace - timedelta(days=2), grace - timedelta(days=1)):
                bump(await bn.trial_notice(db, sub.tenant_id, "trial_restrict_warning", sub.id, ends, grace))
            await db.commit()
        except Exception:  # noqa: BLE001
            await db.rollback()
            logger.exception("trial email failed for tenant %s", sub.tenant_id)
    return out


async def run_once(db: AsyncSession, now: datetime | None = None) -> dict | None:
    now = now or datetime.now(timezone.utc)
    got = (await db.execute(select(func.pg_try_advisory_xact_lock(ADVISORY_LOCK_KEY)))).scalar()
    if not got:
        return None
    # The lock only stops two workers starting the same pass at the same moment. It is released at the first commit; a second worker
    # arriving later is still safe because an invoice period and an email dedupe key are unique (the loser's insert fails and is skipped).
    today = now.date()
    settings = await mb.get_settings(db)
    await db.commit()
    result = {"cancelled": await _cancellations(db, today), "invoiced": 0, "emails": {}}
    if settings.auto_invoice:
        result["invoiced"] = await _invoicing(db, today, settings)
    if settings.emails_enabled:
        result["emails"] = await _emails(db, today, settings)
    return result


async def billing_job_loop() -> None:
    from app.core.database import AsyncSessionLocal
    await asyncio.sleep(90)
    while True:
        try:
            async with AsyncSessionLocal() as db:
                res = await run_once(db)
                if res and (res["cancelled"] or res["invoiced"] or res["emails"]):
                    logger.info("billing job: %s", res)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            logger.exception("billing job pass failed")
        await asyncio.sleep(INTERVAL_SECONDS)
