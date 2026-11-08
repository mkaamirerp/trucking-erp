"""Applicant intake email must be unique before approve (caught on save)."""

from __future__ import annotations

from app.services.people_workspace import APPLICANT_INTAKE_EMAIL_IN_USE_MESSAGE


def test_applicant_email_in_use_message_copy() -> None:
    assert "already in use" in APPLICANT_INTAKE_EMAIL_IN_USE_MESSAGE.lower()
    assert "applied" in APPLICANT_INTAKE_EMAIL_IN_USE_MESSAGE.lower()
    assert "contact us" in APPLICANT_INTAKE_EMAIL_IN_USE_MESSAGE.lower()
