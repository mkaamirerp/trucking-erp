"""Does the uploaded licence belong to this Person? (owner 2026-12-07, licence acceptance feedback item 1)

The identity read from the licence (first name, last name, date of birth; from the existing DL parser) is compared with
the authoritative Person record. It is used for verification ONLY: nothing here ever writes to the Person.

Outcomes
- ``match``    every field matches (case, accents, punctuation and spacing are ignored): renewal allowed.
- ``manual``   something is missing or only similar (minor spelling, a middle name, unreadable barcode, no stored date of
               birth): allowed only with a recorded manual verification (reason) by an authorised person.
- ``blocked``  a name is clearly different or the date of birth differs: refused, no override. A legal name change is
               corrected first through the People identity correction, then the licence is replaced.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date
from typing import Any

OUTCOME_MATCH = "match"
OUTCOME_MANUAL = "manual"
OUTCOME_BLOCKED = "blocked"

F_MATCH, F_SIMILAR, F_DIFFERENT, F_MISSING = "match", "similar", "different", "missing"


def normalise_name(value: str | None) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    text = re.sub(r"[^a-z0-9]+", " ", text)  # hyphens, apostrophes, dots, repeated spaces are insignificant
    return text.strip()


def _distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def compare_name(stored: str | None, extracted: str | None) -> str:
    s, e = normalise_name(stored), normalise_name(extracted)
    if not s or not e:
        return F_MISSING
    if s == e:
        return F_MATCH
    st, et = s.split(), e.split()
    if set(st) <= set(et) or set(et) <= set(st):  # a middle name present on one side only
        return F_SIMILAR
    squashed_s, squashed_e = s.replace(" ", ""), e.replace(" ", "")
    if squashed_s == squashed_e:
        return F_MATCH
    shortest = min(len(squashed_s), len(squashed_e))
    limit = 1 if shortest <= 4 else 2 if shortest <= 12 else 3  # a slip or spelling variant (Ranjeet/Ranjit), not another name
    if shortest >= 4 and _distance(squashed_s, squashed_e) <= limit:
        return F_SIMILAR
    return F_DIFFERENT


def _as_date(v: Any) -> date | None:
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v).strip()[:10]) if v else None
    except ValueError:
        return None


def compare_dob(stored: Any, extracted: Any) -> str:
    s, e = _as_date(stored), _as_date(extracted)
    if s is None or e is None:
        return F_MISSING
    return F_MATCH if s == e else F_DIFFERENT


def compare_identity(person: Any, extracted: dict[str, Any] | None) -> dict[str, Any]:
    """Side-by-side comparison. ``extracted`` is the identity the server read from the licence (never a form value)."""
    ex = extracted or {}
    rows = {
        "first_name": {"stored": getattr(person, "first_name", None), "extracted": ex.get("first_name"),
                       "status": compare_name(getattr(person, "first_name", None), ex.get("first_name"))},
        "last_name": {"stored": getattr(person, "last_name", None), "extracted": ex.get("last_name"),
                      "status": compare_name(getattr(person, "last_name", None), ex.get("last_name"))},
        "date_of_birth": {"stored": _iso(getattr(person, "date_of_birth", None)), "extracted": _iso(ex.get("date_of_birth")),
                          "status": compare_dob(getattr(person, "date_of_birth", None), ex.get("date_of_birth"))},
    }
    statuses = {r["status"] for r in rows.values()}
    if F_DIFFERENT in statuses:
        outcome = OUTCOME_BLOCKED
    elif statuses == {F_MATCH}:
        outcome = OUTCOME_MATCH
    else:
        outcome = OUTCOME_MANUAL
    return {"outcome": outcome, "fields": rows}


def _iso(v: Any) -> str | None:
    d = _as_date(v)
    return d.isoformat() if d else None


def audit_summary(comparison: dict[str, Any], *, manual_reason: str | None, actor_user_id: int | None, at_iso: str) -> dict[str, Any]:
    """What goes into the audit trail: the outcome and per-field status, plus who/when/why. Names are recorded as read;
    the date of birth is recorded only as a status, never as a value."""
    f = comparison["fields"]
    return {
        "outcome": comparison["outcome"],
        "first_name": f["first_name"]["status"], "last_name": f["last_name"]["status"], "date_of_birth": f["date_of_birth"]["status"],
        "extracted_first_name": f["first_name"]["extracted"], "extracted_last_name": f["last_name"]["extracted"],
        "manual_verification_reason": manual_reason, "verified_by_user_id": actor_user_id, "at": at_iso,
    }
