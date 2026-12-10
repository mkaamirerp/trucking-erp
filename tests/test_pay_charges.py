"""Charges Payroll adds to a Person (owner 2026-12-10, Payroll MASTER 3G-1). Pure functions."""
from decimal import Decimal as D

from app.services.pay_charges import instalment, status_of


def test_takes_the_agreed_amount_while_the_pay_covers_it():
    assert instalment(D("5000"), D("250"), D("0"), D("2000")) == D("250.00")


def test_last_instalment_takes_only_what_is_left():
    assert instalment(D("400"), D("150"), D("300"), D("2000")) == D("100.00")


def test_a_small_pay_takes_what_it_has_and_never_goes_negative():
    assert instalment(D("5000"), D("250"), D("0"), D("90.50")) == D("90.50")
    assert instalment(D("5000"), D("250"), D("0"), D("0")) == D("0.00")


def test_nothing_after_it_is_paid_off():
    assert instalment(D("400"), D("100"), D("400"), D("2000")) == D("0.00")


def test_status():
    assert status_of(D("400"), D("100"), False) == "open"
    assert status_of(D("400"), D("400"), False) == "paid"
    assert status_of(D("400"), D("100"), True) == "cancelled"
