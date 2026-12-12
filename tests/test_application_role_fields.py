"""APPLICATION_ROLE_FIELDS: the one config for how the one applicant application differs per role (owner 2026-12-12).

No database: the config module and the submit checks are pure. The DRIVER config must stay exactly today's behaviour."""

from types import SimpleNamespace

import pytest

from app.routers.application_onboarding_admin import InviteLinkRequest

from app.constants.application_role_fields import (
    APPLICATION_ROLE_FIELDS,
    allowed_document_slots,
    is_hidden,
    missing_for_submit,
    public_config,
    role_config,
    tax_id_required,
    is_application_type,
    is_driving_application,
)
from app.services.person_application_tax_pii import assert_application_has_stored_tax_for_submit

DRIVER_DOC_SLOTS = {
    "dot_medical", "mvr", "drug_test", "psp_report",
    "ss_card", "employment_verification", "certificates", "void_cheque",
}


def test_driver_config_is_todays_behaviour() -> None:
    cfg = role_config("DRIVER")
    assert "form" not in cfg
    assert cfg["hidden"] == [] and cfg["extra_sections"] == [] and cfg["forced"] == {}
    assert cfg["labels"] == {} and cfg["submit_required"] == []
    assert cfg["required"] == {"tax_id": True, "licence_class": True}
    assert cfg["licence_countries"] == [] and cfg["address_countries"] == []
    assert cfg["no_licence_option"] is False
    assert {d["key"] for d in cfg["documents"]} == DRIVER_DOC_SLOTS
    assert [d["key"] for d in cfg["documents"] if d["required"]] == ["dot_medical", "mvr", "drug_test", "psp_report"]
    assert allowed_document_slots("DRIVER") == DRIVER_DOC_SLOTS
    assert allowed_document_slots(None) == DRIVER_DOC_SLOTS  # no type = DRIVER, as before
    assert role_config("OWNER_OPERATOR") == cfg


def test_driver_server_checks_unchanged() -> None:
    # The driver application had no licence/identity check at submit; the config adds none.
    assert missing_for_submit("DRIVER", {}) is None
    assert missing_for_submit("OWNER_OPERATOR", {"address_country": "US"}) is None


def test_dispatcher_config_matches_the_instruction() -> None:
    cfg = role_config("DISPATCHER")
    assert "form" not in cfg
    assert set(cfg["hidden"]) == {
        "section.driving_experience", "section.company_information", "section.your_truck",
        "section.trailer", "section.pay_type", "job.equipment_operated", "job.subject_to_fmcsa",
    }
    assert cfg["labels"]["step1_title"] == "Driver's licence or photo ID"
    assert cfg["labels"]["dl_details_heading"] == "Applicant details from ID"
    assert cfg["labels"]["tax_id_label"] == "SIN"
    assert cfg["labels"]["job_position_placeholder"] == "e.g. Dispatcher"
    assert cfg["labels"]["job_location_label"] == "City, province"
    assert cfg["labels"]["docs_employment_verification_desc"] == "T4s or verification letters"
    sec = cfg["extra_sections"][0]
    assert sec["title"] == "Dispatch experience"
    years = next(f for f in sec["fields"] if f["key"] == "dispatch_years_experience")
    assert years["options"] == ["None", "Less than 1", "1-2", "3-5", "More than 5"]
    assert any(f["key"] == "dispatch_systems_used" and f["type"] == "text" for f in sec["fields"])
    docs = {d["key"]: d for d in cfg["documents"]}
    assert set(docs) == {"resume", "ss_card", "employment_verification", "void_cheque"}
    assert not any(d["required"] for d in docs.values())  # all optional
    for hidden_doc in ("dot_medical", "mvr", "drug_test", "psp_report", "certificates"):
        assert hidden_doc not in docs
    assert cfg["licence_countries"] == ["CA"] and cfg["address_countries"] == ["CA"]
    assert cfg["required"]["licence_class"] is False and cfg["required"]["tax_id"] is True
    assert cfg["forced"] == {"driver_pay_type": "payroll"}
    assert [t["label"] for t in cfg["photo_id_types"]] == [
        "Ontario Photo Card", "Other provincial photo card", "Passport",
        "Permanent resident card", "Health card with photo (Quebec)",
    ]
    assert is_hidden("DISPATCHER", "section.pay_type") and not is_hidden("DRIVER", "section.pay_type")
    assert allowed_document_slots("DISPATCHER") == {
        "resume", "ss_card", "employment_verification", "void_cheque", "photo_id_front", "photo_id_back",
    }


def test_role_config_returns_a_copy() -> None:
    role_config("DISPATCHER")["hidden"].append("x")
    assert "x" not in APPLICATION_ROLE_FIELDS["DISPATCHER"]["hidden"]
    assert public_config("dispatcher")["application_type"] == "DISPATCHER"


