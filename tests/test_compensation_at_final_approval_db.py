"""Compensation is saved at the final approval in both hiring modes, for any application type (throwaway DB only).

Owner 2026-11-20: the approver picks the employment type (company driver / owner-operator) and the pay terms that apply
to this hire; nothing depends on the Driver job role or on Driver Setup. Uses the payees / compensation_profiles tables of the Tenant baseline.
"""

from __future__ import annotations

import os
import uuid
from datetime import date, timedelta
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
from app.schemas.person_employment_setup import OoFuelPricingChoice
from app.services.hiring_terms import HiringTerms

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(
        (os.environ.get("TRUCKERP_TEST_TARGET") or "").lower() == "demo",
        reason="creates people, applications and payees: run with tools/run_tests.sh --throwaway",
    ),
]

ADMIN = SimpleNamespace(role="TENANT_ADMIN", member_id=1)
SALARY = PersonCompensationSetupWrite(gross_calc_type="SALARY", salary_amount="60000", settlement_frequency="BIWEEKLY")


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


START = date.today() + timedelta(days=7)
COMMON = {"driving_kind": "long_haul", "team": "no", "own_trailer": "no", "currency": "CAD", "hire_date": date.today(), "start_date": START, "frequency": "BIWEEKLY"}
OO_LINES = [{"key": k, "payer": "company"} for k in ("park", "insurance", "plates", "eld", "ifta", "tolls")]


def _terms(**kw) -> HiringTerms:
    return HiringTerms(**{**COMMON, **kw})


SALARY_TERMS = _terms(method="salary", salary="60000")
OO_TERMS = _terms(
    pay_type="oo", method="comm", commission_pct="25", payday=5, escrow="no",
    deductions=[*OO_LINES, {"key": "fuel", "payer": "oo"}], fuel_option="pct", fuel_value="20",
)


async def _to_final(app_id: int, terms: HiringTerms, mode: str, kw: dict) -> None:
    if mode == "segmented":
        await mod.approve_person_application(app_id, tenant_slug="pytest", **kw)  # screening
    else:
        await mod.recommend_application(app_id, **{k: v for k, v in kw.items() if k != "platform_db"})
    await mod.approve_application_as_draft(app_id, **kw)
    await mod.put_application_hiring_terms(app_id, terms, **kw)


async def _hire(app_id: int, mode: str, kw: dict):
    approve = mod.approve_person_application if mode == "combined" else mod.hr_approve_person_application
    return await approve(app_id, tenant_slug="pytest", **kw)


CASES = [
    # mode, application type, terms, calculation, worker type, fuel option
    ("combined", "DRIVER", _terms(pay_type="payroll", method="mile", rate_per_mile="0.65", empty_miles="no",
                                  escrow="no", detention_rate="25"), "CPM", "EMPLOYEE", None),
    ("combined", "DISPATCHER", SALARY_TERMS, "SALARY", "EMPLOYEE", None),
    ("segmented", "MECHANIC", _terms(method="hour", hourly_rate="31.5"), "HOURLY", "EMPLOYEE", None),
    ("segmented", "DRIVER", OO_TERMS, "PERCENT_REVENUE", "OWNER_OPERATOR", "PERCENT_OF_PROVIDER_DISCOUNT"),
]


@pytest.mark.parametrize("mode,app_type,terms,calc,worker,fuel", CASES, ids=[f"{c[0]}-{c[1]}-{c[3]}" for c in CASES])
async def test_compensation_is_saved_at_final_approval(monkeypatch, mode, app_type, terms, calc, worker, fuel) -> None:
    tid = await _tenant_id()
    _patch_common(monkeypatch, mode)
    async for tdb in open_tenant_session_by_id(tid):
        app, email = await _new_application(tdb, tid, app_type)
        app_id = app.id
        kw = dict(tenant_id=tid, current_user=ADMIN, db=tdb, platform_db=AsyncMock())

        await _to_final(app_id, terms, mode, kw)
        assert (await _facts(tdb, tid, email, app_type))["person"] is None  # still nobody in People

        final = await _hire(app_id, mode, kw)
        assert (final.status, final.setup_status, final.current_workflow_lane) == ("APPROVED", "complete", "complete")

        f = await _facts(tdb, tid, email, app_type)
        p = f["person"]
        assert p.status == "ACTIVE" and f["role_active"] is True
        assert p.employee_id == ("O" if terms.pay_type == "oo" else "E") + str(p.employee_number)
        assert p.employment_relationship_type == ("owner_operator" if terms.pay_type == "oo" else "employee")
        assert f["payee"][1] == worker
        assert len(f["profiles"]) == 1 and f["profiles"][0][0] == calc and f["profiles"][0][5] is None
        stored = (await tdb.execute(
            text("select effective_from, percent_rate, agreed_terms from compensation_profiles where payee_id=:p"),
            {"p": f["payee"][0]},
        )).first()
        assert stored[0] == START and stored[2]["hire_date"] == date.today().isoformat()
        if calc == "PERCENT_REVENUE":
            assert str(stored[1]) == "0.7500"  # the company keeps 25%
        assert [r[0] for r in f["fuel"]] == ([fuel] if fuel else [])
        await tdb.rollback()
        break


