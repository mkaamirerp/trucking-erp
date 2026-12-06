"""Read/write helpers for person_credentials (licences and certificates)."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.person_credential import (
    CREDENTIAL_TYPE_CDL,
    CREDENTIAL_TYPE_DOT_MEDICAL,
    PersonCredential,
)

CDL_API_FIELDS = (
    "driver_license_number",
    "license_region",
    "license_issuing_country",
    "license_issue_date",
    "license_expiry",
    "cdl_class",
    "endorsements",
    "restrictions",
    "conditions",
)

CREDENTIAL_PATCH_KEYS = frozenset({*CDL_API_FIELDS, "dot_medical_card_expiry"})


_US_STATES = frozenset(
    {
        "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS",
        "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY",
        "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV",
        "WI", "WY", "DC",
    }
)


_CA_PROVINCES = frozenset(
    {"AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"}
)


def country_from_licence_region(region: str | None) -> str | None:
    """The one place that turns a licence region code into an issuing country: a US state gives US, a Canadian
    province gives CA, anything else gives None (never guessed). Not derived from citizenship or the home address."""
    code = (region or "").strip().upper()
    if code in _US_STATES:
        return "US"
    if code in _CA_PROVINCES:
        return "CA"
    return None


_COUNTRY_ALIASES = {"CA": "CA", "CAN": "CA", "CANADA": "CA", "US": "US", "USA": "US", "UNITED STATES": "US"}


def normalise_country(value: str | None) -> str | None:
    """CA/US for the spellings we recognise; None when unknown (unknown countries are kept, never judged)."""
    return _COUNTRY_ALIASES.get((value or "").strip().upper())


class LicenceRuleError(ValueError):
    """A licence value breaks a shared credential rule; the message is safe to show to staff."""


def _clean_text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        return text or None
    text = str(value).strip()
    return text or None


def _norm_upper(value: str | None) -> str:
    t = _clean_text(value)
    return t.upper() if t else ""


def cdl_state_from_credential(cdl: PersonCredential | None) -> dict[str, Any]:
    if cdl is None or not cdl.is_current:
        return {key: None for key in CDL_API_FIELDS}
    return {
        "driver_license_number": cdl.number,
        "license_region": cdl.region,
        "license_issuing_country": cdl.country,
        "license_issue_date": cdl.issue_date,
        "license_expiry": cdl.expiry_date,
        "cdl_class": cdl.class_,
        "endorsements": cdl.endorsements,
        "restrictions": cdl.restrictions,
        "conditions": cdl.conditions,
    }


def dot_medical_expiry_from_credential(dot: PersonCredential | None) -> date | None:
    if dot is None or not dot.is_current:
        return None
    return dot.expiry_date


async def current_credential(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    credential_type: str,
) -> PersonCredential | None:
    return await db.scalar(
        select(PersonCredential)
        .where(
            PersonCredential.tenant_id == tenant_id,
            PersonCredential.person_id == person_id,
            PersonCredential.credential_type == credential_type,
            PersonCredential.is_current.is_(True),
        )
        .limit(1)
    )


async def list_credentials_for_person(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
) -> list[PersonCredential]:
    result = await db.scalars(
        select(PersonCredential)
        .where(
            PersonCredential.tenant_id == tenant_id,
            PersonCredential.person_id == person_id,
        )
        .order_by(desc(PersonCredential.created_at), desc(PersonCredential.id))
    )
    return list(result.all())


async def batch_current_cdl_for_people(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_ids: set[int],
) -> dict[int, PersonCredential]:
    if not person_ids:
        return {}
    result = await db.scalars(
        select(PersonCredential).where(
            PersonCredential.tenant_id == tenant_id,
            PersonCredential.person_id.in_(person_ids),
            PersonCredential.credential_type == CREDENTIAL_TYPE_CDL,
            PersonCredential.is_current.is_(True),
        )
    )
    return {int(row.person_id): row for row in result.all()}


def _cdl_payload_from_api(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "number": _clean_text(data.get("driver_license_number")),
        "region": _clean_text(data.get("license_region")),
        "country": _clean_text(data.get("license_issuing_country")),
        "issue_date": data.get("license_issue_date"),
        "expiry_date": data.get("license_expiry"),
        "class_": _clean_text(data.get("cdl_class")),
        "endorsements": _clean_text(data.get("endorsements")),
        "restrictions": _clean_text(data.get("restrictions")),
        "conditions": _clean_text(data.get("conditions")),
    }


def _cdl_is_empty(payload: dict[str, Any]) -> bool:
    return all(
        payload.get(k) is None
        for k in (
            "number",
            "region",
            "country",
            "issue_date",
            "expiry_date",
            "class_",
            "endorsements",
            "restrictions",
            "conditions",
        )
    )


def _audit_pair(before: Any, after: Any) -> dict[str, Any] | None:
    if before == after:
        return None
    return {"before": before, "after": after}


def _apply_cdl_audit_from_state(
    changed: dict[str, dict[str, Any]],
    *,
    before: dict[str, Any],
    after: dict[str, Any],
) -> None:
    for api_key in CDL_API_FIELDS:
        pair = _audit_pair(before.get(api_key), after.get(api_key))
        if pair:
            changed[api_key] = pair


def _new_cdl_row(
    *,
    tenant_id: int,
    person_id: int,
    payload: dict[str, Any],
) -> PersonCredential:
    return PersonCredential(
        tenant_id=tenant_id,
        person_id=person_id,
        credential_type=CREDENTIAL_TYPE_CDL,
        number=payload.get("number"),
        class_=payload.get("class_"),
        region=payload.get("region"),
        country=payload.get("country"),
        endorsements=payload.get("endorsements"),
        restrictions=payload.get("restrictions"),
        conditions=payload.get("conditions"),
        issue_date=payload.get("issue_date"),
        expiry_date=payload.get("expiry_date"),
        is_current=True,
    )


async def _upsert_cdl(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    payload: dict[str, Any],
    changed: dict[str, dict[str, Any]],
    renew: bool = False,
) -> None:
    """A CORRECTION (renew=False) edits the one current row in place: no new record, whatever field changed. Only an
    explicit RENEWAL (renew=True, a new licence was issued/uploaded) retires the current row and adds a new one
    (owner 2026-12-07: a fixed number, region or country is not a renewal)."""
    current = await current_credential(
        db, tenant_id=tenant_id, person_id=person_id, credential_type=CREDENTIAL_TYPE_CDL
    )
    before = cdl_state_from_credential(current)

    if _cdl_is_empty(payload):
        if current is not None and current.is_current:
            current.is_current = False
            after = cdl_state_from_credential(None)
            _apply_cdl_audit_from_state(changed, before=before, after=after)
        return

    if current is None or not current.is_current:
        db.add(_new_cdl_row(tenant_id=tenant_id, person_id=person_id, payload=payload))
        after = {
            "driver_license_number": payload.get("number"),
            "license_region": payload.get("region"),
            "license_issuing_country": payload.get("country"),
            "license_issue_date": payload.get("issue_date"),
            "license_expiry": payload.get("expiry_date"),
            "cdl_class": payload.get("class_"),
            "endorsements": payload.get("endorsements"),
            "restrictions": payload.get("restrictions"),
            "conditions": payload.get("conditions"),
        }
        _apply_cdl_audit_from_state(changed, before=before, after=after)
        return

    if renew:
        current.is_current = False
        db.add(_new_cdl_row(tenant_id=tenant_id, person_id=person_id, payload=payload))
        after = {
            "driver_license_number": payload.get("number"),
            "license_region": payload.get("region"),
            "license_issuing_country": payload.get("country"),
            "license_issue_date": payload.get("issue_date"),
            "license_expiry": payload.get("expiry_date"),
            "cdl_class": payload.get("class_"),
            "endorsements": payload.get("endorsements"),
            "restrictions": payload.get("restrictions"),
            "conditions": payload.get("conditions"),
        }
        _apply_cdl_audit_from_state(changed, before=before, after=after)
        return

    field_map = {
        "number": "driver_license_number",
        "region": "license_region",
        "country": "license_issuing_country",
        "issue_date": "license_issue_date",
        "expiry_date": "license_expiry",
        "class_": "cdl_class",
        "endorsements": "endorsements",
        "restrictions": "restrictions",
        "conditions": "conditions",
    }
    for attr, api_key in field_map.items():
        new_val = payload.get(attr)
        old_val = getattr(current, attr if attr != "class_" else "class_", None)
        if old_val != new_val:
            setattr(current, "class_" if attr == "class_" else attr, new_val)
            pair = _audit_pair(before.get(api_key), new_val)
            if pair:
                changed[api_key] = pair
                before[api_key] = new_val


async def _upsert_dot_medical(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    expiry: date | None,
    changed: dict[str, dict[str, Any]],
) -> None:
    current = await current_credential(
        db, tenant_id=tenant_id, person_id=person_id, credential_type=CREDENTIAL_TYPE_DOT_MEDICAL
    )
    before = dot_medical_expiry_from_credential(current)

    if expiry is None:
        if current is not None and current.is_current:
            current.is_current = False
            pair = _audit_pair(before, None)
            if pair:
                changed["dot_medical_card_expiry"] = pair
        return

    if current is None or not current.is_current:
        db.add(
            PersonCredential(
                tenant_id=tenant_id,
                person_id=person_id,
                credential_type=CREDENTIAL_TYPE_DOT_MEDICAL,
                expiry_date=expiry,
                is_current=True,
            )
        )
        pair = _audit_pair(before, expiry)
        if pair:
            changed["dot_medical_card_expiry"] = pair
        return

    if current.expiry_date != expiry:
        current.is_current = False
        db.add(
            PersonCredential(
                tenant_id=tenant_id,
                person_id=person_id,
                credential_type=CREDENTIAL_TYPE_DOT_MEDICAL,
                expiry_date=expiry,
                is_current=True,
            )
        )
        pair = _audit_pair(before, expiry)
        if pair:
            changed["dot_medical_card_expiry"] = pair


def _require_country_matches_region(merged: dict[str, Any]) -> None:
    """A recognised region and a recognised country must agree (ON is Canada, TX is the US); never overwritten."""
    by_region = country_from_licence_region(_clean_text(merged.get("license_region")))
    given = normalise_country(_clean_text(merged.get("license_issuing_country")))
    if by_region and given and by_region != given:
        raise LicenceRuleError(
            f"Issuing country {merged.get('license_issuing_country')} does not match region "
            f"{merged.get('license_region')} ({by_region}). Correct one of them."
        )


async def upsert_credentials_from_people_patch(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    patch: dict[str, Any],
    renew: bool = False,
) -> dict[str, dict[str, Any]]:
    """Apply People PATCH licence/medical fields to person_credentials (renew=True only for a new licence)."""
    changed: dict[str, dict[str, Any]] = {}
    cdl_keys = [k for k in CDL_API_FIELDS if k in patch]
    if cdl_keys:
        merged = cdl_state_from_credential(
            await current_credential(db, tenant_id=tenant_id, person_id=person_id, credential_type=CREDENTIAL_TYPE_CDL)
        )
        for key in CDL_API_FIELDS:
            if key in patch:
                merged[key] = patch[key]
        # One shared rule for every workflow (approval promotion and People PATCH): an explicit or already stored
        # country is kept; only an empty one is derived, and only from the licence's own region code (a US state or a
        # Canadian province). Never from citizenship or the home address.
        if not _clean_text(merged.get("license_issuing_country")):
            derived = country_from_licence_region(_clean_text(merged.get("license_region")))
            if derived:
                merged["license_issuing_country"] = derived
        _require_country_matches_region(merged)
        if renew and not (_clean_text(merged.get("driver_license_number")) and merged.get("license_expiry")):
            raise LicenceRuleError("A renewed licence needs its number and expiry date.")
        await _upsert_cdl(
            db,
            tenant_id=tenant_id,
            person_id=person_id,
            payload=_cdl_payload_from_api(merged),
            changed=changed,
            renew=renew,
        )
    if "dot_medical_card_expiry" in patch:
        await _upsert_dot_medical(
            db,
            tenant_id=tenant_id,
            person_id=person_id,
            expiry=patch.get("dot_medical_card_expiry"),
            changed=changed,
        )
    return changed


def _coerce_optional_date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            return None
    return None


async def apply_credentials_from_intake(
    db: AsyncSession,
    *,
    tenant_id: int,
    person_id: int,
    intake: dict[str, Any],
) -> None:
    """On approval promote: write CDL + DOT credentials from intake JSON (not people columns)."""
    patch: dict[str, Any] = {}
    for api_key in CDL_API_FIELDS:
        if api_key == "driver_license_number":
            raw = intake.get("driver_license_number") or intake.get("license_number")
        elif api_key == "license_region":
            raw = intake.get("license_region") or intake.get("license_state")
        elif api_key == "cdl_class":
            raw = intake.get("cdl_class") or intake.get("license_class")
        elif api_key in ("license_issue_date", "license_expiry"):
            raw = _coerce_optional_date(intake.get(api_key))
        else:
            raw = _clean_text(intake.get(api_key))
        if raw is not None:
            patch[api_key] = raw
    dot = _coerce_optional_date(intake.get("dot_medical_card_expiry"))
    if dot is not None:
        patch["dot_medical_card_expiry"] = dot
    if not patch:
        return
    has_cdl = any(k in patch for k in CDL_API_FIELDS)
    if has_cdl and not _clean_text(patch.get("license_issuing_country")):
        from app.services.people_directory.approval import derive_license_issuing_country_from_intake

        derived = derive_license_issuing_country_from_intake(intake)
        if derived:
            patch["license_issuing_country"] = derived
    await upsert_credentials_from_people_patch(
        db, tenant_id=tenant_id, person_id=person_id, patch=patch
    )


def credential_to_out(row: PersonCredential) -> dict[str, Any]:
    return {
        "id": int(row.id),
        "tenant_id": int(row.tenant_id),
        "person_id": int(row.person_id),
        "credential_type": row.credential_type,
        "number": row.number,
        "class": row.class_,
        "region": row.region,
        "country": row.country,
        "endorsements": row.endorsements,
        "restrictions": row.restrictions,
        "conditions": row.conditions,
        "issue_date": row.issue_date,
        "expiry_date": row.expiry_date,
        "is_current": bool(row.is_current),
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }
