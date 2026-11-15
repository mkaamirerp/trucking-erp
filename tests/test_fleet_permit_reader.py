"""Fleet step 3a: local permit reader. FABRICATED OCR text and VINs only; no real permit data in this file."""

from __future__ import annotations

import pytest
from PIL import Image

from app.services import fleet_permit_reader as pr
from app.services.fleet_permit_reader import Word

VIN_A = "1M8GDM9AXKP042788"  # fabricated, valid check digit, has a zero
VIN_J = "1AJ4C77AXDJ123456"  # fabricated, valid check digit, has J
BAD_CHECK = "1M8GDM9A5KP042788"


def W(text: str, x: int, y: int, h: int = 20, conf: float = 90.0) -> Word:
    return Word(text, x, y, 12 * len(text), h, conf)


def layout() -> list[Word]:
    """Fabricated fixed-layout permit: labels in a row, printed values on the row below each label."""
    return [
        W("VEHICLE", 50, 100), W("IDENTIFICATION", 150, 100), W("NUMBER/NUMERO", 330, 100),
        W(VIN_A, 50, 130),
        W("YEAR/ANNEE", 50, 200), W("MAKE/MARQUE", 250, 200), W("MODEL/MODELE", 450, 200), W("COLOUR/COULEUR", 650, 200),
        W("2019", 50, 230), W("TESTMAKE", 250, 230), W("X900", 450, 230), W("BLU", 650, 230),
        W("FUEL/CARBURANT", 50, 300), W("AXLES/ESSIEUX", 250, 300), W("GROSS", 450, 300), W("WEIGHT/POIDS", 520, 300),
        W("DIESEL", 50, 330), W("3", 250, 330), W("36,000", 450, 330), W("KG", 560, 330),
        W("PLATE/PLAQUE", 50, 400), W("EXPIRY/EXPIRATION", 300, 400), W("PERMIT", 600, 400), W("NO/NUMERO", 690, 400),
        W("AB12345", 50, 430), W("2027/05/31", 300, 430), W("987654321", 600, 430),
        W("OWNER/PROPRIETAIRE", 50, 500), W("EXAMPLE", 50, 530), W("TRUCKING", 160, 530), W("LTD", 280, 530),
    ]


# --- VIN ---

def test_check_digit_known_vins() -> None:
    assert pr.vin_check_digit_ok(VIN_A) and pr.vin_check_digit_ok(VIN_J) and pr.vin_check_digit_ok("11111111111111111")
    assert not pr.vin_check_digit_ok(BAD_CHECK)
    assert not pr.vin_check_digit_ok("1M8GDM9AXKP04278")  # 16 chars
    assert not pr.vin_check_digit_ok("1M8GDM9AXKP04278I")  # contains I


def test_clean_vin_found_without_repairs() -> None:
    c = pr.vin_candidates_from_token(VIN_A)
    assert [x["vin"] for x in c] == [VIN_A] and c[0]["repairs"] == [] and c[0]["score"] == 1.0


def test_letter_o_read_for_zero_is_repaired() -> None:
    ocr = VIN_A.replace("0", "O")
    out = pr.vin_candidates_from_token(ocr)
    assert VIN_A in [x["vin"] for x in out]
    assert next(x for x in out if x["vin"] == VIN_A)["score"] < 1.0


def test_letter_i_is_j_or_one_both_returned_letter_ranked_first_in_the_letter_zone() -> None:
    # J and 1 have the same check-digit value, so the check cannot choose: return both, never pick silently
    out = sorted(pr.vin_candidates_from_token(VIN_J.replace("J", "I")), key=lambda x: -x["score"])
    vins = [x["vin"] for x in out]
    assert vins[0] == VIN_J and "1A14C77AXD1123456" in vins and len(vins) >= 2
    assert all(x["vin"][8] == "X" and "I" not in x["vin"] for x in out)


def test_q_is_never_valid_and_maps_to_zero() -> None:
    out = pr.vin_candidates_from_token(VIN_A.replace("0", "Q"))
    assert VIN_A in [x["vin"] for x in out]
    assert all("Q" not in x["vin"] and "I" not in x["vin"] and "O" not in x["vin"] for x in out)


