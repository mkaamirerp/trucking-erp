"""AGY P1-07: email-only invites; a failed approval takes no Employee ID and leaves no files. Demo; database writes
are rolled back (see item 4's test) and files go to the test container's temporary storage.

``nextval`` is intercepted in every approval here, so these tests never use up a real demo Employee ID."""
from __future__ import annotations

from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select, text

from app.core.database import engine as platform_engine
from app.core.storage import get_durable_storage, get_staging_storage
from app.models.people_document import PeopleDocument
from app.models.people_document_file import PeopleDocumentFile
from app.models.person import Person
from app.routers import application_onboarding as onboarding
from app.routers import application_onboarding_admin as invites
from app.schemas.application_onboarding import ApplicantApplicationUpdate, ApplicantIntakeRequest
from app.schemas.person_compensation_setup import PersonCompensationSetupWrite
from app.services.people_directory import approval
from tests.test_application_compensation_after_approval import _submitted_application

PAY = PersonCompensationSetupWrite(gross_calc_type="PERCENT_REVENUE", percent_rate="0.75", settlement_frequency="WEEKLY")
FAKE_ID = 987654321


def test_invite_needs_an_email():
    # The route's body model; FastAPI answers 422 when it does not validate.
    with pytest.raises(ValidationError, match="email"):
        invites.InviteLinkRequest(phone="+15195550142")
    with pytest.raises(ValidationError, match="Email is required"):
        invites.InviteLinkRequest(email="  ", phone="+15195550142")


@pytest.mark.asyncio
async def test_invite_with_email_works_and_keeps_phone_as_contact(monkeypatch):
    async with _submitted_application(monkeypatch) as (db, application, kw):
        monkeypatch.setattr(invites, "queue_department_email", AsyncMock(return_value=__import__("app.services.email_send.department", fromlist=["Queued"]).Queued(1, "queued", None)))
        platform_db = AsyncMock()
        platform_db.add = MagicMock()
        platform_db.scalar = AsyncMock(return_value=None)
        email = f"test-invite-{application.intake_payload['last_name']}@example.com"
        out = await invites.create_invite_link(
            MagicMock(base_url="https://demo.example.test/"),
            invites.InviteLinkRequest(email=email, phone="+15195550142"),
            tenant_id=kw["tenant_id"], current_user=kw["current_user"], db=db, platform_db=platform_db,
        )
        assert out.email_sent
        created = await db.get(type(application), out.application_id)
        assert (created.intake_payload["email"], created.intake_payload["phone"]) == (email, "+15195550142")


@asynccontextmanager
async def _approvable(monkeypatch, documents: dict[str, bool]):
    """A SUBMITTED application with pay saved and the given documents (True = the file is really there)."""
    async with _submitted_application(monkeypatch) as (db, application, kw):
        monkeypatch.setattr(onboarding, "assign_employee_number_on_first_approve",
                            approval.assign_employee_number_on_first_approve)  # the real one
        minted: list[str] = []
        real_execute = db.execute

        async def execute(statement, *args, **kwargs):
            if "nextval('people_employee_number_seq')" in str(statement):
                minted.append("nextval")
                return MagicMock(scalar_one=lambda: FAKE_ID)
            return await real_execute(statement, *args, **kwargs)

        monkeypatch.setattr(db, "execute", execute)
        await onboarding.put_application_compensation_setup(application.id, PAY, **kw)
        slots = {}
        for doc_type, present in documents.items():
            if present:
                stored = await get_staging_storage().save_bytes(
                    "demo", "applicant_docs", "application", application.id, b"TEST-DOC",
                    filename_hint=f"{doc_type}.pdf", content_type="application/pdf")
                key = stored.storage_key
            else:
                key = f"demo/applicant_docs/application/{application.id}/missing.pdf"
            slots[doc_type] = {"storage_key": key, "original_filename": f"{doc_type}.pdf"}
        application.intake_payload = {**application.intake_payload, "documents": slots}
        await db.commit()
        yield db, application, kw, minted, slots


async def _sequence(db):
    return (await db.execute(text("select last_value, is_called from people_employee_number_seq"))).one()


def _on_durable(slots) -> list[bool]:
    return [get_durable_storage().exists(s["storage_key"], "applicant_docs", "demo") for s in slots.values()]


@pytest.mark.asyncio
async def test_failed_validation_takes_no_employee_id_and_copies_nothing(monkeypatch):
    async with _approvable(monkeypatch, {"dot_medical": True, "mvr": False}) as (db, application, kw, minted, slots):
        before = await _sequence(db)
        with pytest.raises(HTTPException) as refused:
            await onboarding.approve_person_application(int(application.id), tenant_slug="demo", **kw)
        assert refused.value.detail["code"] == "approval_document_copy_failed"
        assert minted == [] and await _sequence(db) == before
        assert _on_durable(slots) == [False, False]


