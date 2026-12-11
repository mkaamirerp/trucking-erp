"""One shared text-normalization rule for every form (owner 2026-12-11).

Everything is in this file: the rules, ``FIELD_RULES`` (which stored field gets which rule) and one SQLAlchemy
``before_flush`` listener that applies them to both the company and the platform databases. Routers, schemas and
forms do not call the rules. **A new field needs only a new FIELD_RULES line.**

- Every field: trim, collapse repeated spaces.
- Postal code (Canada Post): "A1A 1A1". US ZIP: 12345 or 12345-6789. The country on the same record decides.
- Province/state: stored as the 2-letter code; documents print the full name.
- City / street and person names: re-capitalized only when typed all lowercase or ALL CAPS. Anything in mixed
  case is the person's own choice and is kept (W3C: never force personal-name casing).
- Company, corporation and operating (DBA) names: spaces only, never case.
- Email: lowercase. Phone: stored form unchanged (existing E.164 rule); ``format_phone`` is for display.

The listener only touches values that changed in this save. A value a person typed that fails raises
``TextNormalizeError`` (one global handler: HTTP 422). A value written by the system (barcode read, OCR, import:
``system_write(session)``) is never refused: it is kept as read and, on an application, listed in
``intake_payload.needs_fix``. Locked history (submitted snapshots, signed agreements and their frozen terms,
approved or rejected applications) is not in FIELD_RULES or is skipped.
"""

from __future__ import annotations

import copy
import logging
import re
from typing import Any, Callable

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

POSTAL_CA_MESSAGE = "Enter a valid postal code (A1A 1A1)"
ZIP_US_MESSAGE = "ZIP code must be 12345 or 12345-6789."

_CA_POSTAL = re.compile(r"[A-Z]\d[A-Z]\d[A-Z]\d")
_US_ZIP = re.compile(r"\d{5}(-\d{4})?")

CA_PROVINCES = {
    "AB": "Alberta", "BC": "British Columbia", "MB": "Manitoba", "NB": "New Brunswick",
    "NL": "Newfoundland and Labrador", "NS": "Nova Scotia", "NT": "Northwest Territories", "NU": "Nunavut",
    "ON": "Ontario", "PE": "Prince Edward Island", "QC": "Quebec", "SK": "Saskatchewan", "YT": "Yukon",
}
US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan",
    "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina",
    "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas",
    "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin",
    "WY": "Wyoming",
}
_REGIONS = {**CA_PROVINCES, **US_STATES}
_REGION_CODES = {name.lower(): code for code, name in _REGIONS.items()}
_REGION_CODES.update({"québec": "QC", "newfoundland": "NL", "pei": "PE", "yukon territory": "YT"})

_PARTICLES = {"de", "da", "del", "van", "von", "der", "la", "le", "du"}
_ROMAN = {"ii", "iii", "iv"}
# "Mac" starts these surnames without being a prefix, so no second capital.
_NOT_MAC_PREFIX = {"macias", "maciel", "machado", "machin", "macedo", "macek", "macchi", "mack", "mackey",
                   "mackin", "mackie", "macy", "maciejewski", "mackiewicz"}
_DIRECTIONS = {"n", "s", "e", "w", "ne", "nw", "se", "sw"}
_ORDINAL = re.compile(r"\d+(st|nd|rd|th)", re.IGNORECASE)


class TextNormalizeError(ValueError):
    """A value a person typed that cannot be saved; the message and field are shown to them (HTTP 422)."""

    def __init__(self, message: str, field: str | None = None):
        super().__init__(message)
        self.field = field


def clean(value: Any) -> Any:
    """Trim and collapse spaces. Blank becomes None; non-strings pass through."""
    if not isinstance(value, str):
        return value
    return " ".join(value.split()) or None


def clean_multiline(value: Any) -> Any:
    """``clean`` for free text: line breaks are kept."""
    if not isinstance(value, str):
        return value
    return "\n".join(" ".join(line.split()) for line in value.strip().splitlines()) or None


def email(value: Any) -> Any:
    value = clean(value)
    return value.lower() if isinstance(value, str) else value


def country_code(country: str | None) -> str:
    c = " ".join(re.sub(r"[.\s]+", " ", country or "").split()).upper()
    if c in ("CA", "CAN", "CANADA"):
        return "CA"
    if c in ("US", "USA", "U S", "U S A", "UNITED STATES", "UNITED STATES OF AMERICA"):
        return "US"
    return c


