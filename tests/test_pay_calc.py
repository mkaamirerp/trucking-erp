"""Draft pay arithmetic (no database). All figures are made-up test values, not pay terms."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal as D

import pytest

from app.services.pay_calc import (
    Agreement,
    Charge,
    Hours,
    Miles,
    Terms,
    agreement_for_work_dates,
    build_statement,
    totals_by_currency,
)

OO = Terms("OWNER_OPERATOR", "CPM", cpm_loaded=D("2.0000"), cpm_empty=D("1.0000"))
EMPLOYEE = Terms("EMPLOYEE", "HOURLY", hourly_rate=D("10.0000"))


def _miles(id_=1, movement="loaded", miles="100.5", load="L-1", cleared=True) -> Miles:
    return Miles(id_, "T-1", load, movement, D(miles), True, cleared)


def _build(terms, **kw):
    args = {"trip_numbers": ["T-1"], "miles": [], "hours": [], "fuel": [], "tolls": []}
    return build_statement(terms, **{**args, **kw})


def test_loaded_and_empty_miles_use_their_own_rates_and_keep_the_source() -> None:
    out = _build(OO, miles=[_miles(), _miles(2, "empty", "10.0", load=None, cleared=False)])
    assert [(x.source_module, x.source_id, x.amount, x.is_sample) for x in out.lines] == [
        ("trip_miles", 1, D("201.00"), True),
        ("trip_miles", 2, D("10.00"), True),
    ]


def test_owner_operator_loaded_miles_wait_for_a_cleared_pod() -> None:
    out = _build(OO, miles=[_miles(cleared=False)])
    assert out.lines == []
    assert any("POD not cleared for Load L-1" in b for b in out.blockers)


def test_fuel_is_deducted_in_its_own_currency_and_never_netted() -> None:
    out = _build(OO, miles=[_miles()], fuel=[Charge(5, "Diesel", D("600"), "USD", "NO_DISCOUNT")])
    totals = totals_by_currency([(x.kind, x.currency, x.amount) for x in out.lines])
    assert totals == [
        {"currency": None, "earnings": D("201.00"), "deductions": D("0.00")},
        {"currency": "USD", "earnings": D("0.00"), "deductions": D("600.00")},
    ]


def test_unrecorded_toll_payer_or_fuel_option_deducts_nothing() -> None:
    terms = Terms("OWNER_OPERATOR", "CPM", cpm_loaded=D("2"))
    out = _build(terms, fuel=[Charge(5, "Diesel", D("600"), "USD")], tolls=[Charge(9, "Toll", D("40"), None)])
    assert out.lines == []
    assert any("who pays tolls" in b for b in out.blockers)
    assert any("fuel option not recorded" in b for b in out.blockers)


def test_hourly_employee_is_paid_hours_and_never_charged_fuel() -> None:
    start = datetime(2030, 1, 1, 8, 0, tzinfo=timezone.utc)
    out = _build(
        EMPLOYEE,
        hours=[Hours(3, "T-1", start, start.replace(hour=11, minute=20), True)],
        fuel=[Charge(5, "Diesel", D("200"), "CAD")],
    )
    assert [(x.source_module, x.quantity, x.amount) for x in out.lines] == [("work_hours", D("3.33"), D("33.30"))]
    assert any("source deductions" in b for b in out.blockers)


def test_missing_inputs_are_reported_not_defaulted() -> None:
    out = _build(Terms("OWNER_OPERATOR", "CPM", cpm_loaded=D("2")), miles=[_miles(movement="empty")])
    assert out.lines == []
    assert any("No empty mileage rate" in b for b in out.blockers)
    assert any("No miles recorded for completed Trip T-1" in b for b in _build(OO).blockers)
    assert any("not for payment" in b for b in out.blockers)


# Made-up agreement versions; effective_to is the inclusive last day.
OLD = Agreement(1, date(2030, 1, 1), date(2030, 1, 15))
NEW = Agreement(2, date(2030, 1, 16), None)


@pytest.mark.parametrize(
    ("days", "expected"),
    [((date(2030, 1, 2), date(2030, 1, 15)), OLD), ((date(2030, 1, 16), date(2030, 1, 20)), NEW)],
)
def test_agreement_follows_the_work_dates_not_a_later_change(days, expected) -> None:
    assert agreement_for_work_dates([NEW, OLD], [("Trip T-1", d) for d in days]) == expected


def test_work_crossing_agreements_is_refused() -> None:
    with pytest.raises(ValueError, match="crosses pay agreements.*T-1 on 2030-01-15.*T-2 on 2030-01-16"):
        agreement_for_work_dates([OLD, NEW], [("Trip T-2", date(2030, 1, 16)), ("Trip T-1", date(2030, 1, 15))])


def test_work_date_without_an_agreement_is_refused() -> None:
    with pytest.raises(ValueError, match="no pay agreement covers Trip T-1 on 2029-12-31"):
        agreement_for_work_dates([OLD], [("Trip T-1", date(2029, 12, 31)), ("Trip T-1", date(2030, 1, 2))])


def test_owner_operator_settlement_stays_blocked_with_every_pod_cleared() -> None:
    out = _build(OO, miles=[_miles(cleared=True)])
    assert out.lines  # earnings are calculated
    assert out.settlement_status == "blocked"
    assert "company has been paid" in out.settlement_reason


def test_employee_draft_is_never_marked_eligible() -> None:
    assert _build(EMPLOYEE).settlement_status == "not_evaluated"


def test_fuel_option_is_applied_per_transaction() -> None:
    out = _build(OO, miles=[_miles()], fuel=[
        Charge(5, "Diesel A", D("10"), "USD", "NO_DISCOUNT"),
        Charge(6, "Diesel B", D("10"), "USD", None),
    ])
    assert [x.source_id for x in out.lines if x.source_module == "fuel_transaction"] == [5]


def test_bvd_fuel_codes_and_pump_price() -> None:
    from app.services.pay_calc import is_fuel_product, pump_amount

    assert [c for c in ("TA", "TF", "DF", "S", "C", "O") if is_fuel_product("BVD", c)] == ["TA", "TF", "DF"]
    assert is_fuel_product("MANUAL_ENTRY", "Diesel") and not is_fuel_product("MANUAL_ENTRY", "TA")
    assert pump_amount(D("554.24"), D("4.1490"), D("158.40"))[0] == D("657.20")
    assert pump_amount(D("600"), None, None) == (D("600.00"), "pump price")


def test_driver_incorporated_is_never_treated_as_an_employee() -> None:
    from app.models.enums import WorkerType
    from app.services.person_compensation_setup import worker_type_for_employment_relationship

    assert [worker_type_for_employment_relationship(k) for k in ("employee", "driver_inc", "owner_operator")] == [
        WorkerType.EMPLOYEE, WorkerType.DRIVER_INC, WorkerType.OWNER_OPERATOR]
    out = _build(Terms("DRIVER_INC", "CPM", cpm_loaded=D("1"), cpm_empty=D("1")), miles=[_miles()],
                 fuel=[Charge(5, "Diesel", D("200"), "CAD", "NO_DISCOUNT")])
    assert [x.kind for x in out.lines] == ["earning"]  # company pays fuel; no source deductions
    assert not any("source deductions" in b for b in out.blockers)
    assert out.settlement_status == "blocked"


def test_earnings_carry_the_agreement_currency() -> None:
    out = _build(Terms("DRIVER_INC", "CPM", cpm_loaded=D("1"), currency="USD"), miles=[_miles()])
    assert [x.currency for x in out.lines] == ["USD"]
    assert not any("currency is not recorded" in b for b in out.blockers)
