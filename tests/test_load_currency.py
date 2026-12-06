"""Load currency (owner 2026-12-05): CAD / USD / null, one per load, read from the document, never inferred."""
import pytest
from pydantic import ValidationError

from app.schemas.load import LoadCreate, LoadUpdate
from app.schemas.load_document_parse_semantic import coerce_semantic_extracted
from app.services.load_parser_mechanical_validation import _validate_numerics
from app.services.load_parser_rate_con_field_rules import get_load_rate_con_field_rules
from app.services.load_parser_semantic_to_product import map_semantic_extracted_to_product
from app.services.load_workspace_draft_mapper import DraftJsonMappingError, _parse_optional_currency


def _product(currency):
    sem = coerce_semantic_extracted({"broker_company": {}, "broker_agent": {}, "equipment": {}, "rate": 2841.0, "currency": currency})
    return map_semantic_extracted_to_product(sem)


@pytest.mark.parametrize("raw,want", [("USD", "USD"), ("CAD", "CAD"), (None, None)])
def test_parser_output_carries_currency_or_null(raw, want):
    assert _product(raw).currency == want


def test_parser_never_fills_customer_rate_or_converts():
    out = _product("USD")
    assert out.customer_rate is None and str(out.rate) == "2841.00"


def test_unknown_currency_from_the_model_is_dropped():
    out, warnings, _ = _validate_numerics({"rate": 100, "currency": "EUR"})
    assert out["currency"] is None and "invalid_currency: currency" in warnings


def test_contract_tells_the_model_to_read_not_infer():
    rule = get_load_rate_con_field_rules()["rules"]["rate_broker_pay"]
    text = " ".join(step.get("rule", "") for step in rule["before_populating"])
    assert "CAD, USD or null" in text and "Never infer currency from addresses" in text
    assert "currency" in rule["product_fields"]


def test_one_currency_per_load_and_only_cad_usd():
    assert LoadCreate(rate=1, currency="USD").currency == "USD"
    assert LoadCreate(rate=1).currency is None
    with pytest.raises(ValidationError):
        LoadCreate(rate=1, currency="EUR")
    assert LoadUpdate(expected_concurrency_version=1, currency="CAD").currency == "CAD"
    assert not hasattr(LoadCreate(), "customer_currency")


def test_draft_currency_blank_is_empty_and_bad_value_refused():
    assert _parse_optional_currency("") is None and _parse_optional_currency(None) is None
    assert _parse_optional_currency("usd") == "USD"
    with pytest.raises(DraftJsonMappingError):
        _parse_optional_currency("GBP")


def test_phone_extension_is_returned_separately_digits_only():
    sem = coerce_semantic_extracted({"broker_company": {}, "broker_agent": {"direct_phone": "555-123-4567", "extension": "x 123"}, "equipment": {}})
    out = map_semantic_extracted_to_product(sem)
    assert out.broker_contact_phone_snapshot == "555-123-4567" and out.broker_contact_extension_snapshot == "123"
    none = map_semantic_extracted_to_product(coerce_semantic_extracted({"broker_company": {}, "broker_agent": {}, "equipment": {}}))
    assert none.broker_contact_extension_snapshot is None


def test_contract_has_extension_rule():
    rules = get_load_rate_con_field_rules()["rules"]["broker_agent"]
    assert "broker_agent.extension" in rules["product_fields"] and "800-580-3101 x51879" in rules["extension_rule"] and "keep the complete text" in rules["extension_rule"]
