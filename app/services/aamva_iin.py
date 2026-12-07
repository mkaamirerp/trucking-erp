"""AAMVA Issuer Identification Numbers (IIN): the issuing jurisdiction of a licence barcode.

The IIN is the 6-digit number in the PDF417 header right after "ANSI ". It names the jurisdiction that
ISSUED the licence. It is never the residential address jurisdiction (that is DAJ in the barcode).

Data copied from aamva_barcode_library (aamva/issuing_authority.py, v0.6-beta, commit d37bc8d),
https://github.com/benhovinga/aamva_barcode_library, under the MIT licence below.
Checked 2026-12-07 against https://www.aamva.org/identity/issuer-identification-numbers-(iin):
all 72 IIN numbers and names match. Owner corrections (2026-12-07): Colorado GM -> CO,
Newfoundland NF -> NL. Countries stored as ISO codes US / CA / MX.

MIT License

Copyright (c) 2025 Benjamin P.C. Hovinga

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

from __future__ import annotations

from typing import NamedTuple


class IssuingJurisdiction(NamedTuple):
    iin: str
    name: str
    abbr: str | None
    country: str  # US | CA | MX


ISSUING_JURISDICTIONS: dict[str, IssuingJurisdiction] = {
    "604426": IssuingJurisdiction("604426", "Prince Edward Island", "PE", "CA"),
    "604427": IssuingJurisdiction("604427", "American Samoa", "AS", "US"),
    "604428": IssuingJurisdiction("604428", "Quebec", "QC", "CA"),
    "604429": IssuingJurisdiction("604429", "Yukon", "YT", "CA"),
    "604430": IssuingJurisdiction("604430", "Norther Marianna Islands", "MP", "US"),
    "604431": IssuingJurisdiction("604431", "Puerto Rico", "PR", "US"),
    "604432": IssuingJurisdiction("604432", "Alberta", "AB", "CA"),
    "604433": IssuingJurisdiction("604433", "Nunavut", "NU", "CA"),
    "604434": IssuingJurisdiction("604434", "Northwest Territories", "NT", "CA"),
    "636000": IssuingJurisdiction("636000", "Virginia", "VA", "US"),
    "636001": IssuingJurisdiction("636001", "New York", "NY", "US"),
    "636002": IssuingJurisdiction("636002", "Massachusetts", "MA", "US"),
    "636003": IssuingJurisdiction("636003", "Maryland", "MD", "US"),
    "636004": IssuingJurisdiction("636004", "North Carolina", "NC", "US"),
    "636005": IssuingJurisdiction("636005", "South Carolina", "SC", "US"),
    "636006": IssuingJurisdiction("636006", "Connecticut", "CT", "US"),
    "636007": IssuingJurisdiction("636007", "Louisiana", "LA", "US"),
    "636008": IssuingJurisdiction("636008", "Montana", "MT", "US"),
    "636009": IssuingJurisdiction("636009", "New Mexico", "NM", "US"),
    "636010": IssuingJurisdiction("636010", "Florida", "FL", "US"),
    "636011": IssuingJurisdiction("636011", "Delaware", "DE", "US"),
    "636012": IssuingJurisdiction("636012", "Ontario", "ON", "CA"),
    "636013": IssuingJurisdiction("636013", "Nova Scotia", "NS", "CA"),
    "636014": IssuingJurisdiction("636014", "California", "CA", "US"),
    "636015": IssuingJurisdiction("636015", "Texas", "TX", "US"),
    "636016": IssuingJurisdiction("636016", "Newfoundland", "NL", "CA"),
    "636017": IssuingJurisdiction("636017", "New Brunswick", "NB", "CA"),
    "636018": IssuingJurisdiction("636018", "Iowa", "IA", "US"),
    "636019": IssuingJurisdiction("636019", "Guam", "GU", "US"),
    "636020": IssuingJurisdiction("636020", "Colorado", "CO", "US"),
    "636021": IssuingJurisdiction("636021", "Arkansas", "AR", "US"),
    "636022": IssuingJurisdiction("636022", "Kansas", "KS", "US"),
    "636023": IssuingJurisdiction("636023", "Ohio", "OH", "US"),
    "636024": IssuingJurisdiction("636024", "Vermont", "VT", "US"),
    "636025": IssuingJurisdiction("636025", "Pennsylvania", "PA", "US"),
    "636026": IssuingJurisdiction("636026", "Arizona", "AZ", "US"),
    "636027": IssuingJurisdiction("636027", "State Dept. (Diplomatic)", None, "US"),
    "636028": IssuingJurisdiction("636028", "British Columbia", "BC", "CA"),
    "636029": IssuingJurisdiction("636029", "Oregon", "OR", "US"),
    "636030": IssuingJurisdiction("636030", "Missouri", "MO", "US"),
    "636031": IssuingJurisdiction("636031", "Wisconsin", "WI", "US"),
    "636032": IssuingJurisdiction("636032", "Michigan", "MI", "US"),
    "636033": IssuingJurisdiction("636033", "Alabama", "AL", "US"),
    "636034": IssuingJurisdiction("636034", "North Dakota", "ND", "US"),
    "636035": IssuingJurisdiction("636035", "Illinois", "IL", "US"),
    "636036": IssuingJurisdiction("636036", "New Jersey", "NJ", "US"),
    "636037": IssuingJurisdiction("636037", "Indiana", "IN", "US"),
    "636038": IssuingJurisdiction("636038", "Minnesota", "MN", "US"),
    "636039": IssuingJurisdiction("636039", "New Hampshire", "NH", "US"),
    "636040": IssuingJurisdiction("636040", "Utah", "UT", "US"),
    "636041": IssuingJurisdiction("636041", "Maine", "ME", "US"),
    "636042": IssuingJurisdiction("636042", "South Dakota", "SD", "US"),
    "636043": IssuingJurisdiction("636043", "District of Columbia", "DC", "US"),
    "636044": IssuingJurisdiction("636044", "Saskatchewan", "SK", "CA"),
    "636045": IssuingJurisdiction("636045", "Washington", "WA", "US"),
    "636046": IssuingJurisdiction("636046", "Kentucky", "KY", "US"),
    "636047": IssuingJurisdiction("636047", "Hawaii", "HI", "US"),
    "636048": IssuingJurisdiction("636048", "Manitoba", "MB", "CA"),
    "636049": IssuingJurisdiction("636049", "Nevada", "NV", "US"),
    "636050": IssuingJurisdiction("636050", "Idaho", "ID", "US"),
    "636051": IssuingJurisdiction("636051", "Mississippi", "MS", "US"),
    "636052": IssuingJurisdiction("636052", "Rhode Island", "RI", "US"),
    "636053": IssuingJurisdiction("636053", "Tennessee", "TN", "US"),
    "636054": IssuingJurisdiction("636054", "Nebraska", "NE", "US"),
    "636055": IssuingJurisdiction("636055", "Georgia", "GA", "US"),
    "636056": IssuingJurisdiction("636056", "Coahuila", "CU", "MX"),
    "636057": IssuingJurisdiction("636057", "Hidalgo", "HL", "MX"),
    "636058": IssuingJurisdiction("636058", "Oklahoma", "OK", "US"),
    "636059": IssuingJurisdiction("636059", "Alaska", "AK", "US"),
    "636060": IssuingJurisdiction("636060", "Wyoming", "WY", "US"),
    "636061": IssuingJurisdiction("636061", "West Virginia", "WV", "US"),
    "636062": IssuingJurisdiction("636062", "Virgin Islands", "VI", "US"),
}


def issuing_jurisdiction_by_iin(iin: str | None) -> IssuingJurisdiction | None:
    """The jurisdiction for a 6-digit IIN, or None when the IIN is not in the AAMVA list."""
    return ISSUING_JURISDICTIONS.get((iin or "").strip())


_COUNTRY_BY_ABBR: dict[str, str] = {j.abbr: j.country for j in ISSUING_JURISDICTIONS.values() if j.abbr}


def country_of_us_or_canadian_jurisdiction(abbr: str | None) -> str | None:
    """US or CA for a US state/territory/DC or Canadian province/territory code (e.g. NY -> US, ON -> CA); else None.
    Used for the residential address country from DAJ. Mexican codes give None (the forms offer US and Canada only)."""
    country = _COUNTRY_BY_ABBR.get((abbr or "").strip().upper())
    return country if country in ("US", "CA") else None
