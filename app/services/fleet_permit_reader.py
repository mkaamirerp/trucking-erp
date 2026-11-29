"""Fleet: LOCAL reader for the Ontario vehicle permit (PDF or image). No network, no AI service.

Pipeline: render (pdftoppm, ~400 dpi) -> grayscale/auto-contrast -> pick rotation (0/90/180/270) by how many
permit labels tesseract finds -> straighten + sharpen -> tesseract sparse modes -> VIN candidates + label-anchored
fields. Nothing is saved; a value that cannot be read is None, never guessed.
"""

from __future__ import annotations

import difflib
import itertools
import os
import re
import subprocess
import tempfile
import unicodedata
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageFilter, ImageOps, ImageSequence

MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_PAGES = 3
RENDER_DPI = 300
ROTATIONS = (0, 90, 180, 270)
FINAL_PSMS = (11, 12, 6)
SCORE_PSM = 11
SCORE_LONG_SIDE = 2400  # rotation scoring runs on a reduced copy
OCR_TIMEOUT_SECONDS = 180

FIELD_NAMES = (
    "year", "make", "model", "colour", "fuel", "axles", "plate_number", "plate_region",
    "expiry_date", "registered_gross_weight", "owner_name", "permit_number",
)


class PermitReadError(Exception):
    """Input problem (too big, unreadable, tool missing). Message is safe to show."""


@dataclass(frozen=True)
class Word:
    text: str
    left: int
    top: int
    width: int
    height: int
    conf: float = 90.0

    @property
    def right(self) -> int:
        return self.left + self.width

    @property
    def bottom(self) -> int:
        return self.top + self.height

    @property
    def cy(self) -> float:
        return self.top + self.height / 2


# ---------------------------------------------------------------- VIN

_VIN_VALUES = {**{str(i): i for i in range(10)}}
_VIN_VALUES.update(dict(zip("ABCDEFGH", range(1, 9))))
_VIN_VALUES.update(dict(zip("JKLMN", range(1, 6))))
_VIN_VALUES.update({"P": 7, "R": 9})
_VIN_VALUES.update(dict(zip("STUVWXYZ", range(2, 10))))
_VIN_WEIGHTS = (8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2)
_VIN_OK = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")
_SUBSTITUTES = {"I": ("1", "J"), "O": ("0",), "Q": ("0",)}
_MAX_REPAIR_COMBOS = 32
MAX_VIN_SUBSTITUTIONS = 2
TAIL_PENALTY = 0.3  # North American VINs end in digits; plain words (CANADA, STREET) rank low
MIN_VIN_DIGITS = 5  # real VINs are mostly digits after the first block; cuts check-digit false hits in plain words


def vin_check_digit_ok(vin: str) -> bool:
    if not _VIN_OK.match(vin):
        return False
    total = sum(_VIN_VALUES[c] * w for c, w in zip(vin, _VIN_WEIGHTS))
    rem = total % 11
    return vin[8] == ("X" if rem == 10 else str(rem))


def _sub_cost(pos: int, old: str, new: str) -> float:
    """I is a 1 or a J and the check digit cannot tell them apart (both count 1): prefer the digit in the
    numeric tail (last six), the letter elsewhere. Every I/O/Q replacement costs score."""
    if old == "I":
        preferred = "1" if pos >= 11 else "J"
        return 0.15 if new == preferred else 0.2
    return 0.15


def _repairs(token: str) -> list[tuple[str, int, float]]:
    """Variants of a 17-char token with I/O/Q replaced per VIN rules; (variant, substitutions, score cost)."""
    options = [_SUBSTITUTES.get(c, (c,)) for c in token]
    bad = sum(1 for c in token if c in _SUBSTITUTES)
    if 2 ** bad > _MAX_REPAIR_COMBOS * 4:
        return []
    out = []
    for combo in itertools.islice(itertools.product(*options), _MAX_REPAIR_COMBOS):
        v = "".join(combo)
        diff = [(i, a, b) for i, (a, b) in enumerate(zip(token, v)) if a != b]
        out.append((v, len(diff), sum(_sub_cost(i, a, b) for i, a, b in diff)))
    return out


