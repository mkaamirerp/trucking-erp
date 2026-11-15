"""Fleet step 2: VIN lookup (NHTSA vPIC mapping, validation, failure handling, authz binding)."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from fastapi import HTTPException

from app.services import fleet_vin_lookup as svc

SAMPLE = "1XKYD49X9FJ973044"

NHTSA_ROW = {
    "ErrorCode": "0",
    "ErrorText": "0 - VIN decoded clean. Check Digit (9th position) is correct",
    "ModelYear": "2015",
    "Make": "KENWORTH",
    "Model": "T680",
    "EngineManufacturer": "PACCAR",
    "EngineModel": "MX-13",
    "EngineHP": "455",
    "FuelTypePrimary": "Diesel",
    "BodyClass": "Truck-Tractor",
    "GVWR": "Class 8: 33,001 lb and above (14,969 kg and above)",
}


def _client(json_body=None, exc: Exception | None = None, status: int = 200):
    client = MagicMock()
    resp = httpx.Response(status, json=json_body or {}, request=httpx.Request("GET", "https://x"))
    client.get = AsyncMock(side_effect=exc) if exc else AsyncMock(return_value=resp)
    return client


def test_mapping_fills_fields_and_normal_case() -> None:
    out = svc.map_nhtsa_result(NHTSA_ROW)
    s = out["suggestions"]
    assert (s["year"], s["make"], s["model"]) == (2015, "Kenworth", "T680")
    assert (s["engine_make"], s["engine_model"], s["horsepower"], s["fuel_type"]) == ("Paccar", "MX-13", 455, "diesel")
    assert out["info"]["body_class"] == "Truck-Tractor"
    assert out["info"]["weight_class"].startswith("Class 8")


def test_gvwr_class_never_becomes_pounds_or_axles() -> None:
    out = svc.map_nhtsa_result(NHTSA_ROW)
    assert "gvwr_lbs" not in out["suggestions"] and "num_axles" not in out["suggestions"]


@pytest.mark.parametrize(
    "raw,expected",
    [("Diesel", "diesel"), ("Gasoline", "gas"), ("Compressed Natural Gas (CNG)", "cng"), ("Electric", "electric"),
     ("Diesel, Electric (PHEV)", "diesel"), ("Hydrogen", None), ("", None), (None, None)],
)
def test_fuel_type_mapped_to_form_values_or_blank(raw, expected) -> None:
    assert svc.map_nhtsa_result({**NHTSA_ROW, "FuelTypePrimary": raw})["suggestions"]["fuel_type"] == expected


def test_mixed_case_and_empty_values_untouched() -> None:
    s = svc.map_nhtsa_result({"Make": "Great Dane", "Model": "", "ModelYear": "", "EngineHP": "Not Applicable"})["suggestions"]
    assert s["make"] == "Great Dane" and s["model"] is None and s["year"] is None and s["horsepower"] is None


def test_lookup_ok_sends_only_the_vin() -> None:
    client = _client({"Results": [NHTSA_ROW]})
    out = asyncio.run(svc.lookup_vin(SAMPLE, client=client))
    assert out["status"] == "ok" and out["error"] is None and out["suggestions"]["make"] == "Kenworth"
    args, kwargs = client.get.call_args
    assert args[0].endswith("/DecodeVinValues/" + SAMPLE)
    assert kwargs["params"] == {"format": "json"}
    assert set(kwargs) <= {"params", "timeout"}
    assert kwargs["timeout"] <= 8.0


def test_not_decoded_returns_nhtsa_error_text() -> None:
    row = {"ErrorCode": "1,11", "ErrorText": "1 - Check Digit (9th position) does not calculate properly", "Make": ""}
    out = asyncio.run(svc.lookup_vin(SAMPLE, client=_client({"Results": [row]})))
    assert out["status"] == "not_decoded" and "Check Digit" in out["error"]
    assert out["suggestions"]["make"] is None


@pytest.mark.parametrize(
    "client",
    [
        _client(exc=httpx.ReadTimeout("slow")),
        _client(exc=httpx.ConnectError("down")),
        _client({"x": 1}, status=503),
        _client({"Results": ["junk"]}),
    ],
    ids=["timeout", "connect", "http503", "bad-payload"],
)
def test_timeout_or_error_is_service_unavailable_never_raises(client) -> None:
    out = asyncio.run(svc.lookup_vin(SAMPLE, client=client))
    assert out["status"] == "unavailable" and "unavailable" in out["error"]
    assert all(v is None for v in out["suggestions"].values())


@pytest.mark.parametrize("vin", ["", "ABC", SAMPLE[:-1], SAMPLE + "1", "1XKYD49X9FJ97304O", "1XKYD49X9FJ97304I", "1XKYD49X9FJ97304Q", "1XKYD49X9FJ97304-"])
def test_invalid_vin_422_and_no_outbound_call(vin, monkeypatch) -> None:
    from app.routers import trucks as router

    called = AsyncMock()
    monkeypatch.setattr(svc, "lookup_vin", called)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(router.vin_lookup(vin, tenant_id=1, _user=None))
    assert exc.value.status_code == 422 and isinstance(exc.value.detail, str)
    called.assert_not_called()


def test_valid_vin_goes_out_normalised_and_rate_limited(monkeypatch) -> None:
    from app.routers import trucks as router

    called = AsyncMock(return_value={"status": "ok"})
    monkeypatch.setattr(svc, "lookup_vin", called)
    monkeypatch.setattr(svc, "vin_lookup_per_tenant", svc.SlidingWindowLimiter(2, 60))
    assert asyncio.run(router.vin_lookup(" " + SAMPLE.lower() + " ", tenant_id=1, _user=None)) == {"status": "ok"}
    called.assert_awaited_once_with(SAMPLE)
    asyncio.run(router.vin_lookup(SAMPLE, tenant_id=1, _user=None))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(router.vin_lookup(SAMPLE, tenant_id=1, _user=None))
    assert exc.value.status_code == 429
    asyncio.run(router.vin_lookup(SAMPLE, tenant_id=2, _user=None))  # other tenant has its own bucket


def test_route_before_truck_id_and_manage_binding() -> None:
    from app.authz.routes import binding_for
    from app.routers.trucks import router

    paths = [r.path for r in router.routes if "GET" in getattr(r, "methods", set())]
    assert paths.index("/trucks/vin-lookup/{vin}") < paths.index("/trucks/{truck_id}")
    b = binding_for("GET", "/api/v1/trucks/vin-lookup/{vin}")
    assert (b.resource, b.action) == ("assets.trucks", "manage")
