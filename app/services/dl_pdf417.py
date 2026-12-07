from __future__ import annotations

import re
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from PIL import Image, ImageEnhance, ImageFilter, ImageOps
import zxingcpp

# --- Applicant upload latency (strict monotonic budgets inside decode thread) ---
PDF417_APPLICANT_FAST_BUDGET_SEC = 1.5
PDF417_APPLICANT_THOROUGH_FALLBACK_BUDGET_SEC = 4.0
# asyncio guard (slightly above fast + thorough + PIL overhead)
PDF417_APPLICANT_THREAD_TIMEOUT_SEC = (
    PDF417_APPLICANT_FAST_BUDGET_SEC + PDF417_APPLICANT_THOROUGH_FALLBACK_BUDGET_SEC + 0.75
)
# LocalAverage on large stills can overrun the remaining slice; do not start it below this.
PDF417_LOCAL_AVERAGE_MIN_REMAINING_SEC = 0.75

_FIELD_CODES = (
    "DAQ", "DCS", "DAC", "DAD", "DAA",
    "DBA", "DBD", "DBB", "DBC", "DAU", "DAY",
    "DAG", "DAI", "DAJ", "DAK",
    "DCA", "DCB", "DCD", "DCF", "DCG", "DCK",
    "DDE", "DDF", "DDG",
)
_FIELD_CODES_SET = frozenset(_FIELD_CODES)
# Shared by position and line extractors. Zxx codes bound values only; they are not mapped.
_Z_EXTENSION_CODE = r"Z[A-Z0-9]{2}"
_FIELD_DELIMITER_RE = re.compile(
    r"(?:%s|%s)" % ("|".join(re.escape(c) for c in _FIELD_CODES), _Z_EXTENSION_CODE)
)

PDF417_INTAKE_METADATA_KEYS: frozenset[str] = frozenset(
    {"field_sources", "pdf417_text", "license_extract_warnings", "aamva_parse_meta"}
)

_MAX_DEBUG_ATTEMPTS = 120
# FAST (applicant): GlobalHistogram first (Ontario-back winner), LocalAverage after.
_ZXING_TRIES_FAST = (
    (zxingcpp.Binarizer.GlobalHistogram, False),
    (zxingcpp.Binarizer.GlobalHistogram, True),
    (zxingcpp.Binarizer.LocalAverage, False),
    (zxingcpp.Binarizer.LocalAverage, True),
)
# THOROUGH: same cheap-first order so the 4s budget can reach GlobalHistogram.
_ZXING_TRIES_THOROUGH = (
    (zxingcpp.Binarizer.GlobalHistogram, False),
    (zxingcpp.Binarizer.GlobalHistogram, True),
    (zxingcpp.Binarizer.LocalAverage, False),
    (zxingcpp.Binarizer.LocalAverage, True),
)


def _binarizer_label(b: zxingcpp.Binarizer) -> str:
    return getattr(b, "name", None) or str(b).split(".")[-1]


def _merge_field_sources(existing: dict | None, incoming: dict | None) -> dict:
    merged = dict(existing or {})
    for key, value in (incoming or {}).items():
        if value:
            merged[key] = value
    return merged


def meaningful_license_field_count(extracted: dict[str, Any]) -> int:
    n = 0
    for k, v in extracted.items():
        if k in PDF417_INTAKE_METADATA_KEYS:
            continue
        if v is None:
            continue
        if isinstance(v, str) and not v.strip():
            continue
        if isinstance(v, dict):
            continue
        n += 1
    return n


@dataclass(frozen=True)
class Pdf417DecodeMeta:
    winning_candidate: str | None
    winning_engine: str | None
    attempts: list[dict[str, Any]]
    """``fast`` | ``fast+thorough_fallback`` | ``thorough``"""
    pipeline: str = "thorough"
    fast_elapsed_ms: float | None = None
    thorough_elapsed_ms: float | None = None
    fast_candidate_count: int = 0
    thorough_candidate_count: int = 0
    source_width: int | None = None
    source_height: int | None = None

    def as_debug_dict(self) -> dict[str, Any]:
        return {
            "decode_winning_candidate": self.winning_candidate,
            "decode_winning_engine": self.winning_engine,
            "decode_attempt_count": len(self.attempts),
            "decode_attempts": self.attempts[:_MAX_DEBUG_ATTEMPTS],
            "decode_pipeline": self.pipeline,
            "decode_fast_elapsed_ms": self.fast_elapsed_ms,
            "decode_thorough_elapsed_ms": self.thorough_elapsed_ms,
            "decode_fast_candidate_count": self.fast_candidate_count,
            "decode_thorough_candidate_count": self.thorough_candidate_count,
            "source_width": self.source_width,
            "source_height": self.source_height,
        }


def _try_pyzbar_pdf417(pil_image: Image.Image) -> str | None:
    try:
        from pyzbar.pyzbar import ZBarSymbol
        from pyzbar.pyzbar import decode as zbar_decode
    except ImportError:
        return None
    try:
        codes = zbar_decode(pil_image, symbols=[ZBarSymbol.PDF417])
    except Exception:
        return None
    for code in codes:
        raw = getattr(code, "data", None)
        if raw:
            try:
                return raw.decode("utf-8", errors="replace")
            except Exception:
                return str(raw)
    return None


