"""Fleet: read the VIN from a permit scan (local OCR) and confirm it with the NHTSA decoder. Only VINs leave the server."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, Callable

import httpx

from app.services import fleet_permit_reader as reader
from app.services import fleet_vin_lookup as lookup

MAX_LOOKUPS = 6


async def read_vin_and_decode(
    path: str | Path,
    *,
    ocr: reader.OcrFn = reader.tesseract_vin_words,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """OCR finds VIN candidates; NHTSA decodes the best few. confirmed = decoded cleanly (no NHTSA error text)."""
    found = await asyncio.to_thread(reader.find_vin_quick, path, ocr=ocr)
    cands = found["vin_candidates"][:MAX_LOOKUPS]
    results = await asyncio.gather(*(lookup.lookup_vin(c["vin"], client=client) for c in cands)) if cands else []
    decoded = [
        {**r, "ocr_score": c["score"], "confirmed": r["status"] == "ok" and r["error"] is None}
        for c, r in zip(cands, results)
        if r["status"] == "ok"
    ]
    warnings = list(found["warnings"])
    if cands and results and all(r["status"] == "unavailable" for r in results):
        warnings.append("VIN lookup service unavailable; VIN candidates are unconfirmed.")
    elif cands and not decoded:
        warnings.append("NHTSA could not decode any candidate; check the VIN by hand.")
    best = next((d for d in decoded if d["confirmed"]), decoded[0] if decoded else None)
    return {
        "vin": best["vin"] if best else None,
        "confirmed": bool(best and best["confirmed"]),
        "decoded": best,
        "vin_candidates": found["vin_candidates"],
        "warnings": warnings,
        "seconds_ocr": found["seconds"],
    }