@pytest.mark.parametrize("role", ["HR", "MECHANIC", "PAYROLL", "SAFETY", "OFFICE_ADMIN", "OTHER"])
def test_other_roles_are_the_dispatcher_config_with_a_general_experience_section(role: str) -> None:
    assert is_application_type(role)
    cfg, disp = role_config(role), role_config("DISPATCHER")
    sec = cfg["extra_sections"]
    assert [x["key"] for x in sec] == ["role_experience"] and sec[0]["title"] == "Experience"
    years = next(f for f in sec[0]["fields"] if f["key"] == "role_years_experience")
    assert years["options"] == ["None", "Less than 1", "1-2", "3-5", "More than 5"]
    assert any(f["key"] == "role_skills_used" and f["type"] == "text" for f in sec[0]["fields"])
    assert cfg["labels"]["job_position_placeholder"].startswith("e.g.")
    # Everything else is the Dispatcher config.
    for key in ("hidden", "documents", "required", "licence_countries", "address_countries", "no_licence_option",
                "photo_id_types", "forced", "submit_required", "driving"):
        assert cfg[key] == disp[key], key
    assert InviteLinkRequest(email="applicant@example.com", application_type=role).application_type == role


def test_unknown_type_cannot_be_invited() -> None:
    assert not is_application_type("PILOT")
    with pytest.raises(KeyError):
        role_config("PILOT")
    with pytest.raises(ValueError):
        InviteLinkRequest(email="applicant@example.com", application_type="PILOT")


def test_driving_applications_are_the_config_flag() -> None:
    assert {t for t in APPLICATION_ROLE_FIELDS if is_driving_application(t)} == {"DRIVER", "OWNER_OPERATOR"}
    assert not is_driving_application("DISPATCHER") and not is_driving_application("HR")


def test_dispatcher_keeps_the_sin_field_and_requires_it() -> None:
    app = SimpleNamespace(application_type="DISPATCHER", tax_id_encrypted=None)
    with pytest.raises(ValueError):
        assert_application_has_stored_tax_for_submit(app)
    assert_application_has_stored_tax_for_submit(SimpleNamespace(application_type="DISPATCHER", tax_id_encrypted=b"x"))
    with pytest.raises(ValueError):  # DRIVER unchanged
        assert_application_has_stored_tax_for_submit(SimpleNamespace(application_type="DRIVER", tax_id_encrypted=None))


def _photo_docs(front: bool = True, back: bool = True) -> dict:
    d: dict = {}
    if front:
        d["photo_id_front"] = {"storage_key": "a"}
    if back:
        d["photo_id_back"] = {"storage_key": "b"}
    return {"documents": d}


def test_dispatcher_with_licence_needs_number_province_expiry_but_not_class() -> None:
    base = {"address_country": "CA", "driver_license_number": "K1234-56789-01234", "license_region": "ON", "license_expiry": "2030-01-01"}
    assert missing_for_submit("DISPATCHER", base) is None  # no Class, Restrictions, Conditions, Height needed
    assert "Licence number" in (missing_for_submit("DISPATCHER", {**base, "driver_license_number": ""}) or "")
    assert "Expiry" in (missing_for_submit("DISPATCHER", {**base, "license_expiry": ""}) or "")


def test_dispatcher_without_licence_needs_the_photo_id() -> None:
    base = {
        "address_country": "CA", "no_drivers_licence": "yes", "photo_id_type": "ontario_photo_card",
        "photo_id_issued_by": "Ontario", "photo_id_number": "123456789", "photo_id_expiry": "2030-01-01",
        **_photo_docs(),
    }
    assert missing_for_submit("DISPATCHER", base) is None
    assert "type of photo ID" in (missing_for_submit("DISPATCHER", {**base, "photo_id_type": ""}) or "")
    assert "Issued by" in (missing_for_submit("DISPATCHER", {**base, "photo_id_issued_by": ""}) or "")
    assert "ID number" in (missing_for_submit("DISPATCHER", {**base, "photo_id_number": ""}) or "")
    assert "Expiry" in (missing_for_submit("DISPATCHER", {**base, "photo_id_expiry": ""}) or "")
    assert "front" in (missing_for_submit("DISPATCHER", {**base, **_photo_docs(front=False)}) or "")
    assert "back" in (missing_for_submit("DISPATCHER", {**base, **_photo_docs(back=False)}) or "")
    # a passport has no back
    passport = {**base, "photo_id_type": "passport", **_photo_docs(back=False)}
    assert missing_for_submit("DISPATCHER", passport) is None
    # the licence is not asked when the box is ticked
    assert missing_for_submit("DISPATCHER", {**base, "driver_license_number": ""}) is None


def test_dispatcher_address_must_be_canada() -> None:
    base = {"driver_license_number": "K1", "license_region": "ON", "license_expiry": "2030-01-01"}
    assert "Canada" in (missing_for_submit("DISPATCHER", {**base, "address_country": "US"}) or "")


def test_frontend_test_fixture_matches_the_config() -> None:
    """The page tests use a JSON copy of the config; it must not drift from the one source."""
    import json
    from pathlib import Path

    fixture = Path(__file__).resolve().parents[1] / "apps/web/src/pages/__fixtures__/applicationRoleConfig.json"
    if not fixture.exists():  # not mounted in this environment
        pytest.skip("frontend fixture not present")
    data = json.loads(fixture.read_text(encoding="utf-8"))
    assert data == {k: public_config(k) for k in ("DRIVER", "DISPATCHER", "MECHANIC")}
