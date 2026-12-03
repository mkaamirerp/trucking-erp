"""Item 12: the customer rate is entered by a person; required on create, never cleared. Demo, rolled back."""
from __future__ import annotations

import os
import uuid
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.db_url import to_async_pg_url
import app.main  # noqa: F401 - registers every model
from app.models.load import Load
from app.models.tenant_auth import TenantUser
from app.schemas.load import LoadCreate, LoadUpdate
from app.schemas.load_document_parse import LoadParseExtractedFields
from app.services import loads as loads_service
from app.services.load_workspace_draft_mapper import draft_json_to_load_create


def _refused(exc: HTTPException, message: str) -> None:
    assert exc.status_code == 422
    assert (exc.detail[0]["loc"], exc.detail[0]["msg"]) == (["body", "customer_rate"], message)


def test_parse_and_draft_mapping_never_fill_the_customer_rate():
    assert LoadParseExtractedFields(rate="1500", customer_rate="1500").customer_rate is None
    assert draft_json_to_load_create({"rate": "1500", "customerRate": ""}).customer_rate is None


@pytest.mark.asyncio
async def test_required_on_create_changeable_never_cleared():
    engine = create_async_engine(to_async_pg_url(os.environ["TENANT_DATABASE_URL"]))
    try:
        async with engine.connect() as conn:
            outer = await conn.begin()
            try:
                async with AsyncSession(bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint") as db:
                    tenant_id = await db.scalar(select(TenantUser.tenant_id).where(
                        TenantUser.id == int(os.environ["TRUCKERP_TEST_ACTOR_MEMBER_ID"])))
                    ref = f"TEST-RATE-{uuid.uuid4().hex[:8]}"

                    with pytest.raises(HTTPException) as missing:
                        await loads_service.create_load(db, tenant_id, LoadCreate(rate=1500, broker_load_reference=ref))
                    _refused(missing.value, "Customer rate is required")
                    with pytest.raises(HTTPException) as zero:
                        await loads_service.create_load(
                            db, tenant_id, LoadCreate(rate=1500, customer_rate=0, broker_load_reference=ref))
                    _refused(zero.value, "Customer rate must be greater than 0")
                    assert await db.scalar(select(Load.id).where(Load.broker_load_reference == ref)) is None

                    load = await loads_service.create_load(
                        db, tenant_id, LoadCreate(rate=1500, customer_rate=1200, broker_load_reference=ref))
                    load_id = int(load.id)
                    assert (load.rate, load.customer_rate) == (Decimal("1500.00"), Decimal("1200.00"))

                    load = await loads_service.update_load(db, tenant_id, load_id, LoadUpdate(
                        customer_rate=1300, expected_concurrency_version=load.concurrency_version))
                    assert load.customer_rate == Decimal("1300.00")
                    version = load.concurrency_version

                    for cleared in (None, ""):
                        with pytest.raises(HTTPException) as refused:
                            await loads_service.update_load(db, tenant_id, load_id, LoadUpdate(
                                customer_rate=cleared, expected_concurrency_version=version))
                        _refused(refused.value, "customer rate cannot be cleared")
                        await db.rollback()
                    with pytest.raises(HTTPException) as zero:
                        await loads_service.update_load(db, tenant_id, load_id, LoadUpdate(
                            customer_rate=0, expected_concurrency_version=version))
                    _refused(zero.value, "Customer rate must be greater than 0")
                    await db.rollback()

                    # a load that never had one (Load Inbox path): saving without it says "required"
                    await db.execute(update(Load).where(Load.id == load_id).values(customer_rate=None))
                    await db.commit()
                    with pytest.raises(HTTPException) as never_set:
                        await loads_service.update_load(db, tenant_id, load_id, LoadUpdate(
                            customer_rate=None, expected_concurrency_version=version))
                    _refused(never_set.value, "Customer rate is required")
                    await db.rollback()
                    await db.execute(update(Load).where(Load.id == load_id).values(customer_rate=Decimal("1300")))
                    await db.commit()
                    row = (await db.execute(select(Load.customer_rate, Load.concurrency_version)
                                            .where(Load.id == load_id))).one()
                    assert tuple(row) == (Decimal("1300.00"), version)
            finally:
                await outer.rollback()
    finally:
        await engine.dispose()
