"""person_work_details: schema and model rules. The API is PATCH /people/{person_id}/driver-role-configuration."""

from __future__ import annotations

import os
import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from app.schemas.person_work_details import PersonWorkDetailsWrite
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("ALLOW_TENANT_RESOLUTION_SHORTCUTS", "true")

from app.core.db_url import to_async_pg_url
from app.main import app
from app.models.person_work_details import PersonWorkDetails
from app.models.person import Person
from tests.support.integration_auth import (
    clear_current_user_and_tenant_overrides,
    install_host_aligned_current_user_and_tenant,
)
from tests.support.integration_isolation import INTEGRATION_AUTH_HOST
from tests.support.tenant_test_ids import platform_tenant_id_for_slug


def _tenant_async_url() -> str | None:
    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    if not raw:
        return None
    return to_async_pg_url(raw)


REQUIRES_TENANT_DB = _tenant_async_url() is None


def _valid_body(**overrides):
    base = {
        "employment_relationship_type": "company_driver",
        "driver_operating_subtype": "long_haul",
        "is_team_driver": False,
        "team_role_type": None,
        "provides_own_truck": False,
        "provides_own_trailer": False,
        "equipment_contribution_type": "company_equipment",
        "insurance_commercial_approved": False,
    }
    base.update(overrides)
    return base


class TestPersonWorkDetailsWriteValidation:
    """No DB — Pydantic rules only."""

    def test_owner_operator_forbidden_as_subtype(self) -> None:
        with pytest.raises(ValidationError) as ei:
            PersonWorkDetailsWrite(
                **_valid_body(driver_operating_subtype="owner_operator"),
            )
        assert "owner_operator" in str(ei.value).lower()

    def test_contractor_rejected(self) -> None:
        with pytest.raises(ValidationError):
            PersonWorkDetailsWrite(
                **_valid_body(employment_relationship_type="contractor"),
            )

    def test_team_role_required_when_team(self) -> None:
        with pytest.raises(ValidationError):
            PersonWorkDetailsWrite(
                **_valid_body(is_team_driver=True, team_role_type=None),
            )

    def test_team_role_forbidden_when_not_team(self) -> None:
        with pytest.raises(ValidationError):
            PersonWorkDetailsWrite(
                **_valid_body(is_team_driver=False, team_role_type="primary"),
            )

    def test_equipment_contradiction_company_equipment(self) -> None:
        with pytest.raises(ValidationError):
            PersonWorkDetailsWrite(
                **_valid_body(
                    equipment_contribution_type="company_equipment",
                    provides_own_truck=True,
                    provides_own_trailer=False,
                ),
            )

    def test_valid_team_payload(self) -> None:
        m = PersonWorkDetailsWrite(
            **_valid_body(
                is_team_driver=True,
                team_role_type="primary",
            ),
        )
        assert m.team_role_type == "primary"


@pytest.fixture
async def demo_tenant_id():
    return await platform_tenant_id_for_slug()


@pytest.fixture
async def tenant_session():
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


@pytest.mark.asyncio
async def test_old_person_work_details_route_is_gone(monkeypatch: pytest.MonkeyPatch) -> None:
    """It wrote the row with no DRIVER-role check and no audit; nothing may bring it back."""
    monkeypatch.setenv("TEST_BYPASS_AUTH", "1")  # signed in, so the answer is about the route, not the login
    install_host_aligned_current_user_and_tenant(app)
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r = await client.put(
                "/api/v1/person-work-details/1", json=_valid_body(), headers={"host": INTEGRATION_AUTH_HOST}
            )
    finally:
        clear_current_user_and_tenant_overrides(app)
    assert r.status_code == 404, r.text
    assert not [p for p in (getattr(route, "path", "") for route in app.routes) if "person-work-details" in p]


@pytest.mark.asyncio
@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="tenant DB URL required")
class TestPersonWorkDetailsUniqueness:
    async def test_duplicate_tenant_person_raises(
        self,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        p = Person(
            tenant_id=demo_tenant_id,
            first_name="Uq",
            last_name=f"T{suffix}",
            email=f"uq.{suffix}@dpe-test.invalid",
        )
        tenant_session.add(p)
        await tenant_session.flush()

        a = PersonWorkDetails(
            tenant_id=demo_tenant_id,
            person_id=p.id,
            employment_relationship_type="company_driver",
            driver_operating_subtype="long_haul",
            is_team_driver=False,
            team_role_type=None,
            provides_own_truck=False,
            provides_own_trailer=False,
            equipment_contribution_type="company_equipment",
            insurance_commercial_approved=False,
        )
        b = PersonWorkDetails(
            tenant_id=demo_tenant_id,
            person_id=p.id,
            employment_relationship_type="company_driver",
            driver_operating_subtype="city_local",
            is_team_driver=False,
            team_role_type=None,
            provides_own_truck=False,
            provides_own_trailer=False,
            equipment_contribution_type="company_equipment",
            insurance_commercial_approved=False,
        )
        tenant_session.add(a)
        await tenant_session.flush()
        tenant_session.add(b)
        with pytest.raises(IntegrityError):
            await tenant_session.flush()

        await tenant_session.rollback()