def postal_code(value: Any, country: str | None) -> Any:
    """CA and US codes in their standard form; raises when it is neither. Other countries are only space-cleaned.
    With no country on the record, only an unmistakable Canadian code is re-formatted."""
    value = clean(value)
    if not isinstance(value, str):
        return value
    country = country_code(country)
    compact = re.sub(r"[\s-]", "", value).upper()
    if country in ("CA", "") and _CA_POSTAL.fullmatch(compact):
        return f"{compact[:3]} {compact[3:]}"
    if country == "CA":
        raise TextNormalizeError(POSTAL_CA_MESSAGE)
    if country == "US":
        if re.fullmatch(r"\d{9}", value):  # barcodes give ZIP+4 without the hyphen
            return f"{value[:5]}-{value[5:]}"
        if not _US_ZIP.fullmatch(value):
            raise TextNormalizeError(ZIP_US_MESSAGE)
    return value


def province(value: Any) -> Any:
    """2-letter code for a Canadian province or US state, from the code or the full name. Anything else is kept."""
    value = clean(value)
    if not isinstance(value, str):
        return value
    if value.upper() in _REGIONS:
        return value.upper()
    return _REGION_CODES.get(value.lower(), value)


def region_name(value: str | None) -> str:
    """The full name for documents; an unknown value is printed as stored."""
    code = province(value)
    return _REGIONS.get(code, code or "")


def _one_case(text: str) -> bool:
    """All lowercase or ALL CAPS. Ordinal suffixes are ignored, so "21st AVE" counts as ALL CAPS."""
    letters = _ORDINAL.sub("", text)
    return any(c.isalpha() for c in letters) and (letters == letters.lower() or letters == letters.upper())


def _capital(part: str) -> str:
    return part[:1].upper() + part[1:].lower()


def _name_part(part: str, *, mac: bool) -> str:
    """One word without hyphens: Mc/Mac and O' keep their second capital."""
    low = part.lower()
    pieces = re.split(r"(['’])", low)
    if len(pieces) == 3 and len(pieces[0]) == 1 and len(pieces[2]) > 1:  # O'Neil, D'Souza; not "John's"
        return pieces[0].upper() + pieces[1] + _capital(pieces[2])
    if low.startswith("mc") and len(low) > 3:
        return "Mc" + _capital(low[2:])
    if mac and low.startswith("mac") and len(low) > 5 and low not in _NOT_MAC_PREFIX:
        return "Mac" + _capital(low[3:])
    return _capital(low)


def _word(word: str, *, mac: bool) -> str:
    return "-".join(_name_part(p, mac=mac) for p in word.split("-"))


def personal_name(value: Any, *, first: bool = False) -> Any:
    """A first, middle or last name. ``first=True``: the value starts the full name, so its first word is never a
    lowercase particle. A particle that is the whole surname ("Le") stays capitalized."""
    value = clean(value)
    if not isinstance(value, str) or not _one_case(value):
        return value
    words = value.split(" ")
    out = []
    for i, word in enumerate(words):
        low = word.lower()
        if low in _PARTICLES and i < len(words) - 1 and not (first and i == 0):
            out.append(low)
        elif low in _ROMAN and i:
            out.append(low.upper())
        else:
            out.append(_word(word, mac=True))
    return " ".join(out)


def address_text(value: Any) -> Any:
    """A street line or city."""
    value = clean(value)
    if not isinstance(value, str) or not _one_case(value):
        return value
    words = value.split(" ")
    out = []
    for i, word in enumerate(words):
        bare = word.strip(".,").lower()
        if any(c.isdigit() for c in word):
            # ordinals go lowercase; unit and suite numbers stay as typed
            out.append(word.lower() if _ORDINAL.fullmatch(word.strip(".,")) else word)
        elif bare in _DIRECTIONS:
            out.append(word.upper())
        elif bare == "p.o" or (bare == "po" and i + 1 < len(words) and words[i + 1].lower().startswith("box")):
            out.append(word.upper())
        else:
            out.append(_word(word, mac=False))
    return " ".join(out)


def format_phone(value: str | None) -> str:
    """Display form of a North American number: +1 647 241 9696. Anything else is shown as stored."""
    text = (value or "").strip()
    if not re.fullmatch(r"\+?[\d\s().-]+", text):
        return text
    digits = re.sub(r"\D", "", text)
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    elif len(digits) != 10 or text.startswith("+"):
        return text
    return f"+1 {digits[:3]} {digits[3:6]} {digits[6:]}"


# ---- Rules as the listener calls them: rule(value, record) --------------------------------------------------------
# ``record`` is the whole row, or the JSON object that holds the value.

