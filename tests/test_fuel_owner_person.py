"""Item 10: fuel follows the truck's dated owner Person to that Person's payee. Demo, rolled back."""
from __future__ import annotations

import os
import uuid
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.db_url import to_async_pg_url
from app.models.enums import PayeeType, WorkerType
from app.models.fuel import FuelOwnerOperatorPricingRule, FuelSourceBatch
from app.models.payee import Payee
from app.models.person import Person
from app.models.tenant_auth import TenantUser
from app.models.truck_history import TruckOwnershipHistory
from app.schemas.truck import TruckCreate, TruckUpdate
from app.services import trucks as trucks_service
from app.services.fuel_financial_responsibility_refresh import refresh_fuel_financial_responsibility_for_transaction_row
from app.services.fuel_manual_canonical_projection import build_manual_source_batch, project_manual_draft_to_transaction

TODAY = datetime.now(timezone.utc).date()


@asynccontextmanager
async def _demo():
    engine = create_async_engine(to_async_pg_url(os.environ["TENANT_DATABASE_URL"]))
    try:
        async with engine.connect() as conn:
            outer = await conn.begin()
            try:
                async with AsyncSession(bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint") as db:
                    tenant_id = await db.scalar(select(TenantUser.tenant_id).where(
                        TenantUser.id == int(os.environ["TRUCKERP_TEST_ACTOR_MEMBER_ID"])))
                    yield db, tenant_id
            finally:
                await outer.rollback()
    finally:
        await engine.dispose()


async def _person(db, tenant_id, kind="owner_operator", payee=True):
    person = Person(tenant_id=tenant_id, first_name="TEST-Fuel", last_name=uuid.uuid4().hex[:8],
                    employment_relationship_type=kind)
    db.add(person)
    await db.flush()
    payee_id = None
    if payee:
        row = Payee(tenant_id=tenant_id, person_id=person.id, display_name=f"TEST-Fuel {person.last_name}",
                    payee_type=next(iter(PayeeType)), worker_type=next(iter(WorkerType)))
        db.add(row)
        await db.flush()
        payee_id = row.id
        db.add(FuelOwnerOperatorPricingRule(
            tenant_id=tenant_id, owner_operator_payee_id=payee_id, pricing_mode="NO_DISCOUNT",
            effective_from=datetime(2020, 1, 1, tzinfo=timezone.utc)))
    await db.commit()
    return int(person.id), None if payee_id is None else int(payee_id)


async def _truck(db, tenant_id, **ownership):
    unit = f"TEST-{uuid.uuid4().hex[:8].upper()}"
    return await trucks_service.create_truck(db, tenant_id, TruckCreate(
        unit_number=unit, vin=f"TESTVIN{uuid.uuid4().hex[:10].upper()}", plate_number=unit, plate_region="ON",
        year=2024, make="TEST", **ownership))


async def _charge(db, tenant_id, truck_id, classification, *, on: date = TODAY, person_id=None):
    """A manual fuel entry, stored and then decided."""
    stage_id = uuid.uuid4()
    draft = {"transaction_date": on.isoformat(), "unit_number": "TEST", "product": "DIESEL", "currency": "CAD",
             "total_amount": "100.00", "quantity": "50", "unit_price": "2.00", "entry_method": "DIRECT"}
    batch = build_manual_source_batch(tenant_id=tenant_id, stage_id=stage_id, draft=draft, source_storage_ref=None,
                                      source_hash=None, reviewed_by="TEST")
    db.add(batch)
    await db.flush()
    txn = project_manual_draft_to_transaction(
        tenant_id=tenant_id, batch_id=batch.id, stage_id=stage_id, draft=draft, extraction_raw=None)
    txn.truck_id, txn.classification, txn.person_id = truck_id, classification, person_id
    if classification == "CASH_ADVANCE":
        txn.principal_amount = 100
    db.add(txn)
    await db.flush()
    result = await refresh_fuel_financial_responsibility_for_transaction_row(db, txn)
    await db.commit()
    return txn, result


@pytest.mark.asyncio
async def test_owner_operator_truck_resolves_the_owners_payee_and_manual_entry_is_named():
    async with _demo() as (db, tenant_id):
        owner_id, payee_id = await _person(db, tenant_id)
        driver_id, _ = await _person(db, tenant_id, kind="company_driver")  # whoever drove does not matter
        truck = await _truck(db, tenant_id, ownership_type="owner_operator", owner_person_id=owner_id)
        txn, result = await _charge(db, tenant_id, truck.id, "FUEL", on=TODAY + timedelta(days=1), person_id=driver_id)
        assert (result.financial_responsibility, result.responsible_payee_id) == ("OWNER_OPERATOR_DEDUCTION", payee_id)
        assert txn.owner_operator_payee_id == payee_id
        batch = await db.get(FuelSourceBatch, txn.source_batch_id)
        await db.refresh(batch)
        assert batch.source_type == "MANUAL_ENTRY"


@pytest.mark.asyncio
async def test_owner_without_a_payee_goes_to_review():
    async with _demo() as (db, tenant_id):
        owner_id, _ = await _person(db, tenant_id, payee=False)
        truck = await _truck(db, tenant_id, ownership_type="owner_operator", owner_person_id=owner_id)
        _, result = await _charge(db, tenant_id, truck.id, "FUEL", on=TODAY + timedelta(days=1))
        assert (result.financial_responsibility, result.reason) == ("REVIEW_REQUIRED", "MISSING_PAYEE")


@pytest.mark.asyncio
async def test_truck_sold_mid_period_charges_the_owner_of_that_day():
    async with _demo() as (db, tenant_id):
        first_id, first_payee = await _person(db, tenant_id)
        second_id, second_payee = await _person(db, tenant_id)
        truck = await _truck(db, tenant_id, ownership_type="owner_operator", owner_person_id=first_id)
        await db.execute(update(TruckOwnershipHistory).where(TruckOwnershipHistory.truck_id == truck.id)
                         .values(effective_from=datetime.now(timezone.utc) - timedelta(days=30)))
        await db.commit()
        await trucks_service.update_truck(db, tenant_id, truck.id, TruckUpdate(owner_person_id=second_id))
        rows = (await db.scalars(select(TruckOwnershipHistory).where(TruckOwnershipHistory.truck_id == truck.id)
                                 .order_by(TruckOwnershipHistory.id))).all()
        assert [r.owner_person_id for r in rows] == [first_id, second_id] and rows[1].effective_to is None
        _, before = await _charge(db, tenant_id, truck.id, "FUEL", on=TODAY - timedelta(days=10))
        _, after = await _charge(db, tenant_id, truck.id, "FUEL", on=TODAY + timedelta(days=1))
        assert (before.responsible_payee_id, after.responsible_payee_id) == (first_payee, second_payee)


@pytest.mark.asyncio
async def test_employee_cash_advance_uses_the_payee_id_not_the_person_id():
    async with _demo() as (db, tenant_id):
        employee_id, payee_id = await _person(db, tenant_id, kind="company_driver")
        broke_id, _ = await _person(db, tenant_id, kind="company_driver", payee=False)
        truck = await _truck(db, tenant_id, ownership_type="company")
        txn, result = await _charge(db, tenant_id, truck.id, "CASH_ADVANCE", on=TODAY + timedelta(days=1),
                                    person_id=employee_id)
        assert (result.financial_responsibility, result.responsible_payee_id) == ("PERSON_DEDUCTION", payee_id)
        assert payee_id != employee_id and txn.financial_responsibility == "PERSON_DEDUCTION"
        _, missing = await _charge(db, tenant_id, truck.id, "CASH_ADVANCE", on=TODAY + timedelta(days=1),
                                   person_id=broke_id)
        assert (missing.financial_responsibility, missing.reason) == ("REVIEW_REQUIRED", "MISSING_PAYEE")
