"""Fleet VIN lookup: decode a VIN with the public NHTSA vPIC service. Only the VIN leaves the server."""

from __future__ import annotations

import logging
import re
from typing import Any

import httpx

from app.utils.rate_limit import SlidingWindowLimiter

logger = logging.getLogger(__name__)

NHTSA_DECODE_URL = "https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/{vin}"
NHTSA_TIMEOUT_SECONDS = 8.0
VIN_RE = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")
UNAVAILABLE_MSG = "VIN lookup service unavailable. Enter the details by hand."

# Per workspace: lookups are cheap but go to a free public service.
vin_lookup_per_tenant = SlidingWindowLimiter(max_requests=60, window_seconds=600)

_FUEL_MAP = {"diesel": "diesel", "gasoline": "gas", "compressed natural gas (cng)": "cng", "electric": "electric"}


def normalize_vin(raw: str) -> str:
    return (raw or "").strip().upper()


def vin_format_error(vin: str) -> str | None:
    if len(vin) != 17:
        return f"A VIN has 17 characters (this has {len(vin)})."
    if re.search(r"[IOQ]", vin):
        return "A VIN never contains the letters I, O or Q."
    if not VIN_RE.match(vin):
        return "A VIN may contain only letters and digits."
    return None


def _clean(v: Any) -> str | None:
    s = str(v).strip() if v is not None else ""
    return s if s and s.lower() != "not applicable" else None


def _normal_case(v: str | None) -> str | None:
    """NHTSA often returns ALL CAPS; convert to normal case but leave words with digits alone."""
    if v is None or not v.isupper():
        return v
    return " ".join(w if any(c.isdigit() for c in w) else w.title() for w in v.split(" "))


def _to_int(v: Any) -> int | None:
    m = re.search(r"\d+", _clean(v) or "")
    return int(m.group()) if m else None


def _fuel(v: Any) -> str | None:
    first = (_clean(v) or "").split(",")[0].strip().lower()
    return _FUEL_MAP.get(first)


def map_nhtsa_result(row: dict[str, Any]) -> dict[str, Any]:
    """Map one NHTSA DecodeVinValues result to our fields. Suggestions only; GVWR stays info text."""
    suggestions = {
        "year": _to_int(row.get("ModelYear")),
        "make": _normal_case(_clean(row.get("Make"))),
        "model": _normal_case(_clean(row.get("Model"))),
        "engine_make": _normal_case(_clean(row.get("EngineManufacturer"))),
        "engine_model": _clean(row.get("EngineModel")),
        "horsepower": _to_int(row.get("EngineHP")),
        "fuel_type": _fuel(row.get("FuelTypePrimary")),
    }
    info = {"body_class": _clean(row.get("BodyClass")), "weight_class": _clean(row.get("GVWR"))}
    return {"suggestions": suggestions, "info": info}


def _result(status: str, vin: str, *, error: str | None = None, mapped: dict[str, Any] | None = None) -> dict[str, Any]:
    empty = {k: None for k in ("year", "make", "model", "engine_make", "engine_model", "horsepower", "fuel_type")}
    return {
        "status": status,
        "vin": vin,
        "error": error,
        "suggestions": (mapped or {}).get("suggestions", empty),
        "info": (mapped or {}).get("info", {"body_class": None, "weight_class": None}),
    }


async def lookup_vin(vin: str, *, client: httpx.AsyncClient | None = None) -> dict[str, Any]:
    """vin must already be validated. Returns status ok | not_decoded | unavailable; never raises."""
    try:
        own = client is None
        c = client or httpx.AsyncClient(timeout=NHTSA_TIMEOUT_SECONDS, follow_redirects=False)
        try:
            resp = await c.get(NHTSA_DECODE_URL.format(vin=vin), params={"format": "json"}, timeout=NHTSA_TIMEOUT_SECONDS)
        finally:
            if own:
                await c.aclose()
        resp.raise_for_status()
        results = resp.json().get("Results") or []
        row = results[0] if results else {}
        if not isinstance(row, dict):
            raise ValueError("unexpected NHTSA payload")
    except Exception as exc:  # timeout, network, HTTP status, bad JSON
        logger.warning("NHTSA VIN lookup failed: %s", type(exc).__name__)
        return _result("unavailable", vin, error=UNAVAILABLE_MSG)

    mapped = map_nhtsa_result(row)
    s = mapped["suggestions"]
    if not (s["make"] or s["model"] or s["year"]):
        text = _clean(row.get("ErrorText")) or "NHTSA could not decode this VIN."
        return _result("not_decoded", vin, error=text, mapped=mapped)
    code = _clean(row.get("ErrorCode")) or "0"
    note = _clean(row.get("ErrorText")) if code.split(",")[0].strip() != "0" else None
    return _result("ok", vin, error=note, mapped=mapped)
