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
from app.models.tenant import AuditEvent
from app.routers import application_onboarding as onboarding
from app.schemas.person_compensation_setup import PersonCompensationSetupWrite
from app.services import person_application_setup as setup
from app.services.audit_events import write_audit_event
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
                action="created", source="api", context_json={"marker": marker}, best_effort=False,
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
    body = PersonCompensationSetupWrite(gross_calc_type="PERCENT_REVENUE", percent_rate="0.75")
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
        assert rows[0].context_json == {"fields_saved": ["gross_calc_type", "percent_rate"]}
        assert "0.75" not in str((rows[0].context_json, rows[0].changed_fields))
    finally:
        await engine.dispose()
