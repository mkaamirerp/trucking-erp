"""Combined-mode setup cards (Driver Setup, Compensation) kept in the application's JSON until Approve.

Owner rule 2026-11-20 (Onboarding MASTER §1.0): no Person exists before the final approval, so nothing the admin
fills in during review may be written to People tables. It lives in ``person_applications.intake_payload`` under
the two keys below and is applied to the Person inside the approval transaction.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.person import Person
from app.models.person_application import PersonApplication
from app.models.person_work_details import PersonWorkDetails
from app.schemas.person_compensation_setup import PersonCompensationSetupWrite
from app.schemas.person_work_details import PersonWorkDetailsWrite

SETUP_WORK_DETAILS_KEY = "setup_work_details"
SETUP_COMPENSATION_KEY = "setup_compensation"

# Intake keys that carry the work details into ``people`` fields at approval (see approval._payload_to_people_fields).
_WORK_DETAILS_INTAKE_KEYS = (
    "employment_relationship_type",
    "driver_operating_subtype",
    "team_role_type",
    "equipment_contribution_type",
)


def read_setup_json(app: PersonApplication, key: str) -> dict[str, Any] | None:
    raw = (app.intake_payload or {}).get(key) if isinstance(app.intake_payload, dict) else None
    return dict(raw) if isinstance(raw, dict) and raw else None


def write_setup_json(app: PersonApplication, key: str, value: dict[str, Any]) -> None:
    intake = dict(app.intake_payload or {})
    intake[key] = value
    app.intake_payload = intake


def parse_work_details(app: PersonApplication) -> PersonWorkDetailsWrite | None:
    raw = read_setup_json(app, SETUP_WORK_DETAILS_KEY)
    return PersonWorkDetailsWrite(**raw) if raw else None


def parse_compensation(app: PersonApplication) -> PersonCompensationSetupWrite | None:
    raw = read_setup_json(app, SETUP_COMPENSATION_KEY)
    return PersonCompensationSetupWrite(**raw) if raw else None


def copy_work_details_into_intake(app: PersonApplication) -> None:
    """Before the Person is built: the saved Driver Setup answers feed the people fields (and Employee ID rule)."""
    wd = parse_work_details(app)
    if wd is None:
        return
    intake = dict(app.intake_payload or {})
    for key in _WORK_DETAILS_INTAKE_KEYS:
        value = getattr(wd, key, None)
        if value:
            intake[key] = value
    app.intake_payload = intake


async def apply_setup_to_person(db: AsyncSession, app: PersonApplication, person: Person) -> None:
    """Inside the approval transaction: turn the saved JSON setup into the Person's real rows.

    Raises ValueError with the compensation service's stable code when compensation cannot be stored.
    """
    wd = parse_work_details(app)
    if wd is not None:
        row = await db.scalar(
            select(PersonWorkDetails).where(
                PersonWorkDetails.tenant_id == app.tenant_id, PersonWorkDetails.person_id == person.id
            )
        )
        data = wd.model_dump()
        if row is None:
            db.add(PersonWorkDetails(tenant_id=app.tenant_id, person_id=person.id, **data))
        else:
            for k, v in data.items():
                setattr(row, k, v)
        await db.flush()

    comp = parse_compensation(app)
    if comp is not None:
        from app.services.person_compensation_setup import compensation_storage_available, upsert_person_compensation_setup

        # Without the compensation tables (payroll not built) the saved terms stay in the application / hire packet
        # and must not block approval (Onboarding MASTER §1.8).
        if await compensation_storage_available(db):
            await upsert_person_compensation_setup(
                db, tenant_id=int(app.tenant_id), person_id=int(person.id), payload=comp, include_provisional=True
            )