def test_lost_leading_character_restored_only_when_check_digit_agrees() -> None:
    out = pr.vin_candidates_from_token(VIN_A[1:])
    vins = [x["vin"] for x in out]
    assert VIN_A in vins
    assert next(x for x in out if x["vin"] == VIN_A)["score"] < 1.0
    assert all(v[0] in "123" for v in vins)


def test_lost_leading_char_and_i_together() -> None:
    out = pr.vin_candidates_from_token(VIN_J[1:].replace("J", "I"))
    assert VIN_J in [x["vin"] for x in out]


def test_bad_check_digit_is_not_a_candidate_but_is_reported_as_near_miss() -> None:
    cands, near = pr.find_vin_candidates([W(BAD_CHECK, 10, 10)])
    assert cands == [] and near == [BAD_CHECK]


def test_vin_split_over_two_words_on_one_line() -> None:
    cands, _ = pr.find_vin_candidates([W(VIN_A[:9], 10, 10), W(VIN_A[9:], 130, 10)])
    assert [c["vin"] for c in cands] == [VIN_A]


def test_all_valid_candidates_are_returned_ranked_not_silently_picked() -> None:
    words = [W(VIN_A, 10, 10), W(VIN_J[1:], 10, 60)]  # one exact, one with a lost leading char
    cands, _ = pr.find_vin_candidates(words)
    vins = [c["vin"] for c in cands]
    assert VIN_A in vins and VIN_J in vins
    assert vins[0] == VIN_A  # exact read outranks a repaired one
    assert [c["score"] for c in cands] == sorted((c["score"] for c in cands), reverse=True)


def test_vin_next_to_its_label_ranks_higher() -> None:
    words = [W("VEHICLE", 10, 10), W("IDENTIFICATION", 110, 10), W(VIN_A, 10, 40), W(VIN_J, 10, 600)]
    cands, _ = pr.find_vin_candidates(words)
    assert cands[0]["vin"] == VIN_A


def test_no_vin_text_gives_no_candidates() -> None:
    cands, near = pr.find_vin_candidates([W("HELLO", 1, 1), W("WORLD1234567", 90, 1)])
    assert cands == [] and near == []


# --- labels and fields ---

def test_label_anchored_extraction_reads_value_below_label() -> None:
    f, c = pr.extract_fields(layout())
    assert f["year"] == "2019" and f["make"] == "TESTMAKE" and f["model"] == "X900" and f["colour"] == "BLU"
    assert f["fuel"] == "DIESEL" and f["axles"] == "3" and f["registered_gross_weight"] == "36000"
    assert f["plate_number"] == "AB12345" and f["plate_region"] == "ON"
    assert f["expiry_date"] == "2027-05-31" and f["permit_number"] == "987654321"
    assert f["owner_name"] == "EXAMPLE TRUCKING LTD"
    assert all(0 < c[k] <= 0.95 for k in f if f[k] is not None)
    assert c["owner_name"] <= 0.6


def test_value_to_the_right_of_label_on_same_row() -> None:
    words = [W("YEAR/ANNEE", 50, 100), W("2021", 250, 112), W("AXLES/ESSIEUX", 50, 160), W("2", 250, 160)]
    f, _ = pr.extract_fields(words)
    assert f["year"] == "2021" and f["axles"] == "2"


def test_ocr_noise_in_label_still_matches() -> None:
    words = [W("YEAR/ANNEE", 50, 200), W("MAKF/MARQUE", 250, 200), W("2019", 50, 230), W("TESTMAKE", 250, 230)]
    f, _ = pr.extract_fields(words)
    assert f["year"] == "2019" and f["make"] == "TESTMAKE"


