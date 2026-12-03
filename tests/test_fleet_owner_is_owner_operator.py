"""Item 9 (GR-6 A13): a unit's owner is an active owner-operator, whatever their roles. Demo, rolled back."""
from __future__ import annotations

import os
import uuid
from contextlib import asynccontextmanager

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.db_url import to_async_pg_url
from app.models.person import Person, PersonRole
from app.models.tenant_auth import TenantUser
from app.routers import trucks as trucks_router
from app.schemas.truck import TruckCreate
from app.services import trucks as trucks_service


@asynccontextmanager
async def _owner_operator_and_company_driver():
    """An owner-operator with no role, and a company employee who has the DRIVER role."""
    engine = create_async_engine(to_async_pg_url(os.environ["TENANT_DATABASE_URL"]))
    try:
        async with engine.connect() as conn:
            outer = await conn.begin()
            try:
                async with AsyncSession(bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint") as db:
                    tenant_id = await db.scalar(select(TenantUser.tenant_id).where(
                        TenantUser.id == int(os.environ["TRUCKERP_TEST_ACTOR_MEMBER_ID"])))
                    owner, employee = (
                        Person(tenant_id=tenant_id, first_name="TEST-Fleet", last_name=f"{kind}-{uuid.uuid4().hex[:6]}",
                               employment_relationship_type=kind)
                        for kind in ("owner_operator", "company_driver")
                    )
                    db.add_all([owner, employee])
                    await db.flush()
                    db.add(PersonRole(tenant_id=tenant_id, person_id=employee.id, role_code="DRIVER", is_active=True))
                    await db.commit()
                    yield db, tenant_id, int(owner.id), int(employee.id)
            finally:
                await outer.rollback()
    finally:
        await engine.dispose()


def _truck(owner_person_id: int) -> TruckCreate:
    unit = f"TEST-{uuid.uuid4().hex[:8].upper()}"
    return TruckCreate(ownership_type="owner_operator", owner_person_id=owner_person_id, unit_number=unit,
                       vin=f"TESTVIN{uuid.uuid4().hex[:10].upper()}", plate_number=unit, plate_region="ON",
                       year=2024, make="TEST")


@pytest.mark.asyncio
async def test_candidates_are_owner_operators_not_driver_role_holders():
    async with _owner_operator_and_company_driver() as (db, tenant_id, owner_id, employee_id):
        rows = await trucks_router.owner_candidates(tenant_id=tenant_id, _user=None, db=db)
        ids = {r["person_id"] for r in rows}
        assert owner_id in ids and employee_id not in ids


@pytest.mark.asyncio
async def test_truck_owner_must_be_an_active_owner_operator():
    async with _owner_operator_and_company_driver() as (db, tenant_id, owner_id, employee_id):
        with pytest.raises(HTTPException) as refused:
            await trucks_service.create_truck(db, tenant_id, _truck(employee_id))
        assert refused.value.status_code == 422
        assert refused.value.detail[0]["loc"] == ["body", "owner_person_id"]
        assert refused.value.detail[0]["msg"] == "The owner must be an active owner-operator"
        truck = await trucks_service.create_truck(db, tenant_id, _truck(owner_id))
        assert truck.owner_person_id == owner_id
