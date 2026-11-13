"""One-way sync: the owner's People record (company DB, master) -> platform_owner_profiles (billing copy).

Called after the tenant commit of a People save. A platform failure must never fail the People save.
Email is never pushed (no verification flow yet); an email change on the owner is only logged.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from sqlalchemy import select

logger = logging.getLogger(__name__)

# people column -> platform_owner_profiles column
SYNCED_FIELDS: dict[str, str] = {
    "first_name": "first_name",
    "last_name": "last_name",
    "street_address": "address_street",
    "city": "address_city",
    "region": "address_region",
    "postal_code": "address_postal_code",
    "country": "address_country",
}
# people columns whose change recomputes the single platform phone (work first, else mobile)
PHONE_SOURCE_FIELDS = ("mobile_phone", "work_phone")
_PLATFORM_MAX_LEN = {"first_name": 100, "last_name": 100, "phone": 32, "address_city": 100,
                     "address_region": 100, "address_postal_code": 20, "address_country": 10}
_CA_POSTAL = re.compile(r"^[ABCEGHJ-NPRSTVXY]\d[A-Z] ?\d[A-Z]\d$")
_US_ZIP = re.compile(r"^\d{5}(-\d{4})?$")


def to_e164(raw: str | None) -> str | None:
    """Owner phone as stored on the platform: "+digits". 10 digits -> +1…; 11 digits starting 1 -> +…; "+…" kept."""
    value = (raw or "").strip()
    digits = re.sub(r"\D", "", value)
    if not digits:
        return None
    if value.startswith("+"):
        return f"+{digits}"
    if len(digits) == 10:
        return f"+1{digits}"
    return f"+{digits}"


def platform_owner_phone(mobile: str | None, work: str | None) -> str | None:
    """The one platform phone: work if given, else mobile (both already E.164 or raw; normalised here)."""
    return to_e164(work) or to_e164(mobile)


async def is_owner_person(*, tenant_id: int, person_user_id: str | None) -> bool:
    """True when ``person_user_id`` is the company owner's people.user_id (platform_tenants.owner_person_user_id)."""
    try:
        from app.core.database import AsyncSessionLocal
        from app.models.platform import PlatformTenant

        async with AsyncSessionLocal() as pdb:
            tenant = await pdb.scalar(select(PlatformTenant).where(PlatformTenant.id == int(tenant_id)))
            owner_uid = (tenant.owner_person_user_id or "").strip() if tenant else ""
            return bool(owner_uid) and str(person_user_id or "").strip() == owner_uid
    except Exception:
        logger.exception("is_owner_person_failed tenant_id=%s", tenant_id)
        return False


def _country_code(country: str | None) -> str:
    c = re.sub(r"[.\s]+", " ", (country or "").strip().upper()).strip()
    if c in ("CA", "CAN", "CANADA"):
        return "CA"
    if c in ("US", "USA", "U S", "U S A", "UNITED STATES", "UNITED STATES OF AMERICA"):
        return "US"
    return c


def normalize_postal_for_country(country: str | None, postal: str | None) -> str | None:
    """Validate/normalize a postal code for CA/US; other countries (or no country) pass through unchanged.

    Raises ValueError("postal_code_invalid_ca" | "postal_code_invalid_us").
    """
    if postal is None:
        return None
    value = str(postal).strip()
    if not value:
        return None
    c = _country_code(country)
    if c == "CA":
        up = re.sub(r"\s+", "", value).upper()
        if not _CA_POSTAL.match(up):
            raise ValueError("postal_code_invalid_ca")
        return f"{up[:3]} {up[3:]}"
    if c == "US":
        if not _US_ZIP.match(value):
            raise ValueError("postal_code_invalid_us")
        return value
    return value


async def sync_owner_profile_from_person(*, tenant_id: int, person: Any, changed_keys: set[str]) -> bool:
    """Push the owner's synced fields to platform_owner_profiles. Returns True when a platform row was updated.

    No-op unless ``person.user_id`` equals ``platform_tenants.owner_person_user_id`` for this company.
    """
    try:
        from app.core.database import AsyncSessionLocal
        from app.models.platform import PlatformOwnerProfile, PlatformTenant

        async with AsyncSessionLocal() as pdb:
            tenant = await pdb.scalar(select(PlatformTenant).where(PlatformTenant.id == int(tenant_id)))
            if tenant is None or not tenant.owner_person_user_id:
                return False
            if str(person.user_id) != str(tenant.owner_person_user_id).strip():
                return False
            if "email" in changed_keys:
                logger.warning("owner_email_change_not_synced tenant_id=%s", tenant_id)
            if not (changed_keys & (set(SYNCED_FIELDS) | set(PHONE_SOURCE_FIELDS))):
                return False
            owner = (
                await pdb.get(PlatformOwnerProfile, tenant.owner_profile_id) if tenant.owner_profile_id else None
            )
            if owner is None:
                logger.error("owner_profile_sync_failed tenant_id=%s reason=no_owner_profile", tenant_id)
                return False
            for src, dst in SYNCED_FIELDS.items():
                value = getattr(person, src, None)
                if isinstance(value, str):
                    value = value.strip() or None
                if dst in ("first_name", "last_name") and not value:
                    continue  # platform columns are NOT NULL; never blank them
                limit = _PLATFORM_MAX_LEN.get(dst)
                if value is not None and limit is not None:
                    value = value[:limit]
                setattr(owner, dst, value)
            phone = platform_owner_phone(person.mobile_phone, person.work_phone)
            if phone:  # NOT NULL on the platform: never blank it
                owner.phone = phone[: _PLATFORM_MAX_LEN["phone"]]
            await pdb.commit()
            return True
    except Exception:
        logger.exception("owner_profile_sync_failed tenant_id=%s", tenant_id)
        return False
