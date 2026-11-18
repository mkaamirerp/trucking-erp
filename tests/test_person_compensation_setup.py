"""Driver compensation setup schema + onboarding minimum checks (no DB)."""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from types import SimpleNamespace

from app.models.enums import GrossCalcType, SettlementFrequency
from app.schemas.person_compensation_setup import PersonCompensationSetupWrite
from app.services.person_compensation_setup import compensation_profile_meets_onboarding_minimum


class TestPersonCompensationSetupWrite:
    def test_cpm_requires_loaded(self) -> None:
        with pytest.raises(ValidationError):
            PersonCompensationSetupWrite(
                gross_calc_type="CPM",
                cpm_loaded=None,
                settlement_frequency=SettlementFrequency.BIWEEKLY,
            )

    def test_cpm_ok(self) -> None:
        row = PersonCompensationSetupWrite(
            gross_calc_type="CPM",
            cpm_loaded=Decimal("0.62"),
            settlement_frequency=SettlementFrequency.WEEKLY,
            participates_in_fuel_discount_program=True,
        )
        assert row.gross_calc_type.value == "CPM"

    def test_percent_requires_rate(self) -> None:
        with pytest.raises(ValidationError):
            PersonCompensationSetupWrite(
                gross_calc_type="PERCENT_REVENUE",
                percent_rate=None,
                settlement_frequency=SettlementFrequency.BIWEEKLY,
            )


def _prof(**kwargs):
    base = {
        "gross_calc_type": GrossCalcType.CPM,
        "percent_rate": None,
        "cpm_loaded": Decimal("0.5"),
        "hourly_rate": None,
        "salary_amount": None,
        "flat_amount": None,
    }
    base.update(kwargs)
    return SimpleNamespace(**base)


def test_compensation_profile_meets_onboarding_minimum_cpm() -> None:
    assert compensation_profile_meets_onboarding_minimum(_prof(cpm_loaded=Decimal("0.01")))
    assert not compensation_profile_meets_onboarding_minimum(_prof(cpm_loaded=None))


def test_compensation_profile_meets_onboarding_minimum_percent() -> None:
    assert compensation_profile_meets_onboarding_minimum(
        _prof(
            gross_calc_type=GrossCalcType.PERCENT_REVENUE,
            percent_rate=Decimal("0.82"),
            cpm_loaded=None,
        )
    )
    assert not compensation_profile_meets_onboarding_minimum(
        _prof(
            gross_calc_type=GrossCalcType.PERCENT_REVENUE,
            percent_rate=None,
            cpm_loaded=None,
        )
    )


def _write(**kw):
    base = {"gross_calc_type": "PERCENT_REVENUE", "settlement_frequency": SettlementFrequency.BIWEEKLY}
    base.update(kw)
    return PersonCompensationSetupWrite(**base)


@pytest.mark.parametrize("value", ["0", "-0.1", "1.01", "75", "100", "0.12345", "abc", "NaN"])
def test_percent_rate_rejected_outside_fraction_or_precision(value: str) -> None:
    with pytest.raises(ValidationError):
        _write(percent_rate=value)


@pytest.mark.parametrize("value", ["0.0001", "0.75", "1", "1.0000"])
def test_percent_rate_accepted_as_fraction(value: str) -> None:
    assert _write(percent_rate=value).percent_rate == Decimal(value)


def test_percent_rate_never_divided() -> None:
    assert _write(percent_rate="0.75").percent_rate == Decimal("0.75")


def test_percent_rate_bounded_even_for_other_models() -> None:
    with pytest.raises(ValidationError):
        _write(gross_calc_type="CPM", cpm_loaded="0.5", percent_rate="75")


@pytest.mark.parametrize("loaded", ["0", "0.0000", "-0.1", "0.12345"])
def test_cpm_loaded_must_be_positive(loaded: str) -> None:
    with pytest.raises(ValidationError):
        _write(gross_calc_type="CPM", cpm_loaded=loaded)


def test_cpm_empty_may_be_zero() -> None:
    row = _write(gross_calc_type="CPM", cpm_loaded="0.55", cpm_empty="0")
    assert row.cpm_empty == Decimal("0")
    with pytest.raises(ValidationError):
        _write(gross_calc_type="CPM", cpm_loaded="0.55", cpm_empty="-0.01")


def test_readiness_rejects_zero_cpm_and_percent_over_one() -> None:
    assert not compensation_profile_meets_onboarding_minimum(_prof(cpm_loaded=Decimal("0")))
    assert not compensation_profile_meets_onboarding_minimum(
        _prof(gross_calc_type=GrossCalcType.PERCENT_REVENUE, percent_rate=Decimal("75"), cpm_loaded=None)
    )
    assert compensation_profile_meets_onboarding_minimum(
        _prof(gross_calc_type=GrossCalcType.PERCENT_REVENUE, percent_rate=Decimal("1"), cpm_loaded=None)
    )