def _zxing_read(
    pil_image: Image.Image,
    *,
    binarizer: zxingcpp.Binarizer,
    try_invert: bool,
) -> str | None:
    barcodes = zxingcpp.read_barcodes(
        pil_image,
        formats=zxingcpp.BarcodeFormat.PDF417,
        try_rotate=True,
        try_downscale=True,
        try_invert=try_invert,
        binarizer=binarizer,
    )
    for barcode in barcodes:
        text = getattr(barcode, "text", None)
        if text:
            return str(text)
    return None


def _resize_lanczos(im: Image.Image, scale: float) -> Image.Image:
    w, h = im.size
    nw = max(8, int(w * scale))
    nh = max(8, int(h * scale))
    return im.resize((nw, nh), Image.Resampling.LANCZOS)


def _gray_variants_full(im: Image.Image, prefix: str) -> Iterator[tuple[str, Image.Image]]:
    """Rich preprocessing for full-frame and rotated full-frame paths."""
    g = ImageOps.grayscale(im)
    ac = ImageOps.autocontrast(g)
    yield f"{prefix}_gray_ac", ac
    yield f"{prefix}_gray_eq", ImageOps.equalize(g)
    yield f"{prefix}_gray_ct25", ImageEnhance.Contrast(ac).enhance(2.5)
    yield f"{prefix}_gray_ct32", ImageEnhance.Contrast(ac).enhance(3.2)
    sharp = ImageEnhance.Sharpness(ImageEnhance.Contrast(ac).enhance(2.2)).enhance(2.0)
    yield f"{prefix}_gray_sharp", sharp
    yield f"{prefix}_gray_unsharp", ac.filter(ImageFilter.UnsharpMask(radius=1.5, percent=130, threshold=2))
    yield f"{prefix}_gray_inv", ImageOps.invert(ac)
    yield f"{prefix}_gray_med3", ac.filter(ImageFilter.MedianFilter(size=3))
    yield f"{prefix}_bw128", ac.point(lambda p, _t=128: 255 if p > _t else 0, mode="1").convert("L")
    yield f"{prefix}_bw100", ac.point(lambda p, _t=100: 255 if p > _t else 0, mode="1").convert("L")
    yield f"{prefix}_bw160", ac.point(lambda p, _t=160: 255 if p > _t else 0, mode="1").convert("L")


def _gray_variants_crop(im: Image.Image, prefix: str) -> Iterator[tuple[str, Image.Image]]:
    """Lighter set for spatial crops (many crops × tries must stay bounded)."""
    g = ImageOps.grayscale(im)
    ac = ImageOps.autocontrast(g)
    yield f"{prefix}_gray_ac", ac
    yield f"{prefix}_gray_ct", ImageEnhance.Contrast(ac).enhance(2.9)
    yield f"{prefix}_gray_sharp", ImageEnhance.Sharpness(ImageEnhance.Contrast(ac).enhance(2.1)).enhance(1.9)
    yield f"{prefix}_gray_inv", ImageOps.invert(ac)
    yield f"{prefix}_bw128", ac.point(lambda p, _t=128: 255 if p > _t else 0, mode="1").convert("L")


def _build_spatial_crops(rgb: Image.Image) -> list[tuple[str, Image.Image]]:
    w, h = rgb.size
    out: list[tuple[str, Image.Image]] = []

    def add_crop(name: str, box: tuple[int, int, int, int]) -> None:
        x0, y0, x1, y1 = box
        x0 = max(0, min(w - 1, x0))
        x1 = max(x0 + 8, min(w, x1))
        y0 = max(0, min(h - 1, y0))
        y1 = max(y0 + 8, min(h, y1))
        out.append((name, rgb.crop((x0, y0, x1, y1))))

    add_crop("crop_lower52", (0, int(h * 0.48), w, h))
    add_crop("crop_lower45", (0, int(h * 0.55), w, h))
    add_crop("crop_lower38", (0, int(h * 0.62), w, h))
    add_crop("crop_lower30", (0, int(h * 0.70), w, h))
    add_crop("crop_lower25", (0, int(h * 0.75), w, h))
    add_crop("crop_lower20", (0, int(h * 0.80), w, h))
    add_crop("crop_lower15", (0, int(h * 0.85), w, h))
    add_crop("crop_lower25_inset", (int(w * 0.04), int(h * 0.75), int(w * 0.96), h))
    add_crop("crop_lower30_inset", (int(w * 0.06), int(h * 0.70), int(w * 0.94), h))
    add_crop("crop_band_bar", (int(w * 0.08), int(h * 0.82), int(w * 0.92), int(h * 0.98)))
    add_crop("crop_center_bottom", (int(w * 0.12), int(h * 0.58), int(w * 0.88), h))
    return out


def _build_fast_candidates(rgb: Image.Image) -> list[tuple[str, Image.Image]]:
    """Small prioritized set for applicant FAST phase (exactly 8 PIL variants)."""
    w, h = rgb.size
    out: list[tuple[str, Image.Image]] = []

    def push(name: str, im: Image.Image) -> None:
        out.append((name, im))

    push("fast_full_rgb", rgb)
    g = ImageOps.grayscale(rgb)
    ac = ImageOps.autocontrast(g)
    push("fast_full_gray_ac", ac)
    sharp = ImageEnhance.Sharpness(ImageEnhance.Contrast(ac).enhance(2.2)).enhance(1.9)
    push("fast_full_gray_sharp", sharp)
    push("fast_full_gray_inv", ImageOps.invert(ac))

    y25 = int(h * 0.75)
    band = rgb.crop((int(w * 0.08), int(h * 0.82), int(w * 0.92), int(h * 0.98)))
    push("fast_crop_band_rgb", band.convert("RGB"))
    push("fast_crop_band_gray_ac", ImageOps.autocontrast(ImageOps.grayscale(band)))
    lower = rgb.crop((0, y25, w, h))
    push("fast_crop_lower25_rgb", lower.convert("RGB"))
    g_lo = ImageOps.autocontrast(ImageOps.grayscale(lower))
    push("fast_crop_lower25_gray_ac", g_lo)
    return out


