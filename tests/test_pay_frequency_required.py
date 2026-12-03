"""AGY P1-06: pay frequency is always chosen by a person. Demo; writes are rolled back (see item 4's test)."""
from __future__ import annotations

import httpx
import pytest
from fastapi import HTTPException
from sqlalchemy import func, select

from app.core.database import engine as platform_engine
from app.deps.auth import get_current_user
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.main import app
from app.models.payee import CompensationProfile, Payee
from app.models.person import Person
from app.routers import application_onboarding as onboarding
from app.schemas.person_compensation_setup import PersonCompensationSetupWrite
from app.services import person_application_setup as setup
from tests.test_application_compensation_after_approval import _submitted_application

NO_FREQUENCY = {"gross_calc_type": "PERCENT_REVENUE", "percent_rate": "0.75"}


async def _counts(db):
    return [await db.scalar(select(func.count()).select_from(m)) for m in (Person, Payee, CompensationProfile)]


@pytest.mark.asyncio
async def test_save_without_frequency_is_422_and_writes_nothing(monkeypatch):
    async with _submitted_application(monkeypatch) as (db, application, kw):
        before = await _counts(db), dict(application.intake_payload)
        # Signed-in admin and the rolled-back session stand in; the request body is validated by the real route.
        monkeypatch.setattr(app, "dependency_overrides", {
            get_current_user: lambda: kw["current_user"],
            require_tenant: lambda: kw["tenant_id"],
            get_tenant_db: lambda: db,
        })
        monkeypatch.setattr("app.middleware.tenant_context.TenantContextMiddleware.dispatch",
                            lambda self, request, call_next: call_next(request))
        app.middleware_stack = None
        platform_engine.sync_engine.dispose(close=False)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.put(
                f"/api/v1/application-onboarding/applications/{application.id}/compensation-setup", json=NO_FREQUENCY)
        await platform_engine.dispose()
        app.middleware_stack = None
        assert response.status_code == 422, response.text[:300]
        assert "settlement_frequency" in response.text
        await db.refresh(application)
        assert (await _counts(db), dict(application.intake_payload)) == before


@pytest.mark.asyncio
async def test_weekly_is_saved_as_weekly(monkeypatch):
    async with _submitted_application(monkeypatch) as (db, application, kw):
        body = PersonCompensationSetupWrite(**NO_FREQUENCY, settlement_frequency="WEEKLY")
        await onboarding.put_application_compensation_setup(application.id, body, **kw)
        await onboarding.approve_person_application(int(application.id), tenant_slug="demo", **kw)
        await db.refresh(application)
        saved = await db.scalar(
            select(CompensationProfile.settlement_frequency)
            .join(Payee, Payee.id == CompensationProfile.payee_id)
            .where(Payee.person_id == application.person_id))
        assert saved.value == "WEEKLY"


@pytest.mark.asyncio
async def test_final_approval_without_frequency_is_refused_and_writes_nothing(monkeypatch):
    async with _submitted_application(monkeypatch) as (db, application, kw):
        # A setup saved before the rule: no frequency in the application JSON.
        setup.write_setup_json(application, setup.SETUP_COMPENSATION_KEY, NO_FREQUENCY)
        await db.commit()
        before = await _counts(db)
        with pytest.raises(HTTPException) as refused:
            await onboarding.approve_person_application(int(application.id), tenant_slug="demo", **kw)
        assert refused.value.status_code == 409
        assert await _counts(db) == before
        await db.refresh(application)
        assert (application.status, application.person_id) == ("SUBMITTED", None)