Rule = Callable[[Any, dict], Any]
_COUNTRY_KEYS = ("address_country", "country", "country_code")


def _country_of(record: dict) -> str:
    return next((str(record[k]) for k in _COUNTRY_KEYS if str(record.get(k) or "").strip()), "")


def POSTAL(value: Any, record: dict) -> Any:
    return postal_code(value, _country_of(record))


def PROVINCE(value: Any, record: dict) -> Any:
    return province(value)


def PLACE(value: Any, record: dict) -> Any:
    return address_text(value)


def FIRST_NAME(value: Any, record: dict) -> Any:
    """A first name, or a full name in one field: its first word is never a lowercase particle."""
    return personal_name(value, first=True)


def NAME(value: Any, record: dict) -> Any:
    """A middle or last name."""
    return personal_name(value)


def COMPANY(value: Any, record: dict) -> Any:
    """Company names, and names that may be a company: spaces only, never case."""
    return clean(value)


def EMAIL(value: Any, record: dict) -> Any:
    return email(value)


def TEXT(value: Any, record: dict) -> Any:
    return clean(value)


# ---- FIELD_RULES: "table.column", or "table.json_column.key.path" ("[]" = every item of a list) ------------------
# Left out on purpose, because they are history or a copy of a source document: *_snapshot columns and tables,
# intake_submitted_snapshot, compensation_agreements, agreement_signatures, compensation_profiles.agreed_terms,
# pay_statements.terms, audit tables, and imported fuel / toll statement rows.


def _fields(prefix: str, rule: Rule, *names: str) -> dict[str, Rule]:
    return {f"{prefix}.{n}": rule for n in names}


_INTAKE = "person_applications.intake_payload"