FAST_DECODE_CANDIDATE_COUNT = 8
"""Number of distinct images in :func:`_build_fast_candidates` (ZXing tries multiply this)."""


def _budget_hit(deadline_mon: float | None) -> bool:
    return deadline_mon is not None and time.monotonic() >= deadline_mon


def _remaining_sec(deadline_mon: float | None) -> float | None:
    if deadline_mon is None:
        return None
    return deadline_mon - time.monotonic()


def _is_expensive_binarizer(binarizer: zxingcpp.Binarizer) -> bool:
    return binarizer == zxingcpp.Binarizer.LocalAverage


def _should_skip_expensive(binarizer: zxingcpp.Binarizer, deadline_mon: float | None) -> bool:
    if not _is_expensive_binarizer(binarizer):
        return False
    remaining = _remaining_sec(deadline_mon)
    if remaining is None:
        return False
    return remaining < PDF417_LOCAL_AVERAGE_MIN_REMAINING_SEC


def _record_attempt(
    attempts: list[dict[str, Any]],
    *,
    phase: str,
    decoder: str,
    ok: bool,
    loop_t0: float,
    elapsed_ms: float = 0.0,
    candidate: str | None = None,
    binarizer: str | None = None,
    invert: bool | None = None,
    width: int | None = None,
    height: int | None = None,
    decoded_char_count: int = 0,
    skipped_due_to_budget: bool = False,
    note: str | None = None,
) -> None:
    row: dict[str, Any] = {
        "phase": phase,
        "decoder": decoder,
        "engine": decoder,
        "ok": ok,
        "elapsed_ms": round(elapsed_ms, 1),
        "cumulative_ms": round((time.monotonic() - loop_t0) * 1000, 1),
        "decoded_char_count": decoded_char_count if ok else 0,
        "skipped_due_to_budget": skipped_due_to_budget,
    }
    if candidate is not None:
        row["candidate"] = candidate
    if binarizer is not None:
        row["binarizer"] = binarizer
    if invert is not None:
        row["invert"] = invert
    if width is not None:
        row["width"] = width
    if height is not None:
        row["height"] = height
    if note is not None:
        row["note"] = note
    attempts.append(row)


def _decode_loop(
    candidates: list[tuple[str, Image.Image]],
    attempts: list[dict[str, Any]],
    *,
    deadline_mon: float | None,
    zxing_tries: tuple[tuple[zxingcpp.Binarizer, bool], ...],
    run_pyzbar: bool,
    phase: str,
    loop_t0: float | None = None,
) -> tuple[str | None, str | None, str | None]:
    """Return ``(text, winning_candidate, engine)``."""
    t0 = loop_t0 if loop_t0 is not None else time.monotonic()
    for cname, pil_im in candidates:
        if _budget_hit(deadline_mon):
            _record_attempt(
                attempts,
                phase=phase,
                decoder="none",
                ok=False,
                loop_t0=t0,
                skipped_due_to_budget=True,
                note="budget_exhausted",
            )
            break
        cw, ch = pil_im.size
        for binarizer, try_inv in zxing_tries:
            if _budget_hit(deadline_mon):
                _record_attempt(
                    attempts,
                    phase=phase,
                    decoder="none",
                    ok=False,
                    loop_t0=t0,
                    candidate=cname,
                    width=cw,
                    height=ch,
                    skipped_due_to_budget=True,
                    note="budget_exhausted",
                )
                return None, None, None
            if _should_skip_expensive(binarizer, deadline_mon):
                _record_attempt(
                    attempts,
                    phase=phase,
                    decoder="zxing",
                    ok=False,
                    loop_t0=t0,
                    candidate=cname,
                    binarizer=_binarizer_label(binarizer),
                    invert=try_inv,
                    width=cw,
                    height=ch,
                    skipped_due_to_budget=True,
                    note="skipped_due_to_budget",
                )
                continue
            t_att = time.monotonic()
            text = _zxing_read(pil_im, binarizer=binarizer, try_invert=try_inv)
            _record_attempt(
                attempts,
                phase=phase,
                decoder="zxing",
                ok=bool(text),
                loop_t0=t0,
                elapsed_ms=(time.monotonic() - t_att) * 1000,
                candidate=cname,
                binarizer=_binarizer_label(binarizer),
                invert=try_inv,
                width=cw,
                height=ch,
                decoded_char_count=len(text) if text else 0,
            )
            if text:
                return text, cname, "zxing"
    if run_pyzbar:
        for cname, pil_im in candidates:
            if _budget_hit(deadline_mon):
                _record_attempt(
                    attempts,
                    phase=phase,
                    decoder="pyzbar",
                    ok=False,
                    loop_t0=t0,
                    candidate=cname,
                    skipped_due_to_budget=True,
                    note="budget_exhausted",
                )
                break
            cw, ch = pil_im.size
            t_att = time.monotonic()
            text = _try_pyzbar_pdf417(pil_im)
            _record_attempt(
                attempts,
                phase=phase,
                decoder="pyzbar",
                ok=bool(text),
                loop_t0=t0,
                elapsed_ms=(time.monotonic() - t_att) * 1000,
                candidate=cname,
                width=cw,
                height=ch,
                decoded_char_count=len(text) if text else 0,
            )
            if text:
                return text, cname, "pyzbar"
    return None, None, None