@pytest.mark.asyncio
async def test_failure_after_copying_deletes_the_copied_files(monkeypatch):
    async with _approvable(monkeypatch, {"dot_medical": True}) as (db, application, kw, minted, slots):
        copied: list[tuple[str, str]] = []

        async def fail(session, **_):
            rows = await session.scalars(select(PeopleDocumentFile.storage_key).order_by(PeopleDocumentFile.id.desc()).limit(1))
            copied.append((rows.one(), "people_docs"))
            assert get_durable_storage().exists(copied[0][0], "people_docs", "demo") and _on_durable(slots) == [True]
            raise RuntimeError("TEST hire packet failure")

        monkeypatch.setattr(onboarding, "insert_people_hire_packet_on_approve", fail)
        with pytest.raises(RuntimeError, match="TEST hire packet"):
            await onboarding.approve_person_application(int(application.id), tenant_slug="demo", **kw)
        assert not get_durable_storage().exists(copied[0][0], "people_docs", "demo")
        assert _on_durable(slots) == [False]
        assert get_staging_storage().exists(slots["dot_medical"]["storage_key"], "applicant_docs", "demo")


@pytest.mark.asyncio
async def test_successful_approval_gets_an_employee_id_and_its_documents(monkeypatch):
    async with _approvable(monkeypatch, {"dot_medical": True}) as (db, application, kw, minted, slots):
        await onboarding.approve_person_application(int(application.id), tenant_slug="demo", **kw)
        await db.refresh(application)
        person = await db.get(Person, application.person_id)
        assert minted == ["nextval"] and person.employee_number == FAKE_ID
        key = await db.scalar(
            select(PeopleDocumentFile.storage_key)
            .join(PeopleDocument, PeopleDocument.id == PeopleDocumentFile.people_document_id)
            .where(PeopleDocument.person_id == person.id))
        assert get_durable_storage().read_bytes(key, "people_docs", "demo") == b"TEST-DOC"


@pytest.mark.asyncio
@pytest.mark.parametrize("committed", [True, False])
async def test_failed_commit_deletes_files_only_when_the_approval_did_not_commit(monkeypatch, committed):
    async with _approvable(monkeypatch, {"dot_medical": True}) as (db, application, kw, minted, slots):
        monkeypatch.setattr(onboarding, "_approval_may_have_committed", AsyncMock(return_value=committed))
        monkeypatch.setattr(db, "commit", AsyncMock(side_effect=RuntimeError("TEST commit failure")))
        with pytest.raises(RuntimeError, match="TEST commit"):
            await onboarding.approve_person_application(int(application.id), tenant_slug="demo", **kw)
        assert _on_durable(slots) == [committed]


@pytest.mark.asyncio
async def test_commit_check_says_no_for_an_application_that_was_never_approved(monkeypatch):
    async with _submitted_application(monkeypatch) as (db, application, kw):
        # Read on a new connection, which cannot see this rolled-back application.
        platform_engine.sync_engine.dispose(close=False)
        assert await onboarding._approval_may_have_committed(kw["tenant_id"], int(application.id)) is False
        await platform_engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("route", ["application", "intake"])
async def test_submit_requires_an_email_and_a_draft_does_not(monkeypatch, route):
    app_row = SimpleNamespace(id=1, tenant_id=1, status="DRAFT", intake_payload={}, application_type="OFFICE")
    monkeypatch.setattr(onboarding, "_get_application_by_token", AsyncMock(return_value=app_row))
    monkeypatch.setattr(onboarding, "_get_application_and_access_by_token",
                        AsyncMock(return_value=(app_row, SimpleNamespace(purpose="invite"))))
    monkeypatch.setattr(onboarding, "_guard_applicant_intake_email", AsyncMock())
    monkeypatch.setattr(onboarding, "_person_application_to_out", lambda a, **_: "saved")

    async def call(submit: bool):
        if route == "application":
            return await onboarding.update_applicant_application(
                ApplicantApplicationUpdate(first_name="TEST", submit=submit), token="t", tenant_id=1, db=AsyncMock())
        return await onboarding.save_applicant_intake(
            ApplicantIntakeRequest(intake_payload={"first_name": "TEST"}, submit=submit),
            token="t", tenant_id=1, db=AsyncMock())

    assert await call(False) == "saved"
    with pytest.raises(HTTPException) as refused:
        await call(True)
    assert (refused.value.status_code, refused.value.detail) == (400, "Email is required to submit the application.")
    assert app_row.status == "DRAFT"
