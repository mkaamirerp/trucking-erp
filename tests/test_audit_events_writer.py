from __future__ import annotations

import os
import uuid
from contextlib import asynccontextmanager
from datetime import date

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.db_url import to_async_pg_url
from app.models.tenant import AuditEvent
from app.models.terminal import Terminal
from app.services.audit_events import write_audit_event
from app.utils.audit_redaction import (
    classify_visibility,
    redact_changed_fields,
    redact_snapshot,
    sanitize_jsonb_payload,
)
from tests.support.demo_company import demo_company_id


class FakeAsyncSession:
    def __init__(self, *, fail_add: bool = False):
        self.fail_add = fail_add
        self.added = []
        self.flushed = False

    def add(self, row):
        if self.fail_add:
            raise RuntimeError("db add failed")
        self.added.append(row)

    async def flush(self):
        self.flushed = True

    @asynccontextmanager
    async def begin_nested(self):
        yield


def test_redact_changed_fields_redacts_sensitive_keys():
    redacted, keys = redact_changed_fields(
        {
            "email": {"before": "a@x.com", "after": "b@x.com"},
            "ssn": {"before": "111-11-1111", "after": "222-22-2222"},
            "api_token": "abc",
        }
    )
    assert "ssn" in keys
    assert "api_token" in keys
    assert redacted["ssn"]["redacted"] is True
    assert redacted["api_token"]["redacted"] is True
    assert redacted["email"]["before"] == "a@x.com"
    assert redacted["email"]["after"] == "b@x.com"


def test_redact_snapshot_redacts_top_level_sensitive_keys():
    redacted, keys = redact_snapshot({"name": "X", "password": "pw", "token": "t"})
    assert redacted["name"] == "X"
    assert redacted["password"] is None
    assert redacted["token"] is None
    assert keys == {"password", "token"}


def test_visibility_upgrades_to_sensitive_when_redaction_occurs():
    assert classify_visibility(base_visibility="normal", redacted_fields={"ssn"}) == "sensitive"
    assert classify_visibility(base_visibility="admin_sensitive", redacted_fields={"ssn"}) == "admin_sensitive"


def test_sanitize_jsonb_payload_serializes_dates_in_nested_stop_audit():
    appt = date(2026, 10, 23)
    out = sanitize_jsonb_payload(
        {
            "load_id": 661,
            "stop_change_summary": {
                "added": [{"after": {"appointment_date": appt, "city": "Dallas"}}],
            },
        }
    )
    assert out["stop_change_summary"]["added"][0]["after"]["appointment_date"] == "2026-10-23"


@pytest.mark.asyncio
async def test_write_audit_event_serializes_date_in_context_json():
    db = FakeAsyncSession()
    appt = date(2026, 1, 15)
    row = await write_audit_event(
        db,
        tenant_id=53,
        module="loads",
        entity_type="load",
        entity_id="661",
        action="load_stops_changed",
        source="ui",
        changed_fields={"stops": {"added": [{"after": {"appointment_date": appt}}]}},
        context_json={
            "load_id": 661,
            "tenant_id": 53,
            "stop_change_summary": {"added": [{"after": {"appointment_date": appt}}]},
        },
        best_effort=False,
    )
    assert row is not None
    assert row.context_json["stop_change_summary"]["added"][0]["after"]["appointment_date"] == "2026-01-15"
    assert row.changed_fields["stops"]["after"]["added"][0]["after"]["appointment_date"] == "2026-01-15"


@pytest.mark.asyncio
async def test_write_audit_event_defaults_actor_type_and_correlation():
    db = FakeAsyncSession()
    row = await write_audit_event(
        db,
        tenant_id=1,
        module="people",
        entity_type="person",
        entity_id=123,
        entity_label="Jane Driver",
        action="people_core_patch",
        source="api",
        actor_user_id=7,
        request_id="req-1",
        changed_fields={"email": {"before": "a@x.com", "after": "b@x.com"}},
        best_effort=False,
    )
    assert row is not None
    assert row.actor_type == "user"
    assert row.request_id == "req-1"
    assert row.correlation_id == "req-1"
    assert row.entity_id == "123"
    assert row.entity_label == "Jane Driver"
    assert db.flushed is True


