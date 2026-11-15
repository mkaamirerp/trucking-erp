"""Fleet registration reader: FABRICATED data only; Claude, NHTSA and storage are mocked."""

from __future__ import annotations

import asyncio
import io
import logging
from datetime import date
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from pypdf import PdfWriter

from app.core.config import settings
from app.services import fleet_registration_http as http
from app.services import fleet_registration_read as rr

VIN = "1M8GDM9AXKP042788"  # fabricated, valid check digit, 10th char K -> 2019
BAD_VIN = "1M8GDM9A5KP042788"  # fabricated, bad check digit
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20
JPG = b"\xff\xd8\xff" + b"0" * 20


def item(value, conf="high"):
    return {"value": value, "confidence": conf}


def raw(**over):
    base = {k: item(None, "low") for k in rr.FIELD_LABELS}
    base.update({
        "vin": item(VIN), "year": item("19"), "make": item("KW"), "model": item("CON"), "colour": item("RED"),
        "fuel": item("D"), "axles": item("3"), "plate_number": item("AB12345"), "plate_region": item("Ontario"),
        "registered_owner_name": item("EXAMPLE ONE INC."), "plate_owner_name": item("EXAMPLE TWO LTD"),
    })
    base.update(over)
    return base


NHTSA_OK = {"status": "ok", "vin": VIN, "error": None, "info": {},
            "suggestions": {"year": 2019, "make": "Kenworth", "model": "T680", "engine_make": "Cummins",
                            "engine_model": "ISX", "horsepower": 450, "fuel_type": "diesel"}}


def pdf_bytes(pages: int) -> bytes:
    w = PdfWriter()
    for _ in range(pages):
        w.add_blank_page(width=100, height=100)
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


