"""Owner-Operator application type: a workflow, not an occupational role; not invitable until its form exists."""

import pytest

from app.models.person_application import (
    APPLICATION_TYPES,
    APPLICATION_TYPES_INVITE_BLOCKED,
    JOB_ROLE_CODES,
)
from app.routers.application_onboarding_admin import InviteLinkRequest

ORIGINAL_JOB_ROLES = {"DRIVER", "DISPATCHER", "HR", "MECHANIC", "PAYROLL", "SAFETY", "OFFICE_ADMIN", "OTHER", "DIRECTOR"}


def test_owner_operator_is_an_application_type_not_a_job_role() -> None:
    assert "OWNER_OPERATOR" in APPLICATION_TYPES
    assert "OWNER_OPERATOR" not in JOB_ROLE_CODES
    assert set(JOB_ROLE_CODES) == ORIGINAL_JOB_ROLES  # existing roles unchanged


def test_owner_operator_invite_is_refused_until_the_application_is_built() -> None:
    assert "OWNER_OPERATOR" in APPLICATION_TYPES_INVITE_BLOCKED
    with pytest.raises(ValueError, match="not available yet"):
        InviteLinkRequest(email="applicant@example.com", application_type="owner_operator")


def test_driver_invite_still_accepted() -> None:
    assert InviteLinkRequest(email="applicant@example.com", application_type="DRIVER").application_type == "DRIVER"
