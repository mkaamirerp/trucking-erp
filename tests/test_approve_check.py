"""Item 8a: no default role; one approve check that lists everything. Demo, rolled back (see item 4's test)."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select

from app.models.tenant_audit_event import AuditEvent
from app.models.person import Person
from app.models.person_application import PersonApplication
from app.routers import application_onboarding as onboarding
from app.routers import application_onboarding_admin as invites
from app.schemas.application_onboarding import PersonApplicationApproveRequest
from app.schemas.person_compensation_setup import PersonCompensationSetupWrite
from tests.test_application_compensation_after_approval import _submitted_application

PAY = PersonCompensationSetupWrite(gross_calc_type="PERCENT_REVENUE", percent_rate="0.75", settlement_frequency="WEEKLY")


async def _check(application, kw):
    out = await onboarding.get_approve_check(
        int(application.id), tenant_id=kw["tenant_id"], current_user=kw["current_user"], db=kw["db"])
    return out, {i.code: i.level for i in out.items}


async def _approve(application, kw, **extra):
    return await onboarding.approve_person_application(int(application.id), tenant_slug="demo", **kw, **extra)


async def _people(db) -> int:
    return await db.scalar(select(func.count()).select_from(Person))


@pytest.mark.asyncio
async def test_invite_without_a_role_has_none_and_the_check_asks_for_it(monkeypatch):
    async with _submitted_application(monkeypatch) as (db, application, kw):
        monkeypatch.setattr(invites, "send_onboarding_invite_email", AsyncMock())
        platform_db = AsyncMock()
        platform_db.add = MagicMock()
        platform_db.scalar = AsyncMock(return_value=None)

        async def invite(**body):
            out = await invites.create_invite_link(
                MagicMock(base_url="https://demo.example.test/"), invites.InviteLinkRequest(**body),
                tenant_id=kw["tenant_id"], current_user=kw["current_user"], db=db, platform_db=platform_db)
            return await db.get(PersonApplication, out.application_id)

        suffix = application.intake_payload["last_name"]
        created = await invite(email=f"test-norole-{suffix}@example.com")
        await db.refresh(created)
        assert created.requested_role_code is None
        out, levels = await _check(created, kw)
        assert not out.ready and levels["role_required"] == "MUST_FIX"
        picked = await invite(email=f"test-picked-{suffix}@example.com", application_type="DISPATCHER")
        assert picked.requested_role_code == "DISPATCHER"


@pytest.mark.asyncio
async def test_check_returns_every_problem_at_once_for_a_non_driver(monkeypatch):
    async with _submitted_application(monkeypatch) as (db, application, kw):
        assert application.requested_role_code == "DISPATCHER"
        application.intake_payload = {"documents": {"mvr": {"requested_at": "2026-12-03T00:00:00+00:00"}}}
        application.requested_role_code = None
        await db.commit()
        out, levels = await _check(application, kw)
        assert not out.ready
        assert levels == {
            "role_required": "MUST_FIX", "employment_kind_missing": "MUST_FIX", "first_name_missing": "MUST_FIX",
            "last_name_missing": "MUST_FIX", "email_missing": "MUST_FIX", "compensation_incomplete": "MUST_FIX",
            "emergency_contact_missing": "IGNORABLE", "document_missing:mvr": "REQUESTABLE",
        }


@pytest.mark.asyncio
async def test_open_must_fix_refuses_even_when_ignored_and_writes_nothing(monkeypatch):
    async with _submitted_application(monkeypatch) as (db, application, kw):
        mint = onboarding.assign_employee_number_on_first_approve  # stubbed by the helper
        application.requested_role_code = None
        await db.commit()
        before = await _people(db)
        everything = PersonApplicationApproveRequest(ignored_codes=["role_required", "compensation_incomplete"])
        with pytest.raises(HTTPException) as refused:
            await _approve(application, kw, body=everything)
        assert refused.value.status_code == 409 and refused.value.detail["code"] == "approve_check_failed"
        assert {i["code"] for i in refused.value.detail["items"]} == {"role_required", "compensation_incomplete"}
        mint.assert_not_awaited()
        await db.refresh(application)
        assert (await _people(db), application.status, application.person_id) == (before, "SUBMITTED", None)


@pytest.mark.asyncio
async def test_missing_compensation_refuses_even_when_named_as_ignored(monkeypatch):
    async with _submitted_application(monkeypatch) as (db, application, kw):
        before = await _people(db)
        for body in (None, PersonApplicationApproveRequest(ignored_codes=["compensation_incomplete"])):
            with pytest.raises(HTTPException) as refused:
                await _approve(application, kw, body=body)
            assert refused.value.status_code == 409
            assert [(i["code"], i["level"]) for i in refused.value.detail["items"]] == [
                ("compensation_incomplete", "MUST_FIX")]
            await db.refresh(application)
        assert (await _people(db), application.status) == (before, "SUBMITTED")


@pytest.mark.asyncio
async def test_pre_8b_items_do_not_refuse_and_are_audited(monkeypatch):
    async with _submitted_application(monkeypatch) as (db, application, kw):
        intake = {k: v for k, v in application.intake_payload.items() if not k.startswith("emergency_contact")}
        application.intake_payload = {**intake, "documents": {"mvr": {"requested_at": "2026-12-03T00:00:00+00:00"}}}
        await db.commit()
        await onboarding.put_application_compensation_setup(application.id, PAY, **kw)
        await db.refresh(application)
        await _approve(application, kw)
        await db.refresh(application)
        assert application.status == "APPROVED" and application.person_id is not None
        context = await db.scalar(select(AuditEvent.context_json).where(
            AuditEvent.action == "application_approved", AuditEvent.entity_id == str(application.id)))
        assert context["ignored_codes"] == []
        assert context["auto_ignored_pre_8b"] == ["document_missing:mvr", "emergency_contact_missing"]