async def test_driver_incorporated_is_hired_with_an_o_series_id_and_own_pay_type(monkeypatch) -> None:
    tid = await _tenant_id()
    _patch_common(monkeypatch, "combined")
    async for tdb in open_tenant_session_by_id(tid):
        app, email = await _new_application(tdb, tid, "DRIVER")
        app_id = app.id
        kw = dict(tenant_id=tid, current_user=ADMIN, db=tdb, platform_db=AsyncMock())
        terms = _terms(pay_type="inc", corporation_legal_name="Costa Haulage Inc.", business_number="812345678", method="mile", rate_per_mile="0.7", empty_miles="no", escrow="no")
        await _to_final(app_id, terms, "combined", kw)
        with pytest.raises(Exception) as exc:  # payday is picked per person, as for an owner-operator
            await _hire(app_id, "combined", kw)
        assert getattr(exc.value, "status_code", None) == 409 and "payday" in str(exc.value.detail).lower()
        await mod.put_application_hiring_terms(app_id, terms.model_copy(update={"payday": 5}), **kw)
        await _hire(app_id, "combined", kw)
        f = await _facts(tdb, tid, email, "DRIVER")
        p = f["person"]
        assert p.employment_relationship_type == "driver_inc"
        assert p.employee_id == f"O{p.employee_number}"
        assert f["payee"][1] == "DRIVER_INC" and f["fuel"] == []
        assert f["payee"][2] == "BUSINESS"
        assert (await tdb.execute(text("select incorporation_name, business_number from payees where person_id=:p"),
                                  {"p": p.id})).one() == ("Costa Haulage Inc.", "812345678")
        assert (p.driver_operating_subtype, p.is_team_driver, p.provides_own_truck) == ("long_haul", False, False)
        from app.services.trips import person_assignment_block_reason
        # Hiring is complete, but driving work also needs a valid licence (owner 2026-12-07); this fixture hire has none.
        assert await person_assignment_block_reason(tdb, tid, p.id) == "No driving licence on file"
        await tdb.rollback()
        break


async def test_compensation_does_not_open_before_the_application_is_approved(monkeypatch) -> None:
    tid = await _tenant_id()
    _patch_common(monkeypatch, "combined")
    async for tdb in open_tenant_session_by_id(tid):
        app, email = await _new_application(tdb, tid, "DISPATCHER")
        app_id = app.id
        kw = dict(tenant_id=tid, current_user=ADMIN, db=tdb, platform_db=AsyncMock())
        with pytest.raises(Exception) as exc:
            await mod.put_application_hiring_terms(app_id, SALARY_TERMS, **kw)
        assert getattr(exc.value, "status_code", None) == 409
        with pytest.raises(Exception) as exc:
            await _hire(app_id, "combined", kw)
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
        app_id = app.id
        await _to_final(app_id, OO_TERMS.model_copy(update={"fuel_option": "full", "fuel_value": None}), "combined", kw)
        await _hire(app_id, "combined", kw)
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
        app_id = app.id
        await _to_final(app_id, SALARY_TERMS, "combined", kw)
        await _hire(app_id, "combined", kw)
        p = (await _facts(tdb, tid, email, "DISPATCHER"))["person"]
        await upsert_person_compensation_setup(tdb, tenant_id=tid, person_id=int(p.id), payload=SALARY.model_copy(update={"effective_from": START}))
        f = await _facts(tdb, tid, email, "DISPATCHER")
        assert len(f["profiles"]) == 1 and f["profiles"][0][5] is None
        await tdb.rollback()
        break