FIELD_RULES: dict[str, Rule] = {
    # ---- company database ----
    "people.first_name": FIRST_NAME,
    **_fields("people", NAME, "middle_name", "last_name"),
    "people.emergency_contact_name": FIRST_NAME,
    "people.email": EMAIL,
    **_fields("people", PLACE, "street_address", "city"),
    "people.region": PROVINCE,
    **_fields("people", POSTAL, "postal_code", "zip_code"),
    "people.personal_references[].full_name": FIRST_NAME,
    "people.personal_references[].email": EMAIL,
    "people.personal_references[].company": COMPANY,
    "people.employment_history[].company_name": COMPANY,
    "people.employment_history[].supervisor_name": FIRST_NAME,
    "person_credentials.region": PROVINCE,
    "tenant_users.email_norm": EMAIL,
    "tenant_email_accounts.email_address": EMAIL,
    "tenant_email_mailboxes.email_address": EMAIL,
    # application form
    f"{_INTAKE}.first_name": FIRST_NAME,
    **_fields(_INTAKE, NAME, "middle_name", "last_name"),
    f"{_INTAKE}.emergency_contact_name": FIRST_NAME,
    f"{_INTAKE}.email": EMAIL,
    **_fields(_INTAKE, PLACE, "address_street", "address_line", "address_city"),
    f"{_INTAKE}.address_region": PROVINCE,
    **_fields(_INTAKE, POSTAL, "address_postal", "zip_code"),
    f"{_INTAKE}.corporation_legal_name": COMPANY,
    **_fields(_INTAKE, TEXT, "phone", "mobile_phone", "home_phone", "work_phone", "whatsapp_phone",
              "emergency_contact_phone", "business_number", "hst_number"),
    f"{_INTAKE}.refs[].full_name": FIRST_NAME,
    f"{_INTAKE}.refs[].email": EMAIL,
    f"{_INTAKE}.refs[].company": COMPANY,
    f"{_INTAKE}.jobs[].company_name": COMPANY,
    f"{_INTAKE}.jobs[].supervisor_name": FIRST_NAME,
    # hiring terms (saved on the application)
    f"{_INTAKE}.setup_terms.province": PROVINCE,
    f"{_INTAKE}.setup_terms.corporation_legal_name": COMPANY,
    **_fields(f"{_INTAKE}.setup_terms", TEXT, "business_number", "hst_number", "licence_class"),
    # company profile
    **_fields("company_profile", COMPANY, "legal_name", "operating_name"),
    **_fields("company_profile", PLACE, "address_street", "address_city"),
    "company_profile.address_region": PROVINCE,
    "company_profile.address_postal": POSTAL,
    "company_profile.company_email": EMAIL,
    # brokers
    **_fields("brokers", COMPANY, "name", "legal_name", "display_name"),
    **_fields("brokers", EMAIL, "email", "email_secondary"),
    **_fields("brokers", PLACE, "address_line1", "address_line2", "address_city"),
    "brokers.address_region": PROVINCE,
    "brokers.address_postal": POSTAL,
    **_fields("broker_contacts", FIRST_NAME, "name", "first_name"),
    "broker_contacts.last_name": NAME,
    "broker_contacts.email": EMAIL,
    "broker_known_senders.email_normalized": EMAIL,
    "customs_brokers.legal_name": COMPANY,
    **_fields("customs_brokers", PLACE, "address_line1", "address_line2", "city"),
    "customs_brokers.admin_area": PROVINCE,
    "customs_brokers.postal_code": POSTAL,
    "customs_brokers.generic_email": EMAIL,
    "customs_broker_contacts.full_name": FIRST_NAME,
    "customs_broker_contacts.email": EMAIL,
    # load stops and terminals
    "load_stops.facility_name": COMPANY,
    **_fields("load_stops", PLACE, "street", "city"),
    "load_stops.state_or_province": PROVINCE,
    "load_stops.postal_code": POSTAL,
    "terminals.name": COMPANY,
    **_fields("terminals", PLACE, "street", "city"),
    "terminals.state_or_province": PROVINCE,
    "terminals.postal_code": POSTAL,
    # equipment and payees
    **{k: v for t in ("trucks", "trailers") for k, v in {
        **_fields(t, COMPANY, "registered_owner_name", "plate_owner_name", "lessor_name"),
        f"{t}.plate_region": PROVINCE,
        f"{t}.lessor_address": TEXT,
        f"{t}.lessor_email": EMAIL,
    }.items()},
    **_fields("payees", COMPANY, "display_name", "incorporation_name"),
    "payee_bank_accounts.account_holder_name": COMPANY,
    # ---- platform database ----
    "platform_owner_profiles.first_name": FIRST_NAME,
    "platform_owner_profiles.last_name": NAME,
    **_fields("platform_owner_profiles", EMAIL, "email", "email_normalized"),
    **_fields("platform_owner_profiles", PLACE, "address_street", "address_city"),
    "platform_owner_profiles.address_region": PROVINCE,
    "platform_owner_profiles.address_postal_code": POSTAL,
    "platform_workspace_intake_requests.first_name": FIRST_NAME,  # signup form, step 1
    "platform_workspace_intake_requests.last_name": NAME,
    "platform_workspace_intake_requests.email": EMAIL,
    "platform_users.first_name": FIRST_NAME,
    "platform_users.last_name": NAME,
    "platform_users.email": EMAIL,
    "platform_admins.email": EMAIL,
    "platform_tenants.name": COMPANY,
    **_fields("global_booking_brokers", COMPANY, "name", "legal_name", "display_name"),
    "global_booking_broker_known_senders.email_normalized": EMAIL,
}

#: Applications in these states are locked history.
LOCKED_APPLICATION_STATUSES = frozenset({"APPROVED", "REJECTED"})
#: Key on the application intake listing system-read values the applicant has to fix: {field: message}.
NEEDS_FIX = "needs_fix"


def _by_table() -> dict[str, tuple[dict[str, Rule], dict[str, list[tuple[list[str], Rule]]]]]:
    """{table: (columns, {json column: [(path, rule)]})}; a path step "[]" means every item of a list."""
    tables: dict = {}
    for key, rule in FIELD_RULES.items():
        table, column, *path = key.split(".")
        columns, documents = tables.setdefault(table, ({}, {}))
        if not path:
            columns[column] = rule
            continue
        name = column.removesuffix("[]")
        if name != column:
            path = ["[]", *path]
        documents.setdefault(name, []).append((path, rule))
    return tables


TABLES = _by_table()

Failure = tuple[str, str]  # (field, message)


def _walk(node: Any, old: Any, path: list[str], rule: Rule, prefix: str, only_changed: bool,
          failures: list[Failure], passed: set[str]) -> None:
    """Apply ``rule`` at ``path`` inside a JSON value, in place, comparing with the same place in the old value."""
    head, rest = path[0], path[1:]
    if head == "[]":
        for i, item in enumerate(node if isinstance(node, list) else []):
            before = old[i] if isinstance(old, list) and i < len(old) else None
            _walk(item, before, rest, rule, f"{prefix}[{i}]", only_changed, failures, passed)
        return
    if not isinstance(node, dict):
        return
    name = head.removesuffix("[]")
    before = old.get(name) if isinstance(old, dict) else None
    field = f"{prefix}.{name}" if prefix else name
    if name != head:
        _walk(node.get(name), before, ["[]", *rest], rule, field, only_changed, failures, passed)
    elif rest:
        _walk(node.get(name), before, rest, rule, field, only_changed, failures, passed)
    else:
        value = node.get(name)
        if not isinstance(value, str):
            return
        if only_changed and before == value:
            # a new country re-judges the postal code beside it
            if not (rule is POSTAL and _country_of(node) != _country_of(old)):
                return
        try:
            node[name] = rule(value, node) or ""
            passed.add(field)
        except TextNormalizeError as exc:
            failures.append((field, str(exc)))


