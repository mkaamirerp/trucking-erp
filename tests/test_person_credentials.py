"""person_credentials read/write helpers."""

import os
from datetime import date
from types import SimpleNamespace

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.db_url import to_async_pg_url
from tests.support.tenant_test_ids import platform_tenant_id_for_slug

from app.models.person import PEOPLE_STATUS_ACTIVE, Person
from app.models.person_credential import CREDENTIAL_TYPE_CDL, PersonCredential
from app.schemas.driver import _apply_person_canonical_license_to_driver_dict
from app.services.person_credentials import (
    apply_credentials_from_intake,
    cdl_state_from_credential,
    current_credential,
    upsert_credentials_from_people_patch,
)


def _tenant_async_url() -> str | None:
    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    return to_async_pg_url(raw) if raw else None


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


def test_cdl_state_from_current_credential() -> None:
    row = SimpleNamespace(
        is_current=True,
        number="X1",
        region="ON",
        country="CA",
        issue_date=date(2020, 1, 1),
        expiry_date=date(2028, 1, 1),
        class_="A",
        endorsements="T",
        restrictions=None,
        conditions=None,
    )
    state = cdl_state_from_credential(row)
    assert state["driver_license_number"] == "X1"
    assert state["license_region"] == "ON"
    assert state["license_expiry"] == date(2028, 1, 1)


def test_driver_overlay_prefers_cdl_credential() -> None:
    cdl = SimpleNamespace(
        is_current=True,
        number="CRED-9",
        region="QC",
        country="CA",
        class_="A",
        issue_date=None,
        expiry_date=date(2032, 5, 5),
    )
    out = _apply_person_canonical_license_to_driver_dict({}, None, cdl=cdl)
    assert out["license_number"] == "CRED-9"
    assert out["issuing_region"] == "QC"
    assert out["license_expiry_date"] == date(2032, 5, 5)


@pytest.mark.asyncio
async def test_correction_edits_in_place_and_only_explicit_renewal_adds_a_row(tenant_session: AsyncSession, demo_tenant_id: int) -> None:
    person = Person(
        tenant_id=demo_tenant_id,
        first_name="Cred",
        last_name="Test",
        status=PEOPLE_STATUS_ACTIVE,
    )
    tenant_session.add(person)
    await tenant_session.flush()
    pid = int(person.id)
    try:
        await upsert_credentials_from_people_patch(
            tenant_session,
            tenant_id=demo_tenant_id,
            person_id=pid,
            patch={
                "driver_license_number": "NUM1",
                "license_region": "ON",
                "license_expiry": date(2026, 1, 1),
            },
        )
        await tenant_session.flush()
        await upsert_credentials_from_people_patch(
            tenant_session,
            tenant_id=demo_tenant_id,
            person_id=pid,
            patch={"license_expiry": date(2028, 1, 1), "driver_license_number": "NUM1-FIXED", "license_region": "QC"},
        )
        await tenant_session.flush()
        n = await tenant_session.scalar(
            select(func.count()).select_from(PersonCredential).where(
                PersonCredential.tenant_id == demo_tenant_id, PersonCredential.person_id == pid,
                PersonCredential.credential_type == CREDENTIAL_TYPE_CDL)
        )
        assert n == 1  # a correction (even of number, region and expiry) never adds a record
        await upsert_credentials_from_people_patch(
            tenant_session, tenant_id=demo_tenant_id, person_id=pid, renew=True,
            patch={"driver_license_number": "NUM2", "license_region": "ON", "license_expiry": date(2031, 1, 1)},
        )
        await tenant_session.flush()
        rows = (
            await tenant_session.scalars(
                select(PersonCredential).where(
                    PersonCredential.tenant_id == demo_tenant_id,
                    PersonCredential.person_id == pid,
                    PersonCredential.credential_type == CREDENTIAL_TYPE_CDL,
                )
            )
        ).all()
        assert len(rows) == 2
        currents = [r for r in rows if r.is_current]
        assert len(currents) == 1
        assert currents[0].expiry_date == date(2031, 1, 1) and currents[0].number == "NUM2"
    finally:
        await tenant_session.execute(
            delete(PersonCredential).where(
                PersonCredential.tenant_id == demo_tenant_id,
                PersonCredential.person_id == pid,
            )
        )
        await tenant_session.execute(delete(Person).where(Person.id == pid, Person.tenant_id == demo_tenant_id))
        await tenant_session.commit()


