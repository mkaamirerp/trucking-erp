"""Compensation is saved at the final approval in both hiring modes, for any application type (throwaway DB only).

Owner 2026-11-20: the approver picks the employment type (company driver / owner-operator) and the pay terms that apply
to this hire; nothing depends on the Driver job role or on Driver Setup. Uses the payees / compensation_profiles tables of the Tenant baseline.
"""

from __future__ import annotations

import os
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select, text

from app.deps.tenant_db import open_tenant_session_by_id
from app.models.person import Person, PersonRole
from app.models.person_application import PersonApplication
from app.models.platform import PlatformTenant
from app.routers import application_onboarding as mod
from app.routers import people_directory as people_mod
from app.schemas.person_compensation_setup import PersonCompensationSetupWrite
from app.schemas.person_employment_setup import OoFuelPricingChoice, PersonEmploymentSetup
from app.schemas.person_work_details import PersonWorkDetailsWrite

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(
        (os.environ.get("TRUCKERP_TEST_TARGET") or "").lower() == "demo",
        reason="creates people, applications and payees: run with tools/run_tests.sh --throwaway",
    ),
]

ADMIN = SimpleNamespace(role="TENANT_ADMIN", member_id=1)
WD = PersonWorkDetailsWrite(
    employment_relationship_type="company_driver", driver_operating_subtype="long_haul", is_team_driver=False,
    team_role_type=None, provides_own_truck=False, provides_own_trailer=False,
    equipment_contribution_type="company_equipment", insurance_commercial_approved=False,
)
PERCENT = PersonCompensationSetupWrite(gross_calc_type="PERCENT_REVENUE", percent_rate="0.75", settlement_frequency="BIWEEKLY")
SALARY = PersonCompensationSetupWrite(gross_calc_type="SALARY", salary_amount="4200", settlement_frequency="BIWEEKLY")
HOURLY = PersonCompensationSetupWrite(gross_calc_type="HOURLY", hourly_rate="31.5", settlement_frequency="WEEKLY")


async def _tenant_id() -> int:
    from app.core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as pdb:
        t = await pdb.scalar(select(PlatformTenant).where(PlatformTenant.slug == "pytest"))
    return int(t.id)


