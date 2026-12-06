"""The one Approve check (Onboarding MASTER, "Approve check — Fix / Ignore / Request"): every problem in one list.

Levels: MUST_FIX is never ignored; IGNORABLE and REQUESTABLE are approved only when the approver names their code.
Checks the owner has not classified yet (marked below) keep blocking, so they are reported as MUST_FIX.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.person_application import PersonApplication
from app.schemas.application_onboarding import ApproveCheckItem
from app.services import hiring_terms
from app.services.people_directory.approval import (
    assert_people_email_unique_within_tenant,
    intake_payload_scalar,
    normalize_occupational_role_code,
    workflow_intake_dict,
)
from app.services.person_application_setup import parse_compensation, parse_employment

MUST_FIX = "MUST_FIX"
IGNORABLE = "IGNORABLE"
REQUESTABLE = "REQUESTABLE"


def _item(code: str, field: str, level: str, message: str) -> ApproveCheckItem:
    return ApproveCheckItem(code=code, field=field, level=level, message=message)


def _licence_date_items(intake: dict, app: PersonApplication) -> list[ApproveCheckItem]:
    """Driving applications: licence dates must be real dates, issued before they expire and not issued in the future.
    HR corrects them in the review corrections before approving; the submitted snapshot is never rewritten."""
    from app.models.person_application import DRIVING_APPLICATION_TYPES

    if (app.application_type or "DRIVER") not in DRIVING_APPLICATION_TYPES:
        return []
    out: list[ApproveCheckItem] = []
    parsed: dict[str, date | None] = {}
    for key, label in (("license_issue_date", "issue date"), ("license_expiry", "expiry date")):
        raw = (intake_payload_scalar(intake, key) or "").strip()
        if not raw:
            parsed[key] = None
            continue
        try:
            parsed[key] = date.fromisoformat(raw[:10])
        except ValueError:
            parsed[key] = None
            out.append(_item(f"license_date_invalid:{key}", key, MUST_FIX, f"The licence {label} is not a valid date."))
    issue, expiry = parsed["license_issue_date"], parsed["license_expiry"]
    if issue and issue > date.today():
        out.append(_item("license_issue_in_future", "license_issue_date", MUST_FIX, "The licence issue date is in the future."))
    if issue and expiry and issue > expiry:
        out.append(_item("license_issue_after_expiry", "license_issue_date", MUST_FIX,
                         "The licence issue date is after its expiry date (they may be swapped)."))
    from app.services.person_credentials import country_from_licence_region, normalise_country

    by_region = country_from_licence_region((intake_payload_scalar(intake, "license_region") or intake_payload_scalar(intake, "license_state") or "").strip())
    given = normalise_country((intake_payload_scalar(intake, "license_issuing_country") or intake_payload_scalar(intake, "issuing_country") or "").strip())
    if by_region and given and by_region != given:
        out.append(_item("license_country_region_conflict", "license_issuing_country", MUST_FIX,
                         "The licence issuing country does not match its region. Correct one of them."))
    return out


async def run_approve_check(
    db: AsyncSession,
    *,
    tenant_id: int,
    app: PersonApplication,
    unconfirmed_license_sides: list[str],
    is_rehire: bool,
) -> list[ApproveCheckItem]:
    items: list[ApproveCheckItem] = []
    intake = workflow_intake_dict(app)

    if not (app.requested_role_code or "").strip():
        items.append(_item("role_required", "requested_role_code", MUST_FIX, "Assign a job role."))
    else:
        try:
            normalize_occupational_role_code(app.requested_role_code)
        except ValueError:  # unclassified: a workspace authority is not a job role
            items.append(_item("role_not_occupational", "requested_role_code", MUST_FIX,
                               "The requested role is workspace authority, not a job role."))

    for field, label in (("first_name", "first name"), ("last_name", "last name"), ("email", "email")):
        if not (intake_payload_scalar(intake, field) or "").strip():
            items.append(_item(f"{field}_missing", field, MUST_FIX, f"Enter the {label}."))

    try:
        await assert_people_email_unique_within_tenant(
            db, tenant_id=tenant_id, email=intake_payload_scalar(intake, "email"), exclude_person_id=app.person_id
        )
    except ValueError:
        items.append(_item("possible_duplicate_person", "email", MUST_FIX,
                           "Another person in this company already uses this email."))

    # Unclassified (owner question): confirmed licence images, rehire.
    for side in unconfirmed_license_sides:
        items.append(_item(f"license_not_confirmed:{side}", side, MUST_FIX, f"Licence image {side} is not confirmed."))
    if is_rehire:
        items.append(_item("rehire_not_built", "rehire_person_id", MUST_FIX,
                           "This is a rehire of a former employee. Rehire approval is not built yet."))

    items.extend(_licence_date_items(intake, app))

    if hiring_terms.stage(app) < 3:
        items.append(_item("application_not_approved", "hiring_stage", MUST_FIX, "Approve the application first."))
    # Hiring stages (Onboarding MASTER §1.0): compensation is complete before the final approval.
    gaps = hiring_terms.missing(app, hiring_terms.read_terms(app), date.today())
    if not gaps and (parse_employment(app) is None or parse_compensation(app) is None):
        gaps = [("save", "Save the compensation step.")]
    for field, message in gaps:
        items.append(_item(f"compensation:{field}", field, MUST_FIX, message))
    if not all((intake_payload_scalar(intake, f) or "").strip()
               for f in ("emergency_contact_name", "emergency_contact_phone")):
        items.append(_item("emergency_contact_missing", "emergency_contact_name", IGNORABLE,
                           "No emergency contact."))

    documents = (app.intake_payload or {}).get("documents")
    for doc_type, slot in sorted(documents.items() if isinstance(documents, dict) else []):
        if isinstance(slot, dict) and slot.get("requested_at") and not (slot.get("storage_key") or slot.get("file_id")):
            items.append(_item(f"document_missing:{doc_type}", doc_type, REQUESTABLE,
                               f"Requested document {doc_type} has not been uploaded."))
    return items


def auto_ignored_pre_8b(item: ApproveCheckItem) -> bool:
    """Until the 8b screen can send ignored codes, these two never refuse; the audit row records them."""
    return item.code == "emergency_contact_missing" or item.code.startswith("document_missing:")


def open_items(items: list[ApproveCheckItem], ignored_codes: set[str]) -> list[ApproveCheckItem]:
    """The items that still refuse approval."""
    return [
        i for i in items
        if i.level == MUST_FIX or not (i.code in ignored_codes or auto_ignored_pre_8b(i))
    ]
