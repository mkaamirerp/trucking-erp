"""Read/write the company's own profile in the company database (``company_profile``, one row per company)."""

from __future__ import annotations

import logging
from datetime import datetime
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.company_profile import CompanyProfile

logger = logging.getLogger(__name__)

ID_FIELDS = ("usdot_number", "mc_number", "cvor_number", "operator_license", "hst_number")


async def get_company_profile_row(tdb: AsyncSession, tenant_id: int) -> CompanyProfile | None:
    return await tdb.scalar(select(CompanyProfile).where(CompanyProfile.tenant_id == int(tenant_id)))


async def ensure_company_profile(tdb: AsyncSession, tenant_id: int, legal_name: str) -> CompanyProfile:
    row = await get_company_profile_row(tdb, tenant_id)
    if row is None:
        row = CompanyProfile(tenant_id=int(tenant_id), legal_name=legal_name)
        tdb.add(row)
        await tdb.flush()
    return row


async def save_company_profile(
    tdb: AsyncSession,
    *,
    tenant_id: int,
    tenant_name: str,
    legal_name: str | None,
    address: dict,
    company_phone: str | None,
    company_email: str | None,
    clear_phone: bool = False,
    clear_email: bool = False,
    ids: dict,
    save_for_later: bool,
    now: datetime,
    w9_storage_key: str | None = None,
    w9_original_filename: str | None = None,
) -> CompanyProfile:
    """Write what the company setup form sent. Blank address parts are stored as NULL."""
    row = await ensure_company_profile(tdb, tenant_id, tenant_name)
    row.legal_name = (legal_name or "").strip() or row.legal_name or tenant_name
    for key in ("street", "city", "region", "postal", "country"):
        setattr(row, f"address_{key}", (address.get(key) or "").strip() or None)
    # A value replaces; an explicitly sent blank clears; an omitted field leaves the stored value alone.
    if company_phone or clear_phone:
        row.company_phone = company_phone
    if company_email or clear_email:
        row.company_email = company_email
    for key in ID_FIELDS:
        setattr(row, key, ids.get(key))
    row.w9_storage_key = w9_storage_key or row.w9_storage_key
    row.w9_original_filename = w9_original_filename or row.w9_original_filename
    if not save_for_later:
        row.setup_completed_at = now
    row.updated_at = now
    await tdb.commit()
    return row


async def fetch_company_profile(tenant_id: int, *, strict: bool = False) -> SimpleNamespace | None:
    """Detached snapshot of the company's profile, read from its own database. None when there is no row.

    A failed read (company database unreachable, table missing) is different from "no profile": with
    ``strict=True`` it raises, so callers that cache or print results never mistake an outage for an empty profile.
    The default (soft) mode logs and returns None; use it only where degrading is harmless (e.g. a display block)."""
    from app.deps.tenant_db import open_tenant_session_by_id

    try:
        async for tdb in open_tenant_session_by_id(int(tenant_id)):
            row = await get_company_profile_row(tdb, int(tenant_id))
            if row is None:
                return None
            return SimpleNamespace(
                **{c.name: getattr(row, c.name) for c in CompanyProfile.__table__.columns}
            )
    except Exception:
        logger.warning("company_profile_read_failed tenant_id=%s", tenant_id, exc_info=True)
        if strict:
            raise
    return None
