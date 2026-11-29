"""Owner's People record -> platform_owner_profiles (billing copy). One-way; email is never synced."""

from __future__ import annotations

import logging
import os
import uuid
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.main import app  # noqa: F401  (imports every model so all mappers resolve)
from app.core.database import AsyncSessionLocal
from app.models.person import Person
from app.models.platform import PlatformOwnerProfile, PlatformTenant
from app.routers.people_directory import patch_person_core
from app.schemas.people_directory import PeopleCorePatch
from app.services.owner_profile_sync import normalize_postal_for_country, sync_owner_profile_from_person
from tests.support.integration_isolation import integration_tenant_slug

pytestmark = pytest.mark.skipif(
    not os.environ.get("TRUCKERP_TEST_ISOLATED"), reason="needs the isolated test database (tools/run_tests.sh)"
)


@pytest.mark.parametrize(
    "country,raw,expected",
    [
        ("CA", "m5v1a1", "M5V 1A1"),
        ("CA", " m5v   1a1 ", "M5V 1A1"),
        ("Canada", "K1A0B1", "K1A 0B1"),
        ("US", "12345", "12345"),
        ("US", "12345-6789", "12345-6789"),
        ("USA", "90210", "90210"),
        ("MX", "any thing", "any thing"),
        (None, "whatever", "whatever"),
        ("CA", "", None),
        ("US", None, None),
    ],
)
def test_postal_normalization(country, raw, expected) -> None:
    assert normalize_postal_for_country(country, raw) == expected


@pytest.mark.parametrize(
    "country,raw,code",
    [
        ("CA", "12345", "postal_code_invalid_ca"),
        ("CA", "D1A 1A1", "postal_code_invalid_ca"),  # D is not a valid first letter
        ("CA", "M5V1A", "postal_code_invalid_ca"),
        ("US", "1234", "postal_code_invalid_us"),
        ("US", "A1A 1A1", "postal_code_invalid_us"),
        ("US", "12345-67", "postal_code_invalid_us"),
    ],
)
def test_postal_rejection(country, raw, code) -> None:
    with pytest.raises(ValueError, match=code):
        normalize_postal_for_country(country, raw)


@pytest.fixture
async def world():
    """Throwaway tenant (slug pytest): an owner profile + owner person, plus a second (non-owner) person."""
    tag = uuid.uuid4().hex[:10]
    engine = create_async_engine(os.environ["TENANT_DATABASE_URL"])
    tenant_session = async_sessionmaker(engine, expire_on_commit=False)
    async with AsyncSessionLocal() as pdb:
        tenant = await pdb.scalar(select(PlatformTenant).where(PlatformTenant.slug == integration_tenant_slug()))
        tenant_id = int(tenant.id)
        old_owner_profile_id, old_owner_person = tenant.owner_profile_id, tenant.owner_person_user_id
        owner_profile = PlatformOwnerProfile(
            first_name="Olive", last_name="Owner", email=f"own_{tag}@example.com",
            email_normalized=f"own_{tag}@example.com", phone="+15550000001",
        )
        pdb.add(owner_profile)
        await pdb.flush()
        owner_profile_id = owner_profile.id
        await pdb.commit()
    async with tenant_session() as tdb:
        owner = Person(tenant_id=tenant_id, first_name="Olive", last_name="Owner", email=f"own_{tag}@example.com")
        other = Person(tenant_id=tenant_id, first_name="Nina", last_name="Notowner", email=f"oth_{tag}@example.com")
        tdb.add_all([owner, other])
        await tdb.flush()
        await tdb.refresh(owner)
        await tdb.refresh(other)
        await tdb.commit()
        ids = (int(owner.id), int(other.id), str(owner.user_id).strip())
    async with AsyncSessionLocal() as pdb:
        await pdb.execute(
            update(PlatformTenant)
            .where(PlatformTenant.id == tenant_id)
            .values(owner_profile_id=owner_profile_id, owner_person_user_id=ids[2])
        )
        await pdb.commit()
    try:
        yield SimpleNamespace(tenant_id=tenant_id, owner_id=ids[0], other_id=ids[1], owner_profile_id=owner_profile_id,
                              session=tenant_session)
    finally:
        async with AsyncSessionLocal() as pdb:
            await pdb.execute(
                update(PlatformTenant)
                .where(PlatformTenant.id == tenant_id)
                .values(owner_profile_id=old_owner_profile_id, owner_person_user_id=old_owner_person)
            )
            obj = await pdb.get(PlatformOwnerProfile, owner_profile_id)
            if obj is not None:
                await pdb.delete(obj)
            await pdb.commit()
        async with tenant_session() as tdb:
            for pid in ids[:2]:
                p = await tdb.get(Person, pid)
                if p is not None:
                    await tdb.delete(p)
            await tdb.commit()
        await engine.dispose()


def _request():
    return SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"), headers={}, state=SimpleNamespace(), url=SimpleNamespace(path="/x"))


async def _patch(world, person_id: int, **fields):
    admin = SimpleNamespace(role="TENANT_ADMIN", member_id=None, tenant_user=None, user_id="1")
    async with world.session() as tdb:
        return await patch_person_core(
            person_id, PeopleCorePatch(**fields), _request(), tenant_id=world.tenant_id, current_user=admin, db=tdb
        )


async def _owner_profile(world) -> PlatformOwnerProfile:
    async with AsyncSessionLocal() as pdb:
        return await pdb.get(PlatformOwnerProfile, world.owner_profile_id)