def test_worker_type_mapping_requires_known_classification() -> None:
    from app.models.enums import WorkerType
    from app.services.person_compensation_setup import worker_type_for_employment_relationship

    assert worker_type_for_employment_relationship("company_driver") == WorkerType.EMPLOYEE_DRIVER
    assert worker_type_for_employment_relationship("owner_operator") == WorkerType.OWNER_OPERATOR_LEASED_ON
    for unknown in (None, "", "contractor", "lease_purchase"):
        with pytest.raises(ValueError, match="driver_classification_unknown"):
            worker_type_for_employment_relationship(unknown)


# ---- sheet #12 Part B: identity check (UUID = people.user_id + name; employee number is not used) ----

import asyncio  # noqa: E402


class _FakeDb:
    def __init__(self, people):
        self.people = people

    async def get(self, model, pk):
        return self.people.get(pk)

    async def scalar(self, *a, **k):  # compensation_storage_available -> tables exist
        return True


def _person(pid, user_id, first="Ana", last="Lopez", tenant_id=1):
    return SimpleNamespace(id=pid, tenant_id=tenant_id, user_id=user_id, first_name=first, last_name=last)


def _run_readiness(monkeypatch, *, payee, people):
    from app.services import person_compensation_setup as svc

    async def ext(*a, **k):
        return object()

    async def drv(*a, **k):
        return SimpleNamespace(payee_id=payee.id)

    async def pay(*a, **k):
        return payee

    async def prof(*a, **k):
        return _prof(cpm_loaded=Decimal("0.5"))

    monkeypatch.setattr(svc, "_get_driver_extension", ext)
    monkeypatch.setattr(svc, "_get_operational_driver_for_person", drv)
    monkeypatch.setattr(svc, "_get_payee_for_person", pay)
    monkeypatch.setattr(svc, "_select_current_profile_for_payee", prof)
    app = SimpleNamespace(person_id=10)
    return asyncio.run(svc.assert_combined_application_onboarding_ready(_FakeDb(people), tenant_id=1, app=app))


def test_identity_check_passes_on_matching_uuid_and_name(monkeypatch) -> None:
    people = {10: _person(10, "a" * 24)}
    payee = SimpleNamespace(id=5, person_id=10, display_name="  ana   LOPEZ ")
    _run_readiness(monkeypatch, payee=payee, people=people)


def test_identity_check_rejects_other_person_uuid(monkeypatch) -> None:
    people = {10: _person(10, "a" * 24), 11: _person(11, "b" * 24)}
    payee = SimpleNamespace(id=5, person_id=11, display_name="Ana Lopez")
    with pytest.raises(ValueError, match="onboarding_payee_identity_mismatch"):
        _run_readiness(monkeypatch, payee=payee, people=people)


def test_identity_check_rejects_name_mismatch_and_unlinked_payee(monkeypatch) -> None:
    people = {10: _person(10, "a" * 24)}
    with pytest.raises(ValueError, match="onboarding_payee_identity_mismatch"):
        _run_readiness(monkeypatch, payee=SimpleNamespace(id=5, person_id=10, display_name="Ana Perez"), people=people)
    with pytest.raises(ValueError, match="onboarding_payee_identity_mismatch"):
        _run_readiness(monkeypatch, payee=SimpleNamespace(id=5, person_id=None, display_name="Ana Lopez"), people=people)


# ---- compensation storage not built yet (payroll tables first): fail safe, never a server error ----


class _NoTablesDb:
    async def scalar(self, *a, **k):
        return False


def test_reads_are_empty_and_writes_refused_when_storage_missing(monkeypatch) -> None:
    from app.services import person_compensation_setup as svc

    async def ext(*a, **k):
        return SimpleNamespace(employment_relationship_type="company_driver")

    monkeypatch.setattr(svc, "_get_driver_extension", ext)
    out = asyncio.run(svc.get_person_compensation_setup(_NoTablesDb(), tenant_id=1, person_id=2))
    assert out.payee_id is None and out.gross_calc_type is None
    assert out.employment_relationship_type == "company_driver"
    with pytest.raises(ValueError, match="compensation_storage_unavailable"):
        asyncio.run(svc.upsert_person_compensation_setup(_NoTablesDb(), tenant_id=1, person_id=2, payload=_write(percent_rate="0.7")))
    with pytest.raises(ValueError, match="compensation_storage_unavailable"):
        asyncio.run(
            svc.apply_people_workspace_compensation_correction(_NoTablesDb(), tenant_id=1, person_id=2, payload=_write(percent_rate="0.7"))
        )


def test_approval_guard_does_not_require_compensation_when_storage_missing(monkeypatch) -> None:
    from app.services import person_compensation_setup as svc

    async def ext(*a, **k):
        return object()

    async def drv(*a, **k):
        return SimpleNamespace(payee_id=None)

    monkeypatch.setattr(svc, "_get_driver_extension", ext)
    monkeypatch.setattr(svc, "_get_operational_driver_for_person", drv)
    asyncio.run(
        svc.assert_combined_application_onboarding_ready(_NoTablesDb(), tenant_id=1, app=SimpleNamespace(person_id=10))
    )
