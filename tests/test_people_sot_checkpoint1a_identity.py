"""People SoT Checkpoint 1A — login ↔ Person identity link invariants."""

from __future__ import annotations

import os
import uuid

import pytest

from app.services.people_workspace import reconcile_tenant_user_person_id_from_platform_user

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
async def test_reconcile_sets_tenant_user_person_id_from_platform_user(
    tenant_session,
    demo_tenant_id: int,
) -> None:
    from sqlalchemy import delete, select

    from app.models.person import Person
    from app.models.tenant_auth import TenantUser

    tenant_id = demo_tenant_id
    suffix = uuid.uuid4().hex[:8]
    platform_uid = f"test-platform-{suffix}"

    person = Person(
        tenant_id=tenant_id,
        first_name="Sync",
        last_name="Test",
        email=f"sync-{suffix}@example.test",
        platform_user_id=platform_uid,
    )
    tenant_user = TenantUser(
        tenant_id=tenant_id,
        email_norm=f"sync-{suffix}@example.test",
        first_name="Sync",
        last_name="Test",
        person_id=None,
    )
    tenant_session.add_all([person, tenant_user])
    await tenant_session.flush()

    updated = await reconcile_tenant_user_person_id_from_platform_user(
        tenant_session,
        tenant_id=tenant_id,
        tenant_user_id=int(tenant_user.id),
        platform_user_id=platform_uid,
    )
    assert updated is True
    await tenant_session.refresh(tenant_user)
    assert tenant_user.person_id == person.id

    updated_again = await reconcile_tenant_user_person_id_from_platform_user(
        tenant_session,
        tenant_id=tenant_id,
        tenant_user_id=int(tenant_user.id),
        platform_user_id=platform_uid,
    )
    assert updated_again is False

    await tenant_session.execute(delete(TenantUser).where(TenantUser.id == tenant_user.id))
    await tenant_session.execute(delete(Person).where(Person.id == person.id))
    await tenant_session.commit()


@pytest.mark.asyncio
@pytest.mark.skipif(REQUIRES_DB, reason="DATABASE_URL required")
@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="tenant DB URL required")
async def test_reconcile_raises_on_person_id_conflict(
    tenant_session,
    demo_tenant_id: int,
) -> None:
    from sqlalchemy import delete

    from app.models.person import Person
    from app.models.tenant_auth import TenantUser

    tenant_id = demo_tenant_id
    suffix = uuid.uuid4().hex[:8]
    platform_uid = f"test-platform-conflict-{suffix}"

    person_linked = Person(
        tenant_id=tenant_id,
        first_name="Linked",
        last_name="One",
        email=f"linked-{suffix}@example.test",
        platform_user_id=platform_uid,
    )
    person_other = Person(
        tenant_id=tenant_id,
        first_name="Other",
        last_name="Two",
        email=f"other-{suffix}@example.test",
    )
    tenant_session.add_all([person_linked, person_other])
    await tenant_session.flush()

    tenant_user = TenantUser(
        tenant_id=tenant_id,
        email_norm=f"tu-{suffix}@example.test",
        person_id=person_other.id,
    )
    tenant_session.add(tenant_user)
    await tenant_session.flush()

    with pytest.raises(ValueError, match="identity_link_conflict"):
        await reconcile_tenant_user_person_id_from_platform_user(
            tenant_session,
            tenant_id=tenant_id,
            tenant_user_id=int(tenant_user.id),
            platform_user_id=platform_uid,
        )

    await tenant_session.execute(delete(TenantUser).where(TenantUser.id == tenant_user.id))
    await tenant_session.execute(
        delete(Person).where(Person.id.in_([person_linked.id, person_other.id]))
    )
    await tenant_session.commit()
