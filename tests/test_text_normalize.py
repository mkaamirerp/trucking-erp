"""The shared text rules and the before_flush listener (owner 2026-12-11). No database."""

import pytest
from sqlalchemy.orm import Session, make_transient_to_detached

import app.models  # noqa: F401  (every mapper that FIELD_RULES names)
import app.models.global_booking_broker  # noqa: F401
import app.models.platform  # noqa: F401
import app.models.platform_admin  # noqa: F401
from app.models.base import Base
from app.models.company_profile import CompanyProfile
from app.models.person import Person
from app.models.person_application import PersonApplication
from app.scripts.normalize_text_data import row_changes
from app.services import text_normalize as tn


@pytest.mark.parametrize("raw", ["N2R0N4", "n2r-0n4", "n2r 0n4", "  N2R  0N4 ", "N2R-0N4"])
def test_ca_postal_code(raw):
    assert tn.postal_code(raw, "CA") == "N2R 0N4"


@pytest.mark.parametrize("raw", ["12345", "N2R0N", "N2R0N44", "2NR0N4"])
def test_bad_ca_postal_code(raw):
    with pytest.raises(tn.TextNormalizeError, match=r"Enter a valid postal code \(A1A 1A1\)"):
        tn.postal_code(raw, "Canada")


@pytest.mark.parametrize("raw", ["12345", "12345-6789", " 12345 "])
def test_us_zip(raw):
    assert tn.postal_code(raw, "US") == raw.strip()


@pytest.mark.parametrize("raw", ["1234", "12345-67", "A1A 1A1"])
def test_bad_us_zip(raw):
    with pytest.raises(tn.TextNormalizeError, match="12345"):
        tn.postal_code(raw, "US")


@pytest.mark.parametrize("raw,code", [("on", "ON"), (" On ", "ON"), ("ontario", "ON"), ("Québec", "QC"),
                                      ("new york", "NY"), ("Federal", "Federal"), ("Punjab", "Punjab")])
def test_province_is_stored_as_code(raw, code):
    assert tn.province(raw) == code


def test_nine_digit_zip_gets_its_hyphen():
    assert tn.postal_code("123456789", "US") == "12345-6789"


@pytest.mark.parametrize("raw", [
    "D6Y 1A1", "F1A 1A1", "I1A 1A1", "O1A 1A1", "Q1A 1A1", "U1A 1A1", "W1A 1A1", "Z1A 1A1",  # first letter
    "A1D 1A1", "A1A 1O1", "A1U 1A1", "A1A 1Q1",  # D F I O Q U in the other places
])
def test_letters_canada_post_does_not_use(raw):
    for country in ("CA", ""):
        if country:
            with pytest.raises(tn.TextNormalizeError):
                tn.postal_code(raw, country)
        else:
            assert tn.postal_code(raw, country) == raw  # no country: never re-formatted


def test_w_and_z_are_allowed_after_the_first_letter():
    assert tn.postal_code("a1w1z1", "CA") == "A1W 1Z1"


@pytest.mark.parametrize("raw,expected", [
    ("kitchener", "Kitchener"),
    ("KITCHENER", "Kitchener"),
    ("592 FLORENCEDALE CRES", "592 Florencedale Cres"),
    ("21ST AVE", "21st Ave"),
    ("45 2nd st", "45 2nd St"),
    ("3RD LINE", "3rd Line"),
    ("12 main st ne", "12 Main St NE"),
    ("100 KING ST W", "100 King St W"),
    ("po box 120", "PO Box 120"),
    ("P.O. BOX 7", "P.O. Box 7"),
    ("88 hwy 7 unit 4b", "88 Hwy 7 Unit 4b"),
    ("UNIT 12-B 5 QUEEN BLVD", "Unit 12-B 5 Queen Blvd"),
    ("  10   elm   rd  dr ", "10 Elm Rd Dr"),
    ("ST. JOHN'S", "St. John's"),
    ("niagara-on-the-lake", "Niagara-On-The-Lake"),
    # mixed case is what the person typed
    ("McCowan Rd", "McCowan Rd"),
    ("12 rue de la Gare", "12 rue de la Gare"),
])
def test_city_and_street(raw, expected):
    assert tn.address_text(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("McDonald", "McDonald"),
    ("MCDONALD", "McDonald"),
    ("macdonald", "MacDonald"),
    ("MACK", "Mack"),
    ("MACHADO", "Machado"),
    ("o'neil", "O'Neil"),
    ("O’NEIL", "O’Neil"),
    ("smith-jones", "Smith-Jones"),
    ("DE SOUZA", "de Souza"),
    ("VAN DER BERG", "van der Berg"),
    ("LE", "Le"),
    ("SMITH III", "Smith III"),
    ("DeSouza", "DeSouza"),
    ("van Dyke", "van Dyke"),
    ("  mary   ann ", "Mary Ann"),
])
def test_surname(raw, expected):
    assert tn.personal_name(raw) == expected


