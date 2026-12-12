"""Tax identifier PII on PersonApplication (encrypted) and promotion to People on approve."""

from __future__ import annotations

import logging
from copy import deepcopy
from typing import Any

from app.models.person import Person
from app.models.person_application import PersonApplication
from app.services.people_directory.approval import _INTAKE_TAX_SECRET_KEYS, _clean_person_text, _digits_only, _infer_tax_id_type
from app.utils.pii_encryption import PiiEncryptionKeyMissingError, encrypt_tax_identifier, pii_encryption_configured

logger = logging.getLogger(__name__)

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


def intake_has_plain_tax_keys(intake: dict[str, Any]) -> bool:
    return any(k in intake for k in _PLAIN_TAX_INTAKE_KEYS)


def scrub_plain_tax_from_intake(intake: dict[str, Any]) -> dict[str, Any]:
    out = dict(intake)
    for key in _PLAIN_TAX_INTAKE_KEYS:
        out.pop(key, None)
    return out


def application_tax_last4_for_display(
    app: PersonApplication,
    intake: dict[str, Any] | None = None,
) -> str | None:
    if getattr(app, "tax_id_last4", None):
        return str(app.tax_id_last4)
    i = intake or {}
    last4 = _clean_person_text(i.get("tax_id_last4"))
    if not last4:
        return None
    digits = _digits_only(last4)
    return digits[-4:] if len(digits) >= 4 else digits or None


def _scrub_tax_dict_preserving_last4(data: dict[str, Any], last4: str | None) -> dict[str, Any]:
    cleaned = scrub_plain_tax_from_intake(data)
    if last4:
        cleaned["tax_id_last4"] = last4
    return cleaned


def application_has_encrypted_tax(app: PersonApplication) -> bool:
    return bool(getattr(app, "tax_id_encrypted", None))


def freeze_intake_submitted_snapshot(app: PersonApplication) -> None:
    """Replace submitted snapshot with current intake (each applicant submit)."""
    app.intake_submitted_snapshot = deepcopy(app.intake_payload or {})


def assert_application_has_stored_tax_for_submit(app: PersonApplication) -> None:
    """Require encrypted tax on the application row before SUBMITTED, when the role's config asks for it.

    A role whose application has no SIN field (hidden field) never demands one (owner 2026-12-12)."""
    from app.constants.application_role_fields import tax_id_required

    if not tax_id_required(getattr(app, "application_type", None)):
        return
    if application_has_encrypted_tax(app):
        return
    raise ValueError(
        "A full Social Security number or SIN is required before submitting."
    )


def persist_tax_on_application_from_intake(app: PersonApplication, intake: dict[str, Any]) -> dict[str, Any]:
    """Encrypt full tax id on the application row; return intake with plain tax keys removed."""
    digits, used_sin = extract_plain_tax_digits_from_intake(intake)
    cleaned = scrub_plain_tax_from_intake(intake)
    if not digits:
        if application_has_encrypted_tax(app) and app.tax_id_last4 and "tax_id_last4" not in cleaned:
            cleaned["tax_id_last4"] = app.tax_id_last4
        return scrub_plain_tax_from_intake(cleaned)

    if not pii_encryption_configured():
        raise PiiEncryptionKeyMissingError(
            "Tax ID storage is not configured (PII_ENCRYPTION_KEY missing or invalid). "
            "Contact your administrator."
        )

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


def backfill_person_application_tax_pii(app: PersonApplication) -> bool:
    """Encrypt legacy plain tax in intake JSON and scrub snapshots. Returns True if the row was mutated."""
    changed = False
    intake = dict(app.intake_payload or {}) if isinstance(app.intake_payload, dict) else {}
    digits, _ = extract_plain_tax_digits_from_intake(intake)
    if digits:
        if not pii_encryption_configured():
            logger.warning(
                "person_application_tax_pii_backfill_skipped application_id=%s reason=no_pii_key",
                getattr(app, "id", None),
            )
        else:
            app.intake_payload = persist_tax_on_application_from_intake(app, intake)
            changed = True
    elif intake_has_plain_tax_keys(intake):
        app.intake_payload = _scrub_tax_dict_preserving_last4(intake, getattr(app, "tax_id_last4", None))
        changed = True

    snap = getattr(app, "intake_submitted_snapshot", None)
    if isinstance(snap, dict):
        snap_dict = dict(snap)
        snap_digits, _ = extract_plain_tax_digits_from_intake(snap_dict)
        last4 = application_tax_last4_for_display(app, dict(app.intake_payload or {}))
        if snap_digits:
            if pii_encryption_configured() and not getattr(app, "tax_id_encrypted", None):
                persist_tax_on_application_from_intake(app, snap_dict)
            app.intake_submitted_snapshot = _scrub_tax_dict_preserving_last4(snap_dict, last4)
            changed = True
        elif intake_has_plain_tax_keys(snap_dict):
            app.intake_submitted_snapshot = _scrub_tax_dict_preserving_last4(snap_dict, last4)
            changed = True

    return changed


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
            last4 = person.tax_id_last4
            app.intake_submitted_snapshot = _scrub_tax_dict_preserving_last4(deepcopy(snapshot), last4)


def sanitize_intake_tax_for_api(intake: dict[str, Any] | None) -> dict[str, Any] | None:
    if intake is None:
        return None
    out = dict(intake)
    for key in _INTAKE_TAX_SECRET_KEYS | _PLAIN_TAX_INTAKE_KEYS:
        out.pop(key, None)
    return out
