"""One audit trail (AGY P1-10): audit_events is append-only; hiring/pay writes are audited. Runs on demo.

The rows these tests add to audit_events stay there (append-only).
"""
from __future__ import annotations

import os
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import delete, select, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.db_url import to_async_pg_url
from app.models.person import Person
from app.models.person_application import PersonApplication
from app.models.tenant import AuditEvent
from app.routers import application_onboarding as onboarding
from app.schemas.person_employment_setup import OoFuelPricingChoice
from app.schemas.person_compensation_setup import PersonCompensationSetupOut, PersonCompensationSetupWrite
from app.services import person_application_setup as setup
from app.services.audit_events import write_audit_event
from app.services.person_compensation_setup import compensation_setup_audit_diff, fuel_option_audit_value
from tests.support.demo_company import demo_company_id


def _sessions():
    engine = create_async_engine(to_async_pg_url(os.environ["TENANT_DATABASE_URL"]))
    return engine, async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


@pytest.mark.asyncio
async def test_database_refuses_update_and_delete_on_audit_events():
    engine, Session = _sessions()
    tenant_id = await demo_company_id(Session)
    marker = f"TEST-AUDIT-{uuid.uuid4().hex[:8]}"
    where = (AuditEvent.tenant_id == tenant_id, AuditEvent.entity_id == marker)
    try:
        async with Session() as db:
            await write_audit_event(
                db, tenant_id=tenant_id, module="test", entity_type="test", entity_id=marker,
                action="created", source="api", entity_label=marker, context_json={"marker": marker}, best_effort=False,
            )
            await db.commit()
        for statement in (update(AuditEvent).where(*where).values(action="changed"), delete(AuditEvent).where(*where)):
            async with Session() as db:
                with pytest.raises(DBAPIError, match="append-only"):
                    await db.execute(statement)
        async with Session() as db:
            assert list(await db.scalars(select(AuditEvent.action).where(*where))) == ["created"]
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_compensation_setup_save_writes_one_audit_row_without_amounts(monkeypatch: pytest.MonkeyPatch):
    """The application is a stub (no Person, nothing else written); the audit row is real."""
    engine, Session = _sessions()
    tenant_id = await demo_company_id(Session)
    app_id = 900_000_000 + uuid.uuid4().int % 90_000_000  # no real application has this id
    app = SimpleNamespace(
        id=app_id, tenant_id=tenant_id, person_id=None, status="SUBMITTED",
        intake_payload={setup.SETUP_EMPLOYMENT_KEY: {"employment_relationship_type": "company_driver"}},
    )
    monkeypatch.setattr(onboarding, "_get_person_application_admin_or_404", AsyncMock(return_value=app))
    monkeypatch.setattr(onboarding, "_require_setup_cards_mode", AsyncMock())
    monkeypatch.setattr(onboarding, "ensure_processing_lane_if_submitted_admin_engaged", lambda a: None)
    admin = SimpleNamespace(role="TENANT_ADMIN", member_id=int(os.environ["TRUCKERP_TEST_ACTOR_MEMBER_ID"]))
    marker = f"TEST-AUDIT-{uuid.uuid4().hex[:8]}"
    real_write = onboarding.write_audit_event

    async def marked_write(db, **kwargs):  # the row stays on demo, so it must say it is a test row
        return await real_write(db, **{**kwargs, "entity_label": marker})

    monkeypatch.setattr(onboarding, "write_audit_event", marked_write)
    body = PersonCompensationSetupWrite(gross_calc_type="PERCENT_REVENUE", percent_rate="0.75", settlement_frequency="WEEKLY")
    try:
        async with Session() as db:
            await onboarding.put_application_compensation_setup(
                app_id, body, tenant_id=tenant_id, current_user=admin, db=db, platform_db=AsyncMock()
            )
        async with Session() as db:
            rows = list(
                await db.scalars(
                    select(AuditEvent).where(
                        AuditEvent.tenant_id == tenant_id,
                        AuditEvent.entity_type == "person_application",
                        AuditEvent.entity_id == str(app_id),
                    )
                )
            )
        assert [r.action for r in rows] == ["compensation_setup_saved"]
        assert rows[0].visibility == "finance_sensitive"
        assert rows[0].entity_label == marker
        assert rows[0].context_json == {"fields_saved": ["gross_calc_type", "percent_rate", "settlement_frequency"]}
        assert "0.75" not in str((rows[0].context_json, rows[0].changed_fields))
    finally:
        await engine.dispose()


