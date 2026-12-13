"""Item 8a: no default role; one approve check that lists everything. Demo, rolled back (see item 4's test)."""
from __future__ import annotations

from datetime import date, timedelta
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

from app.services import hiring_terms  # noqa: E402

PAY = PersonCompensationSetupWrite(gross_calc_type="PERCENT_REVENUE", percent_rate="0.75", settlement_frequency="WEEKLY")


async def _check(application, kw):
    out = await onboarding.get_approve_check(
        int(application.id), tenant_id=kw["tenant_id"], current_user=kw["current_user"], db=kw["db"])
    return out, {i.code: i.level for i in out.items}


async def _approve(application, kw, **extra):
    return await onboarding.approve_person_application(int(application.id), tenant_slug="demo", **kw, **extra)


def _stage_3(application) -> None:
    """Hiring stage 3 (Onboarding MASTER section 1.0): screening done and HR has approved the application (still a draft)."""
    application.intake_review_audit = [{"event": hiring_terms.EVENT_RECOMMENDED}, {"event": hiring_terms.EVENT_APPLICATION_APPROVED}]


def _only_compensation_gaps(items) -> bool:
    return bool(items) and all(c.startswith("compensation:") and level == "MUST_FIX" for c, level in items)


async def _people(db) -> int:
    return await db.scalar(select(func.count()).select_from(Person))


@pytest.mark.asyncio
async def test_invite_without_a_role_has_none_and_the_check_asks_for_it(monkeypatch):
    async with _submitted_application(monkeypatch) as (db, application, kw):
        monkeypatch.setattr(invites, "queue_department_email", AsyncMock(return_value=__import__("app.services.email_send.department", fromlist=["Queued"]).Queued(1, "queued", None)))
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
        # (The employment kind is no longer a separate item: it is the pay type inside compensation:<field>.)
        # Every problem is listed at once. Since the stage-3 rule, "compensation is incomplete" is the itemised
        # compensation:<field> list and the application must be approved first.
        compensation = {c: l for c, l in levels.items() if c.startswith("compensation:")}
        assert _only_compensation_gaps(compensation.items())
        assert {c: l for c, l in levels.items() if c not in compensation} == {
            "role_required": "MUST_FIX", "first_name_missing": "MUST_FIX",
            "last_name_missing": "MUST_FIX", "email_missing": "MUST_FIX", "application_not_approved": "MUST_FIX",
            "emergency_contact_missing": "IGNORABLE", "document_missing:mvr": "REQUESTABLE",
        }


@pytest.mark.asyncio
async def test_open_must_fix_refuses_even_when_ignored_and_writes_nothing(monkeypatch):
    async with _submitted_application(monkeypatch) as (db, application, kw):
        mint = onboarding.assign_employee_number_on_first_approve  # stubbed by the helper
        application.requested_role_code = None
        await db.commit()
        before = await _people(db)
        _, levels = await _check(application, kw)
        must_fix = sorted(c for c, level in levels.items() if level == "MUST_FIX")
        assert "role_required" in must_fix and "application_not_approved" in must_fix
        everything = PersonApplicationApproveRequest(ignored_codes=must_fix)  # naming every MUST_FIX as ignored changes nothing
        with pytest.raises(HTTPException) as refused:
            await _approve(application, kw, body=everything)
        assert refused.value.status_code == 409 and refused.value.detail["code"] == "approve_check_failed"
        assert {i["code"] for i in refused.value.detail["items"] if i["level"] == "MUST_FIX"} == set(must_fix)
        mint.assert_not_awaited()
        await db.refresh(application)
        assert (await _people(db), application.status, application.person_id) == (before, "SUBMITTED", None)


@pytest.mark.asyncio
async def test_missing_compensation_refuses_even_when_named_as_ignored(monkeypatch):
    async with _submitted_application(monkeypatch) as (db, application, kw):
        _stage_3(application)  # approved application, compensation not saved yet: only compensation gaps remain
        await db.commit()
        _, levels = await _check(application, kw)
        gaps = {c: l for c, l in levels.items() if c.startswith("compensation:")}
        assert gaps and _only_compensation_gaps(gaps.items())
        before = await _people(db)
        for body in (None, PersonApplicationApproveRequest(ignored_codes=sorted(gaps))):
            with pytest.raises(HTTPException) as refused:
                await _approve(application, kw, body=body)
            assert refused.value.status_code == 409
            assert _only_compensation_gaps([(i["code"], i["level"]) for i in refused.value.detail["items"] if i["level"] == "MUST_FIX"])
            await db.refresh(application)
        assert (await _people(db), application.status) == (before, "SUBMITTED")


@pytest.mark.asyncio
async def test_pre_8b_items_do_not_refuse_and_are_audited(monkeypatch):
    async with _submitted_application(monkeypatch) as (db, application, kw):
        intake = {k: v for k, v in application.intake_payload.items() if not k.startswith("emergency_contact")}
        application.intake_payload = {**intake, "documents": {"mvr": {"requested_at": "2026-12-03T00:00:00+00:00"}}}
        await db.commit()
        _stage_3(application)
        today = date.today()
        terms = hiring_terms.HiringTerms(
            method="salary", salary="60000", currency="CAD", hire_date=today + timedelta(days=7),
            start_date=today + timedelta(days=7), frequency="BIWEEKLY", province="Ontario", overtime="40")
        hiring_terms.save_terms(application, terms, today)
        await db.commit()
        assert hiring_terms.missing(application, hiring_terms.read_terms(application), today) == []
        await _approve(application, kw)
        await db.refresh(application)
        assert application.status == "APPROVED" and application.person_id is not None
        context = await db.scalar(select(AuditEvent.context_json).where(
            AuditEvent.action == "application_approved", AuditEvent.entity_id == str(application.id)))
        assert context["ignored_codes"] == []
        assert context["auto_ignored_pre_8b"] == ["document_missing:mvr", "emergency_contact_missing"]
