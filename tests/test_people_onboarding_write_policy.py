"""Onboarding → People write policy (People SoT)."""

from app.services.people_workspace import (
    person_already_linked_before_materialization,
    should_promote_intake_from_application_on_approve,
)


def test_person_already_linked_before_materialization_uses_app_person_id() -> None:
    class App:
        person_id = 42

    assert person_already_linked_before_materialization(App()) is True


def test_person_not_linked_before_materialization() -> None:
    class App:
        person_id = None

    assert person_already_linked_before_materialization(App()) is False


def test_combined_mode_still_promotes_intake_on_first_approve() -> None:
    class App:
        person_id = 99
        status = "SUBMITTED"

    assert person_already_linked_before_materialization(App()) is True
    assert should_promote_intake_from_application_on_approve(App(), activate=True) is True

    class Approved:
        person_id = 99
        status = "APPROVED"

    assert should_promote_intake_from_application_on_approve(Approved(), activate=True) is False


def test_approved_application_intake_mutations_locked() -> None:
    from pathlib import Path

    text = Path("app/routers/application_onboarding.py").read_text(encoding="utf-8")
    assert "_require_submitted_for_intake_mutation" in text
    assert "application_locked" in text
    assert "APPLICATION_LOCKED_DETAIL" in text


def test_directory_promotion_runs_on_first_approve_not_person_id_null() -> None:
    from pathlib import Path

    text = Path("app/routers/application_onboarding.py").read_text(encoding="utf-8")
    assert "should_promote_intake_from_application_on_approve" in text
    assert "promote_person_directory_from_application(" in text


def test_onboarding_approve_reactivation_uses_lifecycle_audit() -> None:
    """Contract: approval must not silently set people.status ACTIVE (D1 gap)."""
    from pathlib import Path

    text = Path("app/routers/application_onboarding.py").read_text(encoding="utf-8")
    assert "set_person_status(" in text
    assert 'action="people_reactivate"' in text
    assert "person.status = PEOPLE_STATUS_ACTIVE" not in text
