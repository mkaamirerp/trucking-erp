"""Invite pre-check helpers and lookup precedence (unit)."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.person import PEOPLE_STATUS_ACTIVE, PEOPLE_STATUS_DISABLED
from app.routers.admin_onboarding import (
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
    db.scalar = AsyncMock(return_value=person)
    r = await _invite_lookup(db, 1, "ada@example.com", None)
    assert r.result == "active_person"
    assert r.person is not None
    assert r.person.id == 7
    assert db.scalar.await_count == 1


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
    db.scalar = AsyncMock(return_value=person)
    r = await _invite_lookup(db, 1, "bob@example.com", None)
    assert r.result == "former_person"
    assert r.person is not None
    assert r.person.termination_date == "2024-06-01"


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
    db.scalar = AsyncMock(return_value=person)
    r = await _invite_lookup(db, 1, "pat@example.com", "5195550142")
    assert r.result == "active_person"
    assert db.scalar.await_count == 1


def test_reject_again_reason_required() -> None:
    with pytest.raises(ValueError, match="reason"):
        RejectAgainRequest(rejection_reason="   ")


def test_reject_again_reason_trimmed() -> None:
    m = RejectAgainRequest(rejection_reason="  bad fit  ")
    assert m.rejection_reason == "bad fit"
