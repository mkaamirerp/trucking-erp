"""A failed licence renewal leaves the previous credential and documents authoritative and removes unreferenced copies.
Runs on Demo inside an outer transaction that is rolled back (no data is left behind)."""
import io
import os
import uuid
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from PIL import Image
from sqlalchemy import func, select

import app.models.application_access_token  # noqa: F401  (register mappers PersonApplication needs)
from app.models.person import PEOPLE_STATUS_ACTIVE, Person
from app.models.person_credential import CREDENTIAL_TYPE_CDL, PersonCredential
from app.models.people_document import PeopleDocument
from app.routers import people_directory as pd
from app.services import people_licence_renewal as plr


def _png() -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (800, 500), "white").save(b, "PNG")
    return b.getvalue()


@pytest.mark.asyncio
async def test_failed_renewal_keeps_old_credential_and_cleans_staged_copies(monkeypatch):
    from sqlalchemy import delete

    from app.core.database import AsyncSessionLocal
    from app.deps.tenant_db import open_tenant_session_by_id
    from app.models.platform import PlatformTenant

    async with AsyncSessionLocal() as pdb:
        t = await pdb.scalar(select(PlatformTenant).where(PlatformTenant.slug == (os.environ.get("TRUCKERP_TEST_TENANT_SLUG") or "demo")))
    tenant_id, tenant_slug = int(t.id), t.slug
    actor = 1
    async for db in open_tenant_session_by_id(tenant_id):
        person = Person(tenant_id=tenant_id, first_name="Renata", last_name="Okafor-" + uuid.uuid4().hex[:6],
                        status=PEOPLE_STATUS_ACTIVE, email=f"renata.{uuid.uuid4().hex[:6]}@example.com")
        db.add(person)
        await db.flush()
        pid = int(person.id)
        db.add(PersonCredential(tenant_id=tenant_id, person_id=pid, credential_type=CREDENTIAL_TYPE_CDL,
                                number="R1111-22222-33333", region="ON", country="CA", class_="AZ",
                                issue_date=date(2020, 1, 1), expiry_date=date(2026, 1, 1), is_current=True))
        await db.commit()
        try:
            staged = await plr.read_licence_images(tenant_id=tenant_id, tenant_slug=tenant_slug, person_id=pid,
                                                   back=_png(), front=_png())

            async def boom(*a, **k):
                raise RuntimeError("storage or database failure")

            monkeypatch.setattr("app.services.people_directory.documents.retire_superseded_people_dl_documents", boom)
            body = pd.LicenceRenewalRequest(
                driver_license_number="R1111-22222-44444", license_expiry=date(2031, 1, 1),
                license_issue_date=date(2026, 12, 1), license_region="ON", cdl_class="AZ",
                staged_front_token=staged["staged_front_token"], staged_back_token=staged["staged_back_token"],
                manual_identity_verification_reason="Checked the card against the employee file at the desk.")
            req = MagicMock()
            req.client.host = "127.0.0.1"
            req.headers = {}
            req.state = SimpleNamespace(request_id=None)
            with pytest.raises(RuntimeError):
                await pd.renew_person_licence(
                    pid, body, req, tenant_id=tenant_id, tenant_slug=tenant_slug,
                    current_user=SimpleNamespace(role="TENANT_ADMIN", member_id=actor), db=db)
            rows = (await db.scalars(select(PersonCredential).where(
                PersonCredential.person_id == pid, PersonCredential.credential_type == CREDENTIAL_TYPE_CDL))).all()
            assert len(rows) == 1 and rows[0].number == "R1111-22222-33333" and rows[0].is_current
            assert await db.scalar(select(func.count()).select_from(PeopleDocument).where(PeopleDocument.person_id == pid)) == 0
            from app.core.storage import get_durable_storage
            assert get_durable_storage().list_keys(f"{tenant_slug}/people_docs/person/{pid}/doc") == []
        finally:
            await db.rollback()
            keys = [plr.open_stage(tok, tenant_id=tenant_id, tenant_slug=tenant_slug, person_id=pid, side=sd)["k"]
                    for sd, tok in (("front", staged["staged_front_token"]), ("back", staged["staged_back_token"]))] if "staged" in dir() else []
            plr.discard_staged(tenant_slug, keys)
            await db.execute(delete(PersonCredential).where(PersonCredential.person_id == pid))
            await db.execute(delete(Person).where(Person.id == pid))
            await db.commit()
