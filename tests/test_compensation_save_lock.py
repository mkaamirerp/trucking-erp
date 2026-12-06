"""Item 16: a compensation save and an approval of one application run one after the other. Commits real rows, so
throwaway only: tools/run_tests.sh --throwaway."""
from __future__ import annotations

import asyncio
import os
import uuid
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.db_url import to_async_pg_url
from app.models.person_application import PersonApplication
from app.routers import application_onboarding as onboarding
from app.schemas.person_compensation_setup import PersonCompensationSetupWrite
from app.services import hiring_terms
from app.services import person_application_setup as setup

pytestmark = pytest.mark.skipif(
    os.environ.get("TRUCKERP_TEST_ISOLATED") != "1", reason="needs the disposable database (tools/run_tests.sh --throwaway)"
)

TENANT = 1
# The approved hiring design: the compensation step is saved after the application is approved, with currency, hire and
# start dates and the pay frequency (Onboarding MASTER section 1.0). A non-driver role is paid hourly or by salary.
TERMS = hiring_terms.HiringTerms(
    method="salary", salary=Decimal("72000.00"), currency="CAD", frequency="BIWEEKLY",
    hire_date=date.today(), start_date=date.today() + timedelta(days=14))
LATE_PAY = {"gross_calc_type": "SALARY", "salary_amount": "90000.00", "currency": "CAD", "settlement_frequency": "BIWEEKLY"}


@pytest.mark.asyncio
async def test_compensation_save_waits_for_the_approval_then_is_refused(monkeypatch):
    engine = create_async_engine(to_async_pg_url(os.environ["TENANT_DATABASE_URL"]))
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    monkeypatch.setattr(onboarding, "get_person_setup_ui_mode", AsyncMock(return_value="combined"))
    locked, release = asyncio.Event(), asyncio.Event()
    real_ensure = onboarding._ensure_person_entities_for_application

    async def pause_while_locked(*args, **kwargs):  # approval holds the row lock here
        locked.set()
        await release.wait()
        return await real_ensure(*args, **kwargs)

    monkeypatch.setattr(onboarding, "_ensure_person_entities_for_application", pause_while_locked)
    suffix = uuid.uuid4().hex[:8]
    try:
        async with Session() as db:
            application = PersonApplication(
                tenant_id=TENANT, status="SUBMITTED", application_type="OFFICE", requested_role_code="DISPATCHER",
                intake_review_audit=[{"event": hiring_terms.EVENT_RECOMMENDED}, {"event": hiring_terms.EVENT_APPLICATION_APPROVED}],
                intake_payload={
                    "first_name": "TEST-Lock", "last_name": suffix, "email": f"test-lock-{suffix}@example.com",
                })
            hiring_terms.save_terms(application, TERMS, date.today())
            db.add(application)
            await db.commit()
        admin = SimpleNamespace(role="TENANT_ADMIN", member_id=1)
        async with Session() as first, Session() as second:
            approval = asyncio.create_task(onboarding.approve_person_application(
                application.id, tenant_id=TENANT, tenant_slug="pytest", current_user=admin, db=first,
                platform_db=AsyncMock()))
            await asyncio.wait_for(locked.wait(), 10)
            save = asyncio.create_task(onboarding.put_application_compensation_setup(
                application.id, PersonCompensationSetupWrite(**LATE_PAY), tenant_id=TENANT, current_user=admin,
                db=second, platform_db=AsyncMock()))
            done, _ = await asyncio.wait({save}, timeout=1.0)
            assert not done, "the save did not wait for the approval"
            release.set()
            await asyncio.wait_for(approval, 20)
            with pytest.raises(HTTPException) as refused:
                await asyncio.wait_for(save, 20)
            assert refused.value.status_code == 409
        async with Session() as db:
            saved = await db.get(PersonApplication, application.id)
            assert saved.status == "APPROVED"
            assert saved.intake_payload[setup.SETUP_COMPENSATION_KEY]["salary_amount"] == "72000.00"
    finally:
        release.set()
        await engine.dispose()
