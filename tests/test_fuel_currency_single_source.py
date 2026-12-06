"""Currency aliases come from the provider profiles only; BVD ``US`` maps to USD."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.services.fuel_canonical import classify_currency, evidenced_currency_map
from app.services.fuel_bvd_extraction import extract_bvd_rows_from_digital_pdf
from app.services.fuel_provider_profile import apply_field_aliases

REPO = Path(__file__).resolve().parents[1]
PROFILES = json.loads((REPO / "app/contracts/fuel_provider_profiles.json").read_text())
EXPECTED = {"CN": "CAD", "US": "USD", "CAD": "CAD", "USD": "USD"}


def test_profiles_are_the_one_currency_list() -> None:
    assert PROFILES["BVD"]["currency_mappings"] == EXPECTED
    assert PROFILES["NATIONWIDE"]["currency_mappings"] == EXPECTED
    assert dict(evidenced_currency_map()) == EXPECTED
    assert classify_currency("US") == ("US", "USD")
    assert classify_currency("us") == ("us", "USD")
    assert classify_currency("ZZ") == ("ZZ", None)


@pytest.mark.parametrize(
    "pdf",
    [
        "scenario/samples/BVD_SAMPLE_990101_USD.pdf",
        "docs/fixtures/fuel/BVD_invoice_838710.pdf",
    ],
)
def test_bvd_us_lines_get_usd(pdf: str) -> None:
    rows, _warnings, _version = extract_bvd_rows_from_digital_pdf((REPO / pdf).read_bytes())
    with_currency = [r.fields for r in rows if r.fields.get("cur")]
    assert with_currency
    assert {f["cur"] for f in with_currency} == {"US"}
    for fields in with_currency:
        hydrated = apply_field_aliases({"CUR": fields["cur"]}, profile=PROFILES["BVD"])
        assert (hydrated["currency_raw"], hydrated["currency"]) == ("US", "USD")
        if fields.get("qty"):
            with_qty = apply_field_aliases(
                {"CUR": fields["cur"], "QTY": fields["qty"]}, profile=PROFILES["BVD"]
            )
            assert with_qty["quantity_unit"] == "gallons"


def test_api_rows_carry_iso_only_and_unknown_is_null() -> None:
    from app.schemas.fuel import FuelBvdRowOut

    base = {"id": 1, "import_id": "x", "row_type": "TRANSACTION", "qty": "10"}
    fields = {name: None for name, f in FuelBvdRowOut.model_fields.items() if f.is_required()}
    row = FuelBvdRowOut(**{**fields, **base, "cur": "CN"})
    assert (row.cur, row.currency_raw, row.quantity_unit) == ("CAD", "CN", "litres")
    unknown = FuelBvdRowOut(**{**fields, **base, "cur": "ZZ"})
    assert (unknown.cur, unknown.currency_raw, unknown.quantity_unit) == (None, "ZZ", None)
