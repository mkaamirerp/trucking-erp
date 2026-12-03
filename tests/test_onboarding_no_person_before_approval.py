"""Owner hard rule 2026-11-20 (Onboarding MASTER §1.0): no Person exists before the final approval.

Unit tests with stubbed sessions: nothing here touches a database.
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.routers import application_onboarding as mod
from app.schemas.person_work_details import PersonWorkDetailsWrite
from app.services import person_application_setup as setup
from app.services.person_compensation_setup import assert_combined_application_onboarding_ready

ADMIN = SimpleNamespace(role="TENANT_ADMIN", member_id=1)

WORK_DETAILS = {
    "employment_relationship_type": "company_driver",
    "driver_operating_subtype": "long_haul",
    "is_team_driver": False,
    "team_role_type": None,
    "provides_own_truck": False,
    "provides_own_trailer": False,
    "equipment_contribution_type": "company_equipment",
    "insurance_commercial_approved": False,
}
COMPENSATION = {"gross_calc_type": "PERCENT_REVENUE", "percent_rate": "0.75", "settlement_frequency": "BIWEEKLY"}


def _app(**kw):
    base = dict(
        id=3, tenant_id=1, person_id=None, status="SUBMITTED", application_type="DRIVER",
        requested_role_code="DRIVER", intake_payload={}, reviewed_at=None, current_workflow_lane="submitted",
        setup_status="pending", rehire=None,
    )
    base.update(kw)
    return SimpleNamespace(**base)


def test_materialize_route_is_gone() -> None:
    paths = {getattr(r, "path", "") for r in mod.router.routes}
    assert not any("materialize-person" in p for p in paths)
    assert not hasattr(mod, "_maybe_ensure_person_for_combined_admin_setup")


@pytest.mark.asyncio
async def test_saving_review_corrections_never_creates_a_person(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app()
    ensure = AsyncMock()
    monkeypatch.setattr(mod, "_get_person_application_admin_for_update_or_404", AsyncMock(return_value=app))
    monkeypatch.setattr(mod, "_require_submitted_for_intake_mutation", lambda a: None)
    monkeypatch.setattr(mod, "_apply_person_application_review_patch", lambda *a, **k: None)
    monkeypatch.setattr(mod, "_guard_applicant_intake_email", AsyncMock())
    monkeypatch.setattr(mod, "_ensure_person_entities_for_application", ensure)
    monkeypatch.setattr(mod, "_person_application_to_out", lambda a, include_review_meta=False: {"ok": True})
    db = AsyncMock()
    out = await mod.patch_person_application_review_fields(
        3, MagicMock(), tenant_id=1, current_user=ADMIN, db=db, platform_db=AsyncMock()
    )
    assert out == {"ok": True}
    ensure.assert_not_awaited()
    assert app.person_id is None


@pytest.mark.asyncio
async def test_approve_is_refused_without_a_role(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app(requested_role_code="  ")
    monkeypatch.setattr(mod, "_get_person_application_admin_for_update_or_404", AsyncMock(return_value=app))
    monkeypatch.setattr(mod, "_rehire_person_id", lambda a: None)
    ensure = AsyncMock()
    monkeypatch.setattr(mod, "_ensure_person_entities_for_application", ensure)
    with pytest.raises(HTTPException) as exc:
        await mod.approve_person_application(
            3, tenant_id=1, tenant_slug="demo", current_user=ADMIN, db=AsyncMock(), platform_db=AsyncMock()
        )
    assert exc.value.status_code == 409 and exc.value.detail["code"] == "approve_check_failed"
    assert "role_required" in {i["code"] for i in exc.value.detail["items"]}
    ensure.assert_not_awaited()


@pytest.mark.asyncio
async def test_setup_cards_are_saved_in_the_application_json(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app()
    monkeypatch.setattr(mod, "_require_setup_cards_mode", AsyncMock())
    monkeypatch.setattr(mod, "_get_person_application_admin_for_update_or_404", AsyncMock(return_value=app))
    audit = AsyncMock()
    monkeypatch.setattr(mod, "write_audit_event", audit)
    db = AsyncMock()
    body = PersonWorkDetailsWrite(**WORK_DETAILS)
    await mod.put_application_setup_work_details(
        3, body, tenant_id=1, current_user=ADMIN, db=db, platform_db=AsyncMock()
    )
    assert app.intake_payload[setup.SETUP_WORK_DETAILS_KEY]["driver_operating_subtype"] == "long_haul"
    assert app.person_id is None  # still no Person
    db.add.assert_not_called()
    assert audit.await_args.kwargs["action"] == "application_setup_work_details_saved"
    assert audit.await_args.kwargs["best_effort"] is False


@pytest.mark.asyncio
async def test_setup_cards_cannot_be_edited_once_a_person_exists(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app(person_id=5)
    monkeypatch.setattr(mod, "_require_setup_cards_mode", AsyncMock())
    monkeypatch.setattr(mod, "_get_person_application_admin_for_update_or_404", AsyncMock(return_value=app))
    with pytest.raises(HTTPException) as exc:
        await mod.put_application_setup_work_details(
            3, PersonWorkDetailsWrite(**WORK_DETAILS), tenant_id=1, current_user=ADMIN,
            db=AsyncMock(), platform_db=AsyncMock(),
        )
    assert exc.value.status_code == 409


EMPLOYMENT = {"employment_relationship_type": "company_driver"}


@pytest.mark.asyncio
async def test_readiness_without_a_person_reads_the_json(monkeypatch: pytest.MonkeyPatch) -> None:
    db = AsyncMock()
    with pytest.raises(ValueError, match="onboarding_employment_type_missing"):
        await assert_combined_application_onboarding_ready(db, tenant_id=1, app=_app())

    only_employment = _app(intake_payload={setup.SETUP_EMPLOYMENT_KEY: EMPLOYMENT})
    # the Driver form also needs Driver Setup
    with pytest.raises(ValueError, match="onboarding_driver_configuration_incomplete"):
        await assert_combined_application_onboarding_ready(db, tenant_id=1, app=only_employment)

    monkeypatch.setattr(
        "app.services.person_compensation_setup.compensation_storage_available", AsyncMock(return_value=False)
    )
    with_wd = _app(intake_payload={setup.SETUP_EMPLOYMENT_KEY: EMPLOYMENT, setup.SETUP_WORK_DETAILS_KEY: WORK_DETAILS})
    await assert_combined_application_onboarding_ready(db, tenant_id=1, app=with_wd)  # no tables: compensation not required

    monkeypatch.setattr(
        "app.services.person_compensation_setup.compensation_storage_available", AsyncMock(return_value=True)
    )
    with pytest.raises(ValueError, match="onboarding_compensation_incomplete"):
        await assert_combined_application_onboarding_ready(db, tenant_id=1, app=with_wd)
    complete = _app(
        intake_payload={
            setup.SETUP_EMPLOYMENT_KEY: EMPLOYMENT,
            setup.SETUP_WORK_DETAILS_KEY: WORK_DETAILS,
            setup.SETUP_COMPENSATION_KEY: COMPENSATION,
        }
    )
    await assert_combined_application_onboarding_ready(db, tenant_id=1, app=complete)


@pytest.mark.asyncio
async def test_readiness_for_a_non_driver_form_needs_no_driver_setup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.services.person_compensation_setup.compensation_storage_available", AsyncMock(return_value=True)
    )
    app = _app(
        application_type="DISPATCHER",
        intake_payload={setup.SETUP_EMPLOYMENT_KEY: EMPLOYMENT, setup.SETUP_COMPENSATION_KEY: COMPENSATION},
    )
    await assert_combined_application_onboarding_ready(AsyncMock(), tenant_id=1, app=app)


def test_saved_driver_setup_feeds_the_people_fields_before_the_person_is_built() -> None:
    app = _app(intake_payload={setup.SETUP_WORK_DETAILS_KEY: {**WORK_DETAILS, "employment_relationship_type": "owner_operator"}})
    setup.copy_work_details_into_intake(app)
    assert app.intake_payload["employment_relationship_type"] == "owner_operator"
    assert app.intake_payload["driver_operating_subtype"] == "long_haul"


def test_the_employment_type_picked_by_the_approver_wins_over_driver_setup() -> None:
    app = _app(
        intake_payload={
            setup.SETUP_EMPLOYMENT_KEY: {"employment_relationship_type": "company_driver"},
            setup.SETUP_WORK_DETAILS_KEY: {**WORK_DETAILS, "employment_relationship_type": "owner_operator"},
        }
    )
    setup.copy_work_details_into_intake(app)
    assert app.intake_payload["employment_relationship_type"] == "company_driver"


@pytest.mark.asyncio
async def test_apply_setup_writes_people_columns_and_work_details_and_skips_compensation_without_storage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.services.person_compensation_setup.compensation_storage_available", AsyncMock(return_value=False)
    )
    upsert = AsyncMock()
    monkeypatch.setattr("app.services.person_compensation_setup.upsert_person_compensation_setup", upsert)
    db = AsyncMock()
    db.scalar = AsyncMock(return_value=None)
    db.add = MagicMock()
    app = _app(
        intake_payload={
            setup.SETUP_EMPLOYMENT_KEY: {"employment_relationship_type": "company_driver"},
            setup.SETUP_WORK_DETAILS_KEY: WORK_DETAILS,
            setup.SETUP_COMPENSATION_KEY: COMPENSATION,
        }
    )
    person = SimpleNamespace(id=9, employment_relationship_type=None)
    await setup.apply_setup_to_person(db, app, person)
    assert person.employment_relationship_type == "company_driver"  # the empty column the owner reported
    assert person.driver_operating_subtype == "long_haul" and person.equipment_contribution_type == "company_equipment"
    db.add.assert_called_once()
    assert db.add.call_args.args[0].person_id == 9
    upsert.assert_not_awaited()


# ---- Segmented mode: hiring admin screens, HR gives the final approval (owner hard rule 2026-11-20) ----


def _segmented(monkeypatch: pytest.MonkeyPatch, app, *, mode: str = "segmented"):
    monkeypatch.setattr(mod, "get_person_setup_ui_mode", AsyncMock(return_value=mode))
    monkeypatch.setattr(mod, "_get_person_application_admin_for_update_or_404", AsyncMock(return_value=app))
    monkeypatch.setattr(mod, "_rehire_person_id", lambda a: None)
    monkeypatch.setattr(mod, "_confirmed_dl_key", lambda intake, side: "k")
    monkeypatch.setattr(mod, "_revoke_active_access_tokens_for_application", AsyncMock())
    monkeypatch.setattr(mod, "_person_application_to_out", lambda a, include_review_meta=False: a)
    ensure = AsyncMock(side_effect=RuntimeError("person would be created here"))
    monkeypatch.setattr(mod, "_ensure_person_entities_for_application", ensure)
    return ensure


@pytest.mark.asyncio
async def test_segmented_hiring_approve_only_screens_nothing_goes_to_people(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app(intake_payload={"step": "dl_upload"}, intake_review_audit=[])
    ensure = _segmented(monkeypatch, app)
    db = AsyncMock()
    out = await mod.approve_person_application(
        3, tenant_id=1, tenant_slug="demo", current_user=ADMIN, db=db, platform_db=AsyncMock()
    )
    ensure.assert_not_awaited()  # no Person
    assert out.status == "SUBMITTED" and out.person_id is None
    assert out.current_workflow_lane == "hr_payroll"  # waiting for HR
    assert out.intake_review_audit[-1]["event"] == "screening_approved"
    db.commit.assert_awaited()


@pytest.mark.asyncio
async def test_segmented_hiring_admin_cannot_give_the_final_approval(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app(current_workflow_lane="hr_payroll")
    ensure = _segmented(monkeypatch, app)
    with pytest.raises(HTTPException) as exc:
        await mod.approve_person_application(
            3, tenant_id=1, tenant_slug="demo", current_user=ADMIN, db=AsyncMock(), platform_db=AsyncMock()
        )
    assert exc.value.status_code == 409 and exc.value.detail["code"] == "waiting_for_hr"
    ensure.assert_not_awaited()


@pytest.mark.asyncio
async def test_hr_approve_needs_the_hiring_admins_approval_first(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app(current_workflow_lane="submitted")
    ensure = _segmented(monkeypatch, app)
    with pytest.raises(HTTPException) as exc:
        await mod.hr_approve_person_application(
            3, tenant_id=1, tenant_slug="demo", current_user=ADMIN, db=AsyncMock(), platform_db=AsyncMock()
        )
    assert exc.value.status_code == 409 and exc.value.detail["code"] == "not_screened"
    ensure.assert_not_awaited()


@pytest.mark.asyncio
async def test_hr_approve_is_not_used_in_combined_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app(current_workflow_lane="hr_payroll")
    _segmented(monkeypatch, app, mode="combined")
    with pytest.raises(HTTPException) as exc:
        await mod.hr_approve_person_application(
            3, tenant_id=1, tenant_slug="demo", current_user=ADMIN, db=AsyncMock(), platform_db=AsyncMock()
        )
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_hr_approve_requires_employment_and_driver_setup_then_creates_the_person(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = _app(current_workflow_lane="hr_payroll")
    ensure = _segmented(monkeypatch, app)
    monkeypatch.setattr(
        "app.services.approve_check.compensation_storage_available", AsyncMock(return_value=False)
    )
    who = {
        "first_name": "TEST-Hr", "last_name": "Approve", "email": "test-hr@example.com",
        "emergency_contact_name": "TEST-Contact", "emergency_contact_phone": "+15555550100",
    }
    app.intake_payload = dict(who)

    async def hr():
        db = AsyncMock()
        db.scalar = AsyncMock(return_value=None)  # nobody else uses the email
        return await mod.hr_approve_person_application(
            3, tenant_id=1, tenant_slug="demo", current_user=ADMIN, db=db, platform_db=AsyncMock()
        )

    with pytest.raises(HTTPException) as exc:  # employment type not picked yet
        await hr()
    assert exc.value.status_code == 409 and "employment type" in str(exc.value.detail).lower()

    app.intake_payload = {**who, setup.SETUP_EMPLOYMENT_KEY: EMPLOYMENT}
    with pytest.raises(HTTPException) as exc:  # the Driver form still needs Driver Setup
        await hr()
    assert exc.value.status_code == 409
    ensure.assert_not_awaited()

    app.intake_payload = {**who, setup.SETUP_EMPLOYMENT_KEY: EMPLOYMENT, setup.SETUP_WORK_DETAILS_KEY: WORK_DETAILS}
    with pytest.raises(RuntimeError, match="person would be created here"):  # the final step reached the Person
        await hr()
    ensure.assert_awaited_once()


@pytest.mark.asyncio
async def test_setup_cards_open_for_hr_only_after_screening(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mod, "get_person_setup_ui_mode", AsyncMock(return_value="segmented"))
    await mod._require_setup_cards_mode(AsyncMock(), 1, _app(current_workflow_lane="hr_payroll"), "x")
    with pytest.raises(HTTPException) as exc:
        await mod._require_setup_cards_mode(AsyncMock(), 1, _app(current_workflow_lane="processing"), "x")
    assert exc.value.status_code == 404