def test_maria_de_souza():
    row, _ = tn.normalize_row("people", {"first_name": "Maria", "last_name": "DE SOUZA"})
    assert f"{row['first_name']} {row['last_name']}" == "Maria de Souza"
    assert tn.personal_name("MARIA DE SOUZA", first=True) == "Maria de Souza"
    assert tn.personal_name("DE ANDRE", first=True) == "De Andre"


@pytest.mark.parametrize("raw", ["11036696 Canada Inc", "ACME HAULING LTD", "acme hauling", "McX Transport ULC"])
def test_company_names_never_change_case(raw):
    row, _ = tn.normalize_row("company_profile", {"legal_name": f"  {raw}  ", "operating_name": raw.replace(" ", "   ")})
    assert row == {"legal_name": raw, "operating_name": raw}


def test_email_is_trimmed_and_lowercased():
    assert tn.email("  Jane.Doe@Example.COM ") == "jane.doe@example.com"


@pytest.mark.parametrize("raw,shown", [
    ("+16472419696", "+1 647 241 9696"),
    ("6472419696", "+1 647 241 9696"),
    ("16472419696", "+1 647 241 9696"),
    ("(647) 241-9696", "+1 647 241 9696"),
    ("+1 647 241 9696", "+1 647 241 9696"),
    ("+442071234567", "+442071234567"),
    ("+4471234567", "+4471234567"),
    ("647-241-9696 ext 4", "647-241-9696 ext 4"),
    (None, ""),
])
def test_phone_display(raw, shown):
    assert tn.format_phone(raw) == shown


# ---- FIELD_RULES -------------------------------------------------------------------------------------------------

def test_every_field_rule_names_a_real_column():
    for key in tn.FIELD_RULES:
        table, column = key.split(".")[:2]
        assert table in Base.metadata.tables, key
        assert column.removesuffix("[]") in Base.metadata.tables[table].columns, key


def test_locked_history_has_no_rule():
    for key in tn.FIELD_RULES:
        assert "snapshot" not in key
        assert key.split(".")[0] not in ("compensation_agreements", "agreement_signatures", "audit_events")


# ---- The listener ------------------------------------------------------------------------------------------------

def _flush(obj, *, system=False):
    """Run the listener on one object exactly as a flush would, without a database."""
    session = Session()
    if system:
        tn.system_write(session)
    session.add(obj)
    tn._before_flush(session, None, None)
    session.expunge_all()
    return obj


def _stored(model, **values):
    """An object as it comes back from the database."""
    obj = model(id=1, **values)
    make_transient_to_detached(obj)
    return obj


def test_new_person_is_normalized():
    person = _flush(Person(
        tenant_id=1, first_name="JOHN", last_name="MCDONALD", email=" John@Example.com", city="kitchener",
        street_address="592 FLORENCEDALE CRES", region="ontario", postal_code="n2r0n4", country="CA",
    ))
    assert (person.first_name, person.last_name, person.email) == ("John", "McDonald", "john@example.com")
    assert (person.street_address, person.city) == ("592 Florencedale Cres", "Kitchener")
    assert (person.region, person.postal_code) == ("ON", "N2R 0N4")


def test_typed_bad_postal_code_is_refused_with_its_field():
    with pytest.raises(tn.TextNormalizeError) as exc:
        _flush(CompanyProfile(tenant_id=1, legal_name="A", address_postal="123", address_country="CA"))
    assert (exc.value.field, str(exc.value)) == ("address_postal", "Enter a valid postal code (A1A 1A1)")
    with pytest.raises(tn.TextNormalizeError) as exc:
        _flush(PersonApplication(tenant_id=1, status="DRAFT",
                                 intake_payload={"address_country": "CA", "address_postal": "123"}))
    assert exc.value.field == "address_postal"


def test_old_invalid_value_does_not_block_an_unrelated_save():
    person = _stored(Person, tenant_id=1, first_name="A", last_name="B", city="kitchener", postal_code="bad",
                     country="CA")
    person.middle_name = "LEE"
    _flush(person)
    assert (person.middle_name, person.postal_code, person.city) == ("Lee", "bad", "kitchener")


