"""Tax identifier PII on PersonApplication (encrypted) and promotion to People on approve."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from app.models.person import Person
from app.models.person_application import PersonApplication
from app.services.people_workspace import (
    _INTAKE_TAX_SECRET_KEYS,
    _clean_person_text,
    _digits_only,
    _infer_tax_id_type,
    intake_payload_scalar,
)
from app.utils.pii_encryption import encrypt_tax_identifier

_PLAIN_TAX_INTAKE_KEYS = frozenset(
    {
        "ssn",
        "sin",
        "tax_id",
        "tax_id_number",
        "tax_id_sin",
    }
)


def extract_plain_tax_digits_from_intake(intake: dict[str, Any]) -> tuple[str, bool]:
    """Return (digits-only full number, used_sin). Empty if none supplied."""
    sin_val = intake.get("sin") or intake.get("tax_id_sin")
    ssn_val = intake.get("ssn") or intake.get("tax_id") or intake.get("tax_id_number")
    used_sin = bool(sin_val and str(sin_val).strip())
    if used_sin:
        return _digits_only(str(sin_val)), True
    if ssn_val is not None and str(ssn_val).strip():
        return _digits_only(str(ssn_val)), False
    return "", False


def scrub_plain_tax_from_intake(intake: dict[str, Any]) -> dict[str, Any]:
    out = dict(intake)
    for key in _PLAIN_TAX_INTAKE_KEYS:
        out.pop(key, None)
    return out


def persist_tax_on_application_from_intake(app: PersonApplication, intake: dict[str, Any]) -> dict[str, Any]:
    """Encrypt full tax id on the application row; return intake with plain tax keys removed."""
    digits, used_sin = extract_plain_tax_digits_from_intake(intake)
    cleaned = scrub_plain_tax_from_intake(intake)
    if not digits:
        return scrub_plain_tax_from_intake(cleaned)

    encrypted = encrypt_tax_identifier(digits)
    app.tax_id_encrypted = encrypted
    if len(digits) >= 4:
        app.tax_id_last4 = digits[-4:]
        cleaned["tax_id_last4"] = digits[-4:]
    raw_country = _clean_person_text(intake.get("tax_id_country")) or _clean_person_text(
        intake.get("address_country")
    )
    tax_type = _infer_tax_id_type(
        explicit=_clean_person_text(intake.get("tax_id_type")),
        country=raw_country,
        used_sin=used_sin,
    )
    if tax_type:
        app.tax_id_type = tax_type
    if raw_country:
        app.tax_id_country = raw_country[:10]
    return cleaned


def wipe_application_tax_secrets(app: PersonApplication, *, keep_last4_in_intake: bool = True) -> None:
    app.tax_id_encrypted = None
    if not keep_last4_in_intake:
        app.tax_id_last4 = None
        app.tax_id_type = None
        app.tax_id_country = None


def transfer_application_tax_to_person_on_approve(
    person: Person,
    app: PersonApplication,
    *,
    intake: dict[str, Any] | None = None,
) -> None:
    """Move encrypted tax from application to person; clear application ciphertext."""
    ciphertext = getattr(app, "tax_id_encrypted", None)
    if ciphertext:
        person.tax_id_encrypted = ciphertext
        app.tax_id_encrypted = None
    if getattr(app, "tax_id_last4", None):
        person.tax_id_last4 = app.tax_id_last4
    if getattr(app, "tax_id_type", None):
        person.tax_id_type = app.tax_id_type
    if getattr(app, "tax_id_country", None):
        person.tax_id_country = app.tax_id_country

    if intake is not None:
        cleaned = scrub_plain_tax_from_intake(intake)
        if person.tax_id_last4 and "tax_id_last4" not in cleaned:
            cleaned["tax_id_last4"] = person.tax_id_last4
        app.intake_payload = cleaned
        snapshot = getattr(app, "intake_submitted_snapshot", None)
        if isinstance(snapshot, dict):
            app.intake_submitted_snapshot = scrub_plain_tax_from_intake(deepcopy(snapshot))


def sanitize_intake_tax_for_api(intake: dict[str, Any] | None) -> dict[str, Any] | None:
    if intake is None:
        return None
    out = dict(intake)
    for key in _INTAKE_TAX_SECRET_KEYS | _PLAIN_TAX_INTAKE_KEYS:
        out.pop(key, None)
    return out