async def test_owner_edit_updates_platform_profile_incl_address(world) -> None:
    res = await _patch(
        world, world.owner_id,
        first_name="Olivia", last_name="Ownerson", mobile_phone="+15551112222",
        street_address="1 Main St", city="Toronto", region="ON", postal_code="m5v1a1", country="CA",
    )
    assert res.person.postal_code == "M5V 1A1"
    p = await _owner_profile(world)
    assert (p.first_name, p.last_name, p.phone) == ("Olivia", "Ownerson", "+15551112222")  # platform copy is E.164 (mobile only -> mobile)
    assert (p.address_street, p.address_city, p.address_region) == ("1 Main St", "Toronto", "ON")
    assert (p.address_postal_code, p.address_country) == ("M5V 1A1", "CA")


async def test_non_owner_edit_changes_nothing_on_platform(world) -> None:
    before = await _owner_profile(world)
    await _patch(world, world.other_id, first_name="Nora", mobile_phone="+15559998888", work_phone="+15557776666", city="Elsewhere")
    after = await _owner_profile(world)
    for col in ("first_name", "last_name", "phone", "address_street", "address_city", "address_region",
                "address_postal_code", "address_country", "email"):
        assert getattr(after, col) == getattr(before, col), col


async def test_owner_email_change_is_not_pushed_and_is_logged(world, caplog) -> None:
    before = await _owner_profile(world)
    with caplog.at_level(logging.WARNING):
        await _patch(world, world.owner_id, email=f"changed_{uuid.uuid4().hex[:6]}@example.com")
    after = await _owner_profile(world)
    assert after.email == before.email and after.email_normalized == before.email_normalized
    assert "owner_email_change_not_synced" in caplog.text


async def test_platform_failure_does_not_fail_the_people_save(world, caplog) -> None:
    with patch("app.core.database.AsyncSessionLocal", side_effect=RuntimeError("platform down")):
        with caplog.at_level(logging.ERROR):
            res = await _patch(world, world.owner_id, mobile_phone="+15553334444")
    assert (res.person.mobile_phone or "").endswith("15553334444")  # saved in the company DB (owner unknown: as typed)
    assert "owner_profile_sync_failed" in caplog.text and f"tenant_id={world.tenant_id}" in caplog.text
    assert (await _owner_profile(world)).phone != "+15553334444"  # platform copy simply stayed behind


async def test_postal_validation_on_patch_follows_country(world) -> None:
    for fields, needle in (
        ({"country": "CA", "postal_code": "12345"}, "A1A 1A1"),
        ({"country": "US", "postal_code": "A1A 1A1"}, "12345"),
    ):
        with pytest.raises(HTTPException) as exc:
            await _patch(world, world.other_id, **fields)
        assert exc.value.status_code == 422 and needle in exc.value.detail
    ok = await _patch(world, world.other_id, country="US", postal_code="12345-6789")
    assert ok.person.postal_code == "12345-6789"
    # changing only the country re-validates the stored postal code
    with pytest.raises(HTTPException) as exc:
        await _patch(world, world.other_id, country="CA")
    assert exc.value.status_code == 422


async def test_sync_helper_is_a_noop_for_a_non_owner(world) -> None:
    async with world.session() as tdb:
        other = await tdb.get(Person, world.other_id)
    assert await sync_owner_profile_from_person(tenant_id=world.tenant_id, person=other, changed_keys={"mobile_phone"}) is False


@pytest.mark.parametrize(
    "raw,want",
    [("4165550142", "+14165550142"), ("14165550142", "+14165550142"), ("+14165550142", "+14165550142"),
     ("(416) 555-0142", "+14165550142"), ("+44 20 7946 0958", "+442079460958"), ("", None), (None, None)],
)
def test_to_e164(raw, want) -> None:
    from app.services.owner_profile_sync import to_e164

    assert to_e164(raw) == want


@pytest.mark.asyncio
async def test_owner_phone_digits_only_input_is_stored_and_pushed_as_e164(world) -> None:
    res = await _patch(world, world.owner_id, mobile_phone="4165550142")
    assert res.person.mobile_phone == "+14165550142"  # owner's People value is stored E.164
    assert (await _owner_profile(world)).phone == "+14165550142"


async def test_platform_phone_is_work_first_else_mobile_and_ignores_legacy_phone(world) -> None:
    """Same request the People form sends: phone rows -> mobile_phone / work_phone (legacy phone untouched)."""
    await _patch(world, world.owner_id, mobile_phone="4165550142", work_phone=None, home_phone=None)
    assert (await _owner_profile(world)).phone == "+14165550142"
    await _patch(world, world.owner_id, mobile_phone="4165550142", work_phone="(905) 555-0100")
    assert (await _owner_profile(world)).phone == "+19055550100"  # work wins
    await _patch(world, world.owner_id, work_phone="+19055550111")
    assert (await _owner_profile(world)).phone == "+19055550111"
    await _patch(world, world.owner_id, work_phone=None)
    assert (await _owner_profile(world)).phone == "+14165550142"  # back to mobile
    before = (await _owner_profile(world)).phone
    await _patch(world, world.owner_id, phone="+15550009999")  # legacy field: no sync
    assert (await _owner_profile(world)).phone == before


async def test_non_owner_phone_edit_changes_nothing_on_platform_and_is_not_normalised(world) -> None:
    before = (await _owner_profile(world)).phone
    res = await _patch(world, world.other_id, mobile_phone="4165551234", work_phone="9055551234")
    assert res.person.mobile_phone == "4165551234"  # only the owner's numbers are normalised on save
    assert (await _owner_profile(world)).phone == before
