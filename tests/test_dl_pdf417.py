"""AAMVA / PDF417 text parsing (image decode tested indirectly via synthetic barcode strings)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

import pytest
import re
import time

from app.services.dl_pdf417 import (
    FAST_DECODE_CANDIDATE_COUNT,
    PDF417_APPLICANT_FAST_BUDGET_SEC,
    PDF417_APPLICANT_THOROUGH_FALLBACK_BUDGET_SEC,
    aamva_intake_from_pdf417_text,
    apply_pdf417_to_intake,
    decode_pdf417_barcode_with_trace,
    meaningful_license_field_count,
    _ZXING_TRIES_FAST,
    _ZXING_TRIES_THOROUGH,
    _binarizer_label,
    _build_fast_candidates,
    _decode_loop,
    _enumerate_pdf417_image_candidates,
    _extract_field_map,
    _parse_sex,
)


def test_ontario_dbc_day_delimiter_male() -> None:
    """DAY (eye color) must bound DBC so sex is not contaminated as '1 DAYUNK'."""
    text = "DBC1\nDAYUNK\nDAU160 cm\n"
    fields = _extract_field_map(text)
    assert fields.get("DBC") == "1"
    assert fields.get("DAY") == "UNK"
    assert fields.get("DAU") == "160 cm"
    payload = aamva_intake_from_pdf417_text(text)
    assert payload.get("sex") == "M"
    assert "eye_color" not in payload
    assert payload.get("height") == "160 cm"
    out = apply_pdf417_to_intake({}, raw_barcode_text=text, technical_error=None)
    assert out.get("sex") == "M"
    assert "sex" in (out.get("license_extract_debug") or {}).get("extracted_intake_keys", [])


def test_ontario_dbc_day_delimiter_female() -> None:
    text = "DBC2\nDAYUNK\nDAU165 cm\n"
    fields = _extract_field_map(text)
    assert fields.get("DBC") == "2"
    assert fields.get("DAY") == "UNK"
    assert fields.get("DAU") == "165 cm"
    payload = aamva_intake_from_pdf417_text(text)
    assert payload.get("sex") == "F"
    assert "eye_color" not in payload
    out = apply_pdf417_to_intake({}, raw_barcode_text=text, technical_error=None)
    assert out.get("sex") == "F"


def test_parse_sex_stays_strict_on_contaminated_dbc() -> None:
    assert _parse_sex("1") == "M"
    assert _parse_sex("2") == "F"
    assert _parse_sex("9") == "X"
    assert _parse_sex("1 DAYUNK") is None
    assert _parse_sex("2 DAYUNK") is None


def test_ontario_zxx_does_not_contaminate_dak() -> None:
    """Compact DAK immediately followed by ZOZ must not swallow the extension into postal."""
    text = "DAKN2R0N4ZOZEXTDAQH010062911981DCSMOTORISTSAMPLEDACJANEQA"
    fields = _extract_field_map(text)
    assert fields.get("DAK") == "N2R0N4"
    assert "ZOZ" not in (fields.get("DAK") or "")
    assert fields.get("DAQ") == "H010062911981"
    assert "ZOZ" not in fields
    payload = aamva_intake_from_pdf417_text(text)
    assert payload.get("address_postal") == "N2R0N4"
    assert "ZOZ" not in payload
    assert payload.get("driver_license_number") == "H010062911981"


def test_ontario_zxx_truncates_dck() -> None:
    text = (
        "DCK3088730*ZOZOAKH,TEST,NAMEZOBYZOCZOD"
        "DAQH010062911981DCSMOTORISTSAMPLEDACJANEQA"
    )
    fields = _extract_field_map(text)
    dck = fields.get("DCK") or ""
    assert dck == "3088730"
    assert "ZOZ" not in dck
    assert "ZOB" not in dck
    assert re.search(r"Z[A-Z0-9]{2}", dck) is None
    assert fields.get("DAQ") == "H010062911981"
    payload = aamva_intake_from_pdf417_text(text)
    assert "ZOZ" not in payload
    assert payload.get("driver_license_number") == "H010062911981"


def test_extract_field_map_uses_identity_not_field_count() -> None:
    """Three non-identity fields must not skip Zxx-aware segmentation / line fallback."""
    text = "DBC1DAYUNKDAU160 cmDAKN2R0N4ZOZEXT"
    fields = _extract_field_map(text)
    assert fields.get("DBC") == "1"
    assert fields.get("DAY") == "UNK"
    assert fields.get("DAK") == "N2R0N4"
    assert "ZOZ" not in (fields.get("DAK") or "")
    assert not fields.get("DAQ")
    assert not (fields.get("DCS") and fields.get("DAC"))


def test_extract_field_map_single_line_compact() -> None:
    # Many decoders return one physical line with no newlines between element ids.
    text = (
        "DL"
        "DAQH010062911981"
        "DCAF"
        "DCSMOTORISTSAMPLE"
        "DACJANEQA"
        "DAD"
        "DBD20160715"
        "DBA20360115"
        "DBB19850520"
        "DAJON"
        "DCGCAN"
    )
    fields = _extract_field_map(text)
    assert fields.get("DAQ") == "H010062911981"
    assert fields.get("DCS") == "MOTORISTSAMPLE"
    assert fields.get("DAC") == "JANEQA"
    assert fields.get("DCA") == "F"
    assert fields.get("DAJ") == "ON"
    assert fields.get("DCG") == "CAN"


def test_aamva_intake_from_pdf417_text_maps_license_fields() -> None:
    text = (
        "DLDAQH010062911981DCAF^DCSMOTORISTSAMPLE^DACJANEQA^DAD^"
        "DBD20160715^DBA20360115^DBB19850520^DAJON^DCGCAN^"
    )
    payload = aamva_intake_from_pdf417_text(text)
    assert payload.get("driver_license_number") == "H010062911981"
    # No header: no issuer number, so no issuing jurisdiction and no date format (never guessed).
    assert payload.get("license_region") is None
    assert payload.get("address_region") == "ON"
    assert payload.get("license_expiry") is None
    assert payload.get("license_issue_date") is None
    assert payload.get("date_of_birth") is None
    codes = {w["code"] for w in payload.get("license_extract_warnings", [])}
    assert {"issuer_missing", "date_format_unverified"} <= codes
    assert payload.get("cdl_class") == "F"
    assert payload.get("last_name") == "MOTORISTSAMPLE"
    assert payload.get("first_name") == "JANEQA"
    assert "field_sources" in payload
    assert payload.get("address_postal") is None
    assert payload.get("zip_code") is None


def test_aamva_intake_us_sets_zip_code_and_postal_from_dak() -> None:
    text = (
        "DLDAQH010062911981DCAF^DCSMOTORISTSAMPLE^DACJANEQA^DAD^"
        "DBD20160715^DBA20360115^DBB19850520^DAJTX^DCGUSA^DAK75001^"
    )
    payload = aamva_intake_from_pdf417_text(text)
    assert payload.get("address_country") == "US"
    assert payload.get("address_postal") == "75001"
    assert payload.get("zip_code") == "75001"


def test_meaningful_license_field_count_ignores_metadata() -> None:
    text = (
        "DLDAQH010062911981DCAF^DCSMOTORISTSAMPLE^DACJANEQA^DAD^"
        "DBD20160715^DBA20360115^DBB19850520^DAJON^DCGCAN^"
    )
    payload = aamva_intake_from_pdf417_text(text)
    assert meaningful_license_field_count(payload) >= 1
    assert "field_sources" in payload
    assert meaningful_license_field_count({"field_sources": {}, "pdf417_text": "x"}) == 0


def test_apply_pdf417_success_when_mapped_fields() -> None:
    text = (
        "DLDAQH010062911981DCAF^DCSMOTORISTSAMPLE^DACJANEQA^DAD^"
        "DBD20160715^DBA20360115^DBB19850520^DAJON^DCGCAN^"
    )
    out = apply_pdf417_to_intake({"step": "dl_upload"}, raw_barcode_text=text, technical_error=None)
    assert out["license_extract_status"] == "SUCCESS"
    assert out.get("driver_license_number") == "H010062911981"
    dbg = out.get("license_extract_debug") or {}
    assert dbg.get("decode_succeeded") is True
    assert dbg.get("meaningful_field_count", 0) >= 1


def test_apply_pdf417_no_fields_when_no_barcode_text() -> None:
    out = apply_pdf417_to_intake({}, raw_barcode_text=None, technical_error=None)
    assert out["license_extract_status"] == "NO_FIELDS_FOUND"
    dbg = out.get("license_extract_debug") or {}
    assert dbg.get("decode_succeeded") is False
    assert dbg.get("meaningful_field_count") == 0


def test_apply_pdf417_no_fields_when_text_unmapped() -> None:
    out = apply_pdf417_to_intake({}, raw_barcode_text="not an aamva payload", technical_error=None)
    assert out["license_extract_status"] == "NO_FIELDS_FOUND"
    dbg = out.get("license_extract_debug") or {}
    assert dbg.get("decode_succeeded") is True
    assert dbg.get("meaningful_field_count") == 0


def test_apply_pdf417_failed_on_technical_error() -> None:
    out = apply_pdf417_to_intake({}, raw_barcode_text=None, technical_error="decode_timeout")
    assert out["license_extract_status"] == "FAILED"
    assert out.get("license_extract_error") == "decode_timeout"


def test_preprocess_candidate_enumeration_reasonable_range() -> None:
    rgb = Image.new("RGB", (900, 1400), color=(210, 205, 200))
    candidates = _enumerate_pdf417_image_candidates(rgb)
    assert 45 <= len(candidates) <= 220


def test_fast_mode_exactly_eight_candidates() -> None:
    rgb = Image.new("RGB", (900, 1400), color=(210, 205, 200))
    fast = _build_fast_candidates(rgb)
    assert len(fast) == 8
    assert FAST_DECODE_CANDIDATE_COUNT == 8


def test_fast_only_finishes_within_budget_on_blank(tmp_path: Path) -> None:
    p = tmp_path / "blank.jpg"
    Image.new("RGB", (160, 160), "white").save(p, "JPEG")
    t0 = time.perf_counter()
    text, meta = decode_pdf417_barcode_with_trace(p, mode="fast_only")
    elapsed = time.perf_counter() - t0
    assert text is None
    assert meta.pipeline == "fast"
    assert elapsed < PDF417_APPLICANT_FAST_BUDGET_SEC + 0.85


def test_applicant_two_phase_blank_bounded_and_reports_timings(tmp_path: Path) -> None:
    p = tmp_path / "blank.jpg"
    Image.new("RGB", (160, 160), "white").save(p, "JPEG")
    t0 = time.perf_counter()
    text, meta = decode_pdf417_barcode_with_trace(p, mode="applicant_two_phase")
    elapsed = time.perf_counter() - t0
    assert text is None
    assert meta.pipeline == "fast+thorough_fallback"
    assert meta.fast_elapsed_ms is not None
    assert meta.thorough_elapsed_ms is not None
    assert meta.fast_elapsed_ms <= (PDF417_APPLICANT_FAST_BUDGET_SEC + 0.5) * 1000
    assert meta.thorough_elapsed_ms <= (PDF417_APPLICANT_THOROUGH_FALLBACK_BUDGET_SEC + 0.5) * 1000
    assert elapsed < (
        PDF417_APPLICANT_FAST_BUDGET_SEC + PDF417_APPLICANT_THOROUGH_FALLBACK_BUDGET_SEC + 1.25
    )


def test_thorough_mode_allows_many_attempts_on_blank(tmp_path: Path) -> None:
    p = tmp_path / "blank.jpg"
    Image.new("RGB", (160, 160), "white").save(p, "JPEG")
    text, meta = decode_pdf417_barcode_with_trace(p, mode="thorough")
    assert text is None
    assert meta.pipeline == "thorough"
    assert len(meta.attempts) >= 50


def test_decode_trace_on_blank_image_records_attempts(tmp_path: Path) -> None:
    p = tmp_path / "blank.jpg"
    Image.new("RGB", (160, 160), "white").save(p, "JPEG")
    text, meta = decode_pdf417_barcode_with_trace(p, mode="applicant_two_phase")
    assert text is None
    assert meta.winning_engine is None
    assert len(meta.attempts) >= 4
    assert any(a.get("engine") == "zxing" for a in meta.attempts)


def test_multiline_fallback() -> None:
    text = (
        "@\n"
        "ANSI 636000030001DL\n"
        "DAQ12345678\n"
        "DCSPUBLIC\n"
        "DACJANE\n"
        "DBA20301215\n"
        "DBD20151215\n"
        "DAJON\n"
    )
    payload = aamva_intake_from_pdf417_text(text)
    assert payload.get("driver_license_number") == "12345678"
    # Broken header, but the loose ANSI IIN 636000 (Virginia) is still the issuer; DAJ is residential.
    assert payload.get("license_region") == "VA"
    assert payload.get("address_region") == "ON"
    assert payload.get("last_name") == "PUBLIC"


def test_global_histogram_precedes_local_average() -> None:
    thorough = [_binarizer_label(b) for b, _inv in _ZXING_TRIES_THOROUGH]
    assert thorough.index("GlobalHistogram") < thorough.index("LocalAverage")
    fast = [_binarizer_label(b) for b, _inv in _ZXING_TRIES_FAST]
    assert fast[0] == "GlobalHistogram"
    assert fast.index("GlobalHistogram") < fast.index("LocalAverage")


def test_first_global_histogram_success_stops_later_attempts(monkeypatch, tmp_path: Path) -> None:
    calls: list[str] = []

    def fake_read(pil_image, *, binarizer, try_invert):
        calls.append(_binarizer_label(binarizer))
        if _binarizer_label(binarizer) == "GlobalHistogram":
            return "ANSI_SYNTHETIC_NO_PII"
        return None

    monkeypatch.setattr("app.services.dl_pdf417._zxing_read", fake_read)
    p = tmp_path / "blank.jpg"
    Image.new("RGB", (80, 80), "white").save(p, "JPEG")
    text, meta = decode_pdf417_barcode_with_trace(p, mode="applicant_two_phase")
    assert text == "ANSI_SYNTHETIC_NO_PII"
    assert calls == ["GlobalHistogram"]
    assert "LocalAverage" not in calls
    zxing_ok = [a for a in meta.attempts if a.get("engine") == "zxing"]
    assert len(zxing_ok) == 1
    assert zxing_ok[0].get("binarizer") == "GlobalHistogram"
    assert zxing_ok[0].get("decoded_char_count") == len("ANSI_SYNTHETIC_NO_PII")
    assert "ANSI_SYNTHETIC_NO_PII" not in str(meta.as_debug_dict())


def test_budget_skips_local_average_when_remaining_too_small(monkeypatch) -> None:
    launched: list[str] = []

    def fake_read(pil_image, *, binarizer, try_invert):
        launched.append(_binarizer_label(binarizer))
        return None

    monkeypatch.setattr("app.services.dl_pdf417._zxing_read", fake_read)
    rgb = Image.new("RGB", (24, 24), "white")
    attempts: list[dict] = []
    deadline = time.monotonic() + 0.05
    _decode_loop(
        [("full_rgb", rgb)],
        attempts,
        deadline_mon=deadline,
        zxing_tries=_ZXING_TRIES_THOROUGH,
        run_pyzbar=False,
        phase="thorough_fallback",
    )
    assert "GlobalHistogram" in launched
    assert "LocalAverage" not in launched
    assert any(a.get("skipped_due_to_budget") and a.get("binarizer") == "LocalAverage" for a in attempts)


def test_successful_decode_diagnostics_omit_barcode_payload() -> None:
    import json

    text = (
        "DLDAQH010062911981DCAF^DCSMOTORISTSAMPLE^DACJANEQA^DAD^"
        "DBD20160715^DBA20360115^DBB19850520^DAJON^DCGCAN^"
    )
    out = apply_pdf417_to_intake({"step": "dl_upload"}, raw_barcode_text=text, technical_error=None)
    dbg = out.get("license_extract_debug") or {}
    dumped = json.dumps(dbg)
    assert "pdf417_text" not in dbg
    assert "H010062911981" not in dumped
    assert "MOTORISTSAMPLE" not in dumped
    assert dbg.get("barcode_char_length") == len(text)
    assert dbg.get("meaningful_field_count", 0) >= 1
    assert out.get("driver_license_number") == "H010062911981"


_IMG0084_ORIGINAL = Path("/tmp/dl_pdf417_regress/img0084_original.jpg")
_IMG6446_PROCESSED = Path("/tmp/dl_pdf417_regress/img6446_processed.jpg")


def _assert_no_zxx_in_value(value: str | None) -> None:
    assert not re.search(r"Z[A-Z0-9]{2}", value or "")


@pytest.mark.skipif(not _IMG0084_ORIGINAL.is_file(), reason="live IMG_0084 original not on host")
def test_frozen_img0084_zxx_truncates_dck_preserves_intake() -> None:
    raw, _meta = decode_pdf417_barcode_with_trace(_IMG0084_ORIGINAL, mode="applicant_two_phase")
    assert raw
    fields = _extract_field_map(raw)
    assert fields.get("DAK") == "N2R0N4"
    _assert_no_zxx_in_value(fields.get("DAK"))
    assert fields.get("DCK")
    _assert_no_zxx_in_value(fields.get("DCK"))
    assert "ZOZ" not in fields
    payload = aamva_intake_from_pdf417_text(raw)
    out = apply_pdf417_to_intake({}, raw_barcode_text=raw, technical_error=None)
    assert out["license_extract_status"] == "SUCCESS"
    assert payload.get("sex") == "M"
    assert payload.get("license_region") == "ON"
    assert payload.get("address_postal") == "N2R0N4"
    assert payload.get("driver_license_number")
    assert payload.get("first_name")
    assert payload.get("last_name")
    assert payload.get("date_of_birth")
    assert payload.get("license_expiry")
    assert payload.get("license_issue_date")


@pytest.mark.skipif(not _IMG6446_PROCESSED.is_file(), reason="live IMG_6446 processed warp not on host")
def test_frozen_img6446_zxx_truncates_dck_preserves_intake() -> None:
    raw, _meta = decode_pdf417_barcode_with_trace(_IMG6446_PROCESSED, mode="applicant_two_phase")
    assert raw
    fields = _extract_field_map(raw)
    assert fields.get("DAK") == "N2R0N4"
    _assert_no_zxx_in_value(fields.get("DAK"))
    assert fields.get("DCK")
    _assert_no_zxx_in_value(fields.get("DCK"))
    assert "ZOZ" not in fields
    payload = aamva_intake_from_pdf417_text(raw)
    out = apply_pdf417_to_intake({}, raw_barcode_text=raw, technical_error=None)
    assert out["license_extract_status"] == "SUCCESS"
    assert payload.get("sex") == "F"
    assert payload.get("license_region") == "ON"
    assert payload.get("address_postal") == "N2R0N4"
    assert payload.get("driver_license_number")
    assert payload.get("first_name")
    assert payload.get("last_name")
    assert payload.get("date_of_birth")
    assert payload.get("license_expiry")
    assert payload.get("license_issue_date")


# --- Structured AAMVA parsing (owner instruction 2026-12-07-aamva-structured-parser-approved) ---------

from app.services.aamva_iin import ISSUING_JURISDICTIONS, issuing_jurisdiction_by_iin  # noqa: E402
from app.services.applicant_dl_pdf417 import clear_pdf417_extract_from_intake  # noqa: E402
from app.services.dl_pdf417 import parse_aamva_text  # noqa: E402


def _barcode(iin: str, version: int, elements: list[tuple[str, str]], *, escaped: bool = False,
             offset_shift: int = 0) -> str:
    """A well-formed AAMVA file: header, DL designator with true offset/length, DL subfile, ZX subfile."""
    dl_body = "DL" + "\n".join(code + value for code, value in elements) + "\r"
    z_body = "ZXZXA01\r"
    header_len = 21 if version >= 2 else 19
    first = header_len + 2 * 10
    head = f"@\n\x1e\rANSI {iin}{version:02d}" + ("00" if version >= 2 else "") + "02"
    designators = f"DL{first + offset_shift:04d}{len(dl_body):04d}ZX{first + len(dl_body):04d}{len(z_body):04d}"
    text = head + designators + dl_body + z_body
    if escaped:  # zxing-cpp text form
        text = text.replace("\n", "<LF>").replace("\x1e", "<RS>").replace("\r", "<CR>")
    return text


_ON_ELEMENTS = [
    ("DCA", "G"), ("DCB", "NONE"), ("DCD", "NONE"), ("DBA", "20290314"), ("DCS", "HOLIDAY"),
    ("DAC", "MARGARET"), ("DAD", "ANNE"), ("DBD", "20240314"), ("DBB", "19860314"), ("DBC", "2"),
    ("DAY", "BLU"), ("DAU", "165 cm"), ("DAG", "2300 SUNDAY CREEK ROAD"), ("DAI", "KITCHENER"),
    ("DAJ", "ON"), ("DAK", "N2R0N4"), ("DAQ", "H4120-78516-60314"), ("DCF", "HN2034571"),
    ("DCG", "CAN"), ("DDE", "N"), ("DDF", "N"), ("DDG", "N"),
]


def _codes(payload: dict) -> set[str]:
    return {w["code"] for w in payload.get("license_extract_warnings", [])}


def test_structured_holiday_and_sunday_creek_road_not_cut() -> None:
    payload = aamva_intake_from_pdf417_text(_barcode("636012", 9, _ON_ELEMENTS))
    assert payload["last_name"] == "HOLIDAY"
    assert payload["address_street"] == "2300 SUNDAY CREEK ROAD"
    assert payload["address_city"] == "KITCHENER"
    assert payload["first_name"] == "MARGARET"


def test_line_fallback_holiday_not_cut_when_header_is_broken() -> None:
    text = _barcode("636012", 9, _ON_ELEMENTS).replace("@\n\x1e\rANSI", "@\nANSI", 1)
    parsed = parse_aamva_text(text)
    assert parsed.method == "lines"
    payload = aamva_intake_from_pdf417_text(text)
    assert payload["last_name"] == "HOLIDAY"
    assert payload["address_street"] == "2300 SUNDAY CREEK ROAD"
    assert payload["license_region"] == "ON"


def test_new_york_sample_back_escaped_decoder_text() -> None:
    text = (
        "@<LF><RS><CR>ANSI 636001070002DL00410392ZN04330047DLDCANONE  <LF>DCBNONE        <LF>DCDNONE <LF>"
        "DBA08312013<LF>DCSMichael                                 <LF>DACM                                       "
        "<LF>DADMotorist                                <LF>DBD08312013<LF>DBB08312013<LF>DBC1<LF>DAYBRO<LF>"
        "DAU064 in<LF>DAG2345 ANYWHERE STREET               <LF>DAIYOUR CITY           <LF>DAJNY<LF>"
        "DAK123450000  <LF>DAQNONE                     <LF>DCFNONE                     <LF>DCGUSA<LF>DDEN<LF>"
        "DDFN<LF>DDGN<LF><CR>ZNZNAMDEyMzQ1Njc4OTAxMjM0NTY3ODkwMTIzNDU2Nzg5<LF><CR>"
    )
    parsed = parse_aamva_text(text)
    assert (parsed.method, parsed.iin, parsed.aamva_version) == ("structured", "636001", 7)
    assert parsed.notes == ()
    payload = aamva_intake_from_pdf417_text(text)
    assert payload["license_region"] == "NY"
    assert payload["license_issuing_country"] == "US"
    assert payload["license_expiry"] == "2013-08-31"
    assert payload["address_street"] == "2345 ANYWHERE STREET"
    assert payload["address_city"] == "YOUR CITY"
    assert "license_extract_warnings" not in payload


def test_ontario_canadian_dates_ccyymmdd() -> None:
    payload = aamva_intake_from_pdf417_text(_barcode("636012", 9, _ON_ELEMENTS, escaped=True))
    assert payload["license_region"] == "ON"
    assert payload["license_issuing_country"] == "CA"
    assert payload["license_expiry"] == "2029-03-14"
    assert payload["license_issue_date"] == "2024-03-14"
    assert payload["date_of_birth"] == "1986-03-14"
    assert payload["driver_license_number"] == "H4120-78516-60314"
    assert "license_extract_warnings" not in payload


def test_quebec_issuer_and_dates() -> None:
    elements = [
        ("DAQ", "L2563-140378-06"), ("DCS", "LAPOINTE"), ("DAC", "ANNE"), ("DAD", "MARIE"),
        ("DBB", "19780314"), ("DBD", "20220601"), ("DBA", "20300314"), ("DBC", "2"),
        ("DAG", "1450 RUE SAINT-DENIS"), ("DAI", "MONTREAL"), ("DAJ", "QC"), ("DAK", "H2X3K2"),
        ("DCA", "5"), ("DCG", "CAN"),
    ]
    payload = aamva_intake_from_pdf417_text(_barcode("604428", 8, elements))
    assert payload["license_region"] == "QC"
    assert payload["license_issuing_country"] == "CA"
    assert payload["license_expiry"] == "2030-03-14"
    assert payload["date_of_birth"] == "1978-03-14"
    assert payload["address_street"] == "1450 RUE SAINT-DENIS"


def test_american_dates_mmddccyy_and_invalid_left_empty() -> None:
    elements = [
        ("DAQ", "T64235789"), ("DCS", "WALKER"), ("DAC", "DANIEL"), ("DBA", "12102029"),
        ("DBD", "20250105"),  # CCYYMMDD on a US card: not valid as MMDDCCYY, so it stays empty
        ("DBB", "06061986"), ("DAJ", "VA"), ("DCG", "USA"),
    ]
    payload = aamva_intake_from_pdf417_text(_barcode("636000", 10, elements))
    assert payload["license_expiry"] == "2029-12-10"
    assert payload["date_of_birth"] == "1986-06-06"
    assert payload.get("license_issue_date") is None
    warns = [w for w in payload["license_extract_warnings"] if w["code"] == "date_invalid"]
    assert [w["field"] for w in warns] == ["license_issue_date"]


def test_old_aamva_version_dates_not_guessed() -> None:
    elements = [("DAQ", "S530-417-82-061-0"), ("DCS", "BRENNAN"), ("DAC", "PATRICK"),
                ("DBA", "03142029"), ("DBB", "03141982"), ("DAJ", "NJ"), ("DCG", "USA")]
    payload = aamva_intake_from_pdf417_text(_barcode("636036", 2, elements))
    assert payload.get("license_expiry") is None
    assert payload.get("date_of_birth") is None
    assert "date_format_unverified" in _codes(payload)
    assert payload["license_region"] == "NJ"


def test_unknown_issuer_leaves_issuing_jurisdiction_empty() -> None:
    elements = [("DAQ", "D4471-20983"), ("DCS", "OKAFOR"), ("DAC", "CHIDI"), ("DBA", "04182031"),
                ("DAJ", "TX"), ("DAK", "75001"), ("DCG", "USA")]
    payload = aamva_intake_from_pdf417_text(_barcode("636099", 9, elements))
    assert payload.get("license_region") is None
    assert payload.get("license_issuing_country") is None
    assert payload["address_region"] == "TX"
    assert payload["license_expiry"] == "2031-04-18"  # country from the card itself (DCG)
    assert "issuer_unknown" in _codes(payload)


def test_issuing_and_residential_jurisdictions_stay_separate() -> None:
    elements = [("DAQ", "W43218765104283"), ("DCS", "ROSSI"), ("DAC", "VINCENT"), ("DBA", "09212030"),
                ("DAG", "88 HUDSON STREET"), ("DAI", "HOBOKEN"), ("DAJ", "NJ"), ("DAK", "07030"),
                ("DCG", "USA")]
    payload = aamva_intake_from_pdf417_text(_barcode("636001", 10, elements))
    assert payload["license_region"] == "NY"
    assert payload["license_state"] == "NY"
    assert payload["address_region"] == "NJ"


def test_country_conflict_leaves_dates_empty() -> None:
    elements = [("DAQ", "H4120-78516-60314"), ("DCS", "HOLIDAY"), ("DAC", "MARGARET"),
                ("DBA", "20290314"), ("DAJ", "ON"), ("DCG", "USA")]
    payload = aamva_intake_from_pdf417_text(_barcode("636012", 9, elements))
    assert payload.get("license_expiry") is None
    assert "country_conflict" in _codes(payload)
    assert payload["license_region"] == "ON"


def test_malformed_headers_fall_back_without_cutting_values() -> None:
    good = _barcode("636012", 9, _ON_ELEMENTS)
    # Designator garbage: structured refused, line mode reads the elements whole.
    broken = good.replace("DL0041", "DLxx41", 1)
    assert parse_aamva_text(broken).method == "lines"
    assert aamva_intake_from_pdf417_text(broken)["address_street"] == "2300 SUNDAY CREEK ROAD"
    # Offsets off by three characters: structured, realigned.
    shifted = parse_aamva_text(_barcode("636012", 9, _ON_ELEMENTS, offset_shift=3))
    assert shifted.method == "structured"
    assert "subfile_offset_adjusted" in shifted.notes
    assert shifted.elements["DCS"] == "HOLIDAY"
    # No header at all.
    bare = "DAQH4120-78516-60314\nDCSHOLIDAY\nDACMARGARET\nDBA20290314\n"
    payload = aamva_intake_from_pdf417_text(bare)
    assert payload["last_name"] == "HOLIDAY"
    assert payload.get("license_expiry") is None
    assert {"issuer_missing", "date_format_unverified"} <= _codes(payload)
    # Empty / junk.
    assert aamva_intake_from_pdf417_text("@\n\x1e\rANSI 63") == {}


def test_compact_fallback_warns_names_may_be_cut() -> None:
    payload = aamva_intake_from_pdf417_text("DLDAQH4120-78516-60314DCSHOLIDAYDACMARGARET")
    assert payload["driver_license_number"] == "H4120-78516-60314"
    assert payload["last_name"] == "HOLI"  # compact text cannot be split safely ...
    assert "compact_barcode_unchecked" in _codes(payload)  # ... so it is never silent


def test_name_truncation_flags_are_warnings_only() -> None:
    elements = [e if e[0] not in ("DDE", "DDF") else (e[0], "T") for e in _ON_ELEMENTS]
    text = _barcode("636012", 9, elements)
    payload = aamva_intake_from_pdf417_text(text)
    warns = [w for w in payload["license_extract_warnings"] if w["code"] == "name_truncated"]
    assert sorted(w["field"] for w in warns) == ["first_name", "last_name"]
    out = apply_pdf417_to_intake({}, raw_barcode_text=text, technical_error=None)
    assert out["license_extract_status"] == "SUCCESS"
    assert out["last_name"] == "HOLIDAY"


def test_iin_table_corrections_and_size() -> None:
    assert len(ISSUING_JURISDICTIONS) == 72
    assert issuing_jurisdiction_by_iin("636020").abbr == "CO"
    assert issuing_jurisdiction_by_iin("636016").abbr == "NL"
    assert issuing_jurisdiction_by_iin("604428").abbr == "QC"
    assert issuing_jurisdiction_by_iin("636012").country == "CA"
    assert issuing_jurisdiction_by_iin("999999") is None


def test_apply_debug_has_parse_method_no_pii_and_warnings_clear_on_new_photo() -> None:
    import json

    elements = [e if e[0] != "DDE" else ("DDE", "T") for e in _ON_ELEMENTS]
    out = apply_pdf417_to_intake({}, raw_barcode_text=_barcode("636012", 9, elements), technical_error=None)
    dbg = out["license_extract_debug"]
    assert dbg["aamva_parse_method"] == "structured"
    assert dbg["aamva_iin"] == "636012"
    assert dbg["aamva_warning_codes"] == ["name_truncated"]
    assert "HOLIDAY" not in json.dumps(dbg)
    assert "aamva_parse_meta" not in out
    assert out["license_extract_warnings"]
    cleared = clear_pdf417_extract_from_intake(out)
    assert "license_extract_warnings" not in cleared
    assert "license_region" not in cleared and "license_issuing_country" not in cleared


# --- Follow-up 2026-12-07-parser-warnings-cleanup-deploy: subfile length, residential country -------


def _with_dl_length(text: str, new_length: int) -> str:
    m = re.search(r"DL(\d{4})(\d{4})", text)
    return text[:m.start(2)] + f"{new_length:04d}" + text[m.end(2):]


def test_short_subfile_length_does_not_cut_last_element() -> None:
    # The address is the last element of the DL subfile.
    good = _barcode("636012", 9, [e for e in _ON_ELEMENTS if e[0] != "DAG"] + [("DAG", "2300 SUNDAY CREEK ROAD")])
    real = int(re.search(r"DL\d{4}(\d{4})", good).group(1))
    for wrong in (real - 6, real - 1, 5):
        parsed = parse_aamva_text(_with_dl_length(good, wrong))
        assert parsed.method == "structured"
        assert parsed.elements["DAG"] == "2300 SUNDAY CREEK ROAD"
        assert "subfile_length_adjusted" in parsed.notes


def test_long_subfile_length_does_not_run_into_next_subfile() -> None:
    good = _barcode("636012", 9, _ON_ELEMENTS)
    real = int(re.search(r"DL\d{4}(\d{4})", good).group(1))
    parsed = parse_aamva_text(_with_dl_length(good, real + 6))
    assert parsed.elements["DDG"] == "N"
    assert "ZXA" not in parsed.elements
    assert "subfile_length_adjusted" in parsed.notes
    assert parse_aamva_text(good).notes == ()


def test_residential_country_from_daj_not_from_issuing_country() -> None:
    # Ontario licence, cardholder now living in New York: dates follow the issuer (Canada, CCYYMMDD).
    elements = [e for e in _ON_ELEMENTS if e[0] not in ("DAG", "DAI", "DAJ", "DAK")] + [
        ("DAG", "415 WEST 23RD STREET"), ("DAI", "NEW YORK"), ("DAJ", "NY"), ("DAK", "100110000"),
    ]
    payload = aamva_intake_from_pdf417_text(_barcode("636012", 9, elements))
    assert payload["license_region"] == "ON"
    assert payload["license_issuing_country"] == "CA"
    assert payload["license_expiry"] == "2029-03-14"
    assert payload["address_region"] == "NY"
    assert payload["address_country"] == "US"
    assert payload["zip_code"] == "100110000"
    assert "license_extract_warnings" not in payload


def test_residential_country_unknown_when_daj_not_us_or_canada() -> None:
    elements = [e for e in _ON_ELEMENTS if e[0] != "DAJ"] + [("DAJ", "XX")]
    payload = aamva_intake_from_pdf417_text(_barcode("636012", 9, elements))
    assert payload.get("address_country") is None
    assert payload["license_expiry"] == "2029-03-14"


def test_residential_country_lookup_us_and_canada_only() -> None:
    from app.services.aamva_iin import country_of_us_or_canadian_jurisdiction as c

    assert (c("NY"), c("on"), c("NL"), c("CO"), c("DC"), c("HL"), c("XX"), c(None)) == (
        "US", "CA", "CA", "US", "US", None, None, None)


def test_people_licence_read_returns_pdf417_issuing_country() -> None:
    """People replace / temporary licence screens fill the issuing country from the barcode IIN."""
    from app.services import people_licence_renewal as plr

    assert "license_issuing_country" in plr.READ_KEYS
    out = apply_pdf417_to_intake({}, raw_barcode_text=_barcode("636012", 9, _ON_ELEMENTS), technical_error=None)
    fields = {k: out.get(k) for k in plr.READ_KEYS if out.get(k) not in (None, "")}
    assert (fields["license_region"], fields["license_issuing_country"]) == ("ON", "CA")
