"""Licence identity verification rules (owner 2026-12-07): comparison only, never a write to the Person."""
from datetime import date
from types import SimpleNamespace

import pytest

from app.services.licence_identity import OUTCOME_BLOCKED, OUTCOME_MANUAL, OUTCOME_MATCH, compare_identity, compare_name

P = SimpleNamespace(first_name="Ranjeet", last_name="Singh", date_of_birth=date(1988, 2, 3))


def ex(first="Ranjeet", last="Singh", dob="1988-02-03"):
    return {"first_name": first, "last_name": last, "date_of_birth": dob}


@pytest.mark.parametrize("extracted,outcome", [
    (ex(), OUTCOME_MATCH),
    (ex("RANJEET", "singh"), OUTCOME_MATCH),                    # capitalisation
    (ex("Ranjeet", "Sin-gh"), OUTCOME_MATCH),                   # punctuation
    (ex("Ranjit"), OUTCOME_MANUAL),                             # minor spelling
    (ex("Ranjeet Kumar"), OUTCOME_MANUAL),                      # middle name on the licence only
    ({}, OUTCOME_MANUAL),                                       # unreadable barcode: nothing extracted
    (ex(dob=None), OUTCOME_MANUAL),
    (ex("Tim", "Jackson", "1970-01-01"), OUTCOME_BLOCKED),      # someone else
    (ex(dob="1990-02-03"), OUTCOME_BLOCKED),                    # same name, different date of birth
    (ex("Tim"), OUTCOME_BLOCKED),                               # one clearly different name is enough
])
def test_outcomes(extracted, outcome):
    assert compare_identity(P, extracted)["outcome"] == outcome


def test_person_without_stored_birth_date_needs_manual_check():
    p = SimpleNamespace(first_name="Ranjeet", last_name="Singh", date_of_birth=None)
    assert compare_identity(p, ex())["outcome"] == OUTCOME_MANUAL


def test_names():
    assert compare_name("Jackson", "Jakson") == "similar" and compare_name("Tim", "Tom") == "different"
    assert compare_name("José", "Jose") == "match"


def test_comparison_never_modifies_the_person():
    before = (P.first_name, P.last_name, P.date_of_birth)
    compare_identity(P, ex("Tim", "Jackson", "1970-01-01"))
    assert (P.first_name, P.last_name, P.date_of_birth) == before
