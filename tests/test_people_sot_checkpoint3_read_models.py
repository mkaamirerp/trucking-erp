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


def test_operational_driver_contact_for_read_model_matches_driver_api() -> None:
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
