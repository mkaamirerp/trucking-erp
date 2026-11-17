"""DRIVER PersonApplication approval materializes operational `Driver` rows for dispatch."""

from __future__ import annotations

import os
import uuid
from datetime import date

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Before importing Settings/app (matches tests/conftest.py + dispatch integration tests).
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("ALLOW_TENANT_RESOLUTION_SHORTCUTS", "true")

from app.core.db_url import to_async_pg_url
from app.main import app
from app.models.driver import Driver
from app.models.driver_person_extension import DriverPersonExtension
from app.models.payee import CompensationProfile, Payee
from app.models.person import DriverProfile, Person, PersonRole
from app.constants.person_onboarding import (
    PERSON_SETUP_UI_SEGMENTED,
    SETUP_STATUS_COMPLETE,
    SETUP_STATUS_PENDING_DOWNSTREAM,
)
from app.routers import application_onboarding as application_onboarding_router
from app.models.person_application import PersonApplication
from app.schemas.application_onboarding import ApplicationOnboardingStatus
from tests.support.integration_auth import (
    clear_current_user_and_tenant_overrides,
    install_host_aligned_current_user_and_tenant,
)
from tests.support.tenant_test_ids import platform_tenant_id_for_slug

REQUIRES_DB = not os.environ.get("DATABASE_URL")


def _tenant_async_url() -> str | None:
    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    if not raw:
        return None
    return to_async_pg_url(raw)


REQUIRES_TENANT_DB = _tenant_async_url() is None

AUTH_HEADERS = {"host": "pytest.truckerp.me"}


@pytest.fixture(autouse=True)
def test_bypass_env():
    old = os.environ.get("TEST_BYPASS_AUTH")
    os.environ["TEST_BYPASS_AUTH"] = "1"
    yield
    if old is None:
        os.environ.pop("TEST_BYPASS_AUTH", None)
    else:
        os.environ["TEST_BYPASS_AUTH"] = old


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.fixture
def override_auth_tenant(test_bypass_env):
    install_host_aligned_current_user_and_tenant(app)
    yield
    clear_current_user_and_tenant_overrides(app)


@pytest.fixture
def segmented_mode(monkeypatch):
    """Direct-approve tests: segmented setup mode has no in-page Driver/Compensation prerequisites."""

    async def _segmented(_platform_db, _tenant_id):
        return PERSON_SETUP_UI_SEGMENTED

    monkeypatch.setattr(application_onboarding_router, "get_person_setup_ui_mode", _segmented)


async def _fresh_app(session: AsyncSession, app_id: int) -> PersonApplication:
    return (
        await session.execute(
            select(PersonApplication)
            .where(PersonApplication.id == app_id)
            .execution_options(populate_existing=True)
        )
    ).scalar_one()


