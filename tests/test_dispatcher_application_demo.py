"""Dispatcher version of the ONE applicant application, through the real HTTP routes on the demo company.

Owner 2026-12-12 (docs/owner_instructions/2026-12-12-dispatcher-application-role-config.md). Every application it
creates is tagged source='dispatcher_role_test' and removed afterwards (rows, tokens, stored files)."""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("ALLOW_TENANT_RESOLUTION_SHORTCUTS", "true")

from app.core.db_url import to_async_pg_url
from app.core.storage import purge_applicant_dl_application
from app.main import app
from app.models.application_access_token import ApplicationAccessToken
from app.models.person_application import PersonApplication
from app.schemas.application_onboarding import ApplicationOnboardingStatus
from tests.support.integration_isolation import INTEGRATION_AUTH_HOST, integration_tenant_slug
from tests.support.tenant_test_ids import platform_tenant_id_for_slug

SOURCE = "dispatcher_role_test"
BASE = "/api/v1/application-onboarding/applicant/application"
AUTH_HEADERS = {"host": INTEGRATION_AUTH_HOST}


def _tenant_async_url() -> str | None:
    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    return to_async_pg_url(raw) if raw else None


pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(_tenant_async_url() is None, reason="tenant DB URL required"),
]


@pytest.fixture(autouse=True)
def _bypass_auth():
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
async def tenant_id():
    return await platform_tenant_id_for_slug()


@pytest.fixture
async def session():
    engine = create_async_engine(_tenant_async_url(), pool_pre_ping=True)
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    try:
        async with Session() as s:
            yield s
    finally:
        await engine.dispose()


@pytest.fixture(autouse=True)
async def _cleanup(session: AsyncSession, tenant_id: int):
    yield
    await session.rollback()
    ids = list(
        (await session.execute(select(PersonApplication.id).where(PersonApplication.tenant_id == tenant_id, PersonApplication.source == SOURCE))).scalars()
    )
    for app_id in ids:
        purge_applicant_dl_application(integration_tenant_slug(), int(app_id), module="applicant_docs")
    await session.execute(delete(ApplicationAccessToken).where(ApplicationAccessToken.application_id.in_(ids or [-1])))
    await session.execute(delete(PersonApplication).where(PersonApplication.id.in_(ids or [-1])))
    await session.commit()


async def _invite(session: AsyncSession, tenant_id: int, application_type: str, email: str) -> tuple[int, str]:
    row = PersonApplication(
        tenant_id=tenant_id,
        source=SOURCE,
        status=ApplicationOnboardingStatus.DRAFT.value,
        requested_role_code=application_type,
        application_type=application_type,
        intake_payload={
            "email": email,
            "step": "dl_upload",
            "form_country_default": "CA",
            "form_region_default": "ON",
        },
    )
    session.add(row)
    await session.flush()
    token = f"test_token_{uuid.uuid4().hex}"
    session.add(
        ApplicationAccessToken(
            tenant_id=tenant_id, application_id=row.id, token=token, token_hash=None,
            expires_at=datetime.now(timezone.utc) + timedelta(days=1), revoked_at=None,
        )
    )
    await session.commit()
    return int(row.id), token


PERSON = {
    "first_name": "Priya", "last_name": "Raman", "middle_name": "Anne", "date_of_birth": "1992-04-18",
    "ssn": "046454286", "nationality": "Canadian", "sex": "F", "height": "165 cm",
    "address_street": "212 Lakeshore Rd E", "address_city": "Mississauga", "address_region": "ON",
    "address_postal": "L5G 1G6", "address_country": "CA", "phone": "+14165550142",
    "emergency_contact_name": "Arun Raman", "emergency_contact_relationship": "Brother", "emergency_contact_phone": "+14165550177",
    "dispatch_years_experience": "3-5", "dispatch_systems_used": "McLeod, DAT load board",
    "jobs": [{"company_name": "Northbridge Freight", "position_title": "Dispatcher", "start_date": "2019-03-01", "city_state": "Brampton, ON"}],
    "refs": [
        {"full_name": "Dana Whitfield", "phone": "+14165550101", "relationship": "Supervisor"},
        {"full_name": "Marcus Lee", "email": "marcus.lee@northbridgefreight.example", "relationship": "Colleague"},
    ],
    "agree_info_accurate": True, "agree_background_check": True, "agree_dot_compliance": True,
}
LICENCE = {"driver_license_number": "R5521-70466-80418", "license_region": "ON", "license_expiry": "2030-04-18", "license_issuing_country": "CA"}
PHOTO = {
    "no_drivers_licence": "yes", "photo_id_type": "ontario_photo_card", "photo_id_issued_by": "Ontario",
    "photo_id_number": "A4412-88120", "photo_id_expiry": "2031-06-30",
}
def _jpeg() -> bytes:
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (320, 200), (210, 214, 220)).save(buf, "JPEG")
    return buf.getvalue()


JPEG = _jpeg()


async def _save(client: AsyncClient, token: str, intake: dict, submit: bool = False):
    return await client.post(f"{BASE}/intake?token={token}", json={"intake_payload": intake, "submit": submit}, headers=AUTH_HEADERS)


async def _upload(client: AsyncClient, token: str, doc_type: str):
    return await client.post(
        f"{BASE}/document-upload?token={token}", data={"doc_type": doc_type},
        files={"file": ("id.jpg", JPEG, "image/jpeg")}, headers=AUTH_HEADERS,
    )


