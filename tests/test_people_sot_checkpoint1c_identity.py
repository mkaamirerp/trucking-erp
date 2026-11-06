"""People SoT Checkpoint 1C — reconcile identity links on auth paths."""

from __future__ import annotations

import os
import uuid

import pytest

from app.services.people_workspace import reconcile_workspace_identity_links_for_auth

REQUIRES_DB = not os.environ.get("DATABASE_URL")


def _tenant_async_url() -> str | None:
    from app.core.db_url import to_async_pg_url

    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    if not raw:
        return None
    return to_async_pg_url(raw)


REQUIRES_TENANT_DB = _tenant_async_url() is None


@pytest.fixture
async def tenant_session():
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    url = _tenant_async_url()
    if not url:
        pytest.skip("TENANT_DATABASE_URL or ALEMBIC_TENANT_DATABASE_URL required")
    engine = create_async_engine(url, pool_pre_ping=True)
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    try:
        async with Session() as session:
            yield session
    finally:
        await engine.dispose()


@pytest.fixture
async def demo_tenant_id():
    from tests.support.tenant_test_ids import platform_tenant_id_for_slug

    return await platform_tenant_id_for_slug()


@pytest.mark.asyncio
@pytest.mark.skipif(REQUIRES_DB, reason="DATABASE_URL required")
@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="tenant DB URL required")
async def test_reconcile_backfills_person_platform_user_id_when_tenant_user_linked(
    tenant_session,
    demo_tenant_id: int,
) -> None:
    from sqlalchemy import delete

    from app.models.person import Person
    from app.models.tenant_auth import TenantUser

    tenant_id = demo_tenant_id
    suffix = uuid.uuid4().hex[:8]
    platform_uid = f"test-platform-1c-{suffix}"

    person = Person(
        tenant_id=tenant_id,
        first_name="Admin",
        last_name="Linked",
        email=f"admin-{suffix}@example.test",
        platform_user_id=None,
    )
    tenant_user = TenantUser(
        tenant_id=tenant_id,
        email_norm=f"admin-{suffix}@example.test",
        first_name="Admin",
        last_name="Linked",
        person_id=None,
    )
    tenant_session.add_all([person, tenant_user])
    await tenant_session.flush()
    tenant_user.person_id = person.id
    await tenant_session.flush()

    changed = await reconcile_workspace_identity_links_for_auth(
        tenant_session,
        tenant_id=tenant_id,
        tenant_user_id=int(tenant_user.id),
        platform_user_id=platform_uid,
    )
    assert changed is True
    await tenant_session.refresh(person)
    assert person.platform_user_id == platform_uid

    await tenant_session.execute(delete(TenantUser).where(TenantUser.id == tenant_user.id))
    await tenant_session.execute(delete(Person).where(Person.id == person.id))
    await tenant_session.commit()