async def _fresh_driver(session: AsyncSession, tenant_id: int, person_id: int) -> Driver | None:
    return (
        await session.execute(
            select(Driver)
            .where(Driver.tenant_id == tenant_id, Driver.person_id == person_id)
            .order_by(Driver.id.asc())
            .execution_options(populate_existing=True)
        )
    ).scalars().first()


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
@pytest.mark.skipif(REQUIRES_DB, reason="DATABASE_URL required")
@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="tenant DB URL required")
class TestOperationalDriverOnApproval:
    async def test_approve_driver_creates_operational_driver(
        self,
        client: AsyncClient,
        override_auth_tenant,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        email = f"opdrv.{suffix}@application-onboarding-test.invalid"
        app_row = PersonApplication(
            tenant_id=demo_tenant_id,
            source="integration_test",
            status=ApplicationOnboardingStatus.SUBMITTED.value,
            requested_role_code="DRIVER",
            application_type="DRIVER",
            intake_payload={
                "first_name": "Jane",
                "last_name": f"Test{suffix}",
                "email": email,
                "phone": "+15555550201",
                "driver_license_number": f"DL-{suffix}",
                "license_region": "TX",
                "license_expiry": "2031-06-15",
            },
        )
        tenant_session.add(app_row)
        await tenant_session.commit()
        await tenant_session.refresh(app_row)
        app_id = int(app_row.id)

        r_mat = await client.post(
            f"/api/v1/application-onboarding/applications/{app_id}/materialize-person-for-combined-setup",
            headers=AUTH_HEADERS,
        )
        assert r_mat.status_code == 200, r_mat.text
        mat = r_mat.json()
        assert mat.get("person_id") is not None

        person_id = (await tenant_session.scalar(select(PersonApplication.person_id).where(PersonApplication.id == app_id)))
        assert person_id is not None
        person = await tenant_session.get(Person, int(person_id))
        assert person is not None
        assert person.tenant_id == demo_tenant_id

        prof = await tenant_session.scalar(
            select(DriverProfile).where(
                DriverProfile.tenant_id == demo_tenant_id,
                DriverProfile.person_id == person.id,
            )
        )
        assert prof is not None

        provisional = await _fresh_driver(tenant_session, demo_tenant_id, int(person.id))
        assert provisional is not None
        assert provisional.is_active is False, "pre-approval driver must not be dispatchable"
        listed_pre = await client.get(
            "/api/v1/drivers", params={"q": email, "limit": 20}, headers=AUTH_HEADERS
        )
        assert listed_pre.status_code == 200
        assert provisional.id not in {int(x["id"]) for x in listed_pre.json()}

        tenant_session.add(
            DriverPersonExtension(
                tenant_id=demo_tenant_id,
                person_id=person.id,
                employment_relationship_type="company_driver",
                driver_operating_subtype="long_haul",
                is_team_driver=False,
                team_role_type=None,
                provides_own_truck=False,
                provides_own_trailer=False,
                equipment_contribution_type="company_equipment",
                insurance_commercial_approved=False,
            )
        )
        await tenant_session.commit()

        r_comp = await client.put(
            f"/api/v1/application-onboarding/applications/{app_id}/driver-compensation-setup",
            headers=AUTH_HEADERS,
            json={
                "gross_calc_type": "CPM",
                "cpm_loaded": "0.55",
                "settlement_frequency": "BIWEEKLY",
                "participates_in_fuel_discount_program": False,
                "dispatch_fee_enabled": False,
                "dispatch_fee_rate": "0",
                "dispatch_fee_basis": "GROSS",
            },
        )
        assert r_comp.status_code == 200, r_comp.text

        r = await client.post(
            f"/api/v1/application-onboarding/applications/{app_id}/approve",
            headers=AUTH_HEADERS,
        )
        assert r.status_code == 200, r.text

        fresh = await _fresh_app(tenant_session, app_id)
        assert fresh.approved_at is not None
        assert fresh.approved_by_user_id is not None
        assert getattr(fresh, "setup_status", None) == SETUP_STATUS_PENDING_DOWNSTREAM

        r2 = await client.post(
            f"/api/v1/application-onboarding/applications/{app_id}/complete-onboarding",
            headers=AUTH_HEADERS,
        )
        assert r2.status_code == 200, r2.text
        after_onboard = await _fresh_app(tenant_session, app_id)
        assert after_onboard.setup_status == SETUP_STATUS_COMPLETE
        assert after_onboard.onboarded_at is not None
        assert after_onboard.onboarded_by_user_id is not None

        drv = await _fresh_driver(tenant_session, demo_tenant_id, int(person.id))
        assert drv is not None
        assert drv.is_active is True
        assert drv.person_id == person.id
        prof2 = await tenant_session.scalar(
            select(DriverProfile).where(
                DriverProfile.tenant_id == demo_tenant_id,
                DriverProfile.person_id == person.id,
            )
        )
        assert prof2 is not None
        assert prof2.license_number == f"DL-{suffix}"
        assert prof2.license_region == "TX"
        assert prof2.license_expiry == date(2031, 6, 15)

        listed = await client.get(
            "/api/v1/drivers",
            params={"q": email, "limit": 20},
            headers=AUTH_HEADERS,
        )
        assert listed.status_code == 200
        rows = listed.json()
        ids = {int(x["id"]) for x in rows}
        assert drv.id in ids
        listed_drv = next(x for x in rows if int(x["id"]) == drv.id)
        assert listed_drv["first_name"] == person.first_name
        assert listed_drv["last_name"] == person.last_name

        payee_id = drv.payee_id
        await tenant_session.execute(delete(Driver).where(Driver.id == drv.id))
        if payee_id:
            await tenant_session.execute(
                delete(CompensationProfile).where(CompensationProfile.payee_id == payee_id)
            )
            await tenant_session.execute(delete(Payee).where(Payee.id == payee_id))
        await tenant_session.execute(
            delete(DriverPersonExtension).where(
                DriverPersonExtension.tenant_id == demo_tenant_id,
                DriverPersonExtension.person_id == person.id,
            )
        )
        await tenant_session.execute(delete(DriverProfile).where(DriverProfile.id == prof.id))
        await tenant_session.execute(delete(PersonRole).where(PersonRole.person_id == person.id, PersonRole.tenant_id == demo_tenant_id))
        await tenant_session.execute(delete(Person).where(Person.id == person.id))
        await tenant_session.execute(delete(PersonApplication).where(PersonApplication.id == app_id))
        await tenant_session.commit()

    async def test_reapprove_idempotent_single_driver_row(
        self,
        client: AsyncClient,
        override_auth_tenant,
        segmented_mode,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        email = f"idemp.{suffix}@application-onboarding-test.invalid"
        app_row = PersonApplication(
            tenant_id=demo_tenant_id,
            source="integration_test",
            status=ApplicationOnboardingStatus.SUBMITTED.value,
            requested_role_code="DRIVER",
            application_type="DRIVER",
            intake_payload={
                "first_name": "Idem",
                "last_name": f"P{suffix}",
                "email": email,
                "driver_license_number": f"I-{suffix}",
                "license_region": "OK",
            },
        )
        tenant_session.add(app_row)
        await tenant_session.commit()
        await tenant_session.refresh(app_row)
        app_id = int(app_row.id)

        r1 = await client.post(f"/api/v1/application-onboarding/applications/{app_id}/approve", headers=AUTH_HEADERS)
        assert r1.status_code == 200, r1.text
        person_id = int((await tenant_session.scalar(select(PersonApplication.person_id).where(PersonApplication.id == app_id))) or 0)
        cnt1 = await tenant_session.scalar(
            select(func.count()).select_from(Driver).where(Driver.tenant_id == demo_tenant_id, Driver.person_id == person_id)
        )
        first = await _fresh_app(tenant_session, app_id)
        first_approved_at = first.approved_at
        assert (await _fresh_driver(tenant_session, demo_tenant_id, person_id)).is_active is True

        # Later operational changes after approval: deactivated driver + People contact edit.
        drv1 = await _fresh_driver(tenant_session, demo_tenant_id, person_id)
        drv1.is_active = False
        person1 = await tenant_session.get(Person, person_id)
        person1.phone = "+15555550999"
        await tenant_session.commit()

        r2 = await client.post(f"/api/v1/application-onboarding/applications/{app_id}/approve", headers=AUTH_HEADERS)
        assert r2.status_code == 200, r2.text
        assert r2.json()["status"] == ApplicationOnboardingStatus.APPROVED.value
        cnt2 = await tenant_session.scalar(
            select(func.count()).select_from(Driver).where(Driver.tenant_id == demo_tenant_id, Driver.person_id == person_id)
        )
        assert int(cnt1) == 1 and int(cnt2) == 1
        assert (await _fresh_driver(tenant_session, demo_tenant_id, person_id)).is_active is False
        await tenant_session.refresh(person1)
        assert person1.phone == "+15555550999"
        assert (await _fresh_app(tenant_session, app_id)).approved_at == first_approved_at

        drv = await tenant_session.scalar(select(Driver).where(Driver.tenant_id == demo_tenant_id, Driver.person_id == person_id))
        prof = await tenant_session.scalar(select(DriverProfile).where(DriverProfile.person_id == person_id, DriverProfile.tenant_id == demo_tenant_id))
        person = await tenant_session.get(Person, person_id)
        assert drv and prof and person
        await tenant_session.execute(delete(Driver).where(Driver.id == drv.id))
        await tenant_session.execute(delete(DriverProfile).where(DriverProfile.id == prof.id))
        await tenant_session.execute(delete(PersonRole).where(PersonRole.person_id == person.id, PersonRole.tenant_id == demo_tenant_id))
        await tenant_session.execute(delete(Person).where(Person.id == person.id))
        await tenant_session.execute(delete(PersonApplication).where(PersonApplication.id == app_id))
        await tenant_session.commit()

    async def test_non_driver_approval_no_driver_row(
        self,
        client: AsyncClient,
        override_auth_tenant,
        segmented_mode,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        email = f"hr.{suffix}@application-onboarding-test.invalid"
        app_row = PersonApplication(
            tenant_id=demo_tenant_id,
            source="integration_test",
            status=ApplicationOnboardingStatus.SUBMITTED.value,
            requested_role_code="DISPATCHER",
            application_type="DRIVER",
            intake_payload={
                "first_name": "Pat",
                "last_name": f"HR{suffix}",
                "email": email,
            },
        )
        tenant_session.add(app_row)
        await tenant_session.commit()
        await tenant_session.refresh(app_row)
        app_id = int(app_row.id)

        r = await client.post(f"/api/v1/application-onboarding/applications/{app_id}/approve", headers=AUTH_HEADERS)
        assert r.status_code == 200, r.text

        person_id = int((await tenant_session.scalar(select(PersonApplication.person_id).where(PersonApplication.id == app_id))) or 0)
        person = await tenant_session.get(Person, person_id)
        assert person is not None

        n_drivers = await tenant_session.scalar(
            select(func.count()).select_from(Driver).where(Driver.tenant_id == demo_tenant_id, Driver.person_id == person_id)
        )
        assert int(n_drivers or 0) == 0

        await tenant_session.execute(delete(PersonRole).where(PersonRole.person_id == person.id, PersonRole.tenant_id == demo_tenant_id))
        await tenant_session.execute(delete(Person).where(Person.id == person.id))
        await tenant_session.execute(delete(PersonApplication).where(PersonApplication.id == app_id))
        await tenant_session.commit()

    async def test_draft_application_not_in_drivers_list(
        self,
        client: AsyncClient,
        override_auth_tenant,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        email = f"draft.{suffix}@application-onboarding-test.invalid"
        app_row = PersonApplication(
            tenant_id=demo_tenant_id,
            source="integration_test",
            status=ApplicationOnboardingStatus.DRAFT.value,
            requested_role_code="DRIVER",
            application_type="DRIVER",
            intake_payload={
                "first_name": "Drafty",
                "last_name": f"Mc{suffix}",
                "email": email,
                "driver_license_number": f"D-{suffix}",
            },
        )
        tenant_session.add(app_row)
        await tenant_session.commit()
        await tenant_session.refresh(app_row)
        app_id = int(app_row.id)

        listed = await client.get("/api/v1/drivers", params={"q": email, "limit": 20}, headers=AUTH_HEADERS)
        assert listed.status_code == 200
        assert listed.json() == []

        await tenant_session.execute(delete(PersonApplication).where(PersonApplication.id == app_id))
        await tenant_session.commit()

    async def test_existing_driver_row_updated_in_place(
        self,
        client: AsyncClient,
        override_auth_tenant,
        segmented_mode,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        email = f"preop.{suffix}@application-onboarding-test.invalid"

        person = Person(
            tenant_id=demo_tenant_id,
            first_name="OldFirst",
            last_name=f"LN{suffix}",
            email=email,
            phone="+15555550333",
        )
        tenant_session.add(person)
        await tenant_session.flush()

        existing = Driver(
            tenant_id=demo_tenant_id,
            person_id=person.id,
            is_active=False,
        )
        tenant_session.add(existing)
        await tenant_session.commit()
        await tenant_session.refresh(person)
        drv_id = int(existing.id)

        app_row = PersonApplication(
            tenant_id=demo_tenant_id,
            source="integration_test",
            person_id=person.id,
            status=ApplicationOnboardingStatus.SUBMITTED.value,
            requested_role_code="DRIVER",
            application_type="DRIVER",
            intake_payload={
                "first_name": "NewFirst",
                "last_name": f"LN{suffix}",
                "email": email,
                "phone": "+15555550333",
                "driver_license_number": f"NEW-{suffix}",
                "license_region": "NY",
                "license_expiry": "2032-03-20",
            },
        )
        tenant_session.add(app_row)
        await tenant_session.commit()
        await tenant_session.refresh(app_row)
        app_id = int(app_row.id)

        r = await client.post(f"/api/v1/application-onboarding/applications/{app_id}/approve", headers=AUTH_HEADERS)
        assert r.status_code == 200, r.text

        # Approval used another DB session; reload the same ORM instance from the database.
        await tenant_session.refresh(existing)
        again = existing
        assert again is not None
        assert again.is_active is True
        prof_after = await tenant_session.scalar(
            select(DriverProfile).where(DriverProfile.person_id == person.id, DriverProfile.tenant_id == demo_tenant_id)
        )
        assert prof_after is not None
        assert prof_after.license_number == f"NEW-{suffix}"
        assert prof_after.license_region == "NY"
        assert prof_after.license_expiry == date(2032, 3, 20)

        cnt = await tenant_session.scalar(
            select(func.count()).select_from(Driver).where(Driver.tenant_id == demo_tenant_id, Driver.person_id == person.id)
        )
        assert int(cnt) == 1

        prof = await tenant_session.scalar(
            select(DriverProfile).where(DriverProfile.person_id == person.id, DriverProfile.tenant_id == demo_tenant_id)
        )
        await tenant_session.execute(delete(Driver).where(Driver.id == drv_id))
        if prof:
            await tenant_session.execute(delete(DriverProfile).where(DriverProfile.id == prof.id))
        await tenant_session.execute(delete(PersonRole).where(PersonRole.person_id == person.id, PersonRole.tenant_id == demo_tenant_id))
        await tenant_session.execute(delete(Person).where(Person.id == person.id))
        await tenant_session.execute(delete(PersonApplication).where(PersonApplication.id == app_id))
        await tenant_session.commit()

    async def test_duplicate_drivers_deactivated_survivor_lowest_id(
        self,
        client: AsyncClient,
        override_auth_tenant,
        segmented_mode,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        email = f"dup.{suffix}@application-onboarding-test.invalid"

        person = Person(
            tenant_id=demo_tenant_id,
            first_name="Dup",
            last_name=f"P{suffix}",
            email=email,
            phone="+15555550444",
        )
        tenant_session.add(person)
        await tenant_session.flush()

        survivor = Driver(
            tenant_id=demo_tenant_id,
            person_id=person.id,
            is_active=True,
        )
        duplicate = Driver(
            tenant_id=demo_tenant_id,
            person_id=person.id,
            is_active=True,
        )
        tenant_session.add(survivor)
        tenant_session.add(duplicate)
        await tenant_session.commit()
        await tenant_session.refresh(survivor)
        await tenant_session.refresh(duplicate)
        assert survivor.id < duplicate.id

        app_row = PersonApplication(
            tenant_id=demo_tenant_id,
            source="integration_test",
            person_id=person.id,
            status=ApplicationOnboardingStatus.SUBMITTED.value,
            requested_role_code="DRIVER",
            application_type="DRIVER",
            intake_payload={
                "first_name": "Dup",
                "last_name": f"P{suffix}",
                "email": email,
                "driver_license_number": f"DUP-CANON-{suffix}",
                "license_region": "OK",
                "license_expiry": "2033-01-10",
            },
        )
        tenant_session.add(app_row)
        await tenant_session.commit()
        await tenant_session.refresh(app_row)
        app_id = int(app_row.id)

        r = await client.post(f"/api/v1/application-onboarding/applications/{app_id}/approve", headers=AUTH_HEADERS)
        assert r.status_code == 200, r.text

        await tenant_session.refresh(survivor)
        await tenant_session.refresh(duplicate)

        active_for_person = (
            await tenant_session.execute(
                select(Driver).where(
                    Driver.tenant_id == demo_tenant_id,
                    Driver.person_id == person.id,
                    Driver.is_active.is_(True),
                )
            )
        ).scalars().all()
        assert len(active_for_person) == 1
        assert active_for_person[0].id == survivor.id
        assert survivor.is_active is True
        prof_dup = await tenant_session.scalar(
            select(DriverProfile).where(DriverProfile.person_id == person.id, DriverProfile.tenant_id == demo_tenant_id)
        )
        assert prof_dup is not None
        assert prof_dup.license_number == f"DUP-CANON-{suffix}"
        assert prof_dup.license_region == "OK"
        assert prof_dup.license_expiry == date(2033, 1, 10)
        assert duplicate.is_active is False

        listed = await client.get("/api/v1/drivers", params={"q": email, "limit": 20}, headers=AUTH_HEADERS)
        assert listed.status_code == 200
        body = listed.json()
        assert len(body) == 1
        assert int(body[0]["id"]) == survivor.id

        prof = await tenant_session.scalar(
            select(DriverProfile).where(DriverProfile.person_id == person.id, DriverProfile.tenant_id == demo_tenant_id)
        )
        await tenant_session.execute(delete(Driver).where(Driver.id.in_([survivor.id, duplicate.id])))
        if prof:
            await tenant_session.execute(delete(DriverProfile).where(DriverProfile.id == prof.id))
        await tenant_session.execute(delete(PersonRole).where(PersonRole.person_id == person.id, PersonRole.tenant_id == demo_tenant_id))
        await tenant_session.execute(delete(Person).where(Person.id == person.id))
        await tenant_session.execute(delete(PersonApplication).where(PersonApplication.id == app_id))
        await tenant_session.commit()

    async def _cleanup_person(self, session: AsyncSession, tenant_id: int, person_id: int, app_id: int) -> None:
        await session.rollback()
        await session.execute(delete(Driver).where(Driver.tenant_id == tenant_id, Driver.person_id == person_id))
        await session.execute(
            delete(DriverPersonExtension).where(
                DriverPersonExtension.tenant_id == tenant_id, DriverPersonExtension.person_id == person_id
            )
        )
        await session.execute(delete(DriverProfile).where(DriverProfile.tenant_id == tenant_id, DriverProfile.person_id == person_id))
        await session.execute(delete(PersonRole).where(PersonRole.tenant_id == tenant_id, PersonRole.person_id == person_id))
        await session.execute(delete(PersonApplication).where(PersonApplication.id == app_id))
        await session.execute(delete(Person).where(Person.tenant_id == tenant_id, Person.id == person_id))
        await session.commit()

    async def _person_with_driver(
        self, session: AsyncSession, tenant_id: int, suffix: str, **driver_kwargs
    ) -> tuple[Person, Driver]:
        person = Person(tenant_id=tenant_id, first_name="Pre", last_name=f"X{suffix}", phone="+15555550555")
        session.add(person)
        await session.flush()
        drv = Driver(
            tenant_id=tenant_id,
            person_id=person.id,
            **driver_kwargs,
        )
        session.add(drv)
        await session.commit()
        return person, drv

    async def _submitted_app(self, session: AsyncSession, tenant_id: int, suffix: str, person_id: int | None) -> int:
        row = PersonApplication(
            tenant_id=tenant_id,
            source="integration_test",
            person_id=person_id,
            status=ApplicationOnboardingStatus.SUBMITTED.value,
            requested_role_code="DRIVER",
            application_type="DRIVER",
            intake_payload={
                "first_name": "App",
                "last_name": f"X{suffix}",
                "phone": "+15555550666",
                "driver_license_number": f"T-{suffix}",
                "license_region": "TX",
            },
        )
        session.add(row)
        await session.commit()
        return int(row.id)

    async def test_terminated_driver_not_reactivated_by_approval(
        self, client: AsyncClient, override_auth_tenant, segmented_mode, tenant_session: AsyncSession, demo_tenant_id: int
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        person, drv = await self._person_with_driver(
            tenant_session, demo_tenant_id, suffix, is_active=False, termination_date=date(2026, 1, 15)
        )
        app_id = await self._submitted_app(tenant_session, demo_tenant_id, suffix, int(person.id))
        try:
            r = await client.post(f"/api/v1/application-onboarding/applications/{app_id}/approve", headers=AUTH_HEADERS)
            assert r.status_code == 409, r.text
            assert "terminated" in r.text.lower()
            assert (await _fresh_app(tenant_session, app_id)).status == ApplicationOnboardingStatus.SUBMITTED.value
            again = await _fresh_driver(tenant_session, demo_tenant_id, int(person.id))
            assert again.is_active is False
        finally:
            await self._cleanup_person(tenant_session, demo_tenant_id, int(person.id), app_id)

    async def test_review_edit_on_approved_does_not_rematerialize(
        self, client: AsyncClient, override_auth_tenant, segmented_mode, tenant_session: AsyncSession, demo_tenant_id: int
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        app_id = await self._submitted_app(tenant_session, demo_tenant_id, suffix, None)
        r = await client.post(f"/api/v1/application-onboarding/applications/{app_id}/approve", headers=AUTH_HEADERS)
        assert r.status_code == 200, r.text
        person_id = int((await _fresh_app(tenant_session, app_id)).person_id)
        try:
            drv = await _fresh_driver(tenant_session, demo_tenant_id, person_id)
            drv.is_active = False
            await tenant_session.commit()
            r2 = await client.patch(
                f"/api/v1/application-onboarding/applications/{app_id}/review-fields",
                headers=AUTH_HEADERS,
                json={"first_name": "Corrected", "phone": "+15555550777"},
            )
            assert r2.status_code == 200, r2.text
            person = (
                await tenant_session.execute(
                    select(Person).where(Person.id == person_id).execution_options(populate_existing=True)
                )
            ).scalar_one()
            assert person.first_name == "App"
            assert person.phone == "+15555550666"
            assert (await _fresh_driver(tenant_session, demo_tenant_id, person_id)).is_active is False
        finally:
            await self._cleanup_person(tenant_session, demo_tenant_id, person_id, app_id)

    async def test_reject_keeps_provisional_inactive(
        self, client: AsyncClient, override_auth_tenant, tenant_session: AsyncSession, demo_tenant_id: int
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        app_id = await self._submitted_app(tenant_session, demo_tenant_id, suffix, None)
        r_mat = await client.post(
            f"/api/v1/application-onboarding/applications/{app_id}/materialize-person-for-combined-setup",
            headers=AUTH_HEADERS,
        )
        assert r_mat.status_code == 200, r_mat.text
        person_id = int((await _fresh_app(tenant_session, app_id)).person_id)
        try:
            r = await client.post(
                f"/api/v1/application-onboarding/applications/{app_id}/reject",
                headers=AUTH_HEADERS,
                json={"rejection_reason": "integration test"},
            )
            assert r.status_code == 200, r.text
            drv = await _fresh_driver(tenant_session, demo_tenant_id, person_id)
            assert drv is not None and drv.is_active is False
        finally:
            await self._cleanup_person(tenant_session, demo_tenant_id, person_id, app_id)

    async def test_reject_does_not_deactivate_independent_driver(
        self, client: AsyncClient, override_auth_tenant, tenant_session: AsyncSession, demo_tenant_id: int
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        person, _drv = await self._person_with_driver(tenant_session, demo_tenant_id, suffix, is_active=True)
        app_id = await self._submitted_app(tenant_session, demo_tenant_id, suffix, int(person.id))
        try:
            r = await client.post(
                f"/api/v1/application-onboarding/applications/{app_id}/reject",
                headers=AUTH_HEADERS,
                json={"rejection_reason": "integration test"},
            )
            assert r.status_code == 200, r.text
            assert (await _fresh_driver(tenant_session, demo_tenant_id, int(person.id))).is_active is True
        finally:
            await self._cleanup_person(tenant_session, demo_tenant_id, int(person.id), app_id)
