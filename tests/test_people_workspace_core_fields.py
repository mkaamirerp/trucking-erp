"""People workspace batch 1–2: canonical columns 7–20 on people (PATCH + dispatch phone overlay)."""

from datetime import date

import pytest

from app.schemas.driver import (
    _apply_person_canonical_contact_to_driver_dict,
    _apply_person_canonical_license_to_driver_dict,
    _person_primary_phone_for_overlay,
)
from app.schemas.people_workspace import PeopleCorePatch
from app.services.people_workspace import validate_people_core_patch_field_value


def test_people_core_patch_accepts_identity_and_phone_fields() -> None:
    p = PeopleCorePatch(
        middle_name="Q",
        date_of_birth=date(1990, 5, 1),
        sex="M",
        height="5-10",
        mobile_phone="5555550101",
        home_phone="5555550102",
        work_phone="5555550103",
    )
    assert p.middle_name == "Q"
    assert p.date_of_birth == date(1990, 5, 1)
    assert p.mobile_phone == "5555550101"


def test_validate_people_core_patch_rejects_null_non_null_boolean() -> None:
    with pytest.raises(ValueError, match="cannot_be_null"):
        validate_people_core_patch_field_value("is_team_driver", None)


def test_people_core_patch_rejects_empty_required_name() -> None:
    import pytest

    with pytest.raises(ValueError, match="cannot be empty"):
        PeopleCorePatch(first_name="   ")
    with pytest.raises(ValueError, match="cannot be empty"):
        PeopleCorePatch(last_name="")


def test_people_core_patch_strips_blank_optional_text() -> None:
    p = PeopleCorePatch(middle_name="  ", sex="")
    assert p.middle_name is None
    assert p.sex is None


def test_person_primary_phone_prefers_mobile_over_legacy_phone() -> None:
    from types import SimpleNamespace

    assert _person_primary_phone_for_overlay(SimpleNamespace(phone="111", mobile_phone="222")) == "222"
    assert _person_primary_phone_for_overlay(SimpleNamespace(phone=None, mobile_phone="222")) == "222"
    assert _person_primary_phone_for_overlay(SimpleNamespace(phone="", mobile_phone="222")) == "222"
    assert _person_primary_phone_for_overlay(SimpleNamespace(phone="111", mobile_phone=None)) == "111"


def test_driver_overlay_license_prefers_people_over_profile() -> None:
    from types import SimpleNamespace

    person = SimpleNamespace(
        first_name="A",
        last_name="B",
        email=None,
        phone=None,
        mobile_phone=None,
        home_phone=None,
        work_phone=None,
        driver_license_number="P-123",
        license_region="ON",
        license_issuing_country="CA",
        license_issue_date=None,
        license_expiry=None,
        cdl_class="A",
    )
    profile = SimpleNamespace(license_number="OLD", license_region="XX", license_expiry=None)
    out = _apply_person_canonical_license_to_driver_dict({}, person, profile)
    assert out["license_number"] == "P-123"
    assert out["issuing_region"] == "ON"
    assert out["license_class"] == "A"


def test_people_core_patch_accepts_batch6_employment_compliance_fields() -> None:
    p = PeopleCorePatch(
        equipment_contribution_type="company_equipment",
        insurance_commercial_approved=True,
        hire_date=date(2024, 3, 1),
        termination_date=None,
        agree_info_accurate=True,
        agree_background_check=True,
        agree_dot_compliance=False,
    )
    assert p.equipment_contribution_type == "company_equipment"
    assert p.hire_date == date(2024, 3, 1)
    assert p.agree_dot_compliance is False


def test_people_core_patch_accepts_batch7_tax_metadata() -> None:
    p = PeopleCorePatch(tax_id_last4="1234", tax_id_type="SSN", tax_id_country="US")
    assert p.tax_id_last4 == "1234"
    assert p.tax_id_type == "SSN"


def test_people_core_patch_rejects_invalid_tax_last4() -> None:
    with pytest.raises(ValueError, match="4 digits"):
        PeopleCorePatch(tax_id_last4="12")


def test_apply_person_directory_promotes_tax_and_license_country() -> None:
    from types import SimpleNamespace

    from app.services.people_workspace import apply_person_directory_fields_from_application

    person = SimpleNamespace(
        tax_id_last4=None,
        tax_id_type=None,
        tax_id_country=None,
        license_issuing_country=None,
        country="US",
        agree_info_accurate=False,
        agree_background_check=False,
        agree_dot_compliance=False,
        application_compliance_acknowledged_at=None,
        employment_history=None,
        personal_references=None,
    )
    app = SimpleNamespace(
        country="US",
        submitted_at=None,
        intake_submitted_snapshot={"ssn": "123-45-6789", "issuing_country": "US"},
        intake_payload=None,
    )
    apply_person_directory_fields_from_application(person, app, people_fields_base={})
    assert person.tax_id_last4 == "6789"
    assert person.tax_id_type == "SSN"
    assert person.license_issuing_country == "US"


def test_driver_overlay_uses_primary_phone_chain() -> None:
    from types import SimpleNamespace

    person = SimpleNamespace(
        first_name="A",
        last_name="B",
        email="a@example.test",
        phone=None,
        mobile_phone="5555550199",
        home_phone=None,
        work_phone=None,
    )
    out = _apply_person_canonical_contact_to_driver_dict({"first_name": "X", "last_name": "Y"}, person)
    assert out["phone"] == "5555550199"
    assert out["first_name"] == "A"