def test_licence_upload_is_not_blocked_by_an_old_invalid_postal_code():
    old = {"address_country": "CA", "address_postal": "bad", "address_city": "kitchener"}
    app_row = _stored(PersonApplication, tenant_id=1, status="DRAFT", intake_payload=old)
    app_row.intake_payload = {**old, "files": {"CDL_FRONT": {"storage_key": "k"}}}
    _flush(app_row)  # person-entered session: unchanged values are not judged
    assert app_row.intake_payload["address_postal"] == "bad"
    assert app_row.intake_payload["address_city"] == "kitchener"
    assert app_row.intake_payload["files"]


def test_barcode_nine_digit_zip_is_converted():
    app_row = _stored(PersonApplication, tenant_id=1, status="DRAFT", intake_payload={})
    app_row.intake_payload = {"address_country": "US", "zip_code": "123456789", "address_postal": "123456789",
                              "last_name": "MCDONALD", "address_city": "BUFFALO"}
    _flush(app_row, system=True)
    got = app_row.intake_payload
    assert (got["zip_code"], got["address_postal"]) == ("12345-6789", "12345-6789")
    assert (got["last_name"], got["address_city"]) == ("McDonald", "Buffalo")
    assert tn.NEEDS_FIX not in got


def test_unreadable_barcode_value_is_kept_marked_and_cleared_once_fixed():
    app_row = _stored(PersonApplication, tenant_id=1, status="DRAFT", intake_payload={})
    app_row.intake_payload = {"address_country": "CA", "address_postal": "N2R"}
    _flush(app_row, system=True)
    assert app_row.intake_payload["address_postal"] == "N2R"
    assert app_row.intake_payload["needs_fix"] == {"address_postal": "Enter a valid postal code (A1A 1A1)"}

    fixed = _stored(PersonApplication, tenant_id=1, status="DRAFT", intake_payload=app_row.intake_payload)
    fixed.intake_payload = {**app_row.intake_payload, "address_postal": "n2r0n4"}
    _flush(fixed)
    assert fixed.intake_payload["address_postal"] == "N2R 0N4"
    assert "needs_fix" not in fixed.intake_payload


def test_changing_the_country_rechecks_the_postal_code():
    person = _stored(Person, tenant_id=1, first_name="A", last_name="B", postal_code="12345", country="US")
    person.country = "CA"
    with pytest.raises(tn.TextNormalizeError):
        _flush(person)


def test_nested_and_list_values_in_the_application():
    app_row = _flush(PersonApplication(tenant_id=1, status="DRAFT", intake_payload={
        "setup_terms": {"province": "Ontario", "corporation_legal_name": " 11036696  Canada Inc "},
        "refs": [{"full_name": "JANE O'NEIL", "email": "Jane@X.com", "company": "ACME  LTD"}],
    }))
    got = app_row.intake_payload
    assert got["setup_terms"] == {"province": "ON", "corporation_legal_name": "11036696 Canada Inc"}
    assert got["refs"] == [{"full_name": "Jane O'Neil", "email": "jane@x.com", "company": "ACME LTD"}]


@pytest.mark.parametrize("status", ["APPROVED", "REJECTED"])
def test_locked_application_is_not_changed(status):
    app_row = _stored(PersonApplication, tenant_id=1, status=status, intake_payload={})
    app_row.intake_payload = {"address_city": "kitchener"}
    _flush(app_row)
    assert app_row.intake_payload == {"address_city": "kitchener"}


def test_submitted_snapshot_is_not_changed():
    snapshot = {"address_city": "KITCHENER", "last_name": "MCDONALD"}
    app_row = _flush(PersonApplication(
        tenant_id=1, status="SUBMITTED", intake_payload=dict(snapshot), intake_submitted_snapshot=dict(snapshot),
    ))
    assert app_row.intake_payload["address_city"] == "Kitchener"
    assert app_row.intake_submitted_snapshot == snapshot
    updates, _, _ = row_changes("person_applications", {
        "status": "SUBMITTED", "intake_payload": snapshot, "intake_submitted_snapshot": snapshot,
    })
    assert list(updates) == ["intake_payload"]


# ---- Existing data -----------------------------------------------------------------------------------------------

def test_existing_data_listing():
    updates, listed, failures = row_changes("company_profile", {
        "address_city": "kitchener", "address_street": "592 Florencedale Cres", "address_postal": "123",
        "address_country": "CA", "operating_name": None,
    })
    assert updates == {"address_city": "Kitchener"}
    assert listed == [("address_city", "kitchener", "Kitchener")]
    assert failures == [("address_postal", "Enter a valid postal code (A1A 1A1)")]
    assert row_changes("person_applications", {"status": "APPROVED", "intake_payload": {"last_name": "AMIR"}}) == (
        {}, [], [])