def _alnum(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", _ascii(s).upper())


def _ascii(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def _with_digit_one_swaps(variants: list[tuple[str, int, float]]) -> list[tuple[str, int, float]]:
    """OCR often reads the letter J as the digit 1 (same check-digit value). Add a J variant for each 1 in the
    letter zone (positions 2-11); the VIN decoder, not this code, decides which one is real."""
    out = list(variants)
    for v, subs, cost in variants:
        ones = [i for i in range(1, 11) if v[i] == "1"]
        for r in (1, 2):
            for combo in itertools.combinations(ones, r):
                chars = list(v)
                for i in combo:
                    chars[i] = "J"
                out.append(("".join(chars), subs + r, cost + 0.15 * r))
    return out


def vin_candidates_from_token(raw: str) -> list[dict[str, Any]]:
    """Valid (check-digit-correct) VINs obtainable from one OCR token by the VIN repair rules."""
    t = _alnum(raw)
    found: dict[str, dict[str, Any]] = {}

    def consider(token17: str, penalty: float, notes: list[str]) -> None:
        for variant, subs, cost in _with_digit_one_swaps(_repairs(token17)):
            if subs <= MAX_VIN_SUBSTITUTIONS and sum(c.isdigit() for c in variant) >= MIN_VIN_DIGITS and vin_check_digit_ok(variant):
                tail = 0.0 if variant[-4:].isdigit() else TAIL_PENALTY
                score = round(1.0 - penalty - cost - tail, 2)
                n = notes + ([f"{subs} I/O/Q character(s) replaced"] if subs else [])
                if variant not in found or found[variant]["score"] < score:
                    found[variant] = {"vin": variant, "score": score, "repairs": n}

    if len(t) >= 17:
        for i in range(len(t) - 16):
            consider(t[i : i + 17], 0.0 if len(t) == 17 else 0.2, [] if len(t) == 17 else ["cut from a longer token"])
    if len(t) >= 16:
        for i in range(len(t) - 15):
            win = t[i : i + 16]
            for lead in "123":
                consider(lead + win, 0.3, [f"leading '{lead}' added (OCR lost the first character)"])
    return list(found.values())


def _line_groups(words: list[Word]) -> list[list[Word]]:
    rows: list[list[Word]] = []
    for w in sorted(words, key=lambda x: (x.cy, x.left)):
        for row in rows:
            ref = row[0]
            if abs(ref.cy - w.cy) <= 0.6 * max(ref.height, w.height, 1):
                row.append(w)
                break
        else:
            rows.append([w])
    for row in rows:
        row.sort(key=lambda x: x.left)
    return rows


def find_vin_candidates(words: list[Word]) -> tuple[list[dict[str, Any]], list[str]]:
    """Ranked valid VIN candidates (all of them; score is a ranking value, not a probability) and near-miss 17-char strings whose check digit fails."""
    merged: dict[str, dict[str, Any]] = {}
    near: list[str] = []
    label_rows = _vin_label_rows(words)
    for row in _line_groups(words):
        for i in range(len(row)):
            for span in (1, 2, 3):
                seg = row[i : i + span]
                if len(seg) < span:
                    break
                tok = "".join(w.text for w in seg)
                n = len(_alnum(tok))
                if n < 16 or n > (30 if span == 1 else 18):
                    continue
                near_label = any(0 <= seg[0].cy - r < 6 * seg[0].height + 1 or abs(seg[0].cy - r) < seg[0].height for r in label_rows)
                for c in vin_candidates_from_token(tok):
                    if near_label:
                        c = {**c, "score": round(c["score"] + 0.2, 2), "repairs": c["repairs"] + ["next to the VIN label"]}
                    if c["vin"] not in merged or merged[c["vin"]]["score"] < c["score"]:
                        merged[c["vin"]] = c
                a = _alnum(tok)
                if len(a) == 17 and _VIN_OK.match(a) and not vin_check_digit_ok(a) and a not in near:
                    near.append(a)
    ranked = sorted(merged.values(), key=lambda c: (-c["score"], c["vin"]))
    near = [n for n in near if n not in merged]
    return ranked, near


# ---------------------------------------------------------------- labels

# field -> alternative English label word sequences (French halves are skipped separately)
LABELS: dict[str, tuple[tuple[str, ...], ...]] = {
    "vin": (("VEHICLE", "IDENTIFICATION"), ("IDENTIFICATION", "NUMBER"), ("VIN",)),
    "year": (("YEAR",),),
    "make": (("MAKE",),),
    "model": (("MODEL",),),
    "colour": (("COLOUR",), ("COLOR",)),
    "fuel": (("FUEL",),),
    "axles": (("AXLES",), ("AXLE",)),
    "plate_number": (("PLATE",),),
    "expiry_date": (("EXPIRY",), ("EXPIRATION",), ("EXPIRES",)),
    "registered_gross_weight": (("GROSS", "WEIGHT"), ("REGISTERED", "GROSS"), ("GROSS",)),
    "owner_name": (("OWNER",),),
    "permit_number": (("PERMIT", "NO"), ("PERMIT", "NUMBER"), ("PERMIT", "NUM")),
}
# A real form label is printed with its French twin right beside or under it; notice text is not.
TWINS: dict[str, tuple[str, ...]] = {
    "year": ("ANNEE",), "make": ("MARQUE",), "model": ("MODELE",), "colour": ("COULEUR",),
    "fuel": ("CARBURANT",), "axles": ("ESSIEUX", "ESSIEU"), "plate_number": ("PLAQUE",),
    "expiry_date": ("EXPIRATION",), "registered_gross_weight": ("POIDS", "BRUT"),
    "owner_name": ("PROPRIETAIRE",), "permit_number": ("PERMIS", "NUMERO"),
}
FRENCH_SKIP = {
    "ANNEE", "MARQUE", "MODELE", "COULEUR", "CARBURANT", "ESSIEUX", "ESSIEU", "PLAQUE", "EXPIRATION", "POIDS",
    "BRUT", "ENREGISTRE", "PROPRIETAIRE", "PERMIS", "NUMERO", "NO", "DE", "DU", "VEHICULE", "IDENTIFICATION",
    "NOM", "DATE", "TYPE", "NOMBRE", "D", "L", "ET", "OF", "N",
}


def _norm(s: str) -> str:
    return re.sub(r"[^A-Z]", "", _ascii(s).upper())


def _tok_match(word_text: str, kw: str) -> float:
    w = _norm(word_text)
    if not w:
        return 0.0
    if len(kw) <= 3:
        return 1.0 if w == kw else 0.0
    return difflib.SequenceMatcher(None, w, kw).ratio()


def _expand(words: list[Word]) -> list[Word]:
    """Split words like 'YEAR/ANNEE' into separate pieces sharing the box (proportional)."""
    out: list[Word] = []
    for w in words:
        parts = [p for p in re.split(r"[/\\|]+", w.text) if p]
        if len(parts) <= 1:
            out.append(w)
            continue
        total = sum(len(p) for p in parts) or 1
        x = w.left
        for p in parts:
            pw = max(1, int(w.width * len(p) / total))
            out.append(Word(p, x, w.top, pw, w.height, w.conf))
            x += pw
    return out


def find_labels(words: list[Word], threshold: float = 0.75, *, expanded: bool = False) -> dict[str, list[tuple[list[Word], float]]]:
    """Every occurrence of every permit label: field -> [(words that form the label, match quality)]."""
    rows = _line_groups(words if expanded else _expand(words))
    found: dict[str, list[tuple[list[Word], float]]] = {}
    for row in rows:
        for i in range(len(row)):
            for field, alts in LABELS.items():
                for alt in alts:
                    seg = row[i : i + len(alt)]
                    if len(seg) < len(alt):
                        continue
                    qs = [_tok_match(w.text, kw) for w, kw in zip(seg, alt)]
                    if all(q >= threshold for q in qs):
                        found.setdefault(field, []).append((seg, min(qs)))
                        break
    return found


def _has_twin(field: str, seg: list[Word], words: list[Word]) -> bool:
    twins = TWINS.get(field)
    if not twins:
        return True
    h = max(1, max(w.height for w in seg))
    L_left, L_right = min(w.left for w in seg), max(w.right for w in seg)
    L_top, L_bottom = min(w.top for w in seg), max(w.bottom for w in seg)
    for w in words:
        if w in seg or not any(_tok_match(w.text, t) >= 0.75 for t in twins):
            continue
        same_row = abs(w.cy - (L_top + L_bottom) / 2) <= 0.8 * h and L_left <= w.left <= L_right + 8 * h
        below = L_bottom - 0.3 * h <= w.top <= L_bottom + 2.5 * h and w.left <= L_right and w.right >= L_left
        if same_row or below:
            return True
    return False


def anchored_labels(words: list[Word], *, expanded: bool = False) -> dict[str, list[tuple[list[Word], float]]]:
    """Labels whose French twin is printed with them (the VIN label has none and is kept as found)."""
    ex = words if expanded else _expand(words)
    out: dict[str, list[tuple[list[Word], float]]] = {}
    for field, occ in find_labels(ex, expanded=True).items():
        keep = [(seg, q) for seg, q in occ if _has_twin(field, seg, ex)]
        if keep:
            out[field] = keep
    return out


def label_score(words: list[Word]) -> int:
    return len(anchored_labels(words))


def _vin_label_rows(words: list[Word]) -> list[float]:
    return [seg[0].cy for seg, _ in find_labels(words).get("vin", [])]


# ---------------------------------------------------------------- field values

_MONTHS = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}


def parse_date(text: str) -> str | None:
    t = _ascii(text).upper().strip()
    m = re.search(r"\b((?:19|20)\d{2})[\s/\-.]+(\d{1,2})[\s/\-.]+(\d{1,2})\b", t)
    cands = []
    if m:
        cands.append((int(m[1]), int(m[2]), int(m[3])))
    m = re.search(r"\b(\d{1,2})[\s/\-.]*([A-Z]{3})[A-Z]*[\s/\-.,]*((?:19|20)\d{2})\b", t)
    if m and m[2] in _MONTHS:
        cands.append((int(m[3]), _MONTHS[m[2]], int(m[1])))
    m = re.search(r"\b([A-Z]{3})[A-Z]*[\s/\-.]*(\d{1,2})[\s/\-.,]+((?:19|20)\d{2})\b", t)
    if m and m[1] in _MONTHS:
        cands.append((int(m[3]), _MONTHS[m[1]], int(m[2])))
    for y, mo, d in cands:
        try:
            return date(y, mo, d).isoformat()
        except ValueError:
            continue
    return None


def _v_year(t: str) -> str | None:
    m = re.fullmatch(r"\s*((?:19|20)\d{2})\s*", t)
    return m[1] if m else None


def _v_word(t: str, max_words: int = 3, min_len: int = 2) -> str | None:
    t = re.sub(r"[^A-Za-z0-9 \-]", "", t).strip().upper()
    ws = t.split()
    if not ws or len(ws) > max_words or len(t.replace(" ", "")) < min_len:
        return None
    return " ".join(ws)


def _v_alpha(t: str) -> str | None:
    v = _v_word(t, 2, 2)
    return v if v and re.fullmatch(r"[A-Z ]+", v) else None


def _v_axles(t: str) -> str | None:
    m = re.fullmatch(r"\s*([1-9])\s*", t)
    return m[1] if m else None


def _v_plate(t: str) -> str | None:
    s = re.sub(r"[^A-Z0-9]", "", t.upper())
    if 4 <= len(s) <= 8 and re.search(r"\d", s):
        return s
    return None


def _v_weight(t: str) -> str | None:
    m = re.fullmatch(r"\s*(\d{1,3}(?:[ ,.]\d{3})+|\d{3,6})\s*(?:KG|LBS?)?\s*", t.upper())
    return re.sub(r"[ ,.]", "", m[1]) if m else None


def _v_owner(t: str) -> str | None:
    s = re.sub(r"[^A-Za-z0-9 .,&'\-]", "", t).strip()
    return s if len(s) >= 3 and re.search(r"[A-Za-z]{2}", s) else None


def _v_permit(t: str) -> str | None:
    s = re.sub(r"[^A-Z0-9]", "", t.upper())
    return s if 6 <= len(s) <= 14 and re.search(r"\d", s) else None


def _v_fuel(t: str) -> str | None:
    return _v_word(t, 2, 1)


VALIDATORS: dict[str, Callable[[str], str | None]] = {
    "year": _v_year,
    "make": lambda t: _v_word(t, 2, 2),
    "model": lambda t: _v_word(t, 3, 1),
    "colour": _v_alpha,
    "fuel": _v_fuel,
    "axles": _v_axles,
    "plate_number": _v_plate,
    "expiry_date": parse_date,
    "registered_gross_weight": _v_weight,
    "owner_name": _v_owner,
    "permit_number": _v_permit,
}
_MULTI_WORD = {"owner_name": 6, "model": 3, "make": 2, "expiry_date": 4}


def _is_label_like(w: Word, labelled: set[int]) -> bool:
    n = _norm(w.text)
    if id(w) in labelled:
        return True
    return n in FRENCH_SKIP and len(n) >= 2


def _candidates_for(label_seg: list[Word], all_words: list[Word], other_labels: list[list[Word]], field: str) -> list[str]:
    """Texts printed to the right of, or just below, the label (right first)."""
    ids = {id(w) for seg in other_labels for w in seg}
    L_left, L_right = min(w.left for w in label_seg), max(w.right for w in label_seg)
    L_top, L_bottom = min(w.top for w in label_seg), max(w.bottom for w in label_seg)
    h = max(1, max(w.height for w in label_seg))
    cy = sum(w.cy for w in label_seg) / len(label_seg)
    maxw = _MULTI_WORD.get(field, 2)
    cands: list[str] = []

    def collect(row: list[Word]) -> str:
        picked: list[Word] = []
        for w in row:
            if _is_label_like(w, ids):
                if picked:
                    break
                continue
            if picked and w.left - picked[-1].right > 3.5 * h:
                break
            picked.append(w)
            if len(picked) >= maxw:
                break
        return " ".join(w.text for w in picked)

    right_row = sorted(
        [w for w in all_words if w.left >= L_right - 2 and abs(w.cy - cy) <= 1.3 * h and id(w) not in {id(x) for x in label_seg}],
        key=lambda x: x.left,
    )
    if right_row:
        # fixed-layout forms sometimes print the value right after the label on the same row
        cands.append(collect(right_row))
    # labels closer than 1.5 line heights are the French twin of this label, not the next column
    next_label_left = min(
        [min(w.left for w in seg) for seg in other_labels if abs(sum(x.cy for x in seg) / len(seg) - cy) <= 0.6 * h and min(x.left for x in seg) > L_right + 1.5 * h] or [10**9]
    )
    limit = min(next_label_left - 1, L_right + 14 * h)
    below = [w for w in all_words if L_bottom - 0.2 * h <= w.top <= L_bottom + 3.5 * h and w.left <= limit and w.right >= L_left - 0.5 * h]
    if below:
        first = min(_line_groups(below), key=lambda r: min(w.top for w in r))
        cands.append(collect(sorted(first, key=lambda x: x.left)))
    return [c for c in cands if c.strip()]


def extract_fields(words: list[Word]) -> tuple[dict[str, str | None], dict[str, float | None]]:
    expanded = _expand(words)
    labels = anchored_labels(expanded, expanded=True)
    segs = [seg for occ in labels.values() for seg, _ in occ]
    fields: dict[str, str | None] = {k: None for k in FIELD_NAMES}
    conf: dict[str, float | None] = {k: None for k in FIELD_NAMES}
    for field, validator in VALIDATORS.items():
        for seg, q in labels.get(field, []):
            others = [s for s in segs if s is not seg]
            for text in _candidates_for(seg, expanded, others, field):
                v = validator(text)
                if v is None:
                    continue
                c = round(min(0.95, 0.45 + 0.3 * q + 0.15 * (sum(w.conf for w in seg) / len(seg)) / 100), 2)
                if field == "owner_name":
                    c = min(c, 0.6)
                if field == "plate_number" and not re.search(r"[A-Z]", v):
                    c = min(c, 0.55)
                if conf[field] is None or c > conf[field]:  # type: ignore[operator]
                    fields[field], conf[field] = v, c
                break
    if fields["plate_number"]:
        fields["plate_region"], conf["plate_region"] = "ON", 0.9
    return fields, conf


# ---------------------------------------------------------------- OCR plumbing

def tesseract_words(img: Image.Image, psm: int) -> list[Word]:
    """Run local tesseract (no network) and return word boxes."""
    with tempfile.TemporaryDirectory(prefix="permit_ocr_") as tmp:
        p = Path(tmp) / "in.png"
        img.save(p)
        try:
            res = subprocess.run(
                ["tesseract", str(p), "stdout", "--psm", str(psm), "-l", "eng", "tsv"],
                capture_output=True, text=True, timeout=OCR_TIMEOUT_SECONDS, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise PermitReadError(f"OCR failed ({type(exc).__name__})") from exc
    if res.returncode != 0:
        raise PermitReadError("OCR failed")
    return _parse_tsv(res.stdout)


def _parse_tsv(tsv: str) -> list[Word]:
    words: list[Word] = []
    for line in tsv.splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) < 12 or parts[0] != "5":
            continue
        text = parts[11].strip()
        if not text:
            continue
        try:
            words.append(Word(text, int(parts[6]), int(parts[7]), int(parts[8]), int(parts[9]), float(parts[10])))
        except ValueError:
            continue
    return words


VIN_CHARSET = "ABCDEFGHJKLMNPRSTUVWXYZ0123456789"  # no I/O/Q: tesseract must pick a legal character
QUICK_LONG_SIDES = (2000, 3000)  # first pass small and fast, second pass larger only if the first found no VIN


def tesseract_vin_words(img: Image.Image, psm: int = 11) -> list[Word]:
    """Like tesseract_words but limited to VIN characters and one thread per process (4 rotations run in parallel)."""
    with tempfile.TemporaryDirectory(prefix="permit_vin_") as tmp:
        p = Path(tmp) / "in.png"
        img.save(p)
        try:
            res = subprocess.run(
                ["tesseract", str(p), "stdout", "--psm", str(psm), "-l", "eng", "-c", f"tessedit_char_whitelist={VIN_CHARSET}", "tsv"],
                capture_output=True, text=True, timeout=OCR_TIMEOUT_SECONDS, check=False,
                env={**os.environ, "OMP_THREAD_LIMIT": "1"},
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise PermitReadError(f"OCR failed ({type(exc).__name__})") from exc
    if res.returncode != 0:
        raise PermitReadError("OCR failed")
    return _parse_tsv(res.stdout)


def _sharpen(img: Image.Image) -> Image.Image:
    return img.filter(ImageFilter.UnsharpMask(radius=2, percent=150, threshold=3))


def _deskew(img: Image.Image) -> tuple[Image.Image, float]:
    """Small-angle straighten: the angle whose row-sum profile is sharpest (-4..4 degrees)."""
    import numpy as np

    small = ImageOps.invert(img.copy())
    small.thumbnail((700, 700))
    def sharpness(a: float) -> float:
        prof = np.asarray(small.rotate(a, resample=Image.BILINEAR, fillcolor=0), dtype="float32").sum(axis=1)
        return float(prof.var())

    flat = sharpness(0.0)
    best, best_angle = flat, 0.0
    for tenth in range(-40, 41, 5):
        a = tenth / 10
        if a and (v := sharpness(a)) > best:
            best, best_angle = v, a
    if abs(best_angle) < 0.3 or best < flat * 1.03:
        return img, 0.0
    return img.rotate(best_angle, resample=Image.BICUBIC, expand=True, fillcolor=255), best_angle


def prepare(img: Image.Image) -> Image.Image:
    return ImageOps.autocontrast(img.convert("L"), cutoff=1)


def render_pdf(path: Path) -> list[Image.Image]:
    with tempfile.TemporaryDirectory(prefix="permit_pdf_") as tmp:
        try:
            subprocess.run(
                ["pdftoppm", "-r", str(RENDER_DPI), "-gray", "-png", "-f", "1", "-l", str(MAX_PAGES), str(path), str(Path(tmp) / "p")],
                capture_output=True, timeout=180, check=True,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise PermitReadError(f"Could not render the PDF ({type(exc).__name__})") from exc
        pages = []
        for f in sorted(Path(tmp).glob("p*.png"))[:MAX_PAGES]:
            with Image.open(f) as im:
                pages.append(im.copy())
    if not pages:
        raise PermitReadError("The PDF has no pages")
    return pages


def load_pages(path: str | Path) -> list[Image.Image]:
    p = Path(path)
    if not p.is_file():
        raise PermitReadError("File not found")
    if p.stat().st_size > MAX_FILE_BYTES:
        raise PermitReadError("File too large")
    if p.suffix.lower() == ".pdf":
        return render_pdf(p)
    try:
        with Image.open(p) as im:
            return [fr.copy() for i, fr in enumerate(ImageSequence.Iterator(im)) if i < MAX_PAGES]
    except OSError as exc:
        raise PermitReadError("Not a readable image or PDF") from exc


def _scoring_copy(img: Image.Image) -> Image.Image:
    s = img.copy()
    s.thumbnail((SCORE_LONG_SIDE, SCORE_LONG_SIDE))
    return s


OcrFn = Callable[[Image.Image, int], list[Word]]


def read_page(img: Image.Image, ocr: OcrFn = tesseract_words) -> dict[str, Any]:
    """Read one page image: choose the rotation by label count, then OCR in several sparse modes and merge."""
    base = prepare(img)
    scored = []
    for rot in ROTATIONS:
        rotated = base.rotate(rot, expand=True) if rot else base
        scored.append((label_score(ocr(_scoring_copy(rotated), SCORE_PSM)), rot))
    best_score, best_rot = max(scored, key=lambda s: (s[0], -ROTATIONS.index(s[1])))
    warnings: list[str] = []
    if best_score == 0:
        warnings.append("No permit labels were found in any rotation; nothing could be read reliably.")
    rotated = base.rotate(best_rot, expand=True) if best_rot else base
    straight, angle = _deskew(rotated)
    final = _sharpen(straight)

    fields: dict[str, str | None] = {k: None for k in FIELD_NAMES}
    conf: dict[str, float | None] = {k: None for k in FIELD_NAMES}
    vins: dict[str, dict[str, Any]] = {}
    near: list[str] = []
    labels_final = 0
    for psm in FINAL_PSMS:
        words = ocr(final, psm)
        labels_final = max(labels_final, label_score(words))
        f, c = extract_fields(words)
        for k in FIELD_NAMES:
            if f[k] is not None and (conf[k] is None or (c[k] or 0) > conf[k]):  # type: ignore[operator]
                fields[k], conf[k] = f[k], c[k]
        cands, nm = find_vin_candidates(words)
        for cand in cands:
            if cand["vin"] not in vins or vins[cand["vin"]]["score"] < cand["score"]:
                vins[cand["vin"]] = {**cand, "psm": psm}
        near.extend(n for n in nm if n not in near)
    ranked = sorted(vins.values(), key=lambda c: (-c["score"], c["vin"]))
    if not ranked:
        warnings.append("No VIN with a valid check digit was found.")
        if near:
            warnings.append(f"{len(near)} 17-character string(s) looked like a VIN but failed the check digit: {', '.join(near[:5])}")
    elif len(ranked) > 1:
        warnings.append("More than one VIN candidate passed the check digit; a person must choose.")
    return {
        "fields": fields,
        "confidence": conf,
        "vin_candidates": ranked,
        "rotation_degrees": best_rot,
        "rotation_scores": {str(r): s for s, r in scored},
        "straighten_degrees": angle,
        "labels_found": labels_final,
        "warnings": warnings,
    }


def read_permit(path: str | Path, *, ocr: OcrFn = tesseract_words) -> dict[str, Any]:
    """Read a permit PDF/image from disk. Returns fields, per-field confidence, ranked VIN candidates, rotation, warnings."""
    pages = load_pages(path)
    best: dict[str, Any] | None = None
    best_page = 1
    for i, pg in enumerate(pages, 1):
        res = read_page(pg, ocr)
        if best is None or res["labels_found"] > best["labels_found"]:
            best, best_page = res, i
        if res["labels_found"] >= 6:
            break
    assert best is not None
    best["page"] = best_page
    return best


def find_vin_quick(path: str | Path, *, ocr: OcrFn = tesseract_vin_words) -> dict[str, Any]:
    """Fast, local, VIN-only read: first page, four rotations in parallel, VIN characters only.

    Returns every check-digit-valid candidate, ranked (a person or the VIN decoder decides). No network here.
    """
    from concurrent.futures import ThreadPoolExecutor
    from time import monotonic

    t0 = monotonic()
    base = prepare(load_pages(path)[0])
    warnings: list[str] = []
    merged: dict[str, dict[str, Any]] = {}
    for side in QUICK_LONG_SIDES:
        def one(rot: int, side: int = side) -> tuple[int, list[dict[str, Any]]]:
            im = base.rotate(rot, expand=True) if rot else base
            im = im.copy()
            im.thumbnail((side, side))
            cands, _ = find_vin_candidates(ocr(im, 11))
            return rot, cands

        with ThreadPoolExecutor(max_workers=len(ROTATIONS)) as pool:
            for rot, cands in pool.map(one, ROTATIONS):
                for c in cands:
                    if c["vin"] not in merged or merged[c["vin"]]["score"] < c["score"]:
                        merged[c["vin"]] = {**c, "rotation": rot}
        if merged:
            break
    ranked = sorted(merged.values(), key=lambda c: (-c["score"], c["vin"]))
    if not ranked:
        warnings.append("No VIN with a valid check digit was found.")
    elif len(ranked) > 1:
        warnings.append("More than one VIN candidate passed the check digit.")
    return {"vin_candidates": ranked, "warnings": warnings, "seconds": round(monotonic() - t0, 1)}
