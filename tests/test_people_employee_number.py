"""People employee_number: sequence mint on driver approve (disposable tenant DB only)."""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import inspect, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.person import Person
from app.models.person_application import PersonApplication
from app.routers import application_onboarding as application_onboarding_router
from app.schemas.application_onboarding import ApplicationOnboardingStatus
from app.schemas.people_workspace import PeopleCorePatch
from app.services.people_workspace import (
    application_qualifies_for_employee_number,
    assign_employee_number_on_first_approve,
)
from tests.support.tenant_test_ids import platform_tenant_id_for_slug
from tests.support.integration_isolation import temporary_check_database

REPO_ROOT = Path(__file__).resolve().parents[1]
EMPLOYEE_REVISION = "people_employee_number_x5"


def _async_url(sync_url: str) -> str:
    if sync_url.startswith("postgresql+asyncpg://"):
        return sync_url
    return "postgresql+asyncpg://" + sync_url.split("postgresql://", 1)[1]


def _run_alembic_upgrade(sync_url: str, revision: str) -> None:
    env = os.environ.copy()
    env["ALEMBIC_TENANT_DATABASE_URL"] = _async_url(sync_url)
    proc = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic_tenant.ini", "upgrade", revision],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise AssertionError(f"alembic upgrade {revision} failed:\n{proc.stderr}\n{proc.stdout}")


def _postgres_admin_url() -> str | None:
    return (os.environ.get("POSTGRES_ADMIN_URL") or "").strip() or None


@pytest.fixture(scope="module")
def disposable_employee_number_url():
    os.environ.setdefault("TRUCKERP_DEV_PLAYGROUND", "1")
    admin = _postgres_admin_url()
    if not admin:
        pytest.skip("POSTGRES_ADMIN_URL required for disposable employee_number tests")
    base = (os.environ.get("TENANT_DATABASE_URL") or "").strip()
    if not base or "tenant_demo" not in base:
        pytest.skip("TENANT_DATABASE_URL must point at tenant_demo as URL template")
    with temporary_check_database(admin_url=admin) as sync_url:
        _run_alembic_upgrade(sync_url, EMPLOYEE_REVISION)
        yield sync_url


@pytest.fixture
async def demo_tenant_id():
    return await platform_tenant_id_for_slug()


@pytest.fixture
async def disposable_session(disposable_employee_number_url: str):
    engine = create_async_engine(_async_url(disposable_employee_number_url), pool_pre_ping=True)
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with Session() as session:
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_patch_rejects_employee_number_field() -> None:
    with pytest.raises(ValidationError):
        PeopleCorePatch(employee_number=300)  # type: ignore[call-arg]


@pytest.mark.asyncio
async def test_mint_two_drivers_get_300_and_301(
    disposable_session: AsyncSession,
    demo_tenant_id: int,
) -> None:
    tenant_id = demo_tenant_id
    actor = 1
    numbers: list[int] = []
    for i in range(2):
        suffix = uuid.uuid4().hex[:8]
        person = Person(
            tenant_id=tenant_id,
            first_name=f"Emp{i}",
            last_name=f"Num{suffix}",
            email=f"emp.{suffix}@test.invalid",
            employment_relationship_type="company_driver",
        )
        app = PersonApplication(
            tenant_id=tenant_id,
            source="test",
            status=ApplicationOnboardingStatus.SUBMITTED.value,
            application_type="DRIVER",
            requested_role_code="DRIVER",
            intake_payload={"employment_relationship_type": "company_driver"},
        )
        disposable_session.add(person)
        disposable_session.add(app)
        await disposable_session.flush()
        app.person_id = person.id
        num = await assign_employee_number_on_first_approve(
            disposable_session,
            tenant_id=tenant_id,
            person=person,
            app=app,
            actor_user_id=actor,
        )
        assert num is not None
        numbers.append(int(num))
        await disposable_session.commit()
    assert len(numbers) == 2
    assert numbers[0] >= 300
    assert numbers[1] == numbers[0] + 1


@pytest.mark.asyncio
async def test_mint_idempotent(
    disposable_session: AsyncSession,
    demo_tenant_id: int,
) -> None:
    tenant_id = demo_tenant_id
    suffix = uuid.uuid4().hex[:8]
    person = Person(
        tenant_id=tenant_id,
        first_name="Idem",
        last_name=suffix,
        email=f"idem.{suffix}@test.invalid",
        employment_relationship_type="owner_operator",
    )
    app = PersonApplication(
        tenant_id=tenant_id,
        source="test",
        status=ApplicationOnboardingStatus.APPROVED.value,
        application_type="DRIVER",
        requested_role_code="DRIVER",
        intake_payload={"employment_relationship_type": "owner_operator"},
    )
    disposable_session.add(person)
    disposable_session.add(app)
    await disposable_session.flush()
    app.person_id = person.id
    first = await assign_employee_number_on_first_approve(
        disposable_session, tenant_id=tenant_id, person=person, app=app, actor_user_id=1
    )
    second = await assign_employee_number_on_first_approve(
        disposable_session, tenant_id=tenant_id, person=person, app=app, actor_user_id=1
    )
    await disposable_session.commit()
    assert first is not None
    assert first == second


@pytest.mark.asyncio
async def test_combined_materialize_no_number_before_approve(
    disposable_session: AsyncSession,
    demo_tenant_id: int,
) -> None:
    tenant_id = demo_tenant_id
    suffix = uuid.uuid4().hex[:8]
    app = PersonApplication(
        tenant_id=tenant_id,
        source="test",
        status=ApplicationOnboardingStatus.SUBMITTED.value,
        application_type="DRIVER",
        requested_role_code="DRIVER",
        intake_payload={
            "first_name": "Pre",
            "last_name": suffix,
            "email": f"pre.{suffix}@test.invalid",
            "employment_relationship_type": "company_driver",
        },
    )
    disposable_session.add(app)
    await disposable_session.commit()
    await disposable_session.refresh(app)
    person = await application_onboarding_router._ensure_person_entities_for_application(
        disposable_session,
        app,
        activate=False,
        actor_user_id=1,
        tenant_slug="demo",
        promote_intake_on_approve=False,
    )
    app.person_id = person.id
    await disposable_session.commit()
    await disposable_session.refresh(person)
    assert person.employee_number is None
    assert application_qualifies_for_employee_number(app, person)


@pytest.mark.asyncio
async def test_search_filter_includes_employee_number(
    disposable_session: AsyncSession,
    demo_tenant_id: int,
) -> None:
    from app.services.people_workspace import people_search_filter

    tenant_id = demo_tenant_id
    person = Person(
        tenant_id=tenant_id,
        first_name="Search",
        last_name="Me",
        employee_number=301,
    )
    disposable_session.add(person)
    await disposable_session.commit()
    stmt = select(Person).where(Person.tenant_id == tenant_id)
    stmt = people_search_filter(stmt, q="301")
    row = await disposable_session.scalar(stmt)
    assert row is not None
    assert row.employee_number == 301
