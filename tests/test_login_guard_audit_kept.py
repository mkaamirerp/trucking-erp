"""Item 13: the login guard's refusal stays in the audit trail after the request ends. Demo, rolled back."""
from __future__ import annotations

import os
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

import app.main  # noqa: F401 - registers every model
from app.core.db_url import to_async_pg_url
from app.models.person import Person
from app.models.tenant_audit_event import AuditEvent
from app.models.tenant_auth import TenantUser
from app.services.workspace_login_guard import assert_last_signing_admin_guard_tenant


@pytest.mark.asyncio
async def test_refused_change_to_the_last_admin_is_still_audited_after_the_request():
    engine = create_async_engine(to_async_pg_url(os.environ["TENANT_DATABASE_URL"]))
    try:
        async with engine.connect() as conn:
            outer = await conn.begin()

            def session():
                return AsyncSession(bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint")

            try:
                async with session() as db:
                    tenant_id = await db.scalar(select(TenantUser.tenant_id).where(
                        TenantUser.id == int(os.environ["TRUCKERP_TEST_ACTOR_MEMBER_ID"])))
                    person = Person(tenant_id=tenant_id, first_name="TEST-Guard", last_name=uuid.uuid4().hex[:8])
                    db.add(person)
                    await db.flush()
                    only = TenantUser(tenant_id=tenant_id, email_norm=f"test-guard-{uuid.uuid4().hex[:8]}@example.com",
                                      status="ACTIVE", workspace_status="active", workspace_role="TENANT_ADMIN",
                                      person_id=person.id)
                    db.add(only)
                    await db.flush()
                    # make it the only admin for the length of this rolled-back transaction
                    await db.execute(update(TenantUser).where(TenantUser.tenant_id == tenant_id, TenantUser.id != only.id)
                                     .values(workspace_status="suspended"))
                    await db.commit()
                refused = select(func.count()).select_from(AuditEvent).where(
                    AuditEvent.action == "workspace_login_guard_blocked", AuditEvent.entity_id == str(person.id))

                async with session() as request_db:  # closed without a commit, as after a refused request
                    with pytest.raises(HTTPException) as exc:
                        await assert_last_signing_admin_guard_tenant(
                            request_db, tenant_id=tenant_id, target_tenant_user_id=only.id, action="suspend",
                            person_id=person.id)
                    assert exc.value.status_code == 400

                async with session() as db:
                    assert await db.scalar(refused) == 1
            finally:
                await outer.rollback()
    finally:
        await engine.dispose()