def normalize_document(table: str, column: str, value: Any, old: Any = None,
                       *, only_changed: bool = False) -> tuple[Any, list[Failure], set[str]]:
    """(normalized copy, failures, fields that passed) for one JSON column. Failed values are left as they are."""
    new = copy.deepcopy(value)
    failures: list[Failure] = []
    passed: set[str] = set()
    for path, rule in TABLES.get(table, ({}, {}))[1].get(column, []):
        prefix = column if path[0] == "[]" else ""
        _walk(new, old, path, rule, prefix, only_changed, failures, passed)
    return new, failures, passed


def normalize_row(table: str, row: dict) -> tuple[dict, list[Failure]]:
    """Every rule on a whole row, never raising: for SQL that bypasses the ORM and for the existing-data script."""
    out = dict(row)
    failures: list[Failure] = []
    columns, documents = TABLES.get(table, ({}, {}))
    for column, rule in columns.items():
        if isinstance(row.get(column), str):
            try:
                out[column] = rule(row[column], row)
            except TextNormalizeError as exc:
                failures.append((column, str(exc)))
    for column in documents:
        if row.get(column) is not None:
            out[column], found, _ = normalize_document(table, column, row[column])
            failures += found
    return out, failures


# ---- The listener -----------------------------------------------------------------------------------------------

_SYSTEM = "text_normalize_system_write"


def system_write(session: Any) -> None:
    """Mark this session's writes as system-written (barcode read, OCR, import, copy): convert what can be
    converted and never refuse the save. Works for Session and AsyncSession."""
    session.info[_SYSTEM] = True


def _normalize_object(obj: Any, system: bool) -> None:
    table = getattr(type(obj), "__tablename__", None)
    if table not in TABLES:
        return
    state = inspect(obj)
    values = state.dict
    if table == "person_applications" and values.get("status") in LOCKED_APPLICATION_STATUSES:
        return
    columns, documents = TABLES[table]
    country_changed = state.persistent and any(
        k in state.attrs.keys() and state.attrs[k].history.has_changes() for k in _COUNTRY_KEYS
    )

    for column, rule in columns.items():
        history = state.attrs[column].history
        recheck = country_changed and rule is POSTAL
        if not recheck and (not history.added or (history.deleted and history.deleted[0] == history.added[0])):
            continue
        value = values.get(column)
        if not isinstance(value, str):
            continue
        try:
            new = rule(value, values)
        except TextNormalizeError as exc:
            if not system:
                raise TextNormalizeError(str(exc), column) from exc
            logger.warning("text_normalize_kept_as_read table=%s field=%s", table, column)
            continue
        if new is None and not state.mapper.columns[column].nullable:
            new = ""
        if new != value:
            setattr(obj, column, new)

    for column in documents:
        history = state.attrs[column].history
        if not history.added or values.get(column) is None:
            continue
        old = history.deleted[0] if history.deleted else None
        new, failures, passed = normalize_document(table, column, values[column], old, only_changed=True)
        if failures and not system:
            field, message = failures[0]
            raise TextNormalizeError(message, field)
        if table == "person_applications" and column == "intake_payload":
            marks = {k: v for k, v in (new.get(NEEDS_FIX) or {}).items() if k not in passed}
            marks.update(dict(failures))
            if marks:
                new[NEEDS_FIX] = marks
            else:
                new.pop(NEEDS_FIX, None)
        if new != values[column]:
            setattr(obj, column, new)


def _before_flush(session: Session, flush_context: Any, instances: Any) -> None:
    system = bool(session.info.get(_SYSTEM))
    for obj in [*session.new, *session.dirty]:
        _normalize_object(obj, system)


def register() -> None:
    """Attach the listener to every ORM session (company and platform). Safe to call twice."""
    if not event.contains(Session, "before_flush", _before_flush):
        event.listen(Session, "before_flush", _before_flush)
