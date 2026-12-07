"""Read/write helpers for person_credentials (licences and certificates)."""

from __future__ import annotations

from dataclasses import dataclass
import re
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.person_credential import (
    CREDENTIAL_TYPE_CDL,
    CREDENTIAL_TYPE_CDL_TEMPORARY,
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


def canonical_country(value: str | None) -> str | None:
    """One canonical issuing-country code. Only the countries whose jurisdiction list we hold are recognised: CA/CAN/
    Canada give CA, US/USA/United States give US. Any other value (including an arbitrary two-letter code) is NOT a
    recognised country until the owner approves it together with its jurisdiction list (Safety requirement S-1)."""
    return normalise_country(value)


@dataclass(frozen=True)
class LicenceProblem:
    code: str
    field: str
    message: str
    hard: bool  # hard = the recorded values contradict each other or the calendar; soft = something is missing


def _as_date(value: Any) -> tuple[date | None, bool]:
    """(date, ok): ok is False when a value was given but is not a real date."""
    if value in (None, ""):
        return None, True
    if isinstance(value, datetime):
        return value.date(), True
    if isinstance(value, date):
        return value, True
    try:
        return date.fromisoformat(str(value).strip()[:10]), True
    except ValueError:
        return None, False


def validate_cdl_fields(fields: dict[str, Any], today: date | None = None) -> list[LicenceProblem]:
    """THE licence validation, used by Onboarding approval, People corrections, renewal and driving authorization.
    ``fields`` uses the API keys (driver_license_number, license_region, license_issuing_country, license_issue_date,
    license_expiry, cdl_class). Hard problems are contradictions; soft problems are missing required information.
    Class, restrictions and conditions are only checked for presence/consistency here: which class a given truck needs,
    and what a restriction forbids, is a policy that has not been defined (see Onboarding MASTER 7.10)."""
    today = today or date.today()
    out: list[LicenceProblem] = []
    if not _clean_text(fields.get("driver_license_number")):
        out.append(LicenceProblem("license_number_missing", "driver_license_number", "The licence number is missing.", False))
    region = _clean_text(fields.get("license_region"))
    if not region:
        out.append(LicenceProblem("license_region_missing", "license_region", "The issuing jurisdiction is missing.", False))
    given = _clean_text(fields.get("license_issuing_country"))
    country = canonical_country(given)
    if given and country is None:
        out.append(LicenceProblem("license_country_invalid", "license_issuing_country",
                                  f"'{given}' is not a supported issuing country (Canada or United States).", True))
    by_region = country_from_licence_region(region)
    if region and by_region is None:
        out.append(LicenceProblem("license_region_invalid", "license_region",
                                  f"'{region}' is not a recognised Canadian province/territory or US state code.", True))
    if by_region and country and by_region != country:
        out.append(LicenceProblem("license_country_region_conflict", "license_issuing_country",
                                  f"Issuing country {given} does not match region {region} ({by_region}). Correct one of them.", True))
    if not given and not by_region:
        out.append(LicenceProblem("license_country_missing", "license_issuing_country", "The issuing country is missing.", False))
    issue, issue_ok = _as_date(fields.get("license_issue_date"))
    expiry, expiry_ok = _as_date(fields.get("license_expiry"))
    if not issue_ok:
        out.append(LicenceProblem("license_date_invalid:license_issue_date", "license_issue_date", "The licence issue date is not a valid date.", True))
    if not expiry_ok:
        out.append(LicenceProblem("license_date_invalid:license_expiry", "license_expiry", "The licence expiry date is not a valid date.", True))
    if issue_ok and issue is None:
        out.append(LicenceProblem("license_issue_date_missing", "license_issue_date", "The licence issue date is missing.", False))
    if expiry_ok and expiry is None:
        out.append(LicenceProblem("license_expiry_missing", "license_expiry", "The licence expiry date is missing.", False))
    if issue and issue > today:
        out.append(LicenceProblem("license_issue_in_future", "license_issue_date", "The licence issue date is in the future.", True))
    if issue and expiry and issue > expiry:
        out.append(LicenceProblem("license_issue_after_expiry", "license_issue_date",
                                  "The licence issue date is after its expiry date (they may be swapped).", True))
    if not _clean_text(fields.get("cdl_class")):
        out.append(LicenceProblem("license_class_missing", "cdl_class", "The licence class is missing.", False))
    return out


def cdl_state_for_validation(cred: "PersonCredential") -> dict[str, Any]:
    return {"driver_license_number": cred.number, "license_region": cred.region, "license_issuing_country": cred.country,
            "license_issue_date": cred.issue_date, "license_expiry": cred.expiry_date, "cdl_class": cred.class_}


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


def _canonical_country_or_raise(value: str | None) -> str | None:
    if value is None:
        return None
    c = canonical_country(value)
    if c is None:
        raise LicenceRuleError(f"'{value}' is not a supported issuing country (Canada or United States).")
    return c


def _cdl_payload_from_api(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "number": _clean_text(data.get("driver_license_number")),
        "region": (_clean_text(data.get("license_region")) or "").upper() or None,
        "country": _canonical_country_or_raise(_clean_text(data.get("license_issuing_country"))),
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
        hard = [p for p in validate_cdl_fields(merged) if p.hard]
        if hard:
            raise LicenceRuleError(" ".join(p.message for p in hard))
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
        "verified_by_user_id": row.verified_by_user_id,
        "verified_at": row.verified_at,
        "evidence_document_id": row.evidence_document_id,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


# ---------------------------------------------------------------------------------------------------------------------
# Driving authorization (owner 2026-12-07). DERIVED here, from the credential rows, every time it is asked; there is no
# stored eligibility status anywhere. People, Dispatch and future Safety all call driving_authorization().
# Hiring is not blocked by an expired licence; only driving work needs valid authorization.
# ---------------------------------------------------------------------------------------------------------------------

AUTH_VALID = "valid"                    # current permanent licence, not expired
AUTH_VALID_TEMPORARY = "valid_temporary"  # permanent expired/absent, verified temporary licence in its validity period
AUTH_EXPIRED = "expired"                # permanent licence expired, no valid temporary authorization
AUTH_MISSING = "missing"                # no licence on file
AUTH_INCOMPLETE = "incomplete"          # licence on file is incomplete/inconsistent/unverified: never valid


# Policy NOT enforced anywhere yet (no owner-approved rule exists): which licence class a given unit needs, what a
# restriction or condition forbids, and jurisdiction-specific driving rules. Reported with every authorization result.
POLICY_NOT_ENFORCED = ("licence_class_vs_equipment", "restrictions_and_conditions", "jurisdiction_specific_rules")


@dataclass(frozen=True)
class DrivingAuthorization:
    status: str
    authorized: bool
    source: str | None            # "permanent" | "temporary" | None
    valid_until: date | None
    reason: str | None            # shown to staff when not authorized
    problems: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {"status": self.status, "authorized": self.authorized, "source": self.source,
                "valid_until": self.valid_until.isoformat() if self.valid_until else None, "reason": self.reason,
                "problems": list(self.problems), "policy_not_enforced": list(POLICY_NOT_ENFORCED)}


def permanent_licence_problems(cred: PersonCredential | None, evidence_ok: bool, today: date) -> list[str]:
    """Why a permanent licence is not a complete, verifiable credential (empty list = complete). Expiry is judged
    separately, so an expired but otherwise complete licence is reported as expired, not incomplete."""
    if cred is None:
        return []
    msgs = [p.message for p in validate_cdl_fields(cdl_state_for_validation(cred), today)]
    if not evidence_ok:
        msgs.append("There is no accepted licence image on file.")
    return msgs


def temporary_licence_problems(cred: PersonCredential | None, evidence_ok: bool, today: date) -> list[str]:
    if cred is None:
        return []
    msgs: list[str] = []
    if not _clean_text(cred.number):
        msgs.append("The temporary licence number is missing.")
    if not _clean_text(cred.region):
        msgs.append("The temporary licence jurisdiction is missing.")
    if cred.issue_date is None or cred.expiry_date is None:
        msgs.append("The temporary licence needs its issue and expiry dates.")
    else:
        if cred.issue_date > today:
            msgs.append("The temporary licence is not valid yet.")
        if cred.issue_date > cred.expiry_date:
            msgs.append("The temporary licence issue date is after its expiry date.")
    if cred.verified_at is None or cred.verified_by_user_id is None:
        msgs.append("The temporary licence has not been verified.")
    if not evidence_ok:
        msgs.append("The temporary licence document is missing or has no stored file.")
    return msgs


def evaluate_driving_authorization(
    permanent: PersonCredential | None,
    temporary: PersonCredential | None,
    today: date,
    *,
    permanent_evidence_ok: bool = True,
    temporary_evidence_ok: bool = True,
) -> DrivingAuthorization:
    """Pure rule (general validity of the person's licence, not a particular assignment). A permanent licence counts
    only when COMPLETE (number, jurisdiction, country, dates, class, accepted image) and not expired; an incomplete
    credential is never valid because its expiry lies in the future. A temporary licence counts only when verified,
    evidenced and inside its validity period."""
    perm_problems = permanent_licence_problems(permanent, permanent_evidence_ok, today)
    if permanent is not None and not perm_problems and permanent.expiry_date is not None and permanent.expiry_date >= today:
        return DrivingAuthorization(AUTH_VALID, True, "permanent", permanent.expiry_date, None)
    temp_problems = temporary_licence_problems(temporary, temporary_evidence_ok, today)
    if temporary is not None and not temp_problems and temporary.expiry_date >= today:
        return DrivingAuthorization(AUTH_VALID_TEMPORARY, True, "temporary", temporary.expiry_date, None)
    if permanent is None and temporary is None:
        return DrivingAuthorization(AUTH_MISSING, False, None, None, "No driving licence on file")
    if permanent is not None and perm_problems:
        return DrivingAuthorization(AUTH_INCOMPLETE, False, None, None,
                                    "The driving licence record is incomplete or inconsistent: " + " ".join(perm_problems),
                                    tuple(perm_problems))
    if permanent is not None:
        extra = ""
        if temporary is not None:
            extra = "; the temporary licence is not valid: " + " ".join(temp_problems or ["it has expired"])
        return DrivingAuthorization(AUTH_EXPIRED, False, None, permanent.expiry_date,
                                    f"Driving licence expired on {permanent.expiry_date.isoformat()}" + extra, tuple(temp_problems))
    return DrivingAuthorization(AUTH_EXPIRED, False, None, temporary.expiry_date if temporary else None,
                                "The temporary licence is not valid: " + " ".join(temp_problems or ["it has expired"]),
                                tuple(temp_problems))


async def _document_has_stored_file(db: AsyncSession, tenant_id: int, person_id: int, doc_types: tuple[str, ...],
                                    *, document_id: int | None = None, current_only: bool = True) -> bool:
    """True when the person has an active, accepted document of these types with an active stored file row."""
    from app.models.people_document import REVIEW_STATUS_ACCEPTED, PeopleDocument
    from app.models.people_document_file import PeopleDocumentFile

    q = (select(PeopleDocumentFile.id)
         .join(PeopleDocument, PeopleDocument.id == PeopleDocumentFile.people_document_id)
         .where(PeopleDocument.tenant_id == tenant_id, PeopleDocument.person_id == person_id,
                PeopleDocumentFile.tenant_id == tenant_id,
                PeopleDocument.doc_type.in_(doc_types), PeopleDocument.is_active.is_(True),
                PeopleDocument.status == "ACTIVE", PeopleDocument.review_status != "REJECTED",
                PeopleDocumentFile.is_active.is_(True), PeopleDocumentFile.sha256.is_not(None)).limit(1))
    if current_only:
        q = q.where(PeopleDocument.is_current.is_(True), PeopleDocument.review_status == REVIEW_STATUS_ACCEPTED)
    if document_id is not None:
        q = q.where(PeopleDocument.id == document_id)
    return (await db.scalar(q)) is not None


async def _verified_temporary_evidence_is_exact(db: AsyncSession, tenant_id: int, person_id: int,
                                                cred: PersonCredential) -> bool:
    """The verification belongs to the EXACT evidence that was reviewed. The latest ``people_temporary_licence_recorded``
    audit event stores the document id, file id and SHA-256 that the reviewer saw; the verification holds only while
    that same file is still the document's active file with the same hash. A replaced, deactivated or altered file
    (or a document that is no longer active) makes the verification void until a person reviews and records it again.
    Uses existing audit_events and people_document_files; no extra table."""
    from app.models.people_document import PeopleDocument
    from app.models.people_document_file import PeopleDocumentFile
    from app.models.tenant_audit_event import AuditEvent

    if cred.evidence_document_id is None or cred.verified_at is None:
        return False
    ev = await db.scalar(
        select(AuditEvent.changed_fields).where(
            AuditEvent.tenant_id == tenant_id, AuditEvent.entity_type == "person",
            AuditEvent.entity_id == str(person_id), AuditEvent.action == "people_temporary_licence_recorded",
        ).order_by(AuditEvent.id.desc()).limit(1))
    seen = ((ev or {}).get("temporary_licence_verified") or {}).get("after") or {}
    if int(seen.get("document_id") or 0) != int(cred.evidence_document_id) or not seen.get("file_id") or not seen.get("file_sha256"):
        return False
    row = await db.scalar(
        select(PeopleDocumentFile.id).join(PeopleDocument, PeopleDocument.id == PeopleDocumentFile.people_document_id).where(
            PeopleDocumentFile.id == int(seen["file_id"]), PeopleDocumentFile.tenant_id == tenant_id,
            PeopleDocumentFile.people_document_id == int(cred.evidence_document_id),
            PeopleDocumentFile.is_active.is_(True), PeopleDocumentFile.sha256 == seen["file_sha256"],
            PeopleDocument.tenant_id == tenant_id, PeopleDocument.person_id == person_id,
            PeopleDocument.doc_type == "CDL_TEMPORARY", PeopleDocument.is_active.is_(True),
            PeopleDocument.status == "ACTIVE", PeopleDocument.review_status != "REJECTED"))
    if row is None:
        return False
    # Replacement: a newer active file on the same document is a different evidence version than the one reviewed.
    newer = await db.scalar(select(PeopleDocumentFile.id).where(
        PeopleDocumentFile.people_document_id == int(cred.evidence_document_id), PeopleDocumentFile.tenant_id == tenant_id,
        PeopleDocumentFile.is_active.is_(True), PeopleDocumentFile.id > int(seen["file_id"])).limit(1))
    return newer is None


TEMP_VERIFIED = "verified"
TEMP_UNVERIFIED = "unverified"
TEMP_EXPIRED = "expired"
TEMP_INVALIDATED = "invalidated"


async def temporary_verification_state(db: AsyncSession, tenant_id: int, person_id: int, cred: PersonCredential,
                                       today: date | None = None) -> str:
    """What the screen may say about a temporary licence NOW: verified (the reviewed evidence is still the evidence on
    file), unverified (never reviewed), invalidated (it was reviewed but the evidence has since been replaced or
    removed) or expired. An old verification time alone is never proof."""
    if cred.expiry_date is not None and cred.expiry_date < (today or date.today()):
        return TEMP_EXPIRED
    if cred.verified_at is None:
        return TEMP_UNVERIFIED
    return TEMP_VERIFIED if await _verified_temporary_evidence_is_exact(db, tenant_id, person_id, cred) else TEMP_INVALIDATED


async def driving_authorization(
    db: AsyncSession, *, tenant_id: int, person_id: int, today: date | None = None
) -> DrivingAuthorization:
    """The one authoritative driving-authorization answer, derived from person_credentials and the licence documents
    on every call; nothing is stored. People, Dispatch and future Safety all call this."""
    permanent = await current_credential(db, tenant_id=tenant_id, person_id=person_id, credential_type=CREDENTIAL_TYPE_CDL)
    temporary = await current_credential(
        db, tenant_id=tenant_id, person_id=person_id, credential_type=CREDENTIAL_TYPE_CDL_TEMPORARY)
    perm_ev = permanent is not None and await _document_has_stored_file(
        db, tenant_id, person_id, ("CDL_FRONT", "CDL_BACK"))
    temp_ev = temporary is not None and await _verified_temporary_evidence_is_exact(db, tenant_id, person_id, temporary)
    return evaluate_driving_authorization(
        permanent, temporary, today or date.today(), permanent_evidence_ok=perm_ev, temporary_evidence_ok=temp_ev)


async def record_temporary_licence(
    db: AsyncSession,
    *,
    tenant_id: int,
    tenant_slug: str,
    person_id: int,
    licence: dict[str, Any],
    verified_by_user_id: int,
    evidence_document_id: int,
) -> dict[str, dict[str, Any]]:
    """Save a verified temporary licence. The evidence must be a CDL_TEMPORARY document of THIS person and tenant that
    is active, not rejected, and has an active stored file that really exists; the exact file (id and SHA-256) is
    recorded in the audit trail. One current row per person: the same number is corrected in place, a different number
    replaces it (old row kept, not current)."""
    from app.core.storage import get_durable_storage
    from app.models.people_document import PeopleDocument
    from app.models.people_document_file import PeopleDocumentFile

    number = _clean_text(licence.get("number"))
    region = _clean_text(licence.get("region"))
    issue, expiry = licence.get("issue_date"), licence.get("expiry_date")
    if not number or not region or not isinstance(issue, date) or not isinstance(expiry, date):
        raise LicenceRuleError("A temporary licence needs its number, issuing jurisdiction, issue date and expiry date.")
    if expiry < issue:
        raise LicenceRuleError("The temporary licence expires before it was issued.")
    if country_from_licence_region(region) is None:
        raise LicenceRuleError(f"'{region}' is not a recognised Canadian province/territory or US state code.")
    region = region.upper()
    country = _canonical_country_or_raise(_clean_text(licence.get("country"))) or country_from_licence_region(region)
    _require_country_matches_region({"license_region": region, "license_issuing_country": country})
    if not country:
        raise LicenceRuleError("The issuing country could not be determined; enter it.")
    doc = await db.scalar(select(PeopleDocument).where(
        PeopleDocument.id == int(evidence_document_id), PeopleDocument.tenant_id == tenant_id,
        PeopleDocument.person_id == person_id))
    if doc is None or str(doc.doc_type) != "CDL_TEMPORARY":
        raise LicenceRuleError("Upload the temporary licence document (type CDL_TEMPORARY) for this person first.")
    if not doc.is_active or str(doc.status) != "ACTIVE" or str(doc.review_status) == "REJECTED":
        raise LicenceRuleError("The temporary licence document is not active.")
    file_row = await db.scalar(select(PeopleDocumentFile).where(
        PeopleDocumentFile.people_document_id == int(doc.id), PeopleDocumentFile.tenant_id == tenant_id,
        PeopleDocumentFile.is_active.is_(True)).order_by(PeopleDocumentFile.id.desc()).limit(1))
    if file_row is None or not file_row.sha256 or not get_durable_storage().exists(file_row.storage_key, "people_docs", tenant_slug):
        raise LicenceRuleError("The temporary licence document has no stored file. Upload the document image first.")
    current = await current_credential(
        db, tenant_id=tenant_id, person_id=person_id, credential_type=CREDENTIAL_TYPE_CDL_TEMPORARY)
    fields = {
        "number": number, "region": region, "country": country, "issue_date": issue, "expiry_date": expiry,
        "class_": _clean_text(licence.get("class_")), "restrictions": _clean_text(licence.get("restrictions")),
        "conditions": _clean_text(licence.get("conditions")), "endorsements": _clean_text(licence.get("endorsements")),
    }
    changed: dict[str, dict[str, Any]] = {}
    now = datetime.now(timezone.utc)
    if current is not None and _norm_upper(current.number) == _norm_upper(number):
        for k, v in fields.items():
            old = getattr(current, k)
            if old != v:
                setattr(current, k, v)
                changed[f"temporary_licence_{k.rstrip('_')}"] = {"before": old, "after": v}
        row = current
    else:
        if current is not None:
            current.is_current = False
            changed["temporary_licence_replaced"] = {"before": current.number, "after": number}
        row = PersonCredential(tenant_id=tenant_id, person_id=person_id,
                               credential_type=CREDENTIAL_TYPE_CDL_TEMPORARY, is_current=True, **fields)
        db.add(row)
        changed["temporary_licence_number"] = {"before": None, "after": number}
    row.verified_by_user_id, row.verified_at, row.evidence_document_id = int(verified_by_user_id), now, int(evidence_document_id)
    # Audit is the immutable record of exactly which evidence version was verified (document, file id, SHA-256).
    changed["temporary_licence_verified"] = {"before": None, "after": {
        "by": int(verified_by_user_id), "at": now.isoformat(), "document_id": int(doc.id),
        "file_id": int(file_row.id), "file_sha256": file_row.sha256}}
    await db.flush()
    return changed


async def retire_temporary_licence(db: AsyncSession, *, tenant_id: int, person_id: int) -> bool:
    """Called when a new permanent licence that satisfies the authorization requirements is recorded: the temporary
    authorization is no longer needed (row kept as history)."""
    cur = await current_credential(
        db, tenant_id=tenant_id, person_id=person_id, credential_type=CREDENTIAL_TYPE_CDL_TEMPORARY)
    if cur is None:
        return False
    cur.is_current = False
    return True
