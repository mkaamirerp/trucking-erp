"""The one Approve check (Onboarding MASTER, "Approve check — Fix / Ignore / Request"): every problem in one list.

Levels: MUST_FIX is never ignored; IGNORABLE and REQUESTABLE are approved only when the approver names their code.
Checks the owner has not classified yet (marked below) keep blocking, so they are reported as MUST_FIX.
"""
from __future__ import annotations

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.person_application import PersonApplication
from app.schemas.application_onboarding import ApproveCheckItem
from app.services.people_directory.approval import (
    assert_people_email_unique_within_tenant,
    intake_payload_scalar,
    normalize_occupational_role_code,
    workflow_intake_dict,
)
from app.services.person_application_setup import parse_compensation, parse_employment, parse_work_details
from app.services.person_compensation_setup import compensation_storage_available

MUST_FIX = "MUST_FIX"
IGNORABLE = "IGNORABLE"
REQUESTABLE = "REQUESTABLE"


def _item(code: str, field: str, level: str, message: str) -> ApproveCheckItem:
    return ApproveCheckItem(code=code, field=field, level=level, message=message)


def _parsed(parse, app):
    try:
        return parse(app)
    except ValidationError:
        return None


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

    if _parsed(parse_employment, app) is None:
        items.append(_item("employment_kind_missing", "employment_relationship_type", MUST_FIX,
                           "Choose the employment type (company driver or owner-operator)."))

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

    # Unclassified (owner question): Driver Setup for the Driver form, confirmed licence images, rehire.
    if str(app.application_type or "").strip().upper() == "DRIVER" and _parsed(parse_work_details, app) is None:
        items.append(_item("driver_setup_incomplete", "setup_work_details", MUST_FIX,
                           "Save the Driver Setup card."))
    for side in unconfirmed_license_sides:
        items.append(_item(f"license_not_confirmed:{side}", side, MUST_FIX, f"Licence image {side} is not confirmed."))
    if is_rehire:
        items.append(_item("rehire_not_built", "rehire_person_id", MUST_FIX,
                           "This is a rehire of a former employee. Rehire approval is not built yet."))

    if await compensation_storage_available(db) and _parsed(parse_compensation, app) is None:
        # Hiring stages (Onboarding MASTER §1.0): compensation is complete before the final approval.
        items.append(_item("compensation_incomplete", "compensation", MUST_FIX,
                           "Compensation is not set up (pay model, rates, pay frequency, deductions)."))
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