@pytest.mark.asyncio
async def test_write_audit_event_allows_changed_fields_and_snapshots_together():
    db = FakeAsyncSession()
    row = await write_audit_event(
        db,
        tenant_id=1,
        module="loads",
        entity_type="load",
        entity_id="55",
        action="load_updated",
        source="ui",
        changed_fields={"status": {"before": "draft", "after": "assigned"}},
        snapshot_after={"status": "assigned", "token": "should_redact"},
        best_effort=False,
    )
    assert row is not None
    assert row.changed_fields["status"]["after"] == "assigned"
    assert row.snapshot_after["token"] is None


@pytest.mark.asyncio
async def test_write_audit_event_rejects_missing_payload_when_strict():
    db = FakeAsyncSession()
    with pytest.raises(ValueError):
        await write_audit_event(
            db,
            tenant_id=1,
            module="people",
            entity_type="person",
            entity_id="1",
            action="updated",
            source="api",
            best_effort=False,
        )


@pytest.mark.asyncio
async def test_write_audit_event_best_effort_swallows_db_failure():
    db = FakeAsyncSession(fail_add=True)
    row = await write_audit_event(
        db,
        tenant_id=1,
        module="people",
        entity_type="person",
        entity_id="1",
        action="updated",
        source="api",
        changed_fields={"token": {"before": "a", "after": "b"}},
        best_effort=True,
    )
    assert row is None


@pytest.mark.asyncio
async def test_write_audit_event_strict_raises_db_failure():
    db = FakeAsyncSession(fail_add=True)
    with pytest.raises(RuntimeError):
        await write_audit_event(
            db,
            tenant_id=1,
            module="people",
            entity_type="person",
            entity_id="1",
            action="updated",
            source="api",
            changed_fields={"email": {"before": "a", "after": "b"}},
            best_effort=False,
        )



async def _audit_failure_at_database(*, best_effort: bool) -> None:
    """Business change, then an audit insert Postgres rejects (NUL byte in a text column), then commit."""
    engine = create_async_engine(to_async_pg_url(os.environ["TENANT_DATABASE_URL"]))
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    marker = f"TEST-AUDIT-{uuid.uuid4().hex[:8]}"
    tenant_id = await demo_company_id(Session)
    try:
        async with Session() as db:
            terminal = Terminal(tenant_id=tenant_id, name=marker)
            db.add(terminal)
            await db.flush()
            kwargs = dict(
                tenant_id=tenant_id,
                module="test",
                entity_type="terminal",
                entity_id=marker,
                action="created",
                source="api",
                changed_fields={"name": {"before": None, "after": marker}},
                reason_note="bad\x00byte",
                best_effort=best_effort,
            )
            if best_effort:
                assert await write_audit_event(db, **kwargs) is None
            else:
                with pytest.raises(DBAPIError):
                    await write_audit_event(db, **kwargs)
            await db.commit()

        async with Session() as db:
            saved = await db.scalar(
                select(func.count()).select_from(Terminal).where(Terminal.tenant_id == tenant_id, Terminal.name == marker)
            )
            audited = await db.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(AuditEvent.tenant_id == tenant_id, AuditEvent.entity_id == marker)
            )
            assert saved == 1
            assert audited == 0
    finally:
        async with Session() as db:
            await db.execute(delete(Terminal).where(Terminal.tenant_id == tenant_id, Terminal.name == marker))
            await db.commit()
        await engine.dispose()


@pytest.mark.asyncio
async def test_best_effort_audit_failure_keeps_business_change():
    await _audit_failure_at_database(best_effort=True)


@pytest.mark.asyncio
async def test_strict_audit_failure_raises_and_leaves_session_usable():
    await _audit_failure_at_database(best_effort=False)


@pytest.mark.asyncio
async def test_best_effort_does_not_swallow_callers_pending_error():
    engine = create_async_engine(to_async_pg_url(os.environ["TENANT_DATABASE_URL"]))
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    marker = f"TEST-AUDIT-{uuid.uuid4().hex[:8]}"
    tenant_id = await demo_company_id(Session)
    try:
        async with Session() as db:
            db.add(Terminal(tenant_id=tenant_id, name=None))  # pending; Postgres rejects the NULL name
            with pytest.raises(IntegrityError, match="terminals"):
                await write_audit_event(
                    db,
                    tenant_id=tenant_id,
                    module="test",
                    entity_type="terminal",
                    entity_id=marker,
                    action="created",
                    source="api",
                    context_json={"marker": marker},
                    best_effort=True,
                )

        async with Session() as db:
            audited = await db.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(AuditEvent.tenant_id == tenant_id, AuditEvent.entity_id == marker)
            )
            assert audited == 0
    finally:
        await engine.dispose()
