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


# ---- compensation belongs to the Person for any job role (Payroll MASTER 3A; owner 2026-11-20) ----

import asyncio  # noqa: E402


class _OnePersonDb:
    """db.scalar returns the same row for every lookup (enough for the person/payee reads under test)."""

    def __init__(self, person):
        self.person = person

    async def scalar(self, *a, **k):
        return self.person


def test_a_person_without_the_driver_role_can_receive_compensation() -> None:
    from app.services import person_compensation_setup as svc

    dispatcher = SimpleNamespace(id=7, tenant_id=1, termination_date=None, employment_relationship_type="company_driver")
    got = asyncio.run(svc._get_person_for_compensation(_OnePersonDb(dispatcher), tenant_id=1, person_id=7))
    assert got is dispatcher  # no DRIVER role, no Driver Setup row needed


def test_a_terminated_or_unknown_person_cannot_receive_compensation() -> None:
    from datetime import date

    from app.services import person_compensation_setup as svc

    gone = SimpleNamespace(id=7, tenant_id=1, termination_date=date(2026, 1, 1))
    assert asyncio.run(svc._get_person_for_compensation(_OnePersonDb(gone), tenant_id=1, person_id=7)) is None
    assert asyncio.run(svc._get_person_for_compensation(_OnePersonDb(None), tenant_id=1, person_id=7)) is None


def test_employment_type_comes_from_people_and_old_driver_setup_is_only_a_fallback(monkeypatch) -> None:
    from app.services import person_compensation_setup as svc

    async def ext(*a, **k):
        return SimpleNamespace(employment_relationship_type="owner_operator")

    monkeypatch.setattr(svc, "_get_driver_extension", ext)
    with_type = SimpleNamespace(id=1, employment_relationship_type="company_driver")
    without = SimpleNamespace(id=1, employment_relationship_type=None)
    assert asyncio.run(svc._employment_type_for_person(None, tenant_id=1, person=with_type)) == "company_driver"
    assert asyncio.run(svc._employment_type_for_person(None, tenant_id=1, person=without)) == "owner_operator"


def test_saving_compensation_needs_an_employment_type(monkeypatch) -> None:
    from app.services import person_compensation_setup as svc

    async def storage(db):
        return True

    async def nothing(*a, **k):
        return None

    person = SimpleNamespace(id=3, tenant_id=1, termination_date=None, employment_relationship_type=None)
    monkeypatch.setattr(svc, "compensation_storage_available", storage)
    monkeypatch.setattr(svc, "_get_driver_extension", nothing)
    with pytest.raises(ValueError, match="employment_type_required"):
        asyncio.run(svc.upsert_person_compensation_setup(_OnePersonDb(person), tenant_id=1, person_id=3, payload=_write(percent_rate="0.7")))


# ---- compensation storage not built yet (payroll tables first): fail safe, never a server error ----


class _NoTablesDb:
    async def scalar(self, *a, **k):
        return False


def test_reads_are_empty_and_writes_refused_when_storage_missing(monkeypatch) -> None:
    from app.services import person_compensation_setup as svc

    class _Db:
        """First lookup is the person; every later one is the to_regclass storage check (False = no tables)."""

        def __init__(self):
            self.calls = 0

        async def scalar(self, *a, **k):
            self.calls += 1
            return SimpleNamespace(id=2, employment_relationship_type="company_driver") if self.calls == 1 else False

    out = asyncio.run(svc.get_person_compensation_setup(_Db(), tenant_id=1, person_id=2))
    assert out.payee_id is None and out.gross_calc_type is None
    assert out.employment_relationship_type == "company_driver"
    with pytest.raises(ValueError, match="compensation_storage_unavailable"):
        asyncio.run(svc.upsert_person_compensation_setup(_NoTablesDb(), tenant_id=1, person_id=2, payload=_write(percent_rate="0.7")))
    with pytest.raises(ValueError, match="compensation_storage_unavailable"):
        asyncio.run(
            svc.apply_people_workspace_compensation_correction(_NoTablesDb(), tenant_id=1, person_id=2, payload=_write(percent_rate="0.7"))
        )


def test_approval_guard_does_not_require_compensation_when_storage_missing() -> None:
    from app.services import person_compensation_setup as svc

    app = SimpleNamespace(
        application_type="DISPATCHER",
        intake_payload={"setup_employment": {"employment_relationship_type": "company_driver"}},
    )
    # employment type picked, no compensation saved, no compensation tables: approval is not blocked (MASTER 1.8)
    asyncio.run(svc.assert_combined_application_onboarding_ready(_NoTablesDb(), tenant_id=1, app=app))