@pytest.fixture(autouse=True)
def _key(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key-not-real")
    monkeypatch.setattr(rr, "detect_rotation_osd", lambda data, ext: None)
    monkeypatch.setattr(rr, "render_upright", lambda data, ext, deg: [b"jpeg"])


def run(kind="truck", claude_raw=None, lookup=NHTSA_OK, second=None, data=PNG, claude=None):
    claude = claude or AsyncMock(return_value=claude_raw if claude_raw is not None else raw())
    look = AsyncMock(return_value=lookup)
    sec = second or AsyncMock(return_value=None)
    res = asyncio.run(rr.read_registration(data, "reg.png", kind, claude=claude, lookup=look, second_opinion=sec))
    return res, claude, look, sec


# --- confidence filter ---

def test_high_and_medium_fields_survive_low_and_empty_are_listed() -> None:
    kept, medium, unclear = rr.keep_readable(raw(make=item("KW", "medium"), colour=item("RED", "low"), axles=item(None, "high")))
    assert kept["make"] == "KW" and medium == {"make"} and kept["vin"] == VIN
    assert "colour" not in kept and "axles" not in kept
    assert set(unclear) == {"colour", "axles"}


def test_medium_vin_is_never_accepted() -> None:
    kept, medium, unclear = rr.keep_readable(raw(vin=item(VIN, "medium")))
    assert "vin" not in kept and "vin" in unclear and "vin" not in medium


def test_medium_fields_are_filled_and_marked_low_stay_blank_and_are_reported() -> None:
    res, *_ = run(claude_raw=raw(plate_number=item("ZZ999", "medium"), registered_owner_name=item("EXAMPLE ONE INC.", "medium"),
                                 colour=item("RED", "low")))
    assert res["suggestions"]["plate_number"] == "ZZ999" and res["suggestions"]["registered_owner_name"] == "EXAMPLE ONE INC."
    assert sorted(res["check_fields"]) == ["plate_number", "registered_owner_name"]
    assert "color" not in res["suggestions"] and "Colour" in res["not_read_clearly"]
    assert "Plate number" not in res["not_read_clearly"]


def test_high_confidence_fields_get_no_mark() -> None:
    res, *_ = run()
    assert res["check_fields"] == []


def test_medium_field_overridden_by_nhtsa_is_not_marked() -> None:
    res, *_ = run(claude_raw=raw(make=item("KW", "medium"), year=item("19", "medium"), colour=item("RED", "medium"), axles=item("3", "medium")))
    assert res["suggestions"]["make"] == "Kenworth" and res["suggestions"]["year"] == "2019"
    assert sorted(res["check_fields"]) == ["color", "num_axles"]


def test_medium_fields_on_a_trailer_are_filled_and_marked() -> None:
    res, *_ = run("trailer", claude_raw=raw(plate_number=item("ZZ999", "medium"), colour=item("RED", "medium")))
    assert res["suggestions"]["plate_number"] == "ZZ999" and res["check_fields"] == ["plate_number"]


def test_medium_vin_stays_blank_even_though_other_medium_fields_fill() -> None:
    res, *_ = run(claude_raw=raw(vin=item(VIN, "medium"), plate_number=item("ZZ999", "medium")))
    assert "vin" not in res["suggestions"] and "VIN" in res["not_read_clearly"]
    assert res["suggestions"]["plate_number"] == "ZZ999" and "vin" not in res["check_fields"]


def test_malformed_model_output_is_treated_as_nothing_read() -> None:
    kept, medium, unclear = rr.keep_readable({"vin": "not an object", "year": {"value": 5, "confidence": "high"}})
    assert "vin" not in kept and kept["year"] == "5" and "vin" in unclear and medium == set()


# --- mapping ---

def test_full_truck_mapping_year_make_fuel_plate_region_owners() -> None:
    res, *_ = run()
    s = res["suggestions"]
    assert res["status"] == "ok"
    assert (s["vin"], s["year"], s["make"], s["model"]) == (VIN, "2019", "Kenworth", "T680")
    assert (s["engine_make"], s["engine_model"], s["horsepower"], s["fuel_type"]) == ("Cummins", "ISX", "450", "diesel")
    assert (s["color"], s["num_axles"], s["plate_number"], s["plate_region"]) == ("Red", "3", "AB12345", "ON")
    assert s["registered_owner_name"] == "EXAMPLE ONE INC." and s["plate_owner_name"] == "EXAMPLE TWO LTD"
    assert res["warnings"] == []


def test_trailer_returns_only_trailer_form_fields() -> None:
    res, *_ = run("trailer")
    assert set(res["suggestions"]) <= set(rr.FORM_FIELDS["trailer"])
    assert {"engine_make", "horsepower", "fuel_type", "color"}.isdisjoint(res["suggestions"])
    assert res["suggestions"]["make"] == "Kenworth" and "Fuel" not in res["not_read_clearly"]


def test_fuel_codes_used_when_nhtsa_has_no_fuel() -> None:
    nh = {**NHTSA_OK, "suggestions": {**NHTSA_OK["suggestions"], "fuel_type": None}}
    for code, want in (("D", "diesel"), ("G", "gas")):
        res, *_ = run(claude_raw=raw(fuel=item(code)), lookup=nh)
        assert res["suggestions"]["fuel_type"] == want
    res, *_ = run(claude_raw=raw(fuel=item("X")), lookup=nh)
    assert "fuel_type" not in res["suggestions"]


@pytest.mark.parametrize("two,four", [("15", 2015), ("19", 2019), ("99", 1999), ("2021", 2021)])
def test_two_digit_year_expands(two, four) -> None:
    assert rr.expand_year(two, today=date(2026, 11, 15)) == four


@pytest.mark.parametrize("abbr,full", [("KW", "Kenworth"), ("PB", "Peterbilt"), ("FL", "Freightliner"), ("IH", "International"),
                                       ("WS", "Western Star"), ("VOLV", "Volvo"), ("MACK", "Mack"), ("FRHT", "Freightliner")])
def test_make_abbreviations(abbr, full) -> None:
    assert rr.normalise_make(abbr) == full


def test_vin_year_character_options() -> None:
    assert 2019 in rr.vin_year_options(VIN) and 1989 in rr.vin_year_options(VIN)
    assert rr.vin_year_options("1M8GDM9AX1P042788") == {2001, 2031}


# --- NHTSA conflicts keep NHTSA and warn ---

def test_year_conflict_keeps_nhtsa_and_warns() -> None:
    res, *_ = run(claude_raw=raw(year=item("15")))
    assert res["suggestions"]["year"] == "2019"
    assert any(w["field"] == "year" and "2015" in w["message"] and "2019" in w["message"] for w in res["warnings"])


def test_make_conflict_keeps_nhtsa_and_warns() -> None:
    res, *_ = run(claude_raw=raw(make=item("PB")))
    assert res["suggestions"]["make"] == "Kenworth"
    assert any(w["field"] == "make" and "Peterbilt" in w["message"] for w in res["warnings"])


def test_matching_abbreviation_makes_no_warning() -> None:
    assert rr.makes_agree("KW", "KENWORTH") and rr.makes_agree("IH", "International Truck and Engine")
    assert not rr.makes_agree("PB", "Kenworth")


def test_year_conflict_with_vin_character_when_nhtsa_silent_warns_but_keeps_registration() -> None:
    nh = {**NHTSA_OK, "suggestions": {**NHTSA_OK["suggestions"], "year": None}}
    res, *_ = run(claude_raw=raw(year=item("2012")), lookup=nh)
    assert res["suggestions"]["year"] == "2012"
    assert any("year character" in w["message"] for w in res["warnings"])


# --- VIN validation, second opinion ---

@pytest.mark.parametrize("vin", ["1M8GDM9AXKP04278", "1M8GDM9AXKP0427888", "1M8GDM9AXKP04278O", "1M8GDM9AXKP04278I"])
def test_bad_format_vin_never_filled_without_a_confirmed_second_opinion(vin) -> None:
    res, _, look, sec = run(claude_raw=raw(vin=item(vin)))
    assert "vin" not in res["suggestions"] and "VIN" in res["not_read_clearly"]
    assert any(w["field"] == "vin" and "left blank" in w["message"] for w in res["warnings"])
    sec.assert_awaited_once()
    look.assert_not_called()


def test_bad_check_digit_uses_confirmed_second_opinion() -> None:
    second = AsyncMock(return_value={"vin": VIN, "confirmed": True, "decoded": NHTSA_OK})
    res, _, look, _ = run(claude_raw=raw(vin=item(BAD_VIN)), second=second)
    assert res["suggestions"]["vin"] == VIN
    assert any(w["field"] == "vin" and "second reader" in w["message"] for w in res["warnings"])
    look.assert_not_called()  # decode came with the second opinion


def test_unconfirmed_second_opinion_is_not_used() -> None:
    second = AsyncMock(return_value={"vin": VIN, "confirmed": False, "decoded": None})
    res, *_ = run(claude_raw=raw(vin=item(BAD_VIN)), second=second)
    assert "vin" not in res["suggestions"]


def test_valid_vin_needs_no_second_opinion() -> None:
    _, _, _, sec = run()
    sec.assert_not_called()


def test_vin_not_read_with_high_confidence_stays_blank() -> None:
    res, _, look, _ = run(claude_raw=raw(vin=item(VIN, "medium")))
    assert "vin" not in res["suggestions"] and "VIN" in res["not_read_clearly"]
    look.assert_not_called()


def test_nhtsa_unavailable_keeps_valid_vin_and_registration_values() -> None:
    res, *_ = run(lookup={"status": "unavailable", "error": "x", "suggestions": {}, "info": {}})
    assert res["suggestions"]["vin"] == VIN and res["suggestions"]["make"] == "Kenworth"  # abbreviation expanded
    assert res["suggestions"]["year"] == "2019" and "engine_make" not in res["suggestions"]
    assert any("not available" in w["message"] for w in res["warnings"])


def test_nhtsa_cannot_decode_warns_with_its_text() -> None:
    res, *_ = run(lookup={"status": "not_decoded", "error": "NHTSA says no", "suggestions": {}, "info": {}})
    assert any("NHTSA says no" in w["message"] for w in res["warnings"])


# --- not_available, failures, logging ---

def test_no_api_key_gives_not_available_and_no_outbound_call(monkeypatch) -> None:
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    res, claude, look, _ = run()
    assert res["status"] == "not_available" and res["suggestions"] == {} and "by hand" in res["message"]
    claude.assert_not_called()
    look.assert_not_called()


def test_claude_error_is_unavailable_never_raises() -> None:
    res, *_ = run(claude=AsyncMock(side_effect=RuntimeError("boom api-key-detail")))
    assert res["status"] == "unavailable" and "boom" not in str(res)


def test_claude_call_uses_setting_model_schema_and_the_file() -> None:
    _, claude, *_ = run()
    kw = claude.await_args.kwargs
    assert kw["model"] == settings.fleet_registration_model == "claude-sonnet-5-5"
    assert kw["input_file_bytes"] == PNG and kw["schema"]["required"] == [*rr.FIELD_LABELS, rr.ROTATION_KEY]
    props = kw["schema"]["properties"]["vin"]["properties"]
    assert props["confidence"]["enum"] == ["high", "medium", "low"]


def test_document_and_output_are_never_logged(caplog) -> None:
    with caplog.at_level(logging.DEBUG, logger="app.services.fleet_registration_read"):
        run()
    text = " ".join(r.getMessage() for r in caplog.records)
    assert VIN not in text and "EXAMPLE" not in text and "AB12345" not in text and "status=ok" in text


# --- upload limits ---

def test_upload_types_and_limits() -> None:
    assert rr.validate_upload(PNG) == "png" and rr.validate_upload(JPG) == "jpg"
    assert rr.validate_upload(pdf_bytes(3)) == "pdf"
    for bad, msg in ((b"", "empty"), (b"hello world", "PDF, JPG or PNG"), (PNG + b"0" * rr.MAX_UPLOAD_BYTES, "too large"),
                     (pdf_bytes(4), "4 pages"), (b"%PDF-1.4 garbage", "could not be opened")):
        with pytest.raises(rr.UploadRejected, match=msg):
            rr.validate_upload(bad)


def test_http_layer_rejects_before_any_outbound_call(monkeypatch) -> None:
    called = AsyncMock()
    monkeypatch.setattr(rr, "read_registration", called)
    up = MagicMock(filename="x.txt")
    up.read = AsyncMock(return_value=b"not a registration")
    with pytest.raises(HTTPException) as exc:
        asyncio.run(http.registration_read(up, 1, "truck"))
    assert exc.value.status_code == 422
    called.assert_not_called()


def test_http_rate_limit_per_tenant(monkeypatch) -> None:
    monkeypatch.setattr(rr, "registration_read_per_tenant", rr.SlidingWindowLimiter(2, 60))
    monkeypatch.setattr(rr, "read_registration", AsyncMock(return_value={"status": "ok"}))
    up = MagicMock(filename="x.png")
    up.read = AsyncMock(return_value=PNG)
    asyncio.run(http.registration_read(up, 1, "truck"))
    asyncio.run(http.registration_read(up, 1, "truck"))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(http.registration_read(up, 1, "truck"))
    assert exc.value.status_code == 429
    asyncio.run(http.registration_read(up, 2, "truck"))  # other tenant unaffected


# --- save-time document ---

def test_original_saved_as_fleet_document_on_save(monkeypatch) -> None:
    from app.services import fleet_registration_document as doc

    storage = MagicMock()
    storage.save_bytes = AsyncMock(return_value=MagicMock(storage_key="demo/fleet/truck_registration/7-abc/registration.png"))
    monkeypatch.setattr(doc, "get_storage", lambda: storage)
    db = AsyncMock()
    db.add = MagicMock()
    d = asyncio.run(doc.save_registration_document(db, 5, "demo", "truck", 7, PNG, "scan.png"))
    args = storage.save_bytes.await_args.args
    assert args[0] == "demo" and args[1] == "fleet" and args[2] == "truck_registration"
    assert (d.entity_type, d.entity_id, d.doc_type, d.tenant_id) == ("truck", 7, "registration", 5)
    assert d.storage_key.startswith("demo/fleet/") and d.notes == "scan.png"
    db.commit.assert_awaited()


# --- routes and authz ---

@pytest.mark.parametrize("prefix,res", [("trucks", "assets.trucks"), ("trailers", "assets.trailers")])
def test_routes_registered_and_bound_to_manage(prefix, res) -> None:
    from app.authz.routes import binding_for
    from app.routers import trailers, trucks

    router = {"trucks": trucks, "trailers": trailers}[prefix].router
    posts = [r.path for r in router.routes if "POST" in getattr(r, "methods", set())]
    assert f"/{prefix}/registration-read" in posts and f"/{prefix}/{{{prefix[:-1]}_id}}/registration-document" in posts
    for path in (f"/api/v1/{prefix}/registration-read", f"/api/v1/{prefix}/{{{prefix[:-1]}_id}}/registration-document"):
        b = binding_for("POST", path)
        assert (b.resource, b.action) == (res, "manage")


def test_schemas_and_responses_carry_the_two_owner_name_fields() -> None:
    from app.schemas.trailer import TrailerCreate, TrailerResponse, TrailerUpdate
    from app.schemas.truck import TruckCreate, TruckResponse, TruckUpdate

    for cls in (TruckCreate, TruckUpdate, TruckResponse, TrailerCreate, TrailerUpdate, TrailerResponse):
        assert {"registered_owner_name", "plate_owner_name"} <= set(cls.model_fields)
    for model in ("truck", "trailer"):
        mod = __import__(f"app.models.{model}", fromlist=["x"])
        cls = getattr(mod, model.capitalize())
        assert hasattr(cls, "registered_owner_name") and hasattr(cls, "plate_owner_name")


# --- the real request shape (mock transport, no network) ---

def test_claude_request_uses_auto_tool_choice_and_never_forces_a_tool() -> None:
    import json

    import httpx

    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        seen["headers"] = dict(request.headers)
        return httpx.Response(200, json={"content": [{"type": "tool_use", "name": rr.TOOL_NAME, "input": raw()}]})

    out = asyncio.run(rr.call_claude(
        api_key="k", model="claude-sonnet-5-5", system=rr.SYSTEM_PROMPT, user_text=rr.USER_TEXT,
        schema=rr.extraction_schema(), input_file_bytes=PNG, input_filename="x.png", transport=httpx.MockTransport(handler)))
    b = seen["body"]
    assert out["vin"]["value"] == VIN
    assert b["tool_choice"] == {"type": "auto"} and b["model"] == "claude-sonnet-5-5"
    assert b["tools"][0]["name"] == rr.TOOL_NAME and rr.ROTATION_KEY in b["tools"][0]["input_schema"]["required"]
    assert b["messages"][0]["content"][0]["type"] == "image" and "tool exactly once" in b["system"]
    assert seen["headers"]["x-api-key"] == "k"


def test_claude_http_error_surfaces_as_unavailable_through_read_registration() -> None:
    import httpx

    async def failing(**kw):
        raise httpx.HTTPStatusError("bad", request=httpx.Request("POST", "https://x"), response=httpx.Response(400))

    res, *_ = run(claude=failing)
    assert res["status"] == "unavailable"


# --- sideways scans: try the likely rotations, keep the best read ---

def test_upright_page_with_vin_read_makes_one_call_only() -> None:
    res, claude, *_ = run(claude_raw={**raw(), rr.ROTATION_KEY: 0})
    assert claude.await_count == 1 and res["status"] == "ok" and res["read_upright"] is False


def test_sideways_page_is_read_again_upright_with_the_hinted_rotation(monkeypatch) -> None:
    first = {**raw(vin=item(VIN, "medium"), plate_number=item("AB12345", "medium")), rr.ROTATION_KEY: 270}
    second = {**raw(), rr.ROTATION_KEY: 0}
    claude = AsyncMock(side_effect=[first, second])
    rendered = []
    monkeypatch.setattr(rr, "render_upright", lambda data, ext, deg: rendered.append(deg) or [b"jpeg-bytes"])
    res, *_ = run(claude=claude)
    assert claude.await_count == 2 and rendered == [270] and res["read_upright"] is True
    assert claude.await_args_list[1].kwargs["images"] == [b"jpeg-bytes"] and "images" not in claude.await_args_list[0].kwargs
    assert res["suggestions"]["vin"] == VIN and res["suggestions"]["plate_number"] == "AB12345"


def test_wrong_hint_then_local_detection_finds_the_right_rotation(monkeypatch) -> None:
    monkeypatch.setattr(rr, "detect_rotation_osd", lambda data, ext: 270)
    rendered = []
    monkeypatch.setattr(rr, "render_upright", lambda data, ext, deg: rendered.append(deg) or [b"x"])
    blank = {k: item(None, "low") for k in rr.FIELD_LABELS}
    first = {**raw(vin=item(VIN, "low")), rr.ROTATION_KEY: 90}
    claude = AsyncMock(side_effect=[first, {**blank, rr.ROTATION_KEY: 0}, {**raw(), rr.ROTATION_KEY: 0}])
    res, *_ = run(claude=claude)
    assert rendered == [90, 270] and claude.await_count == 3
    assert res["suggestions"]["vin"] == VIN and res["read_upright"] is True


def test_retries_are_capped_and_fields_from_every_read_are_combined() -> None:
    blank = {**{k: item(None, "low") for k in rr.FIELD_LABELS}, rr.ROTATION_KEY: 0}
    first = {**raw(vin=item(VIN, "medium")), rr.ROTATION_KEY: 0}
    claude = AsyncMock(side_effect=[first, blank, blank, blank, blank])
    res, *_ = run(claude=claude)
    assert claude.await_count == 1 + rr.MAX_UPRIGHT_TRIES and res["read_upright"] is True
    assert res["suggestions"]["make"] == "Kenworth"  # still there: it came from the first read


def test_high_confidence_fields_from_different_reads_are_combined(monkeypatch) -> None:
    only_plate = {**{k: item(None, "low") for k in rr.FIELD_LABELS}, "plate_number": item("AB12345"), rr.ROTATION_KEY: 0}
    first = {**raw(vin=item(VIN, "medium"), plate_number=item("AB12345", "medium")), rr.ROTATION_KEY: 270}
    claude = AsyncMock(side_effect=[first, only_plate, {**raw(), rr.ROTATION_KEY: 0}])
    res, *_ = run(claude=claude)
    assert res["suggestions"]["plate_number"] == "AB12345" and res["suggestions"]["vin"] == VIN
    assert "plate_number" not in res["check_fields"]  # a later read had it with high confidence


def test_fields_the_reads_disagree_on_are_dropped_not_guessed() -> None:
    both = rr.merge_reads([({"plate_number": "AB12345", "colour": "RED"}, set()), ({"plate_number": "AB 12345", "colour": "BLUE"}, set())])
    assert both == ({"plate_number": "AB12345"}, set())
    assert rr.merge_reads([({"a": "1"}, set()), ({"b": "2"}, {"b"})]) == ({"a": "1", "b": "2"}, {"b"})
    assert rr.merge_reads([]) == ({}, set())


def test_a_high_read_beats_a_medium_read_that_disagrees_and_agreement_upgrades_to_high() -> None:
    assert rr.merge_reads([({"plate_number": "AB12345"}, {"plate_number"}), ({"plate_number": "AB12346"}, set())]) == ({"plate_number": "AB12346"}, set())
    assert rr.merge_reads([({"plate_number": "AB12345"}, {"plate_number"}), ({"plate_number": "AB 12345"}, set())])[1] == set()
    assert rr.merge_reads([({"plate_number": "AB12345"}, {"plate_number"}), ({"plate_number": "AB12346"}, {"plate_number"})]) == ({}, set())


@pytest.mark.parametrize("failure", ["render", "second_call"])
def test_if_straightening_fails_the_first_answer_is_used(monkeypatch, failure) -> None:
    first = {**raw(plate_number=item("ZZ999", "medium"), vin=item(VIN, "medium")), rr.ROTATION_KEY: 90}
    if failure == "render":
        monkeypatch.setattr(rr, "render_upright", MagicMock(side_effect=RuntimeError("no poppler")))
        claude = AsyncMock(return_value=first)
    else:
        claude = AsyncMock(side_effect=[first] + [RuntimeError("api down")] * rr.MAX_UPRIGHT_TRIES)
    res, *_ = run(claude=claude)
    assert res["status"] == "ok" and res["suggestions"]["plate_number"] == "ZZ999" and "plate_number" in res["check_fields"]
    assert res["read_upright"] is False and "vin" not in res["suggestions"]


def test_render_upright_rotates_clockwise_and_returns_jpeg(monkeypatch) -> None:
    from PIL import Image

    monkeypatch.undo()
    buf = io.BytesIO()
    Image.new("RGB", (200, 100), "white").save(buf, "PNG")
    (jpg,) = rr.render_upright(buf.getvalue(), "png", 90)
    out = Image.open(io.BytesIO(jpg))
    assert out.format == "JPEG" and out.size == (100, 200)
    (same,) = rr.render_upright(buf.getvalue(), "png", 0)
    assert Image.open(io.BytesIO(same)).size == (200, 100)
