"""AGY P1-04: an approved application's compensation cannot be edited. Demo; each test runs inside one outer
transaction that is rolled back, so nothing stays (the app has no delete for applications or people).
The Employee ID mint is stubbed because a sequence value would not roll back."""
from __future__ import annotations

import os
import uuid
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

import app.main  # noqa: F401  (registers every model)
from app.core.db_url import to_async_pg_url
from app.models.payee import CompensationProfile, Payee
from app.models.person_application import PersonApplication
from app.models.tenant_auth import TenantUser
from app.routers import application_onboarding as onboarding
from app.schemas.person_compensation_setup import PersonCompensationSetupWrite
from app.services import person_application_setup as setup

PAY = PersonCompensationSetupWrite(gross_calc_type="PERCENT_REVENUE", percent_rate="0.75", settlement_frequency="WEEKLY")
NEW_PAY = PersonCompensationSetupWrite(gross_calc_type="PERCENT_REVENUE", percent_rate="0.50", settlement_frequency="WEEKLY")


@asynccontextmanager
async def _submitted_application(monkeypatch):
    monkeypatch.setattr(onboarding, "get_person_setup_ui_mode", AsyncMock(return_value="combined"))
    monkeypatch.setattr(onboarding, "assign_employee_number_on_first_approve", AsyncMock())
    actor = int(os.environ["TRUCKERP_TEST_ACTOR_MEMBER_ID"])
    engine = create_async_engine(to_async_pg_url(os.environ["TENANT_DATABASE_URL"]))
    try:
        async with engine.connect() as conn:
            outer = await conn.begin()
            try:
                async with AsyncSession(bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint") as db:
                    tenant_id = await db.scalar(select(TenantUser.tenant_id).where(TenantUser.id == actor))
                    suffix = uuid.uuid4().hex[:8]
                    application = PersonApplication(
                        tenant_id=tenant_id, status="SUBMITTED", application_type="OFFICE",
                        requested_role_code="DISPATCHER",
                        intake_payload={
                            "first_name": "TEST-Comp", "last_name": suffix, "email": f"test-comp-{suffix}@example.com",
                            "emergency_contact_name": "TEST-Contact", "emergency_contact_phone": "+15555550100",
                            setup.SETUP_EMPLOYMENT_KEY: {"employment_relationship_type": "company_driver"},
                        },
                    )
                    db.add(application)
                    await db.commit()
                    kw = dict(
                        tenant_id=tenant_id, db=db, platform_db=AsyncMock(),
                        current_user=SimpleNamespace(role="TENANT_ADMIN", member_id=actor),
                    )
                    yield db, application, kw
            finally:
                await outer.rollback()
    finally:
        await engine.dispose()


async def _pay_rows(db, person_id: int):
    payees = (await db.execute(
        select(Payee.id, Payee.updated_at).where(Payee.person_id == person_id).order_by(Payee.id))).all()
    profiles = (await db.execute(
        select(CompensationProfile.__table__)
        .where(CompensationProfile.payee_id.in_([p.id for p in payees]))
        .order_by(CompensationProfile.id))).all()
    return payees, profiles


@pytest.mark.asyncio
async def test_submitted_application_still_saves(monkeypatch):
    async with _submitted_application(monkeypatch) as (db, application, kw):
        out = await onboarding.put_application_compensation_setup(application.id, PAY, **kw)
        assert str(out.percent_rate) == "0.75"
        await db.refresh(application)
        assert application.person_id is None
        assert application.intake_payload[setup.SETUP_COMPENSATION_KEY]["gross_calc_type"] == "PERCENT_REVENUE"


@pytest.mark.asyncio
async def test_approved_application_is_refused_and_pay_does_not_change(monkeypatch):
    async with _submitted_application(monkeypatch) as (db, application, kw):
        await onboarding.put_application_compensation_setup(application.id, PAY, **kw)
        await onboarding.approve_person_application(int(application.id), tenant_slug="demo", **kw)
        await db.refresh(application)
        assert application.status == "APPROVED"
        before = await _pay_rows(db, int(application.person_id))
        assert before[0] and before[1]
        with pytest.raises(HTTPException) as refused:
            await onboarding.put_application_compensation_setup(application.id, NEW_PAY, **kw)
        assert refused.value.status_code == 409
        assert await _pay_rows(db, int(application.person_id)) == before
