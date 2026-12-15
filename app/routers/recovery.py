"""Restricted-company recovery area (owner approval 2026-12-14). Served to the signed-in company OWNER of a suspended, closed or
not-yet-set-up company; the tenant gate (app/middleware/tenant_context.py) allows no other path for those companies.

It only reads status and lets the owner ask TruckERP support for help. It never reactivates, never changes status, never creates a
company or a trial, and never shows balances, invoices or suspension reasons (none are stored yet)."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.deps.auth import CurrentUser, get_current_user
from app.models.platform import PlatformTenant
from app.services.subscription_state import current_subscription_status
from app.services.workspace_access import classify
from app.utils.email import send_reactivation_request_email
from app.utils.rate_limit import SlidingWindowLimiter

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/recovery", tags=["Recovery"])
_ask_per_tenant = SlidingWindowLimiter(max_requests=3, window_seconds=86400)

_ACTIONS = {
    "suspended": [{"kind": "review", "label": "Ask support to review the suspension"}],
    "closed": [{"kind": "reactivation", "label": "Request reactivation"}],
    "trial_ended": [{"kind": "plan", "label": "Ask about a plan"}],
    "payment_overdue": [{"kind": "payment", "label": "Tell support about this payment"}],
    "setup": [{"kind": "setup", "label": "Continue company setup"}],
}


async def _context(db: AsyncSession, user: CurrentUser):
    tenant = await db.scalar(select(PlatformTenant).where(PlatformTenant.id == int(user.tenant_id)))
    if tenant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found")
    sub = await current_subscription_status(db, tenant.id)
    return tenant, classify(tenant, sub)


@router.get("/status")
async def recovery_status(user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict:
    tenant, access = await _context(db, user)
    support = (settings.platform_support_email or "support@truckerp.me").strip()
    return {
        "mode": access.mode, "general_status": access.general_status, "company": tenant.name, "message": access.message,
        "actions": _ACTIONS.get(access.mode, []), "support_email": support, "support_phone": (settings.platform_support_phone or "").strip() or None,
        # until Subscription & Billing exists, payment and trial questions are answered by support (never a dead end)
        "billing_guidance": "For billing, trial or payment questions, contact TruckERP support with your company name. Online billing will appear here when it is available.",
    }


class AskIn(BaseModel):
    kind: str = Field(pattern="^(reactivation|review|plan|payment)$")


@router.post("/request")
async def recovery_request(body: AskIn, request: Request, user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict:
    tenant, access = await _context(db, user)
    wanted = {"closed": "reactivation", "suspended": "review", "trial_ended": "plan", "payment_overdue": "payment"}.get(access.mode)
    if wanted is None or body.kind != wanted:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That request does not apply to this company right now.")
    if not _ask_per_tenant.allow(f"recovery_ask:{tenant.id}"):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="You already asked recently. Support will contact you.")
    support = (settings.platform_support_email or "support@truckerp.me").strip()
    await send_reactivation_request_email(to=support, company=tenant.name, slug=f"{tenant.slug}.{(settings.base_domain or 'truckerp.me').lower()}",
                                          owner_email=str(getattr(user.user, "email", "") or ""), kind=body.kind)
    logger.info("recovery_request tenant_id=%s kind=%s", tenant.id, body.kind)
    return {"ok": True, "message": "Your request was sent to TruckERP support. Nothing was changed yet; support will contact you."}
