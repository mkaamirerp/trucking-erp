"""Checkpoint 1D: driver list/detail read models prefer People contact when linked."""

from datetime import date
from types import SimpleNamespace

from app.schemas.driver import driver_row_to_list_out, driver_row_to_out


def test_driver_list_out_overlays_people_contact_when_linked() -> None:
    driver = SimpleNamespace(
        id=1,
        person_id=99,
        first_name="Stale",
        last_name="Copy",
        email="stale@example.test",
        phone="1111111111",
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
        email="canonical@example.test",
        phone="3333333333",
        mobile_phone="2222222222",
    )
    out = driver_row_to_list_out(driver, person=person)
    assert out.first_name == "Canonical"
    assert out.last_name == "Person"
    assert out.email == "canonical@example.test"
    assert out.phone == "2222222222"


def test_driver_list_out_prefers_cdl_credential_over_driver_profile() -> None:
    driver = SimpleNamespace(
        id=6,
        person_id=99,
        first_name="Stale",
        last_name="Copy",
        email="stale@example.test",
        phone=None,
        hire_date=None,
        is_active=True,
        termination_date=None,
        issuing_country=None,
        issuing_region="WRONG",
        license_number="BAD",
        license_class=None,
        license_issue_date=None,
        license_expiry_date=None,
    )
    person = SimpleNamespace(
        first_name="Canonical",
        last_name="Person",
        email="canonical@example.test",
        phone=None,
        mobile_phone=None,
        home_phone=None,
        work_phone=None,
    )
    cdl = SimpleNamespace(
        is_current=True,
        number="PEOPLE-99",
        region="ON",
        country="CA",
        class_="A",
        issue_date=None,
        expiry_date=date(2031, 6, 1),
    )
    profile = SimpleNamespace(
        license_number="PROFILE-OLD",
        license_region="TX",
        license_expiry=date(2030, 1, 15),
    )
    out = driver_row_to_list_out(driver, person=person, profile=profile, cdl=cdl)
    assert out.license_number == "PEOPLE-99"
    assert out.issuing_region == "ON"
    assert out.license_expiry_date == date(2031, 6, 1)


def test_driver_list_out_overlays_driver_profile_license_when_linked() -> None:
    driver = SimpleNamespace(
        id=5,
        person_id=99,
        first_name="Stale",
        last_name="Copy",
        email="stale@example.test",
        phone="1111111111",
        hire_date=None,
        is_active=True,
        termination_date=None,
        issuing_country=None,
        issuing_region="WRONG",
        license_number="BAD",
        license_class=None,
        license_issue_date=None,
        license_expiry_date=None,
    )
    person = SimpleNamespace(
        first_name="Canonical",
        last_name="Person",
        email="canonical@example.test",
        phone="2222222222",
        mobile_phone=None,
        home_phone=None,
        work_phone=None,
        driver_license_number=None,
        license_region=None,
        license_issuing_country=None,
        license_issue_date=None,
        license_expiry=None,
        cdl_class=None,
    )
    profile = SimpleNamespace(
        license_number="GOOD",
        license_region="TX",
        license_expiry=date(2030, 1, 15),
    )
    out = driver_row_to_list_out(driver, person=person, profile=profile)
    assert out.license_number == "GOOD"
    assert out.issuing_region == "TX"
    assert out.license_expiry_date == profile.license_expiry


def test_driver_list_out_uses_empty_people_contact_not_driver_copy() -> None:
    driver = SimpleNamespace(
        id=3,
        person_id=99,
        first_name="Stale",
        last_name="Copy",
        email="stale@example.test",
        phone="1111111111",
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
        phone="",
    )
    out = driver_row_to_list_out(driver, person=person)
    assert out.email is None
    assert out.phone is None


def test_driver_list_out_blank_people_names_not_driver_copy() -> None:
    driver = SimpleNamespace(
        id=4,
        person_id=99,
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
    person = SimpleNamespace(first_name="  ", last_name="", email=None, phone=None)
    out = driver_row_to_list_out(driver, person=person)
    assert out.first_name == " "
    assert out.last_name == " "
    assert out.first_name != "Stale"


def test_driver_list_out_keeps_driver_row_when_unlinked() -> None:
    driver = SimpleNamespace(
        id=2,
        person_id=None,
        first_name="Legacy",
        last_name="Only",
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
    out = driver_row_to_out(driver, person=None)
    assert out.first_name == "Legacy"
    assert out.last_name == "Only"
