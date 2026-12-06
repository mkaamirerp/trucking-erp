"""Licence validation at approval and roster dates returned exactly as stored."""

from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from app.schemas.driver import DriverCreate, driver_row_to_list_out, driver_row_to_out
from app.services.approve_check import _licence_date_items


def _row(**kw):
    base = dict(id=1, person_id=1, first_name="A", last_name="B", email=None, phone="4165550101", hire_date=None,
                is_active=True, termination_date=None, issuing_country=None, issuing_region=None, license_number=None,
                license_class=None, license_issue_date=None, license_expiry_date=None)
    base.update(kw)
    return SimpleNamespace(**base)


def test_roster_returns_future_hire_date_unchanged() -> None:
    future = date.today() + timedelta(days=30)
    assert driver_row_to_list_out(_row(hire_date=future)).hire_date == future
    assert driver_row_to_out(_row(hire_date=future)).hire_date == future


def test_roster_returns_future_licence_expiry_unchanged() -> None:
    exp = date.today() + timedelta(days=700)
    cdl = SimpleNamespace(is_current=True, country="CA", region="ON", number="S5231-47918-60725", class_="AZ",
                          issue_date=date(2022, 3, 14), expiry_date=exp)
    out = driver_row_to_list_out(_row(), person=SimpleNamespace(first_name="A", last_name="B", email=None), cdl=cdl)
    assert out.license_expiry_date == exp and out.license_issue_date == date(2022, 3, 14)


def test_new_roster_input_still_rejects_future_dates() -> None:
    with pytest.raises(ValueError):
        DriverCreate(person_id=1, hire_date=date.today() + timedelta(days=1))


def _app(**kw):
    return SimpleNamespace(application_type="OWNER_OPERATOR", **kw)


def test_licence_dates_checked_at_approval() -> None:
    ok = {"license_issue_date": "2022-03-14", "license_expiry": "2027-03-14"}
    assert _licence_date_items(ok, _app()) == []
    swapped = {"license_issue_date": "2027-03-14", "license_expiry": "2022-03-14"}
    assert [i.code for i in _licence_date_items(swapped, _app())] == ["license_issue_in_future", "license_issue_after_expiry"] or \
        "license_issue_after_expiry" in [i.code for i in _licence_date_items(swapped, _app())]
    assert [i.code for i in _licence_date_items({"license_issue_date": "13/45/2020"}, _app())] == ["license_date_invalid:license_issue_date"]
    assert _licence_date_items({}, _app()) == []
    assert _licence_date_items(swapped, SimpleNamespace(application_type="HR")) == []