def test_missing_label_or_unreadable_value_is_none_never_guessed() -> None:
    words = [W("YEAR/ANNEE", 50, 200), W("MAKE/MARQUE", 250, 200), W("20X9", 50, 230), W("2019", 600, 600)]
    f, c = pr.extract_fields(words)
    assert f["year"] is None and c["year"] is None  # value fails validation, the stray 2019 is not label-anchored
    assert f["make"] is None
    assert f["plate_number"] is None and f["plate_region"] is None  # no plate -> no region either
    assert all(v is None for k, v in f.items() if k not in ())


def test_label_without_value_does_not_borrow_the_next_labels_text() -> None:
    words = [W("YEAR/ANNEE", 50, 200), W("MAKE/MARQUE", 250, 200), W("TESTMAKE", 250, 230)]
    f, _ = pr.extract_fields(words)
    assert f["year"] is None and f["make"] == "TESTMAKE"


@pytest.mark.parametrize(
    "text,iso",
    [("2027/05/31", "2027-05-31"), ("2027 05 31", "2027-05-31"), ("31 MAY 2027", "2027-05-31"), ("MAY 31, 2027", "2027-05-31"),
     ("2027/13/40", None), ("hello", None)],
)
def test_parse_date(text, iso) -> None:
    assert pr.parse_date(text) == iso


def test_weight_and_plate_validators() -> None:
    assert pr._v_weight("36 000 KG") == "36000" and pr._v_weight("12") is None
    assert pr._v_plate("AB-12345") == "AB12345" and pr._v_plate("ABCDEF") is None


# --- rotation choice and page flow (OCR faked) ---

def _fake_ocr(good_size: tuple[int, int]):
    calls: list[tuple[tuple[int, int], int]] = []

    def ocr(img: Image.Image, psm: int) -> list[Word]:
        calls.append((img.size, psm))
        return layout() if img.size == good_size else [W("noise", 1, 1)]

    return ocr, calls


def test_rotation_with_most_labels_wins_and_is_reported() -> None:
    img = Image.new("L", (300, 500), 255)  # portrait; rot 90/270 become landscape (500, 300)
    ocr, _ = _fake_ocr((500, 300))
    res = pr.read_page(img, ocr)
    assert res["rotation_degrees"] in (90, 270)
    assert res["rotation_scores"][str(res["rotation_degrees"])] >= 8
    assert res["fields"]["year"] == "2019"
    assert [c["vin"] for c in res["vin_candidates"]] == [VIN_A]
    assert res["warnings"] == []


def test_upright_page_keeps_rotation_zero() -> None:
    img = Image.new("L", (400, 300), 255)
    ocr, _ = _fake_ocr((400, 300))
    res = pr.read_page(img, ocr)
    assert res["rotation_degrees"] == 0 and res["labels_found"] >= 8


def test_final_pass_runs_all_sparse_modes() -> None:
    img = Image.new("L", (400, 300), 255)
    ocr, calls = _fake_ocr((400, 300))
    pr.read_page(img, ocr)
    assert {psm for _, psm in calls} >= {11, 12, 6}


def test_nothing_readable_gives_nulls_and_warnings() -> None:
    res = pr.read_page(Image.new("L", (200, 200), 255), lambda im, psm: [W("noise", 1, 1)])
    assert all(v is None for v in res["fields"].values()) and res["vin_candidates"] == []
    assert any("No permit labels" in w for w in res["warnings"]) and any("No VIN" in w for w in res["warnings"])


def test_two_valid_vins_warn_that_a_person_must_choose() -> None:
    words = layout() + [W(VIN_J, 50, 700)]
    res = pr.read_page(Image.new("L", (400, 300), 255), lambda im, psm: words)
    assert len(res["vin_candidates"]) == 2 and any("must choose" in w for w in res["warnings"])


# --- input limits and isolation ---

def test_missing_and_oversized_files_rejected(tmp_path) -> None:
    with pytest.raises(pr.PermitReadError):
        pr.read_permit(tmp_path / "nope.pdf")
    big = tmp_path / "big.png"
    big.write_bytes(b"0" * (pr.MAX_FILE_BYTES + 1))
    with pytest.raises(pr.PermitReadError, match="too large"):
        pr.read_permit(big)