def _patch_common(monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    monkeypatch.setattr(mod, "get_person_setup_ui_mode", AsyncMock(return_value=mode))
    monkeypatch.setattr(mod, "_confirmed_dl_key", lambda intake, side: "k")
    monkeypatch.setattr(
        mod,
        "promote_people_documents_from_application",
        AsyncMock(return_value={"people_storage_by_doc_type": {}, "staging_cleanup": []}),
    )


async def _new_application(tdb, tid: int, app_type: str) -> tuple[PersonApplication, str]:
    email = f"comp.{app_type.lower()}.{uuid.uuid4().hex[:8]}@example.com"
    intake = {"first_name": "Comp", "last_name": app_type.title(), "email": email, "phone": "+15195550142",
              "step": "dl_upload" if app_type == "DRIVER" else "common"}
    app = PersonApplication(
        tenant_id=tid, status="SUBMITTED", application_type=app_type, requested_role_code=app_type, source="invite",
        intake_payload=dict(intake), intake_submitted_snapshot=dict(intake), current_workflow_lane="processing",
        setup_status="pending",
    )
    tdb.add(app)
    await tdb.commit()
    return app, email


async def _facts(tdb, tid: int, email: str, app_type: str) -> dict:
    p = await tdb.scalar(select(Person).where(Person.tenant_id == tid, Person.email == email))
    if p is None:
        return {"person": None}
    role = await tdb.scalar(select(PersonRole.is_active).where(PersonRole.person_id == p.id, PersonRole.role_code == app_type))
    payee = (await tdb.execute(text("select id, worker_type::text, payee_type::text from payees where person_id=:p"), {"p": p.id})).first()
    prof = None
    if payee:
        prof = (
            await tdb.execute(
                text(
                    "select gross_calc_type::text, percent_rate, salary_amount, hourly_rate, settlement_frequency::text, effective_to "
                    "from compensation_profiles where payee_id=:p order by id"
                ),
                {"p": payee[0]},
            )
        ).all()
    fuel = None
    if payee:
        fuel = (
            await tdb.execute(
                text("select pricing_mode, fixed_discount_per_unit, percent_of_provider_discount, effective_to from fuel_oo_pricing_rules where owner_operator_payee_id=:p order by id"),
                {"p": payee[0]},
            )
        ).all()
    return {"person": p, "role_active": role, "payee": payee, "profiles": prof, "fuel": fuel}


CASES = [
    # mode, application type, employment type, compensation, fuel option
    ("combined", "DRIVER", "company_driver", PERCENT, None),
    ("combined", "DISPATCHER", "company_driver", SALARY, None),
    ("segmented", "MECHANIC", "company_driver", HOURLY, None),
    ("segmented", "DRIVER", "owner_operator", PERCENT, OoFuelPricingChoice(pricing_mode="PERCENT_OF_PROVIDER_DISCOUNT", percent_of_provider_discount="0.20")),
    ("combined", "OFFICE_ADMIN", "owner_operator", SALARY, OoFuelPricingChoice(pricing_mode="FIXED_DISCOUNT", fixed_discount_per_unit="0.05")),
]


@pytest.mark.parametrize("mode,app_type,employment,comp,fuel", CASES, ids=[f"{c[0]}-{c[1]}-{c[2]}" for c in CASES])
async def test_compensation_is_saved_at_final_approval(monkeypatch, mode, app_type, employment, comp, fuel) -> None:
    tid = await _tenant_id()
    _patch_common(monkeypatch, mode)
    async for tdb in open_tenant_session_by_id(tid):
        app, email = await _new_application(tdb, tid, app_type)
        kw = dict(tenant_id=tid, current_user=ADMIN, db=tdb, platform_db=AsyncMock())

        if mode == "segmented":
            screened = await mod.approve_person_application(app.id, tenant_slug="pytest", **kw)
            assert (screened.status, screened.current_workflow_lane) == ("SUBMITTED", "hr_payroll")
            assert (await _facts(tdb, tid, email, app_type))["person"] is None  # nobody in People yet
            app = await tdb.get(PersonApplication, app.id)

        await mod.put_application_setup_employment(
            app.id, PersonEmploymentSetup(employment_relationship_type=employment, oo_fuel_pricing=fuel), **kw
        )
        if app_type == "DRIVER":
            await mod.put_application_setup_work_details(app.id, WD, **kw)
        await mod.put_application_compensation_setup(app.id, comp, **kw)
        assert (await _facts(tdb, tid, email, app_type))["person"] is None  # still nobody in People

        final = await (mod.approve_person_application if mode == "combined" else mod.hr_approve_person_application)(
            app.id, tenant_slug="pytest", **kw
        )
        assert (final.status, final.setup_status, final.current_workflow_lane) == ("APPROVED", "complete", "complete")

        f = await _facts(tdb, tid, email, app_type)
        p = f["person"]
        assert p.status == "ACTIVE" and f["role_active"] is True
        assert p.employee_number is not None  # every application type gets one at the final approval
        assert p.employment_relationship_type == employment  # the column that used to stay empty
        assert f["payee"] is not None
        assert f["payee"][1] == ("EMPLOYEE_DRIVER" if employment == "company_driver" else "OWNER_OPERATOR_LEASED_ON")
        assert len(f["profiles"]) == 1 and f["profiles"][0][0] == comp.gross_calc_type.value and f["profiles"][0][5] is None
        if comp.gross_calc_type.value == "SALARY":
            assert str(f["profiles"][0][2]) == "4200.00"
        if fuel is None:
            assert f["fuel"] == []
        else:
            assert len(f["fuel"]) == 1 and f["fuel"][0][0] == fuel.pricing_mode and f["fuel"][0][3] is None
        await tdb.rollback()
        break


async def test_approval_is_refused_without_an_employment_type(monkeypatch) -> None:
    tid = await _tenant_id()
    _patch_common(monkeypatch, "combined")
    async for tdb in open_tenant_session_by_id(tid):
        app, email = await _new_application(tdb, tid, "DISPATCHER")
        kw = dict(tenant_id=tid, current_user=ADMIN, db=tdb, platform_db=AsyncMock())
        with pytest.raises(Exception) as exc:
            await mod.put_application_compensation_setup(app.id, SALARY, **kw)  # needs the employment type first
        assert getattr(exc.value, "status_code", None) == 400
        with pytest.raises(Exception) as exc:
            await mod.approve_person_application(app.id, tenant_slug="pytest", **kw)
        assert getattr(exc.value, "status_code", None) == 409
        assert (await _facts(tdb, tid, email, "DISPATCHER"))["person"] is None
        await tdb.rollback()
        break


async def test_people_can_change_the_owner_operator_fuel_option_and_history_is_kept(monkeypatch) -> None:
    tid = await _tenant_id()
    _patch_common(monkeypatch, "combined")
    async for tdb in open_tenant_session_by_id(tid):
        app, email = await _new_application(tdb, tid, "DRIVER")
        kw = dict(tenant_id=tid, current_user=ADMIN, db=tdb, platform_db=AsyncMock())
        first = OoFuelPricingChoice(pricing_mode="FULL_PROVIDER_DISCOUNT")
        await mod.put_application_setup_employment(app.id, PersonEmploymentSetup(employment_relationship_type="owner_operator", oo_fuel_pricing=first), **kw)
        await mod.put_application_setup_work_details(app.id, WD, **kw)
        await mod.put_application_compensation_setup(app.id, PERCENT, **kw)
        await mod.approve_person_application(app.id, tenant_slug="pytest", **kw)
        p = (await _facts(tdb, tid, email, "DRIVER"))["person"]

        request = SimpleNamespace(client=None, headers={}, state=SimpleNamespace())
        change = OoFuelPricingChoice(pricing_mode="FIXED_DISCOUNT", fixed_discount_per_unit="0.07")
        out = await people_mod.put_person_oo_fuel_pricing(
            p.id, change, request, tenant_id=tid, current_user=ADMIN, db=tdb
        )
        assert out.pricing.pricing_mode == "FIXED_DISCOUNT"
        fuel = (await _facts(tdb, tid, email, "DRIVER"))["fuel"]
        assert [r[0] for r in fuel] == ["FULL_PROVIDER_DISCOUNT", "FIXED_DISCOUNT"]
        assert fuel[0][3] is not None and fuel[1][3] is None  # the old rule is closed, the new one is open
        same = await people_mod.get_person_oo_fuel_pricing(p.id, tenant_id=tid, current_user=ADMIN, db=tdb)
        assert same.pricing.pricing_mode == "FIXED_DISCOUNT"
        await tdb.rollback()
        break


async def test_saving_the_same_compensation_twice_keeps_one_open_version(monkeypatch) -> None:
    from app.services.person_compensation_setup import upsert_person_compensation_setup

    tid = await _tenant_id()
    _patch_common(monkeypatch, "combined")
    async for tdb in open_tenant_session_by_id(tid):
        app, email = await _new_application(tdb, tid, "DISPATCHER")
        kw = dict(tenant_id=tid, current_user=ADMIN, db=tdb, platform_db=AsyncMock())
        await mod.put_application_setup_employment(app.id, PersonEmploymentSetup(employment_relationship_type="company_driver"), **kw)
        await mod.put_application_compensation_setup(app.id, SALARY, **kw)
        await mod.approve_person_application(app.id, tenant_slug="pytest", **kw)
        p = (await _facts(tdb, tid, email, "DISPATCHER"))["person"]
        await upsert_person_compensation_setup(tdb, tenant_id=tid, person_id=int(p.id), payload=SALARY)
        f = await _facts(tdb, tid, email, "DISPATCHER")
        assert len(f["profiles"]) == 1 and f["profiles"][0][5] is None
        await tdb.rollback()
        break
