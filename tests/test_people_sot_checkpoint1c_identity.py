"""People SoT Checkpoint 1C — login fills null tenant_users.person_id only (no People writes)."""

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
async def test_auth_reconcile_does_not_backfill_person_platform_user_id(
    tenant_session,
    demo_tenant_id: int,
) -> None:
    """Login repair must not write people.platform_user_id (audited People maintenance only)."""
    from sqlalchemy import delete

    from app.models.person import Person
    from app.models.tenant_auth import TenantUser

    tenant_id = demo_tenant_id
    suffix = uuid.uuid4().hex[:8]
    platform_uid = f"test-platform-1c-{suffix}"

    canonical = Person(
        tenant_id=tenant_id,
        first_name="Canonical",
        last_name="Login",
        email=f"canon-{suffix}@example.test",
        platform_user_id=platform_uid,
    )
    wrong_person = Person(
        tenant_id=tenant_id,
        first_name="Wrong",
        last_name="Link",
        email=f"wrong-{suffix}@example.test",
        platform_user_id=None,
    )
    tenant_user = TenantUser(
        tenant_id=tenant_id,
        email_norm=f"canon-{suffix}@example.test",
        first_name="Canonical",
        last_name="Login",
        person_id=None,
    )
    tenant_session.add_all([canonical, wrong_person, tenant_user])
    await tenant_session.flush()
    tenant_user.person_id = wrong_person.id
    await tenant_session.flush()

    with pytest.raises(ValueError, match="identity_link_conflict"):
        await reconcile_workspace_identity_links_for_auth(
            tenant_session,
            tenant_id=tenant_id,
            tenant_user_id=int(tenant_user.id),
            platform_user_id=platform_uid,
        )

    await tenant_session.refresh(wrong_person)
    assert wrong_person.platform_user_id is None

    await tenant_session.execute(delete(TenantUser).where(TenantUser.id == tenant_user.id))
    await tenant_session.execute(
        delete(Person).where(Person.id.in_([canonical.id, wrong_person.id]))
    )
    await tenant_session.commit()