def _enumerate_pdf417_image_candidates(rgb: Image.Image) -> list[tuple[str, Image.Image]]:
    w, h = rgb.size
    acc: list[tuple[str, Image.Image]] = []
    seen: set[int] = set()

    def push(name: str, im: Image.Image) -> None:
        sid = id(im)
        if sid in seen:
            return
        seen.add(sid)
        acc.append((name, im))

    push("full_rgb", rgb)
    for angle, tag in ((90, "r90"), (180, "r180"), (270, "r270")):
        push(f"full_rgb_{tag}", rgb.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC))

    if max(w, h) < 1400:
        push("full_rgb_up135", _resize_lanczos(rgb, 1.35))
        push("full_rgb_up175", _resize_lanczos(rgb, 1.75))
    if max(w, h) < 1100:
        push("full_rgb_up220", _resize_lanczos(rgb, 2.2))
    if w > 2000 or h > 2000:
        push("full_rgb_down2", _resize_lanczos(rgb, 0.5))
    if w > 2800 or h > 2800:
        push("full_rgb_down3", _resize_lanczos(rgb, 0.33))

    for gname, gim in _gray_variants_full(rgb, "full"):
        push(gname, gim)

    crops = _build_spatial_crops(rgb)
    for cname, cim in crops:
        push(f"{cname}_rgb", cim.convert("RGB"))
        for gname, gim in _gray_variants_crop(cim, cname):
            push(gname, gim)
        cw, ch = cim.size
        if cw >= 120 and ch >= 40:
            push(f"{cname}_up2", _resize_lanczos(cim, 2.0))
            push(f"{cname}_up25", _resize_lanczos(cim, 2.5))
        if cw > 900:
            push(f"{cname}_down085", _resize_lanczos(cim, 0.85))

    push("full_rgb_brighter", ImageEnhance.Brightness(rgb).enhance(1.25))
    push("full_rgb_darker", ImageEnhance.Brightness(rgb).enhance(0.82))
    push("full_rgb_sat", ImageEnhance.Color(rgb).enhance(1.35))

    return acc


def decode_pdf417_barcode_with_trace(
    image_path: str | Path,
    *,
    save_candidates_dir: Path | None = None,
    mode: Literal["applicant_two_phase", "thorough", "fast_only"] = "thorough",
) -> tuple[str | None, Pdf417DecodeMeta]:
    attempts: list[dict[str, Any]] = []

    try:
        with Image.open(image_path) as image:
            image = ImageOps.exif_transpose(image)
            rgb = image.convert("RGB")
    except Exception as exc:
        attempts.append({"candidate": "__open__", "engine": "none", "ok": False, "error": type(exc).__name__})
        return None, Pdf417DecodeMeta(None, None, attempts, pipeline="open_error")

    src_w, src_h = rgb.size

    def _meta(
        winner: str | None,
        engine: str | None,
        *,
        pipeline: str,
        fast_elapsed_ms: float | None = None,
        thorough_elapsed_ms: float | None = None,
        fast_candidate_count: int = 0,
        thorough_candidate_count: int = 0,
    ) -> Pdf417DecodeMeta:
        return Pdf417DecodeMeta(
            winner,
            engine,
            attempts,
            pipeline=pipeline,
            fast_elapsed_ms=fast_elapsed_ms,
            thorough_elapsed_ms=thorough_elapsed_ms,
            fast_candidate_count=fast_candidate_count,
            thorough_candidate_count=thorough_candidate_count,
            source_width=src_w,
            source_height=src_h,
        )

    if mode == "fast_only":
        t0 = time.monotonic()
        deadline = t0 + PDF417_APPLICANT_FAST_BUDGET_SEC
        fast_c = _build_fast_candidates(rgb)
        text, winner, engine = _decode_loop(
            fast_c,
            attempts,
            deadline_mon=deadline,
            zxing_tries=_ZXING_TRIES_FAST,
            run_pyzbar=False,
            phase="fast",
            loop_t0=t0,
        )
        elapsed_ms = (time.monotonic() - t0) * 1000
        if text:
            return text, _meta(
                winner, engine, pipeline="fast",
                fast_elapsed_ms=elapsed_ms, fast_candidate_count=len(fast_c),
            )
        return None, _meta(
            None, None, pipeline="fast",
            fast_elapsed_ms=elapsed_ms, fast_candidate_count=len(fast_c),
        )

    if mode == "applicant_two_phase":
        t_fast = time.monotonic()
        deadline_fast = t_fast + PDF417_APPLICANT_FAST_BUDGET_SEC
        fast_c = _build_fast_candidates(rgb)
        text, winner, engine = _decode_loop(
            fast_c,
            attempts,
            deadline_mon=deadline_fast,
            zxing_tries=_ZXING_TRIES_FAST,
            run_pyzbar=False,
            phase="fast",
            loop_t0=t_fast,
        )
        fast_ms = (time.monotonic() - t_fast) * 1000
        if text:
            return text, _meta(
                winner, engine, pipeline="fast",
                fast_elapsed_ms=fast_ms, fast_candidate_count=len(fast_c),
            )

        thorough_c = _enumerate_pdf417_image_candidates(rgb)
        t_th = time.monotonic()
        deadline_th = t_th + PDF417_APPLICANT_THOROUGH_FALLBACK_BUDGET_SEC
        text2, winner2, engine2 = _decode_loop(
            thorough_c,
            attempts,
            deadline_mon=deadline_th,
            zxing_tries=_ZXING_TRIES_THOROUGH,
            run_pyzbar=True,
            phase="thorough_fallback",
            loop_t0=t_th,
        )
        thorough_ms = (time.monotonic() - t_th) * 1000
        if text2:
            return text2, _meta(
                winner2, engine2, pipeline="fast+thorough_fallback",
                fast_elapsed_ms=fast_ms, thorough_elapsed_ms=thorough_ms,
                fast_candidate_count=len(fast_c), thorough_candidate_count=len(thorough_c),
            )
        return None, _meta(
            None, None, pipeline="fast+thorough_fallback",
            fast_elapsed_ms=fast_ms, thorough_elapsed_ms=thorough_ms,
            fast_candidate_count=len(fast_c), thorough_candidate_count=len(thorough_c),
        )

    # mode == "thorough" — ops / debug: full sweep, no time budget, pyzbar last
    candidates = _enumerate_pdf417_image_candidates(rgb)
    if save_candidates_dir is not None:
        save_candidates_dir.mkdir(parents=True, exist_ok=True)
        for idx, (cname, cim) in enumerate(candidates):
            safe = re.sub(r"[^\w.\-]+", "_", cname)[:120]
            out_p = save_candidates_dir / f"{idx:03d}_{safe}.png"
            try:
                cim.save(out_p)
            except Exception:
                pass

    t_th = time.monotonic()
    text, winner, engine = _decode_loop(
        candidates,
        attempts,
        deadline_mon=None,
        zxing_tries=_ZXING_TRIES_THOROUGH,
        run_pyzbar=True,
        phase="thorough",
        loop_t0=t_th,
    )
    if text:
        return text, _meta(
            winner, engine, pipeline="thorough",
            thorough_candidate_count=len(candidates),
        )
    return None, _meta(
        None, None, pipeline="thorough",
        thorough_candidate_count=len(candidates),
    )