async def test_role_config_is_served_with_the_application(client, session, tenant_id) -> None:
    _, tok = await _invite(session, tenant_id, "DISPATCHER", "priya.raman@dispatch-test.example")
    cfg = (await client.get(f"{BASE}?token={tok}", headers=AUTH_HEADERS)).json()["role_config"]
    assert cfg["application_type"] == "DISPATCHER" and cfg["no_licence_option"] is True
    _, dtok = await _invite(session, tenant_id, "DRIVER", "sam.okafor@dispatch-test.example")
    dcfg = (await client.get(f"{BASE}?token={dtok}", headers=AUTH_HEADERS)).json()["role_config"]
    assert dcfg["hidden"] == [] and dcfg["no_licence_option"] is False and dcfg["driving"] is True


async def test_dispatcher_submits_with_a_licence_and_is_company_payroll(client, session, tenant_id) -> None:
    app_id, tok = await _invite(session, tenant_id, "DISPATCHER", "priya.raman@dispatch-test.example")
    r = await _save(client, tok, {**PERSON, **LICENCE}, submit=True)  # no Class, Restrictions, Conditions, Height needed
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "SUBMITTED"
    assert body["intake_payload"]["driver_pay_type"] == "payroll"  # forced by the config, never asked
    assert body["intake_payload"]["dispatch_years_experience"] == "3-5"
    assert body["tax_id_on_file"] is True and "ssn" not in body["intake_payload"]


async def test_dispatcher_without_licence_uses_the_photo_id(client, session, tenant_id) -> None:
    _, tok = await _invite(session, tenant_id, "DISPATCHER", "amelia.chen@dispatch-test.example")
    person = {**PERSON, "first_name": "Amelia", "last_name": "Chen"}
    r = await _save(client, tok, {**person, **PHOTO}, submit=True)
    assert r.status_code == 400 and "front" in r.json()["detail"]
    assert (await _upload(client, tok, "photo_id_front")).status_code == 200
    r = await _save(client, tok, {**person, **PHOTO}, submit=True)
    assert r.status_code == 400 and "back" in r.json()["detail"]  # an Ontario Photo Card has a back
    assert (await _upload(client, tok, "photo_id_back")).status_code == 200
    r = await _save(client, tok, {**person, **PHOTO}, submit=True)
    assert r.status_code == 200, r.text
    docs = r.json()["intake_payload"]["documents"]
    assert "photo_id_front" in docs and "photo_id_back" in docs


async def test_passport_needs_no_back(client, session, tenant_id) -> None:
    _, tok = await _invite(session, tenant_id, "DISPATCHER", "tomas.silva@dispatch-test.example")
    person = {**PERSON, "first_name": "Tomas", "last_name": "Silva"}
    assert (await _upload(client, tok, "photo_id_front")).status_code == 200
    r = await _save(client, tok, {**person, **PHOTO, "photo_id_type": "passport"}, submit=True)
    assert r.status_code == 200, r.text


async def test_dispatcher_sin_is_required_and_a_missing_one_says_so(client, session, tenant_id) -> None:
    _, tok = await _invite(session, tenant_id, "DISPATCHER", "nora.baker@dispatch-test.example")
    person = {k: v for k, v in PERSON.items() if k != "ssn"}
    r = await _save(client, tok, {**person, **LICENCE}, submit=True)
    assert r.status_code == 400 and "SIN" in r.json()["detail"]


async def test_document_slots_follow_the_role_config(client, session, tenant_id) -> None:
    _, tok = await _invite(session, tenant_id, "DISPATCHER", "luis.ortega@dispatch-test.example")
    assert (await _upload(client, tok, "resume")).status_code == 200
    assert (await _upload(client, tok, "dot_medical")).status_code == 400  # hidden for this role
    _, dtok = await _invite(session, tenant_id, "DRIVER", "sam.okafor@dispatch-test.example")
    assert (await _upload(client, dtok, "dot_medical")).status_code == 200  # DRIVER unchanged
    assert (await _upload(client, dtok, "resume")).status_code == 400
    assert (await _upload(client, dtok, "photo_id_front")).status_code == 400


async def test_driver_submit_checks_are_unchanged(client, session, tenant_id) -> None:
    _, tok = await _invite(session, tenant_id, "DRIVER", "sam.okafor@dispatch-test.example")
    person = {k: v for k, v in PERSON.items() if k != "ssn"}
    r = await _save(client, tok, {**person, "address_country": "US", "address_postal": "75001"}, submit=True)
    assert r.status_code == 400 and "Social Security number or SIN" in r.json()["detail"]
    r = await _save(client, tok, {**PERSON, "address_country": "US", "address_region": "TX", "address_postal": "75001", "zip_code": "75001"}, submit=True)
    assert r.status_code == 200, r.text  # no licence check at submit for DRIVER, and the US address is allowed
    assert r.json()["intake_payload"].get("driver_pay_type") in (None, "")  # not forced for DRIVER


@pytest.mark.parametrize("role", ["HR", "MECHANIC", "PAYROLL", "SAFETY", "OFFICE_ADMIN", "OTHER"])
async def test_other_roles_open_and_save_the_general_experience_section(client, session, tenant_id, role) -> None:
    _, tok = await _invite(session, tenant_id, role, "morgan.ellis@dispatch-test.example")
    cfg = (await client.get(f"{BASE}?token={tok}", headers=AUTH_HEADERS)).json()["role_config"]
    assert cfg["application_type"] == role and cfg["extra_sections"][0]["title"] == "Experience"
    r = await _save(client, tok, {"first_name": "Morgan", "last_name": "Ellis", "role_years_experience": "1-2", "role_skills_used": "Sage 50, WSIB"}, submit=False)
    assert r.status_code == 200, r.text
    body = (await client.get(f"{BASE}?token={tok}", headers=AUTH_HEADERS)).json()
    assert body["intake_payload"]["role_years_experience"] == "1-2"
