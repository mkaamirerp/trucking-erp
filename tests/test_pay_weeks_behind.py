"""HR sets how many weeks pay runs behind on the profile; saving never drops what was agreed (owner 2026-12-10)."""
import uuid
from datetime import date

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from app.models.enums import GrossCalcType, PayeeType, SettlementFrequency, WorkerType
from app.models.payee import CompensationProfile, Payee
from app.models.person import Person
from app.schemas.person_compensation_setup import PersonCompensationSetupWrite
from app.services.person_compensation_setup import apply_people_workspace_compensation_correction
from tests.test_people_workspace_compensation import demo_tenant_id, payroll_tables, tenant_session  # noqa: F401

BASE = {"gross_calc_type": "HOURLY", "hourly_rate": "30", "settlement_frequency": "WEEKLY"}


def test_weeks_behind_is_zero_one_or_two():
    assert PersonCompensationSetupWrite(**BASE).pay_weeks_behind is None
    for n in (0, 1, 2):
        assert PersonCompensationSetupWrite(**BASE, pay_weeks_behind=n).pay_weeks_behind == n
    with pytest.raises(ValidationError):
        PersonCompensationSetupWrite(**BASE, pay_weeks_behind=3)


@pytest.mark.asyncio
async def test_new_version_keeps_what_was_agreed(payroll_tables, tenant_session, demo_tenant_id):  # noqa: F811
    db, suffix = tenant_session, uuid.uuid4().hex[:8]
    person = Person(tenant_id=demo_tenant_id, first_name="Daniel", last_name=f"Okafor{suffix}",
                    email=f"daniel.{suffix}@pws-test.invalid")
    db.add(person)
    await db.flush()
    payee = Payee(tenant_id=demo_tenant_id, payee_type=PayeeType.INDIVIDUAL, worker_type=WorkerType.EMPLOYEE,
                  display_name=f"Daniel Okafor{suffix}", person_id=person.id, is_active=True)
    db.add(payee)
    await db.flush()
    agreed = {"hold_weeks": 1, "payday": 5, "deductions": [{"key": "parking", "amount": "250"}]}
    db.add(CompensationProfile(
        tenant_id=demo_tenant_id, payee_id=payee.id, effective_from=date(2024, 1, 1),
        worker_type_snapshot=WorkerType.EMPLOYEE, gross_calc_type=GrossCalcType.HOURLY, hourly_rate=20,
        settlement_frequency=SettlementFrequency.WEEKLY, participates_in_fuel_discount_program=False,
        dispatch_fee_enabled=False, dispatch_fee_rate=0, dispatch_fee_basis="GROSS", agreed_terms=agreed))
    await db.flush()

    async def save(**extra):
        await apply_people_workspace_compensation_correction(
            db, tenant_id=demo_tenant_id, person_id=person.id, payload=PersonCompensationSetupWrite(**BASE, **extra))
        return (await db.scalars(select(CompensationProfile).where(CompensationProfile.payee_id == payee.id)
                                 .order_by(CompensationProfile.effective_from.desc()))).first()

    try:
        assert (await save()).agreed_terms == agreed
        assert (await save(pay_weeks_behind=2)).agreed_terms == {**agreed, "hold_weeks": 2}
    finally:
        await db.rollback()
