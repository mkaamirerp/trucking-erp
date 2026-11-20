"""Invite pre-check helpers and lookup precedence (unit)."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.models.person import PEOPLE_STATUS_ACTIVE, PEOPLE_STATUS_DISABLED
from app.routers.application_onboarding_admin import (
    InviteCheckApplication,
    InviteCheckPerson,
    InviteCheckResponse,
    InviteLinkRequest,
    RejectAgainRequest,
    _invite_lookup,
    _phone_digits,
)


def test_phone_digits_last_ten() -> None:
    assert _phone_digits("(519) 555-0142") == "5195550142"
    assert _phone_digits("+1 519 555 0142") == "5195550142"
    assert _phone_digits("5550142") == ""
    assert _phone_digits(None) == ""


@pytest.mark.asyncio
async def test_invite_lookup_clear_empty() -> None:
    db = AsyncMock()
    r = await _invite_lookup(db, 1, None, None)
    assert r.result == "clear"
    db.scalar.assert_not_called()


@pytest.mark.asyncio
async def test_invite_lookup_active_person_blocks_apps() -> None:
    person = SimpleNamespace(
        id=7,
        first_name="Ada",
        last_name="Lovelace",
        employee_number=42,
        status=PEOPLE_STATUS_ACTIVE,
        termination_date=None,
    )
    db = AsyncMock()
    db.scalar = AsyncMock(side_effect=[person, None])  # person, then the person's open application (none)
    r = await _invite_lookup(db, 1, "ada@example.com", None)
    assert r.result == "active_person"
    assert r.person is not None
    assert r.person.id == 7
    assert r.application is None
    assert db.scalar.await_count == 2


@pytest.mark.asyncio
async def test_invite_lookup_former_person() -> None:
    person = SimpleNamespace(
        id=3,
        first_name="Bob",
        last_name="Driver",
        employee_number=9,
        status=PEOPLE_STATUS_DISABLED,
        termination_date=datetime(2024, 6, 1, tzinfo=timezone.utc).date(),
    )
    db = AsyncMock()
    db.scalar = AsyncMock(side_effect=[person, None])
    r = await _invite_lookup(db, 1, "bob@example.com", None)
    assert r.result == "former_person"
    assert r.person is not None
    assert r.person.termination_date == "2024-06-01"
    assert db.scalar.await_count == 2


@pytest.mark.asyncio
async def test_invite_lookup_disabled_with_open_rehire_application() -> None:
    person = SimpleNamespace(
        id=3,
        first_name="Bob",
        last_name="Driver",
        employee_number=9,
        status=PEOPLE_STATUS_DISABLED,
        termination_date=datetime(2024, 6, 1, tzinfo=timezone.utc).date(),
    )
    open_rehire = SimpleNamespace(
        id=88,
        status="DRAFT",
        rejection_reason=None,
        reviewed_at=None,
        submitted_at=None,
    )
    db = AsyncMock()
    db.scalar = AsyncMock(side_effect=[person, open_rehire])
    r = await _invite_lookup(db, 1, "bob@example.com", None)
    assert r.result == "open_application"
    assert r.person is not None
    assert r.person.id == 3
    assert r.application is not None
    assert r.application.id == 88


@pytest.mark.asyncio
async def test_create_invite_link_409_when_open_rehire_application(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.routers import application_onboarding_admin as mod

    async def fake_lookup(*_args, **_kwargs):
        return InviteCheckResponse(
            result="open_application",
            person=InviteCheckPerson(
                id=3,
                name="Bob Driver",
                employee_number=9,
                status=PEOPLE_STATUS_DISABLED,
                termination_date="2024-06-01",
            ),
            application=InviteCheckApplication(id=88, status="DRAFT"),
        )

    monkeypatch.setattr(mod, "_invite_lookup", fake_lookup)
    request = MagicMock()
    request.base_url = "http://demo.localhost:8080/"
    body = InviteLinkRequest(email="bob@example.com", application_type="DRIVER")
    current_user = SimpleNamespace(role="TENANT_ADMIN", member_id=1)

    with pytest.raises(HTTPException) as exc:
        await mod.create_invite_link(
            request,
            body,
            tenant_id=1,
            current_user=current_user,
            db=AsyncMock(),
            platform_db=AsyncMock(),
        )
    assert exc.value.status_code == 409
    assert isinstance(exc.value.detail, dict)
    assert exc.value.detail.get("result") == "open_application"


@pytest.mark.asyncio
async def test_invite_lookup_open_application() -> None:
    open_app = SimpleNamespace(
        id=55,
        status="DRAFT",
        rejection_reason=None,
        reviewed_at=None,
        submitted_at=None,
    )

    async def _scalar(stmt):
        compiled = str(stmt)
        if "persons" in compiled or "people" in compiled.lower():
            return None
        if 'IN' in compiled or "draft" in compiled.lower() or "DRAFT" in compiled:
            return open_app
        return None

    db = AsyncMock()
    db.scalar = AsyncMock(side_effect=_scalar)
    r = await _invite_lookup(db, 1, "new@example.com", None)
    assert r.result == "open_application"
    assert r.application is not None
    assert r.application.id == 55


@pytest.mark.asyncio
async def test_invite_lookup_person_precedence_over_application() -> None:
    """Active person must win even if a matching application exists."""
    person = SimpleNamespace(
        id=1,
        first_name="Pat",
        last_name="Lee",
        employee_number=1,
        status=PEOPLE_STATUS_ACTIVE,
        termination_date=None,
    )
    db = AsyncMock()
    db.scalar = AsyncMock(side_effect=[person, None])
    r = await _invite_lookup(db, 1, "pat@example.com", "5195550142")
    assert r.result == "active_person"
    assert db.scalar.await_count == 2


def test_reject_again_reason_required() -> None:
    with pytest.raises(ValueError, match="reason"):
        RejectAgainRequest(rejection_reason="   ")


def test_reject_again_reason_trimmed() -> None:
    m = RejectAgainRequest(rejection_reason="  bad fit  ")
    assert m.rejection_reason == "bad fit"


def _person(**kw):
    base = dict(
        id=5, first_name="Attia", last_name="Amir", employee_number=None,
        status=PEOPLE_STATUS_ACTIVE, termination_date=None,
    )
    base.update(kw)
    return SimpleNamespace(**base)


@pytest.mark.asyncio
async def test_active_person_also_reports_their_open_application() -> None:
    open_app = SimpleNamespace(id=3, status="SUBMITTED", rejection_reason=None, reviewed_at=None, submitted_at=None)
    db = AsyncMock()
    db.scalar = AsyncMock(side_effect=[_person(), open_app])
    r = await _invite_lookup(db, 1, "attiaaamir@gmail.com", None)
    assert r.result == "active_person"
    assert r.person is not None and r.person.employee_number is None
    assert r.application is not None and r.application.id == 3 and r.application.status == "SUBMITTED"


@pytest.mark.asyncio
async def test_login_email_different_from_person_email_is_caught() -> None:
    db = AsyncMock()
    # no person by email/phone, then the login join finds the person
    db.scalar = AsyncMock(side_effect=[None, _person(id=9, employee_number=12)])
    r = await _invite_lookup(db, 1, "login.only@example.com", None)
    assert r.result == "login_exists"
    assert r.person is not None and r.person.id == 9 and r.person.employee_number == 12


@pytest.mark.asyncio
async def test_create_invite_link_409_when_only_a_login_matches(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.routers import application_onboarding_admin as mod

    async def _found(*_a, **_k):
        return mod.InviteCheckResponse(result="login_exists", person=mod._person_brief(_person()))

    monkeypatch.setattr(mod, "_invite_lookup", _found)
    admin = SimpleNamespace(role="TENANT_ADMIN")
    with pytest.raises(HTTPException) as exc:
        await mod.create_invite_link(
            MagicMock(), mod.InviteLinkRequest(email="x@example.com"), 1, admin, AsyncMock(), AsyncMock()
        )
    assert exc.value.status_code == 409 and exc.value.detail["result"] == "login_exists"


def test_within_one_edit() -> None:
    from app.routers.application_onboarding_admin import _within_one_edit as w

    assert w("attiaamir@gmail.com", "attiaaamir@gmail.com")  # one inserted letter
    assert w("abc@x.com", "abd@x.com")  # one substituted
    assert w("abcd@x.com", "abc@x.com")  # one deleted
    assert not w("abc@x.com", "abc@x.com")  # identical is not a near miss
    assert not w("abc@x.com", "xyz@x.com")
    assert not w("abc@x.com", "abcde@x.com")


@pytest.mark.asyncio
async def test_clear_result_suggests_a_one_typo_neighbour() -> None:
    def _rows(*emails):
        res = MagicMock()
        res.all.return_value = [(e,) for e in emails]
        return res

    db = AsyncMock()
    db.scalar = AsyncMock(return_value=None)  # no person, no login, no application
    db.execute = AsyncMock(side_effect=[_rows("elena@example.com"), _rows(), _rows("attiaaamir@gmail.com")])
    r = await _invite_lookup(db, 1, "attiaamir@gmail.com", None)
    assert r.result == "clear"
    assert r.suggestion is not None
    assert r.suggestion.email == "attiaaamir@gmail.com" and r.suggestion.source == "application"


@pytest.mark.asyncio
async def test_clear_result_without_neighbour_has_no_suggestion() -> None:
    res = MagicMock()
    res.all.return_value = [("someone.else@example.com",)]
    db = AsyncMock()
    db.scalar = AsyncMock(return_value=None)
    db.execute = AsyncMock(return_value=res)
    r = await _invite_lookup(db, 1, "brand.new@example.com", None)
    assert r.result == "clear" and r.suggestion is None
