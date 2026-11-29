"""Applicant tax PII encryption on person_applications and promotion to people."""

from __future__ import annotations

import pytest
from cryptography.fernet import Fernet

from app.models.person import Person
from app.models.person_application import PersonApplication
from app.routers.application_onboarding import _person_application_canonical_data
from app.services.person_application_tax_pii import (
    assert_application_has_stored_tax_for_submit,
    freeze_intake_submitted_snapshot,
    persist_tax_on_application_from_intake,
    sanitize_intake_tax_for_api,
    transfer_application_tax_to_person_on_approve,
)
from app.services.people_directory.approval import derive_license_issuing_country_from_intake


@pytest.fixture(autouse=True)
def _pii_key(monkeypatch: pytest.MonkeyPatch) -> None:
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("PII_ENCRYPTION_KEY", key)
    from app.core.config import settings
    from app.utils import pii_encryption

    monkeypatch.setattr(settings, "pii_encryption_key", key, raising=False)

    pii_encryption._fernet = Fernet(key.encode("utf-8"))


def test_persist_tax_last4_without_ciphertext_does_not_claim_on_file_intake() -> None:
    app = PersonApplication(tenant_id=1, application_type="DRIVER", requested_role_code="DRIVER", status="DRAFT")
    app.tax_id_last4 = "6789"
    intake = {"first_name": "Pat"}
    cleaned = persist_tax_on_application_from_intake(app, intake)
    assert app.tax_id_encrypted is None
    assert cleaned.get("tax_id_last4") is None


def test_assert_tax_required_when_not_encrypted() -> None:
    app = PersonApplication(tenant_id=1, application_type="DRIVER", requested_role_code="DRIVER", status="DRAFT")
    app.tax_id_last4 = "6789"
    with pytest.raises(ValueError, match="required before submitting"):
        assert_application_has_stored_tax_for_submit(app)


def test_freeze_snapshot_replaces_prior() -> None:
    app = PersonApplication(tenant_id=1, application_type="DRIVER", requested_role_code="DRIVER", status="DRAFT")
    app.intake_submitted_snapshot = {"first_name": "Old"}
    app.intake_payload = {"first_name": "New"}
    freeze_intake_submitted_snapshot(app)
    assert app.intake_submitted_snapshot == {"first_name": "New"}


def test_persist_tax_encrypts_and_scrubs_plaintext() -> None:
    app = PersonApplication(tenant_id=1, application_type="DRIVER", requested_role_code="DRIVER", status="DRAFT")
    intake = {"ssn": "123-45-6789", "address_country": "US", "first_name": "Pat"}
    cleaned = persist_tax_on_application_from_intake(app, intake)
    assert app.tax_id_encrypted is not None
    assert app.tax_id_last4 == "6789"
    assert "ssn" not in cleaned
    assert cleaned.get("tax_id_last4") == "6789"


def test_sanitize_intake_tax_for_api_strips_secrets() -> None:
    out = sanitize_intake_tax_for_api({"ssn": "hidden", "tax_id_last4": "6789", "first_name": "A"})
    assert "ssn" not in out
    assert out.get("tax_id_last4") == "6789"
    assert out.get("first_name") == "A"


def test_backfill_encrypts_legacy_plaintext() -> None:
    app = PersonApplication(tenant_id=1, application_type="DRIVER", requested_role_code="DRIVER", status="DRAFT")
    app.intake_payload = {"ssn": "123-45-6789", "first_name": "Legacy"}
    from app.services.person_application_tax_pii import backfill_person_application_tax_pii

    assert backfill_person_application_tax_pii(app) is True
    assert app.tax_id_encrypted is not None
    assert "ssn" not in (app.intake_payload or {})


def test_transfer_moves_ciphertext_to_person_and_scrubs_app_intake() -> None:
    app = PersonApplication(tenant_id=1, application_type="DRIVER", requested_role_code="DRIVER", status="SUBMITTED")
    app.tax_id_encrypted = b"cipher"
    app.tax_id_last4 = "6789"
    app.tax_id_type = "SSN"
    app.tax_id_country = "US"
    app.intake_payload = {"ssn": "should-remove", "tax_id_last4": "6789"}
    person = Person(tenant_id=1, first_name="A", last_name="B")
    transfer_application_tax_to_person_on_approve(person, app, intake=dict(app.intake_payload))
    assert person.tax_id_encrypted == b"cipher"
    assert app.tax_id_encrypted is None
    assert "ssn" not in (app.intake_payload or {})


def test_canonical_data_address_region_not_from_license() -> None:
    app = PersonApplication(
        tenant_id=1,
        application_type="DRIVER",
        requested_role_code="DRIVER",
        status="SUBMITTED",
        intake_payload={"first_name": "Alex", "last_name": "River", "license_region": "ON", "license_state": "ON", "address_region": None},
    )
    data = _person_application_canonical_data(app)
    assert data.get("address_region") in (None, "")


def test_derive_license_issuing_country_from_region() -> None:
    assert derive_license_issuing_country_from_intake({"license_region": "TX"}) == "US"
    assert derive_license_issuing_country_from_intake({"license_region": "ON"}) == "CA"
    assert derive_license_issuing_country_from_intake({"license_issuing_country": "MX"}) == "MX"
