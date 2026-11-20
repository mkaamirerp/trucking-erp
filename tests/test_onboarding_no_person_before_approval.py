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
    assert exc.value.status_code == 409 and exc.value.detail["code"] == "role_required"
    ensure.assert_not_awaited()


@pytest.mark.asyncio
async def test_setup_cards_are_saved_in_the_application_json(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app()
    monkeypatch.setattr(mod, "_require_combined_mode", AsyncMock())
    monkeypatch.setattr(mod, "_get_person_application_admin_for_update_or_404", AsyncMock(return_value=app))
    db = AsyncMock()
    body = PersonWorkDetailsWrite(**WORK_DETAILS)
    await mod.put_application_setup_work_details(
        3, body, tenant_id=1, current_user=ADMIN, db=db, platform_db=AsyncMock()
    )
    assert app.intake_payload[setup.SETUP_WORK_DETAILS_KEY]["driver_operating_subtype"] == "long_haul"
    assert app.person_id is None  # still no Person
    db.add.assert_not_called()


@pytest.mark.asyncio
async def test_setup_cards_cannot_be_edited_once_a_person_exists(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app(person_id=5)
    monkeypatch.setattr(mod, "_require_combined_mode", AsyncMock())
    monkeypatch.setattr(mod, "_get_person_application_admin_for_update_or_404", AsyncMock(return_value=app))
    with pytest.raises(HTTPException) as exc:
        await mod.put_application_setup_work_details(
            3, PersonWorkDetailsWrite(**WORK_DETAILS), tenant_id=1, current_user=ADMIN,
            db=AsyncMock(), platform_db=AsyncMock(),
        )
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_readiness_without_a_person_reads_the_json(monkeypatch: pytest.MonkeyPatch) -> None:
    db = AsyncMock()
    with pytest.raises(ValueError, match="onboarding_driver_configuration_incomplete"):
        await assert_combined_application_onboarding_ready(db, tenant_id=1, app=_app())

    monkeypatch.setattr(
        "app.services.person_compensation_setup.compensation_storage_available", AsyncMock(return_value=False)
    )
    await assert_combined_application_onboarding_ready(
        db, tenant_id=1, app=_app(intake_payload={setup.SETUP_WORK_DETAILS_KEY: WORK_DETAILS})
    )  # no compensation tables: not required

    monkeypatch.setattr(
        "app.services.person_compensation_setup.compensation_storage_available", AsyncMock(return_value=True)
    )
    with pytest.raises(ValueError, match="onboarding_compensation_incomplete"):
        await assert_combined_application_onboarding_ready(
            db, tenant_id=1, app=_app(intake_payload={setup.SETUP_WORK_DETAILS_KEY: WORK_DETAILS})
        )
    await assert_combined_application_onboarding_ready(
        db,
        tenant_id=1,
        app=_app(intake_payload={setup.SETUP_WORK_DETAILS_KEY: WORK_DETAILS, setup.SETUP_COMPENSATION_KEY: COMPENSATION}),
    )


def test_saved_driver_setup_feeds_the_people_fields_before_the_person_is_built() -> None:
    app = _app(intake_payload={setup.SETUP_WORK_DETAILS_KEY: {**WORK_DETAILS, "employment_relationship_type": "owner_operator"}})
    setup.copy_work_details_into_intake(app)
    assert app.intake_payload["employment_relationship_type"] == "owner_operator"
    assert app.intake_payload["driver_operating_subtype"] == "long_haul"


@pytest.mark.asyncio
async def test_apply_setup_writes_work_details_and_skips_compensation_without_storage(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.services.person_compensation_setup.compensation_storage_available", AsyncMock(return_value=False)
    )
    upsert = AsyncMock()
    monkeypatch.setattr("app.services.person_compensation_setup.upsert_person_compensation_setup", upsert)
    db = AsyncMock()
    db.scalar = AsyncMock(return_value=None)
    db.add = MagicMock()
    app = _app(intake_payload={setup.SETUP_WORK_DETAILS_KEY: WORK_DETAILS, setup.SETUP_COMPENSATION_KEY: COMPENSATION})
    await setup.apply_setup_to_person(db, app, SimpleNamespace(id=9))
    db.add.assert_called_once()
    assert db.add.call_args.args[0].person_id == 9
    upsert.assert_not_awaited()
