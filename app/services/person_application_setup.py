"""Combined-mode setup cards (Driver Setup, Compensation) kept in the application's JSON until Approve.

Owner rule 2026-11-20 (Onboarding MASTER §1.0): no Person exists before the final approval, so nothing the admin
fills in during review may be written to People tables. It lives in ``person_applications.intake_payload`` under
the two keys below and is applied to the Person inside the approval transaction.
"""

from __future__ import annotations

from datetime import date

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.person import Person
from app.models.person_application import PersonApplication
from app.models.person_work_details import PersonWorkDetails
from app.schemas.person_compensation_setup import PersonCompensationSetupWrite
from app.schemas.person_employment_setup import PersonEmploymentSetup
from app.schemas.person_work_details import PersonWorkDetailsWrite
from app.services.audit_events import write_audit_event

SETUP_EMPLOYMENT_KEY = "setup_employment"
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


def parse_employment(app: PersonApplication) -> PersonEmploymentSetup | None:
    raw = read_setup_json(app, SETUP_EMPLOYMENT_KEY)
    return PersonEmploymentSetup(**raw) if raw else None


def parse_work_details(app: PersonApplication) -> PersonWorkDetailsWrite | None:
    raw = read_setup_json(app, SETUP_WORK_DETAILS_KEY)
    return PersonWorkDetailsWrite(**raw) if raw else None


def parse_compensation(app: PersonApplication) -> PersonCompensationSetupWrite | None:
    raw = read_setup_json(app, SETUP_COMPENSATION_KEY)
    return PersonCompensationSetupWrite(**raw) if raw else None


def copy_work_details_into_intake(app: PersonApplication) -> None:
    """Before the Person is built: the saved setup answers feed the Employee ID rule (it reads the live intake).

    The employment type picked by the approver always wins over the Driver Setup field of the same name.
    """
    intake = dict(app.intake_payload or {})
    wd = parse_work_details(app)
    if wd is not None:
        for key in _WORK_DETAILS_INTAKE_KEYS:
            value = getattr(wd, key, None)
            if value:
                intake[key] = value
    emp = parse_employment(app)
    if emp is not None:
        intake["employment_relationship_type"] = emp.employment_relationship_type
    app.intake_payload = intake


async def apply_setup_to_person(
    db: AsyncSession, app: PersonApplication, person: Person, *, actor: str | None = None
) -> None:
    """Inside the approval transaction: turn the saved JSON setup into the Person's real rows.

    Order matters: employment type and work columns on ``people`` first, then Driver Setup, then compensation (which
    creates the payee), then the owner-operator fuel option (which is keyed by the payee).
    Raises ValueError with a stable code when something cannot be stored.
    """
    emp = parse_employment(app)
    wd = parse_work_details(app)

    # people columns (People MASTER §2: the work single-values live on people). Written directly: the directory
    # promotion reads the frozen submission snapshot, which never contains what the approver picked.
    if emp is not None:
        person.employment_relationship_type = emp.employment_relationship_type
    if wd is not None:
        person.driver_operating_subtype = wd.driver_operating_subtype
        person.is_team_driver = bool(wd.is_team_driver)
        person.team_role_type = wd.team_role_type
        person.provides_own_truck = bool(wd.provides_own_truck)
        person.provides_own_trailer = bool(wd.provides_own_trailer)
        person.equipment_contribution_type = wd.equipment_contribution_type
        person.insurance_commercial_approved = bool(wd.insurance_commercial_approved)
        if emp is None:
            person.employment_relationship_type = wd.employment_relationship_type

        row = await db.scalar(
            select(PersonWorkDetails).where(
                PersonWorkDetails.tenant_id == app.tenant_id, PersonWorkDetails.person_id == person.id
            )
        )
        data = wd.model_dump()
        if emp is not None:
            data["employment_relationship_type"] = emp.employment_relationship_type
        if row is None:
            db.add(PersonWorkDetails(tenant_id=app.tenant_id, person_id=person.id, **data))
        else:
            for k, v in data.items():
                setattr(row, k, v)
    await db.flush()

    comp = parse_compensation(app)
    if comp is None:
        return
    from app.services.person_compensation_setup import compensation_storage_available, upsert_person_compensation_setup

    # Without the compensation tables (payroll not built) the saved terms stay in the application / hire packet
    # and must not block approval (Onboarding MASTER §1.8).
    if not await compensation_storage_available(db):
        return
    await upsert_person_compensation_setup(db, tenant_id=int(app.tenant_id), person_id=int(person.id), payload=comp)
    fields_applied = sorted(comp.model_dump(exclude_none=True, exclude_unset=True))

    agreed = read_setup_json(app, "setup_terms")
    if agreed and emp is not None and emp.employment_relationship_type in ("driver_inc", "owner_operator"):
        from app.models.enums import PayeeType
        from app.models.payee import Payee

        payee = await db.scalar(select(Payee).where(Payee.tenant_id == app.tenant_id, Payee.person_id == person.id))
        # Paid to his corporation (People MASTER §1A items 2, 5). The owner-operator's company name is required by
        # the hiring step; an owner-operator without one stays an Individual payee.
        if payee is not None and (emp.employment_relationship_type == "driver_inc" or agreed.get("corporation_legal_name")):
            payee.payee_type = PayeeType.BUSINESS
            payee.incorporation_name = agreed.get("corporation_legal_name")
            payee.business_number = agreed.get("business_number")
            payee.hst_number = agreed.get("hst_number")
    if agreed:
        if agreed.get("hire_date"):
            person.hire_date = date.fromisoformat(agreed["hire_date"])
        from app.models.payee import CompensationProfile
        from app.services.person_compensation_setup import get_payee_id_for_person

        payee_id = await get_payee_id_for_person(db, tenant_id=int(app.tenant_id), person_id=int(person.id))
        profile = await db.scalar(
            select(CompensationProfile).where(
                CompensationProfile.tenant_id == app.tenant_id,
                CompensationProfile.payee_id == payee_id,
                CompensationProfile.effective_to.is_(None),
            )
        )
        if profile is not None:
            profile.agreed_terms = agreed
            await db.flush()

    if emp is not None and emp.oo_fuel_pricing is not None:
        from app.services.person_compensation_setup import get_payee_id_for_person
        from app.services.person_oo_fuel_pricing import oo_fuel_pricing_storage_available, set_oo_fuel_pricing

        if await oo_fuel_pricing_storage_available(db):
            payee_id = await get_payee_id_for_person(db, tenant_id=int(app.tenant_id), person_id=int(person.id))
            if payee_id is not None:
                await set_oo_fuel_pricing(
                    db, tenant_id=int(app.tenant_id), payee_id=payee_id, choice=emp.oo_fuel_pricing, actor=actor
                )

    # Required, in the approval transaction (GR-5). Field names only: no pay amounts until audit reads
    # restrict finance_sensitive.
    await write_audit_event(
        db,
        tenant_id=int(app.tenant_id),
        module="onboarding",
        entity_type="person",
        entity_id=int(person.id),
        action="compensation_applied_on_approval",
        source="ui",
        actor_user_id=int(actor) if actor else None,
        context_json={
            "person_application_id": int(app.id),
            "fields_applied": fields_applied,
            "fuel_option_in_setup": bool(emp is not None and emp.oo_fuel_pricing is not None),
        },
        visibility="finance_sensitive",
        best_effort=False,
    )
