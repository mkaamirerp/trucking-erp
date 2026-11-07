"""Onboarding → People write policy (People SoT)."""

from app.services.people_workspace import person_already_linked_before_materialization


def test_person_already_linked_before_materialization_uses_app_person_id() -> None:
    class App:
        person_id = 42

    assert person_already_linked_before_materialization(App()) is True


def test_person_not_linked_before_materialization() -> None:
    class App:
        person_id = None

    assert person_already_linked_before_materialization(App()) is False


def test_directory_promotion_must_be_gated_when_linked() -> None:
    """Contract: driver_onboarding calls promote only when person_id was unset before materialize."""
    from pathlib import Path

    text = Path("app/routers/driver_onboarding.py").read_text(encoding="utf-8")
    assert "if activate and not person_already_linked:" in text
    assert "promote_person_directory_from_application(" in text


def test_onboarding_approve_reactivation_uses_lifecycle_audit() -> None:
    """Contract: approval must not silently set people.status ACTIVE (D1 gap)."""
    from pathlib import Path

    text = Path("app/routers/driver_onboarding.py").read_text(encoding="utf-8")
    assert "set_person_status(" in text
    assert 'action="people_reactivate"' in text
    assert "person.status = PEOPLE_STATUS_ACTIVE" not in text
