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
