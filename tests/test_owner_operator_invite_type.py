"""Owner-Operator application: a workflow type (not a job role) on the shared driving application."""

from app.constants.application_role_fields import APPLICATION_ROLE_FIELDS, is_driving_application
from app.models.person_application import (
    JOB_ROLE_CODES,
)
from app.routers.application_onboarding_admin import InviteLinkRequest
from app.services import owner_operator_intake as oo

ORIGINAL_JOB_ROLES = {"DRIVER", "DISPATCHER", "HR", "MECHANIC", "PAYROLL", "SAFETY", "OFFICE_ADMIN", "OTHER", "DIRECTOR"}

GOOD = {
    "corporation_legal_name": "Maple Ridge Haulage Inc.",
    "equipment_truck_year": "2021", "equipment_truck_make": "Freightliner", "equipment_truck_model": "Cascadia",
    "equipment_truck_odometer": "412000", "equipment_truck_odometer_unit": "km",
    "equipment_supplies_trailer": "no",
}


def test_owner_operator_is_an_application_type_not_a_job_role() -> None:
    assert "OWNER_OPERATOR" in APPLICATION_ROLE_FIELDS
    assert "OWNER_OPERATOR" not in JOB_ROLE_CODES
    assert set(JOB_ROLE_CODES) == ORIGINAL_JOB_ROLES


def test_owner_operator_uses_the_driving_application() -> None:
    assert {t for t in APPLICATION_ROLE_FIELDS if is_driving_application(t)} == {"DRIVER", "OWNER_OPERATOR"}


def test_owner_operator_invite_accepted() -> None:
    assert InviteLinkRequest(email="applicant@example.com", application_type="owner_operator").application_type == "OWNER_OPERATOR"
    assert InviteLinkRequest(email="applicant@example.com", application_type="DRIVER").application_type == "DRIVER"


def test_odometer_conversion_to_km() -> None:
    assert oo.odometer_to_km("1000", "km") == 1000
    assert oo.odometer_to_km("1000", "mi") == 1609
    assert oo.odometer_to_km("250,000", "mi") == 402336
    assert oo.odometer_to_km("abc", "km") is None
    assert oo.odometer_to_km("100", "") is None
    assert oo.odometer_to_km("-5", "km") is None
    for bad in ("NaN", "nan", "Infinity", "-Infinity", "inf", "1e999", "99999999999"):
        assert oo.odometer_to_km(bad, "km") is None, bad
        assert oo.odometer_to_km(bad, "mi") is None, bad


def test_submit_requirements() -> None:
    assert oo.missing_for_submit(GOOD) is None
    assert "company" in oo.missing_for_submit({**GOOD, "corporation_legal_name": ""})
    assert oo.missing_for_submit({**GOOD, "equipment_truck_odometer_unit": ""})
    assert oo.missing_for_submit({**GOOD, "equipment_truck_year": "21"})
    assert oo.missing_for_submit({**GOOD, "equipment_supplies_trailer": ""})
    assert oo.missing_for_submit({**GOOD, "equipment_supplies_trailer": "yes"})  # trailer details missing
    full = {**GOOD, "equipment_supplies_trailer": "yes", "equipment_trailer_year": "2019",
            "equipment_trailer_make": "Great Dane", "equipment_trailer_model": "Champion"}
    assert oo.missing_for_submit(full) is None


def test_equipment_prefill_keeps_original_and_converts() -> None:
    eq = oo.equipment_from_intake({**GOOD, "equipment_truck_odometer": "1000", "equipment_truck_odometer_unit": "mi"},
                                  {"truck_registration": {"storage_key": "x"}})
    assert eq["truck"]["odometer_entered"] == "1000" and eq["truck"]["odometer_unit_entered"] == "mi"
    assert eq["truck"]["current_odometer_km"] == 1609
    assert eq["trailer"] is None
    assert eq["document_slots"] == ["truck_registration"]


def test_owner_operator_invites_are_limited_to_the_demo_workspace_by_default(monkeypatch) -> None:
    from app.routers.application_onboarding_admin import owner_operator_invites_enabled_for as enabled

    monkeypatch.delenv("OWNER_OPERATOR_INVITE_TENANT_SLUGS", raising=False)
    assert enabled("demo") and enabled("Demo")
    assert not enabled("acme-freight") and not enabled(None)
    monkeypatch.setenv("OWNER_OPERATOR_INVITE_TENANT_SLUGS", "demo, acme-freight")
    assert enabled("acme-freight")
    monkeypatch.setenv("OWNER_OPERATOR_INVITE_TENANT_SLUGS", "*")
    assert enabled("anyone")


def test_processed_application_message_says_submitted_not_request_new_invite() -> None:
    from app.routers.application_onboarding import APPLICATION_CLOSED_MESSAGE, APPLICATION_PROCESSED_MESSAGE

    assert "submitted" in APPLICATION_PROCESSED_MESSAGE and "No further action" in APPLICATION_PROCESSED_MESSAGE
    assert "new" not in APPLICATION_PROCESSED_MESSAGE.lower() and "invit" not in APPLICATION_PROCESSED_MESSAGE.lower()
    assert APPLICATION_CLOSED_MESSAGE == "This application is closed."
