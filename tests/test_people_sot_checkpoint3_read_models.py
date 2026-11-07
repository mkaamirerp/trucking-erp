"""Checkpoint 3 (slice): trip/load labels and nested driver read People when linked."""

from types import SimpleNamespace

from app.services.people_workspace import (
    operational_driver_contact_for_read_model,
    trip_driver_display_name_from_join,
)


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

    from app.services.people_workspace import person_application_admin_list_contact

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

    from app.services.people_workspace import person_application_admin_list_contact

    app = SimpleNamespace(
        person_id=None,
        first_name="App",
        last_name="Only",
        email=None,
        phone=None,
        intake_payload={"email": "intake@example.test"},
    )
    out = person_application_admin_list_contact(app, None)
    assert out["first_name"] == "App"
    assert out["email"] == "intake@example.test"


def test_operational_driver_payee_display_name_uses_people() -> None:
    from types import SimpleNamespace

    from app.services.operational_driver_display import operational_driver_payee_display_name

    driver = SimpleNamespace(
        id=9,
        person_id=1,
        first_name="Stale",
        last_name="Copy",
        email=None,
        phone=None,
        hire_date=None,
        is_active=True,
        termination_date=None,
        issuing_country=None,
        issuing_region=None,
        license_number=None,
        license_class=None,
        license_issue_date=None,
        license_expiry_date=None,
    )
    person = SimpleNamespace(
        first_name="Canonical",
        last_name="Person",
        email=None,
        phone=None,
    )
    assert operational_driver_payee_display_name(driver, person) == "Canonical Person"


def test_operational_driver_contact_uses_mobile_when_primary_phone_blank() -> None:
    from types import SimpleNamespace

    from app.services.people_workspace import operational_driver_contact_for_read_model

    driver = SimpleNamespace(
        id=7,
        person_id=99,
    )
    person = SimpleNamespace(
        first_name="Canonical",
        last_name="Person",
        email="canonical@example.test",
        phone=None,
        mobile_phone="5555550199",
        home_phone=None,
        work_phone=None,
    )
    out = operational_driver_contact_for_read_model(driver, person)
    assert out["phone"] == "5555550199"


def test_operational_driver_contact_for_read_model_matches_driver_api() -> None:
    from types import SimpleNamespace

    driver = SimpleNamespace(
        id=7,
        person_id=99,
        first_name="Stale",
        last_name="Copy",
        email="stale@example.test",
        phone="111",
    )
    person = SimpleNamespace(
        first_name="Canonical",
        last_name="Person",
        email="canonical@example.test",
        phone="222",
    )
    out = operational_driver_contact_for_read_model(driver, person)
    assert out["first_name"] == "Canonical"
    assert out["last_name"] == "Person"
    assert out["email"] == "canonical@example.test"
    assert out["phone"] == "222"
    assert out["id"] == 7
