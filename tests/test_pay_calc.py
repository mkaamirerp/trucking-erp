"""Draft pay arithmetic (no database). All figures are made-up test values, not pay terms."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal as D

import pytest
from decimal import Decimal
from app.services import pay_calc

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
    return Miles(id_, "T-1", load, movement, D(miles), cleared)


def _build(terms, **kw):
    args = {"trip_numbers": ["T-1"], "miles": [], "hours": [], "fuel": [], "tolls": []}
    return build_statement(terms, **{**args, **kw})


def test_loaded_and_empty_miles_use_their_own_rates_and_keep_the_source() -> None:
    out = _build(OO, miles=[_miles(), _miles(2, "empty", "10.0", load=None, cleared=False)])
    assert [(x.source_module, x.source_id, x.amount) for x in out.lines] == [
        ("trip_miles", 1, D("201.00")),
        ("trip_miles", 2, D("10.00")),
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
        hours=[Hours(3, "T-1", start, start.replace(hour=11, minute=20))],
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
    out = _build(Terms("DRIVER_INC", "CPM", cpm_loaded=D("1"), cpm_empty=D("1"), currency="CAD"), miles=[_miles()],
                 fuel=[Charge(5, "Diesel", D("200"), "CAD", "NO_DISCOUNT")])
    assert [x.kind for x in out.lines] == ["earning", "deduction"]  # Driver Inc is charged fuel in company currency (owner 2026-12-06)
    assert not any("source deductions" in b for b in out.blockers)
    assert out.settlement_status == "blocked"


def test_earnings_carry_the_agreement_currency() -> None:
    out = _build(Terms("DRIVER_INC", "CPM", cpm_loaded=D("1"), currency="USD"), miles=[_miles()])
    assert [x.currency for x in out.lines] == ["USD"]
    assert not any("currency is not recorded" in b for b in out.blockers)


# ---- Company Commission, monthly agreement parts and settlement by currency (Payroll MASTER 3B, 3C, 3H) ----

def _commission_terms(**over):
    base = dict(worker_type=pay_calc.OWNER_OPERATOR, method="PERCENT_REVENUE", currency="CAD",
                percent_paid=Decimal("0.93"), tolls_payer="oo")
    return pay_calc.Terms(**{**base, **over})


def _statement(terms, loads, tolls=(), fuel=()):
    return pay_calc.build_statement(terms, trip_numbers=["DM1"], miles=[], hours=[], fuel=list(fuel), tolls=list(tolls),
                                    commission_loads=loads, recurring=[])


def test_commission_is_on_the_customer_rate_in_the_loads_own_currency():
    out = _statement(_commission_terms(), [
        pay_calc.CommissionLoad(1, "Nov-26-0001", "16481", "USD", Decimal("1300.00"), True),
        pay_calc.CommissionLoad(2, "Nov-26-0002", None, "CAD", Decimal("1450.00"), True)])
    got = {(x.currency, x.amount) for x in out.lines if x.kind == "earning"}
    assert got == {("USD", Decimal("1209.00")), ("CAD", Decimal("1348.50"))}  # the approved HTML: 7% kept


def test_commission_holds_uncleared_pod_and_missing_currency_without_blocking_the_rest():
    out = _statement(_commission_terms(), [
        pay_calc.CommissionLoad(1, "L1", None, "USD", Decimal("1000"), False),
        pay_calc.CommissionLoad(2, "L2", None, None, Decimal("1000"), True),
        pay_calc.CommissionLoad(3, "L3", None, "CAD", Decimal("1000"), True)])
    assert [x.amount for x in out.lines] == [Decimal("930.00")]
    assert any("POD not cleared" in b for b in out.blockers) and any("no customer rate or no currency" in b for b in out.blockers)


def test_tolls_are_deducted_only_when_the_agreement_says_the_owner_pays():
    toll = [pay_calc.Charge(9, "Toll NYSTA", Decimal("6.95"), "USD")]
    assert [x.amount for x in _statement(_commission_terms(), [], toll).lines if x.kind == "deduction"] == [Decimal("6.95")]
    assert not [x for x in _statement(_commission_terms(tolls_payer="company"), [], toll).lines if x.kind == "deduction"]
    assert any("who pays tolls" in b for b in _statement(_commission_terms(tolls_payer=None), [], toll).blockers)


def test_monthly_part_splits_by_pay_frequency_and_totals_exactly():
    parts = [pay_calc.monthly_part(Decimal("1234.57"), "WEEKLY", i) for i in range(5)]
    assert parts == [Decimal("308.64")] * 3 + [Decimal("308.65"), Decimal("0.00")]
    assert [pay_calc.monthly_part(Decimal("150"), "BIWEEKLY", i) for i in range(3)] == [Decimal("75.00"), Decimal("75.00"), Decimal("0.00")]
    assert pay_calc.monthly_part(Decimal("150"), "MONTHLY", 0) == Decimal("150.00")


def test_settlement_matches_the_approved_html_example():
    lines = [("earning", "USD", Decimal("1209.00")), ("earning", "CAD", Decimal("1348.50")),
             ("deduction", "USD", Decimal("412.36")), ("deduction", "USD", Decimal("100.00")),
             ("deduction", "USD", Decimal("3.00")), ("deduction", "USD", Decimal("48.75")),
             ("deduction", "CAD", Decimal("45.00")), ("deduction", "CAD", Decimal("1420.00"))]
    out = pay_calc.settle(lines, Decimal("1.3950"))
    assert out["payout"] == {"USD": Decimal("561.38")} and out["shortfall"] == {}
    assert out["conversions"] == [{"from": "USD", "to": "CAD", "from_amount": Decimal("83.51"), "to_amount": Decimal("116.50")}]


def test_settlement_without_a_rate_or_with_two_positive_balances_never_converts():
    lines = [("earning", "USD", Decimal("500")), ("earning", "CAD", Decimal("100")), ("deduction", "CAD", Decimal("160"))]
    no_rate = pay_calc.settle(lines, None)
    assert no_rate["shortfall"] == {"CAD": Decimal("60.00")} and no_rate["payout"] == {"USD": Decimal("500.00")} and not no_rate["conversions"]
    two = pay_calc.settle([("earning", "USD", Decimal("5")), ("earning", "CAD", Decimal("7"))], Decimal("1.4"))
    assert two["payout"] == {"USD": Decimal("5.00"), "CAD": Decimal("7.00")} and not two["conversions"]


def test_shortfall_larger_than_the_other_balance_stays_in_its_currency():
    out = pay_calc.settle([("earning", "USD", Decimal("10")), ("deduction", "CAD", Decimal("100"))], Decimal("1.4"))
    assert out["shortfall"] == {"CAD": Decimal("86.00")} and out["payout"] == {}


def test_company_currency_is_the_currency_of_the_companys_country_and_nothing_else():
    assert pay_calc.company_currency("CA") == "CAD" and pay_calc.company_currency(" us ") == "USD"
    assert pay_calc.company_currency(None) is None and pay_calc.company_currency("MX") is None


def test_driver_inc_statement_is_all_in_company_currency_with_conversion_inside_payroll():
    t = pay_calc.Terms(worker_type=pay_calc.DRIVER_INC, method="CPM", cpm_loaded=Decimal("0.60"), cpm_empty=Decimal("0.50"),
                       currency="CAD", tolls_payer="oo")
    fuel = [pay_calc.Charge(1, "DF fill", Decimal("400.00"), "USD", pay_calc.PUMP_PRICE_MODE)]
    toll = [pay_calc.Charge(2, "Toll NYSTA", Decimal("50.00"), "USD")]
    out = pay_calc.build_statement(t, trip_numbers=[], miles=[], hours=[], fuel=fuel, tolls=toll, bank_rate=Decimal("1.4000"))
    got = [(x.source_module, x.amount, x.currency) for x in out.lines]
    assert got == [("fuel_transaction", Decimal("560.00"), "CAD"), ("toll_transaction", Decimal("70.00"), "CAD")]
    no_rate = pay_calc.build_statement(t, trip_numbers=[], miles=[], hours=[], fuel=fuel, tolls=[], bank_rate=None)
    assert not no_rate.lines and any("cannot be converted" in b for b in no_rate.blockers)


def test_company_driver_has_no_fuel_toll_or_eld_deductions():
    t = pay_calc.Terms(worker_type=pay_calc.EMPLOYEE, method="HOURLY", hourly_rate=Decimal("25"), currency="CAD")
    out = pay_calc.build_statement(t, trip_numbers=[], miles=[], hours=[],
                                   fuel=[pay_calc.Charge(1, "DF", Decimal("10"), "USD", pay_calc.PUMP_PRICE_MODE)],
                                   tolls=[pay_calc.Charge(2, "Toll", Decimal("5"), "USD")], recurring=[])
    assert not [x for x in out.lines if x.kind == "deduction"]
