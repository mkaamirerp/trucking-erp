"""Physical dedupe D1 — stop copying People contact onto linked ``drivers`` rows."""

import uuid

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.driver import Driver
from app.models.person import Person, PersonRole
from app.services.people_workspace import sync_operational_drivers_core_from_person


@pytest.mark.asyncio
async def test_sync_operational_drivers_core_does_not_mutate_driver_contact(
    tenant_session: AsyncSession,
    demo_tenant_id: int,
) -> None:
    suffix = uuid.uuid4().hex[:8]
    p = Person(
        tenant_id=demo_tenant_id,
        first_name="Before",
        last_name=f"Sync{suffix}",
        email=f"d1.sync.{suffix}@test.invalid",
        phone="5555550100",
    )
    tenant_session.add(p)
    await tenant_session.flush()
    tenant_session.add(
        PersonRole(
            tenant_id=demo_tenant_id,
            person_id=p.id,
            role_code="DRIVER",
            is_primary=True,
            is_active=True,
        )
    )
    drv = Driver(
        tenant_id=demo_tenant_id,
        person_id=p.id,
        first_name="StaleFirst",
        last_name="StaleLast",
        email="stale@test.invalid",
        phone="5555550199",
        is_active=True,
    )
    tenant_session.add(drv)
    await tenant_session.commit()
    await tenant_session.refresh(p)
    await tenant_session.refresh(drv)
    pid = int(p.id)
    drv_id = int(drv.id)

    try:
        p.first_name = "After"
        p.last_name = "Renamed"
        p.email = f"after.{suffix}@test.invalid"
        p.phone = "5555550200"
        await tenant_session.flush()

        synced = await sync_operational_drivers_core_from_person(
            tenant_session, tenant_id=demo_tenant_id, person=p
        )
        assert drv_id in synced
        await tenant_session.refresh(drv)
        assert drv.first_name == "StaleFirst"
        assert drv.last_name == "StaleLast"
        assert drv.email == "stale@test.invalid"
        assert drv.phone == "5555550199"
    finally:
        await tenant_session.execute(delete(Driver).where(Driver.id == drv_id))
        await tenant_session.execute(
            delete(PersonRole).where(PersonRole.person_id == pid, PersonRole.tenant_id == demo_tenant_id)
        )
        await tenant_session.execute(delete(Person).where(Person.id == pid, Person.tenant_id == demo_tenant_id))
        await tenant_session.commit()
