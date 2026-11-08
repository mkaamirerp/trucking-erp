"""People SoT Checkpoint 1B — occupational roles and identity materialization (no email merge)."""

from __future__ import annotations

import os
import uuid

import pytest

from app.services.people_workspace import (
    FORBIDDEN_OCCUPATIONAL_ROLE_CODES,
    normalize_occupational_role_code,
)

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

    from app.core.db_url import to_async_pg_url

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


@pytest.mark.parametrize("code", sorted(FORBIDDEN_OCCUPATIONAL_ROLE_CODES))
def test_forbidden_occupational_role_codes_rejected(code: str) -> None:
    with pytest.raises(ValueError, match="role_code_not_occupational"):
        normalize_occupational_role_code(code)


def test_normalize_occupational_role_code_driver() -> None:
    assert normalize_occupational_role_code("driver") == "DRIVER"


def test_normalize_occupational_role_code_unknown_becomes_other() -> None:
    assert normalize_occupational_role_code("NOT_A_REAL_ROLE") == "OTHER"


def test_workspace_invite_person_name_parts_from_email() -> None:
    from types import SimpleNamespace

    from app.services.people_workspace import _workspace_invite_person_name_parts

    pu = SimpleNamespace(first_name=None, last_name=None, email="sam@example.test")
    assert _workspace_invite_person_name_parts(pu) == ("sam", "Invited")


@pytest.mark.asyncio
@pytest.mark.skipif(REQUIRES_DB, reason="DATABASE_URL required")
@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="tenant DB URL required")
async def test_resolve_person_never_merges_by_email(
    tenant_session,
    demo_tenant_id: int,
) -> None:
    """Same email on two apps must not merge rows; second materialize hits people email unique."""
    from sqlalchemy import delete, func, select

    from app.models.person import Person
    from app.models.person_application import PersonApplication
    from app.services.people_workspace import resolve_person_for_application_materialization

    tenant_id = demo_tenant_id
    suffix = uuid.uuid4().hex[:8]
    shared_email = f"shared-contact-{suffix}@example.test"

    app_a = PersonApplication(
        tenant_id=tenant_id,
        application_type="DISPATCHER",
        requested_role_code="DISPATCHER",
        status="SUBMITTED",
        intake_payload={"email": shared_email, "first_name": "Alex", "last_name": "One"},
    )
    app_b = PersonApplication(
        tenant_id=tenant_id,
        application_type="DISPATCHER",
        requested_role_code="DISPATCHER",
        status="SUBMITTED",
        intake_payload={"email": shared_email, "first_name": "Alex", "last_name": "Two"},
    )
    tenant_session.add_all([app_a, app_b])
    await tenant_session.flush()

    person_a = await resolve_person_for_application_materialization(
        tenant_session,
        app_a,
        people_fields={
            "first_name": "Alex",
            "last_name": "One",
            "email": shared_email,
        },
    )
    with pytest.raises(ValueError, match="people_email_duplicate"):
        await resolve_person_for_application_materialization(
            tenant_session,
            app_b,
            people_fields={
                "first_name": "Alex",
                "last_name": "Two",
                "email": shared_email,
            },
        )
    await tenant_session.flush()

    dup_count = await tenant_session.scalar(
        select(func.count())
        .select_from(Person)
        .where(
            Person.tenant_id == tenant_id,
            Person.email == shared_email,
        )
    )
    assert int(dup_count or 0) == 1
    assert person_a.email == shared_email

    await tenant_session.execute(
        delete(PersonApplication).where(
            PersonApplication.tenant_id == tenant_id,
            PersonApplication.id.in_([app_a.id, app_b.id]),
        )
    )
    await tenant_session.execute(
        delete(Person).where(
            Person.tenant_id == tenant_id,
            Person.id.in_([person_a.id, person_b.id]),
        )
    )
    await tenant_session.commit()
