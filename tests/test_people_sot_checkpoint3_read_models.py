"""Checkpoint 3 (slice): trip/load labels and nested driver read People when linked."""

from types import SimpleNamespace

from app.services.people_directory.read_models import trip_driver_display_name_from_join


def test_trip_driver_display_name_prefers_people_when_linked() -> None:
    name = trip_driver_display_name_from_join(
        driver_person_id=10,
        driver_first="Stale",
        driver_last="Copy",
        person_first="Canonical",
        person_last="Person",
    )
    assert name == "Canonical Person"


def test_trip_driver_display_name_falls_back_to_driver_when_unlinked() -> None:
    name = trip_driver_display_name_from_join(
        driver_person_id=None,
        driver_first="Legacy",
        driver_last="Only",
        person_first=None,
        person_last=None,
    )
    assert name == "Legacy Only"


def test_person_application_admin_list_contact_uses_people_when_linked() -> None:
    from types import SimpleNamespace

    from app.services.people_directory.approval import person_application_admin_list_contact

    app = SimpleNamespace(
        person_id=42,
        first_name="App",
        last_name="Copy",
        email="app@example.test",
        phone="111",
        intake_payload={},
    )
    person = SimpleNamespace(
        first_name="Canonical",
        last_name="Person",
        email="person@example.test",
        phone="222",
    )
    out = person_application_admin_list_contact(app, person)
    assert out["first_name"] == "Canonical"
    assert out["email"] == "person@example.test"


def test_person_application_admin_list_contact_keeps_intake_when_unlinked() -> None:
    from types import SimpleNamespace

    from app.services.people_directory.approval import person_application_admin_list_contact

    app = SimpleNamespace(
        person_id=None,
        intake_payload={
            "first_name": "App",
            "last_name": "Only",
            "email": "intake@example.test",
        },
    )
    out = person_application_admin_list_contact(app, None)
    assert out["first_name"] == "App"
    assert out["email"] == "intake@example.test"


def test_operational_driver_payee_display_name_uses_people() -> None:
    from types import SimpleNamespace

    from app.services.operational_driver_display import operational_driver_payee_display_name

    person = SimpleNamespace(first_name="Canonical", last_name="Person")
    assert operational_driver_payee_display_name(person, 1) == "Canonical Person"
    assert operational_driver_payee_display_name(None, 5) == "Person 5"