def decode_pdf417_barcode_from_image(image_path: str | Path) -> str | None:
    text, _meta = decode_pdf417_barcode_with_trace(image_path, mode="applicant_two_phase")
    return text


def aamva_element_code_count(text: str) -> int:
    return len(_extract_field_map(text))


def apply_pdf417_to_intake(
    intake: dict[str, Any],
    *,
    raw_barcode_text: str | None,
    technical_error: str | None = None,
    decode_meta: Pdf417DecodeMeta | None = None,
) -> dict[str, Any]:
    out = dict(intake)
    debug: dict[str, Any] = {
        "attempted": True,
        "doc_side": "CDL_BACK",
        "decode_succeeded": False,
        "barcode_char_length": 0,
        "aamva_element_count": 0,
        "meaningful_field_count": 0,
        "extracted_intake_keys": [],
        "error": technical_error,
        "pdf417_text_stored": False,
    }
    if decode_meta:
        debug.update(decode_meta.as_debug_dict())

    if technical_error:
        out["license_extract_status"] = "FAILED"
        out["license_extract_debug"] = debug
        out["license_extract_error"] = technical_error
        return out

    if not raw_barcode_text:
        out["license_extract_status"] = "NO_FIELDS_FOUND"
        out["license_extract_debug"] = debug
        out.pop("license_extract_error", None)
        return out

    debug["decode_succeeded"] = True
    debug["barcode_char_length"] = len(raw_barcode_text)
    debug["aamva_element_count"] = aamva_element_code_count(raw_barcode_text)

    extracted = aamva_intake_from_pdf417_text(raw_barcode_text)
    debug["meaningful_field_count"] = meaningful_license_field_count(extracted)

    field_sources = extracted.pop("field_sources", None)
    extracted.pop("pdf417_text", None)
    parse_meta = extracted.pop("aamva_parse_meta", None)
    if isinstance(parse_meta, dict):
        debug.update(parse_meta)
    if not extracted.get("license_extract_warnings"):
        out.pop("license_extract_warnings", None)

    for key, value in extracted.items():
        if value not in (None, ""):
            out[key] = value
    if field_sources:
        out["field_sources"] = _merge_field_sources(out.get("field_sources"), field_sources)

    keys = sorted(k for k, v in extracted.items() if v not in (None, ""))
    debug["extracted_intake_keys"] = keys[:40]

    if debug["meaningful_field_count"] == 0:
        out["license_extract_status"] = "NO_FIELDS_FOUND"
    else:
        out["license_extract_status"] = "SUCCESS"
    out["license_extract_debug"] = debug
    out.pop("license_extract_error", None)
    return out


def _parse_date(value: str | None, fmt: str | None) -> str | None:
    """Parse one AAMVA date with exactly one format. No format, or an invalid date, gives None."""
    if not value or not fmt:
        return None
    raw = value.strip()
    if not re.fullmatch(r"\d{8}", raw):
        return None
    try:
        return datetime.strptime(raw, fmt).date().isoformat()
    except ValueError:
        return None


