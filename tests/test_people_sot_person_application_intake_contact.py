"""person_applications contact scalars live only in intake_payload."""

from __future__ import annotations

from types import SimpleNamespace

from app.models.person_application import PersonApplication
from app.routers.application_onboarding import (
    _applicant_email_for_capture,
    _apply_person_application_review_patch,
    _person_application_canonical_data,
)
from app.schemas.application_onboarding import PersonApplicationReviewPatch
from app.services.people_directory.approval import person_application_admin_list_contact


def test_canonical_data_reads_intake_only() -> None:
    app = PersonApplication(
        tenant_id=1,
        application_type="DRIVER",
        requested_role_code="DRIVER",
        status="SUBMITTED",
        intake_payload={
            "first_name": "Alex",
            "last_name": "River",
            "email": "alex@example.test",
            "phone": "+15555550101",
            "address_street": "1 Main",
            "address_city": "Austin",
            "address_region": "TX",
            "address_postal": "78701",
            "address_country": "US",
        },
    )
    data = _person_application_canonical_data(app)
    assert data["first_name"] == "Alex"
    assert data["last_name"] == "River"
    assert data["email"] == "alex@example.test"
    assert data["address_street"] == "1 Main"


def test_applicant_email_for_capture_reads_intake_payload() -> None:
    app = PersonApplication(
        tenant_id=1,
        application_type="DRIVER",
        requested_role_code="DRIVER",
        status="DRAFT",
        intake_payload={"email": "capture@example.test", "step": "dl_upload"},
    )
    assert _applicant_email_for_capture(app) == "capture@example.test"


def test_applicant_email_for_capture_empty_without_intake_email() -> None:
    app = PersonApplication(
        tenant_id=1,
        application_type="DRIVER",
        requested_role_code="DRIVER",
        status="DRAFT",
        intake_payload={"step": "dl_upload"},
    )
    assert _applicant_email_for_capture(app) is None


def test_canonical_data_address_region_only_from_address_region() -> None:
    app = PersonApplication(
        tenant_id=1,
        application_type="DRIVER",
        requested_role_code="DRIVER",
        status="SUBMITTED",
        intake_payload={
            "first_name": "Alex",
            "last_name": "River",
            "license_region": "CA",
            "address_city": "Los Angeles",
        },
    )
    data = _person_application_canonical_data(app)
    assert data.get("address_region") in (None, "")


def test_review_patch_updates_intake_email_for_canonical_data() -> None:
    app = PersonApplication(
        tenant_id=1,
        application_type="DRIVER",
        requested_role_code="DRIVER",
        status="SUBMITTED",
        intake_payload={
            "first_name": "Alex",
            "last_name": "River",
            "email": "duplicate@example.test",
            "phone": "+15555550101",
        },
    )
    _apply_person_application_review_patch(
        app,
        PersonApplicationReviewPatch(email="unique.correction@example.test"),
        actor_member_id=99,
    )
    data = _person_application_canonical_data(app)
    assert data["email"] == "unique.correction@example.test"
    assert app.intake_payload["email"] == "unique.correction@example.test"


def test_admin_list_contact_unlinked_uses_intake() -> None:
    app = SimpleNamespace(
        person_id=None,
        intake_payload={
            "first_name": "Intake",
            "last_name": "Only",
            "email": "intake@example.test",
            "phone": "+1",
        },
    )
    out = person_application_admin_list_contact(app, None)
    assert out["first_name"] == "Intake"
    assert out["email"] == "intake@example.test"
