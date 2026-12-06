from decimal import Decimal
from pathlib import Path

from app.services.toll_ny_tolls_by_mail_pdf import is_ny_tolls_by_mail, parse_ny_tolls_by_mail_pdf
from app.services.toll_pdf_effective import reconcile_effective_pdf_rows

SAMPLE = (Path(__file__).resolve().parents[1] / "scenario/samples/TOLLS_BY_MAIL_SCENARIO01_USD.pdf").read_bytes()


def test_bill_rows_total_plate_and_currency():
    assert is_ny_tolls_by_mail(SAMPLE)
    bill = parse_ny_tolls_by_mail_pdf(SAMPLE)
    tolls = [r for r in bill.rows if r.plate_number]
    assert (len(bill.rows), len(tolls)) == (28, 27)
    assert {r.plate_number for r in tolls} == {"PB48591"}
    assert bill.parsed_total_trip_charge == bill.source_total_trip_charge == Decimal("187.65")
    assert bill.reconciliation_ok and bill.source_total_trip_count is None
    assert (bill.source_metadata["currency"], bill.source_metadata["currency_raw"]) == ("USD", "US$")
    assert bill.source_metadata["late_or_other_fees"] == "$5.00"
    first = bill.rows[0]
    assert (first.entry_location, first.exit_location, first.entry_time) == (None, "Grand Island N", "18:40")


def test_missing_count_passes_only_for_this_profile():
    rows = [{"trip_charge_decimal": Decimal("1.00")}]
    args = dict(source_total_trip_count=None, source_total_trip_charge=Decimal("1.00"))
    assert not reconcile_effective_pdf_rows(rows, **args)["reconciliation_ok"]
    assert reconcile_effective_pdf_rows(rows, profile_code="NY_TOLLS_BY_MAIL_BILL_PDF", **args)["reconciliation_ok"]