def _parse_sex(value: str | None) -> str | None:
    if not value:
        return None
    raw = value.strip().upper()
    if raw in {"1", "M", "MALE"}:
        return "M"
    if raw in {"2", "F", "FEMALE"}:
        return "F"
    if raw in {"9", "X", "U"}:
        return "X"
    return None


def _parse_country(value: str | None) -> str | None:
    if not value:
        return None
    raw = value.strip().upper()
    if raw in {"USA", "US", "UNITED STATES"}:
        return "US"
    if raw in {"CAN", "CA", "CANADA"}:
        return "CA"
    return None


def _normalize_text(text: str) -> str:
    normalized = text.replace("\0", "").replace("\x1e", "\n").replace("\x1d", "\n")
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
    normalized = normalized.replace("^", "\n")
    return normalized


def _clean_value(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = (
        value.replace("<LF>", " ")
        .replace("<CR>", " ")
        .replace("\n", " ")
        .replace("\r", " ")
        .strip(" *-\t")
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or None


def _extract_fields_with_delimiters(text: str) -> dict[str, str]:
    """Split on AAMVA D-codes and Zxx; store mapped D-codes only."""
    fields: dict[str, str] = {}
    matches = list(_FIELD_DELIMITER_RE.finditer(text))
    for idx, m in enumerate(matches):
        code = m.group(0)
        if code not in _FIELD_CODES_SET:
            continue
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        value = _clean_value(text[start:end])
        if value:
            fields.setdefault(code, value)
    return fields


# --- Structured AAMVA parsing --------------------------------------------------------------
# Header, subfile designators and line-by-line element split follow aamva_barcode_library
# (aamva/barcode.py, v0.6-beta, commit d37bc8d, https://github.com/benhovinga/aamva_barcode_library),
# Copyright (c) 2025 Benjamin P.C. Hovinga, MIT licence; full notice in app/services/aamva_iin.py.
# Adapted: decoder escape tokens, subfile offset realignment, controlled fallback, IIN and date rules.

# zxing-cpp returns control characters as readable tokens; header offsets count the real characters.
_DECODER_ESCAPES = (("<LF>", "\n"), ("<RS>", "\x1e"), ("<CR>", "\r"), ("<GS>", "\x1d"))
_LINE_SPLIT_RE = re.compile(r"[\n\r\x1e\x1d]")
_ELEMENT_CODE_RE = re.compile(r"[A-Z]{3}")
_HEADER_RE = re.compile(r"@\n\x1e\r(?:ANSI |AAMVA)(\d{6})(\d{2})")
_LOOSE_HEADER_RE = re.compile(r"(?:ANSI |AAMVA)(\d{6})(\d{2})")
_DESIGNATOR_RE = re.compile(r"([A-Z]{2})(\d{4})(\d{4})")
_ID_SUBFILE_TYPES = ("DL", "ID")
# A subfile may start a few characters away from its designated offset (bad offsets on real cards).
_MAX_OFFSET_SHIFT = 8

_ISO_DATE = "%Y%m%d"
_US_DATE = "%m%d%Y"

# Name and address codes: in the compact fallback these can be cut short at a code inside the value.
_NAME_ADDRESS_CODES = ("DCS", "DAC", "DAD", "DAA", "DAG", "DAI")
_TRUNCATION_FLAGS = (
    ("DDE", "last_name", "The barcode marks the last name as shortened. Check it against the card."),
    ("DDF", "first_name", "The barcode marks the first name as shortened. Check it against the card."),
    ("DDG", "middle_name", "The barcode marks the middle name as shortened. Check it against the card."),
)


@dataclass(frozen=True)
class AamvaParse:
    """Elements of the DL/ID subfile plus what the header said. ``method`` records how it was read."""

    elements: dict[str, str]
    method: str  # structured | lines | compact | none
    iin: str | None = None
    aamva_version: int | None = None
    notes: tuple[str, ...] = ()


def _unescape_decoder_text(text: str) -> str:
    out = text.replace("\0", "")
    for token, char in _DECODER_ESCAPES:
        out = out.replace(token, char)
    return out


def _elements_from_lines(body: str) -> dict[str, str]:
    """One element per line: the first three letters are the code, the rest is the whole value."""
    elements: dict[str, str] = {}
    for line in _LINE_SPLIT_RE.split(body):
        if len(line) < 3 or not _ELEMENT_CODE_RE.fullmatch(line[:3]):
            continue
        value = _clean_value(line[3:])
        if value:
            elements.setdefault(line[:3], value)
    return elements


def _parse_structured(text: str) -> AamvaParse | None:
    """Header + subfile designators + DL/ID subfile split by lines. None when the header is not valid."""
    at = text.find("@")
    if at < 0:
        return None
    t = text[at:]
    m = _HEADER_RE.match(t)
    if not m:
        return None
    iin, version = m.group(1), int(m.group(2))
    if version < 1:
        return None
    cursor = m.end()
    if version >= 2:
        if not re.fullmatch(r"\d{4}", t[cursor:cursor + 4]):
            return None
        entries = int(t[cursor + 2:cursor + 4])
        cursor += 4
    else:
        if not re.fullmatch(r"\d{2}", t[cursor:cursor + 2]):
            return None
        entries = int(t[cursor:cursor + 2])
        cursor += 2
    if entries < 1:
        return None
    designators: list[tuple[str, int, int]] = []
    for i in range(entries):
        d = _DESIGNATOR_RE.fullmatch(t[cursor + i * 10:cursor + i * 10 + 10])
        if not d:
            return None
        designators.append((d.group(1), int(d.group(2)), int(d.group(3))))
    designators_end = cursor + entries * 10

    notes: list[str] = []
    elements: dict[str, str] = {}
    shift: int | None = None
    for subfile_type, offset, length in designators:
        if subfile_type not in _ID_SUBFILE_TYPES:
            continue
        start = offset + (shift or 0)
        if t[start:start + 2] != subfile_type:
            found = t.find(subfile_type, max(designators_end, start - _MAX_OFFSET_SHIFT))
            if found < 0 or abs(found - offset) > _MAX_OFFSET_SHIFT:
                return None
            shift = found - offset
            start = found
            notes.append("subfile_offset_adjusted")
        # The subfile ends at its segment terminator (CR). The stated length is only a cross-check: a wrong
        # length must neither cut the last element nor run into the next subfile.
        stated_end = start + length - 1
        if length > 2 and t[stated_end:stated_end + 1] == "\r":
            end = stated_end
        else:
            terminator = t.find("\r", start + 2)
            end = terminator if terminator >= 0 else len(t)
            notes.append("subfile_length_adjusted")
        for code, value in _elements_from_lines(t[start + 2:end]).items():
            elements.setdefault(code, value)
    if not elements:
        return None
    return AamvaParse(elements, "structured", iin=iin, aamva_version=version, notes=tuple(notes))


def _parse_fallback(text: str) -> AamvaParse:
    """No valid header. Line mode when the text has element lines; compact split only without separators."""
    loose = _LOOSE_HEADER_RE.search(text)
    iin = loose.group(1) if loose else None
    version = int(loose.group(2)) if loose else None

    normalized = _normalize_text(text)
    lines = [ln.strip() for ln in normalized.split("\n") if ln.strip()]
    element_lines: list[str] = []
    for line in lines:
        if line.startswith(_ID_SUBFILE_TYPES) and line[2:5] in _FIELD_CODES_SET:
            line = line[2:]
        elif not _ELEMENT_CODE_RE.fullmatch(line[:3]) or line[:3] not in _FIELD_CODES_SET:
            embedded = re.search(r"(?:DL|ID)(D[A-Z]{2})", line)
            if not embedded or embedded.group(1) not in _FIELD_CODES_SET:
                continue
            line = line[embedded.start(1):]
        element_lines.append(line)

    if len(element_lines) >= 2:
        # Name/address lines are kept whole (HOLIDAY must not become HOLI). Other lines may hold several
        # elements without a break; those are split, and any name/address found that way is flagged.
        elements: dict[str, str] = {}
        notes = ["header_not_valid"]
        for line in element_lines:
            if line[:3] in _NAME_ADDRESS_CODES:
                found = _elements_from_lines(line)
            else:
                found = _extract_fields_with_delimiters(line)
                if any(code in found for code in _NAME_ADDRESS_CODES if code != line[:3]):
                    if "inline_split_name_address" not in notes:
                        notes.append("inline_split_name_address")
            for code, value in found.items():
                elements.setdefault(code, value)
        return AamvaParse(elements, "lines", iin=iin, aamva_version=version, notes=tuple(notes))

    # Compact text: no separators between elements, so the only way in is splitting at element codes.
    fields: dict[str, str] = {}
    for line in lines:
        if line.startswith(_ID_SUBFILE_TYPES) and line[2:5] in _FIELD_CODES_SET:
            line = line[2:]
        for code, value in _extract_fields_with_delimiters(line).items():
            fields.setdefault(code, value)
    method = "compact" if fields else "none"
    return AamvaParse(fields, method, iin=iin, aamva_version=version, notes=("header_not_valid",))


def parse_aamva_text(text: str) -> AamvaParse:
    """The single AAMVA text parser for Onboarding and People. Structured first, controlled fallback second."""
    unescaped = _unescape_decoder_text(text or "")
    return _parse_structured(unescaped) or _parse_fallback(unescaped)


def _extract_field_map(text: str) -> dict[str, str]:
    return parse_aamva_text(text).elements


def _date_format(version: int | None, country: str | None) -> str | None:
    """AAMVA version 3 and later: US dates MMDDCCYY, Canadian dates CCYYMMDD. Anything else is not verified."""
    if version is None or version < 3:
        return None
    if country == "US":
        return _US_DATE
    if country == "CA":
        return _ISO_DATE
    return None


def _warning(code: str, message: str, field: str | None = None) -> dict[str, str]:
    out = {"code": code, "message": message}
    if field:
        out["field"] = field
    return out


def aamva_intake_from_pdf417_text(text: str) -> dict[str, Any]:
    parsed = parse_aamva_text(text)
    fields = parsed.elements
    first_name = fields.get("DAC")
    last_name = fields.get("DCS")
    full_name = fields.get("DAA")
    middle_name = fields.get("DAD")

    if full_name and (not first_name or not last_name):
        parts = [part.strip() for part in re.split(r"[,\s]+", full_name) if part.strip()]
        if parts:
            last_name = last_name or parts[0]
        if len(parts) > 1:
            first_name = first_name or parts[1]
        if len(parts) > 2:
            middle_name = middle_name or " ".join(parts[2:])

    payload: dict[str, Any] = {}
    source_fields: dict[str, dict[str, Any]] = {}
    warnings: list[dict[str, str]] = []

    def put(key: str, value: str | None, source_key: str | None = None, confidence: float = 0.93) -> None:
        if not value:
            return
        payload[key] = value
        source_fields[source_key or key] = {"source": "pdf417", "confidence": confidence}

    # Issuing jurisdiction comes from the IIN only; DAJ is the residential address jurisdiction.
    from app.services.aamva_iin import issuing_jurisdiction_by_iin

    issuer = issuing_jurisdiction_by_iin(parsed.iin)
    if parsed.iin and issuer is None:
        warnings.append(_warning("issuer_unknown",
                                 f"The barcode issuer number {parsed.iin} is not in the AAMVA list. "
                                 "Enter the issuing jurisdiction by hand.", "license_region"))
    elif not parsed.iin and fields:
        warnings.append(_warning("issuer_missing",
                                 "The barcode has no issuer number. Enter the issuing jurisdiction by hand.",
                                 "license_region"))
    issuing_region = issuer.abbr if issuer else None
    card_country = _parse_country(fields.get("DCG"))
    issuing_country: str | None = issuer.country if issuer else card_country
    if issuer and card_country and card_country != issuer.country:
        warnings.append(_warning("country_conflict",
                                 f"The issuer number says {issuer.country} but the card says {card_country}. "
                                 "Dates were left empty.", "license_issuing_country"))
        issuing_country = None

    date_fmt = _date_format(parsed.aamva_version, issuing_country)
    date_values = {"DBA": "license_expiry", "DBD": "license_issue_date", "DBB": "date_of_birth"}
    present_dates = [code for code in date_values if fields.get(code)]
    if present_dates and date_fmt is None:
        warnings.append(_warning("date_format_unverified",
                                 "The date format for this barcode is not verified. Enter the dates by hand."))
    parsed_dates: dict[str, str | None] = {}
    for code, key in date_values.items():
        value = _parse_date(fields.get(code), date_fmt)
        parsed_dates[key] = value
        if fields.get(code) and date_fmt and value is None:
            warnings.append(_warning("date_invalid", "This date in the barcode is not a valid date.", key))

    license_number = fields.get("DAQ")
    residential_region = fields.get("DAJ")

    put("driver_license_number", license_number, "license_number")
    put("license_number", license_number, "license_number")
    put("license_region", issuing_region, "license_state")
    put("license_state", issuing_region, "license_state")
    put("license_issuing_country", issuing_country if issuer else None, confidence=0.95)
    put("license_expiry", parsed_dates["license_expiry"])
    put("license_issue_date", parsed_dates["license_issue_date"])
    put("license_class", fields.get("DCA"))
    put("cdl_class", fields.get("DCA"), "license_class")
    put("restrictions", fields.get("DCB"))
    put("endorsements", fields.get("DCD"))
    put("first_name", first_name)
    put("middle_name", middle_name, confidence=0.88)
    put("last_name", last_name)
    put("date_of_birth", parsed_dates["date_of_birth"])
    put("sex", _parse_sex(fields.get("DBC")))
    put("height", fields.get("DAU"))
    put("address_line", fields.get("DAG"), confidence=0.88)
    put("address_street", fields.get("DAG"), confidence=0.88)
    put("address_city", fields.get("DAI"), confidence=0.88)
    put("address_region", residential_region, confidence=0.88)
    # DCG is the country of ISSUE (AAMVA Annex D). The residential country comes only from DAJ, the state
    # or province of the cardholder address; unknown when DAJ is not a US state or Canadian province.
    from app.services.aamva_iin import country_of_us_or_canadian_jurisdiction

    residential_country = country_of_us_or_canadian_jurisdiction(residential_region)
    dak = fields.get("DAK")
    put("address_postal", dak, confidence=0.88)
    if residential_country == "US" and dak:
        put("zip_code", dak, confidence=0.88)
    put("address_country", residential_country, confidence=0.95)

    # Informational only: never blocks, never asks for confirmation, never compares identities.
    for code, key, message in _TRUNCATION_FLAGS:
        if (fields.get(code) or "").upper() == "T":
            warnings.append(_warning("name_truncated", message, key))
    if parsed.method == "compact" or "inline_split_name_address" in parsed.notes:
        for code in _NAME_ADDRESS_CODES:
            if fields.get(code):
                warnings.append(_warning("compact_barcode_unchecked",
                                         "The barcode had no line breaks. Names and address may be cut short; "
                                         "check them against the card."))
                break

    if payload:
        payload["field_sources"] = source_fields
        payload["pdf417_text"] = text
        if warnings:
            payload["license_extract_warnings"] = warnings
    payload_meta = {
        "aamva_parse_method": parsed.method,
        "aamva_iin": parsed.iin,
        "aamva_version": parsed.aamva_version,
        "aamva_parse_notes": list(parsed.notes),
        "aamva_warning_codes": [w["code"] for w in warnings],
    }
    if payload:
        payload["aamva_parse_meta"] = payload_meta
    return payload


def extract_pdf417_fields(
    image_path: str | Path,
    *,
    decode_meta_out: list[Pdf417DecodeMeta] | None = None,
) -> dict[str, Any]:
    text, meta = decode_pdf417_barcode_with_trace(image_path, mode="applicant_two_phase")
    if decode_meta_out is not None:
        decode_meta_out.append(meta)
    if not text:
        return {}
    return aamva_intake_from_pdf417_text(text)