@pytest.mark.asyncio
async def test_apply_credentials_from_intake_derives_country_from_region(
    tenant_session: AsyncSession, demo_tenant_id: int,
) -> None:
    person = Person(
        tenant_id=demo_tenant_id,
        first_name="Region",
        last_name="Country",
        status=PEOPLE_STATUS_ACTIVE,
    )
    tenant_session.add(person)
    await tenant_session.flush()
    pid = int(person.id)
    try:
        await apply_credentials_from_intake(
            tenant_session,
            tenant_id=demo_tenant_id,
            person_id=pid,
            intake={
                "driver_license_number": "ON-123",
                "license_region": "ON",
                "license_expiry": "2030-12-31",
            },
        )
        await tenant_session.flush()
        cdl = await current_credential(
            tenant_session, tenant_id=demo_tenant_id, person_id=pid, credential_type=CREDENTIAL_TYPE_CDL
        )
        assert cdl is not None
        assert cdl.country == "CA"
        assert cdl.region == "ON"
    finally:
        await tenant_session.execute(
            delete(PersonCredential).where(
                PersonCredential.tenant_id == demo_tenant_id,
                PersonCredential.person_id == pid,
            )
        )
        await tenant_session.execute(delete(Person).where(Person.id == pid, Person.tenant_id == demo_tenant_id))
        await tenant_session.commit()


@pytest.mark.asyncio
async def test_apply_credentials_from_intake(tenant_session: AsyncSession, demo_tenant_id: int) -> None:
    person = Person(
        tenant_id=demo_tenant_id,
        first_name="Intake",
        last_name="Cred",
        status=PEOPLE_STATUS_ACTIVE,
    )
    tenant_session.add(person)
    await tenant_session.flush()
    pid = int(person.id)
    try:
        await apply_credentials_from_intake(
            tenant_session,
            tenant_id=demo_tenant_id,
            person_id=pid,
            intake={
                "driver_license_number": "DL-88",
                "license_region": "ON",
                "license_expiry": "2030-12-31",
                "cdl_class": "A",
                "dot_medical_card_expiry": "2030-06-01",
            },
        )
        await tenant_session.flush()
        cdl = await current_credential(
            tenant_session, tenant_id=demo_tenant_id, person_id=pid, credential_type=CREDENTIAL_TYPE_CDL
        )
        assert cdl is not None
        assert cdl.number == "DL-88"
    finally:
        await tenant_session.execute(
            delete(PersonCredential).where(
                PersonCredential.tenant_id == demo_tenant_id,
                PersonCredential.person_id == pid,
            )
        )
        await tenant_session.execute(delete(Person).where(Person.id == pid, Person.tenant_id == demo_tenant_id))
        await tenant_session.commit()


@pytest.mark.parametrize(
    ("stored_country", "region", "patch_country", "expected"),
    [
        (None, "ON", None, "CA"),   # empty country, Canadian province: derived
        (None, "TX", None, "US"),   # empty country, US state: derived
        (None, "ZZ", None, "CONFLICT"),   # unrecognised region is refused (owner 2026-12-07, item 2)
        (None, None, None, None),   # no region: nothing to derive from
        ("US", "ON", None, "CONFLICT"),   # conflicting country and region are refused, never overwritten
        ("Canada", "ON", None, "CA"),   # recognised spellings are stored as the one canonical code
        (None, "ON", "US", "CONFLICT"),   # explicit country that contradicts the region is refused
    ],
)
async def test_patch_country_rule_is_shared_with_approval(monkeypatch, stored_country, region, patch_country, expected) -> None:
    import app.services.person_credentials as pc

    stored = SimpleNamespace(is_current=True, number="N5518-30417-60112", region=region, country=stored_country,
                             issue_date=date(2021, 6, 2), expiry_date=date(2027, 6, 2), class_="AZ",
                             endorsements=None, restrictions=None, conditions=None)

    async def fake_current(*a, **k):
        return stored

    seen = {}

    async def fake_upsert(db, *, tenant_id, person_id, payload, changed, renew=False):
        seen.update(payload)

    monkeypatch.setattr(pc, "current_credential", fake_current)
    monkeypatch.setattr(pc, "_upsert_cdl", fake_upsert)
    patch = {"cdl_class": "DZ"}
    if patch_country:
        patch["license_issuing_country"] = patch_country
    if expected == "CONFLICT":
        with pytest.raises(pc.LicenceRuleError):
            await pc.upsert_credentials_from_people_patch(None, tenant_id=1, person_id=1, patch=patch)
        return
    await pc.upsert_credentials_from_people_patch(None, tenant_id=1, person_id=1, patch=patch)
    assert seen["country"] == expected
