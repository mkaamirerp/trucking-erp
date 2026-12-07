"""Owner decision 2026-12-07: no automatic identity matching; the administrator confirms the licence belongs to the person."""
import pytest
from fastapi import HTTPException

from app.routers import people_directory as pd


def test_save_without_confirmation_is_refused():
    for value in (False, None):
        with pytest.raises(HTTPException) as e:
            pd._ownership_confirmation(value, actor_user_id=1)
        assert e.value.status_code == 422 and e.value.detail["code"] == "LICENCE_OWNERSHIP_CONFIRMATION_REQUIRED"


def test_confirmation_records_statement_actor_and_time():
    out = pd._ownership_confirmation(True, actor_user_id=7)
    assert out["confirmed"] is True and out["confirmed_by_user_id"] == 7 and out["at"]
    assert out["statement"] == "I confirm that this driving licence belongs to the selected person."


def test_request_models_default_to_unconfirmed_and_have_no_identity_reason():
    assert "manual_identity_verification_reason" not in pd.LicenceRenewalRequest.model_fields
    assert "manual_identity_verification_reason" not in pd.TemporaryLicenceRequest.model_fields
    assert pd.LicenceRenewalRequest.model_fields["confirm_licence_belongs_to_person"].default is False
    assert pd.TemporaryLicenceRequest.model_fields["confirm_licence_belongs_to_person"].default is False