def test_compensation_correction_diff_stores_no_pay_amounts():
    before = PersonCompensationSetupOut(percent_rate="0.70", salary_amount="1000.00", settlement_frequency="WEEKLY")
    after = PersonCompensationSetupOut(percent_rate="0.75", salary_amount="2000.00", settlement_frequency="BIWEEKLY")
    changed = compensation_setup_audit_diff(before, after)
    hidden = {"before": "not recorded", "after": "not recorded"}
    assert changed["percent_rate"] == hidden and changed["salary_amount"] == hidden
    assert changed["settlement_frequency"] == {"before": "WEEKLY", "after": "BIWEEKLY"}


def test_fuel_option_audit_stores_no_discount_values():
    out = fuel_option_audit_value(OoFuelPricingChoice(pricing_mode="FIXED_DISCOUNT", fixed_discount_per_unit="0.05"))
    assert out == {
        "pricing_mode": "FIXED_DISCOUNT",
        "fixed_discount_per_unit": "not recorded",
        "percent_of_provider_discount": None,
    }
    assert fuel_option_audit_value(None) is None


@pytest.mark.asyncio
async def test_final_approval_writes_approved_and_compensation_applied_rows(monkeypatch: pytest.MonkeyPatch):
    """A real Combined approval inside an outer transaction that is rolled back: nothing stays on demo.

    The Employee ID mint is stubbed because a sequence value would not roll back.
    """
    engine, Session = _sessions()
    tenant_id = await demo_company_id(Session)
    suffix = uuid.uuid4().hex[:8]
    monkeypatch.setattr(onboarding, "get_person_setup_ui_mode", AsyncMock(return_value="combined"))
    monkeypatch.setattr(onboarding, "assign_employee_number_on_first_approve", AsyncMock())
    admin = SimpleNamespace(role="TENANT_ADMIN", member_id=int(os.environ["TRUCKERP_TEST_ACTOR_MEMBER_ID"]))
    try:
        async with engine.connect() as conn:
            outer = await conn.begin()
            try:
                async with AsyncSession(
                    bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
                ) as db:
                    app = PersonApplication(
                        tenant_id=tenant_id,
                        status="SUBMITTED",
                        application_type="OFFICE",
                        requested_role_code="DISPATCHER",
                        intake_payload={
                            "first_name": "TEST-Audit",
                            "last_name": suffix,
                            "email": f"test-audit-{suffix}@example.com",
                            setup.SETUP_EMPLOYMENT_KEY: {"employment_relationship_type": "company_driver"},
                            setup.SETUP_COMPENSATION_KEY: {
                                "gross_calc_type": "PERCENT_REVENUE", "percent_rate": "0.75", "settlement_frequency": "WEEKLY",
                            },
                        },
                    )
                    db.add(app)
                    await db.commit()
                    await onboarding.approve_person_application(
                        int(app.id), tenant_id=tenant_id, tenant_slug="demo", current_user=admin,
                        db=db, platform_db=AsyncMock(),
                    )
                    rows = {
                        (r.action, r.entity_type, r.entity_id): r
                        for r in await db.scalars(
                            select(AuditEvent).where(
                                AuditEvent.tenant_id == tenant_id,
                                AuditEvent.action.in_(("application_approved", "compensation_applied_on_approval")),
                            )
                        )
                    }
                    person_id = int(app.person_id)
                    assert ("application_approved", "person_application", str(app.id)) in rows
                    applied = rows[("compensation_applied_on_approval", "person", str(person_id))]
                    assert applied.visibility == "finance_sensitive"
                    assert "0.75" not in str(applied.context_json)
            finally:
                await outer.rollback()
        async with Session() as db:
            assert await db.scalar(
                select(Person.id).where(Person.tenant_id == tenant_id, Person.last_name == suffix)
            ) is None
    finally:
        await engine.dispose()