def test_image_file_path_end_to_end_with_fake_ocr(tmp_path) -> None:
    p = tmp_path / "scan.png"
    Image.new("L", (400, 300), 255).save(p)
    res = pr.read_permit(p, ocr=lambda im, psm: layout())
    assert res["page"] == 1 and res["fields"]["make"] == "TESTMAKE"


def test_reader_is_local_only_and_isolated_from_other_parsers() -> None:
    import inspect

    src = inspect.getsource(pr)
    for banned in ("requests", "httpx", "urllib", "socket", "anthropic", "openai", "app.services.dl_", "toll", "fuel", "rate_conf"):
        assert f"import {banned}" not in src and f"from {banned}" not in src


def test_notice_text_with_the_same_words_is_not_a_label() -> None:
    notice = [W("make", 50, 100), W("sure", 100, 100), W("2019", 160, 100), W("owner", 50, 140), W("EXAMPLE", 120, 140), W("LTD", 230, 140)]
    f, _ = pr.extract_fields(notice)
    assert all(v is None for v in f.values())
    assert pr.label_score(notice) == 0


def test_digit_only_plate_is_accepted_with_capped_confidence() -> None:
    words = [W("PLATE/PLAQUE", 50, 100), W("1234567", 250, 104)]
    f, c = pr.extract_fields(words)
    assert f["plate_number"] == "1234567" and c["plate_number"] <= 0.55 and f["plate_region"] == "ON"


def test_vin_lookalike_made_of_words_ranks_below_a_numeric_tail_vin() -> None:
    # fabricated: a check-digit-valid 17-char string ending in letters vs a normal VIN
    word_vin = next(v for v in _letter_tail_vins())
    cands, _ = pr.find_vin_candidates([W(word_vin, 10, 10), W(VIN_A, 10, 60)])
    assert cands[0]["vin"] == VIN_A


def _letter_tail_vins():
    base = "1M8GDM9A?KP04ABCD"
    T = pr._VIN_VALUES
    for d in "0123456789X":
        v = base.replace("?", d)
        if pr.vin_check_digit_ok(v):
            yield v


# --- quick VIN-only path (fabricated) ---

def test_quick_path_returns_ranked_candidates_from_whichever_rotation_reads(tmp_path) -> None:
    p = tmp_path / "s.png"
    Image.new("L", (300, 500), 255).save(p)
    seen = []

    def ocr(img, psm):
        seen.append(img.size)
        return [W("noise", 1, 1), W(VIN_A, 10, 10)] if img.size == (500, 300) else [W("noise", 1, 1)]

    res = pr.find_vin_quick(p, ocr=ocr)
    assert [c["vin"] for c in res["vin_candidates"]] == [VIN_A] and res["vin_candidates"][0]["rotation"] in (90, 270)
    assert len(seen) == 4  # one pass x four rotations; found, so no second pass


def test_quick_path_second_pass_only_when_first_finds_nothing(tmp_path) -> None:
    p = tmp_path / "s.png"
    Image.new("L", (300, 500), 255).save(p)
    calls = []
    res = pr.find_vin_quick(p, ocr=lambda im, psm: calls.append(1) or [W("noise", 1, 1)])
    assert res["vin_candidates"] == [] and len(calls) == 8 and any("No VIN" in w for w in res["warnings"])


def test_vin_charset_has_no_i_o_q() -> None:
    assert not set("IOQ") & set(pr.VIN_CHARSET) and len(pr.VIN_CHARSET) == 33


def test_digit_one_in_letter_zone_also_offered_as_j() -> None:
    ocr = VIN_J.replace("J", "1")  # OCR read both J as 1
    vins = [c["vin"] for c in pr.vin_candidates_from_token(ocr)]
    assert VIN_J in vins and ocr in vins


def test_leading_country_digit_and_tail_ones_are_not_swapped() -> None:
    vins = [c["vin"] for c in pr.vin_candidates_from_token("11111111111111111")]
    assert vins[0] == "11111111111111111" and all(v[0] == "1" and v[11:] == "111111" for v in vins)
