"""NY Tolls by Mail toll bill (digital PDF). Embedded text only; a scanned image is refused.

Rows are the "Toll Activity Detail" lines, including the admin surcharge (no plate: it names none).
The only control the bill prints for them is "Total Tolls"; there is no trip-count control.
Late fees and past-due totals are bill-level figures, kept in metadata, never rows.
Currency is USD only when the coupon prints "US$". Does not post TollTransaction rows.
"""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal
from typing import Any, Final

from app.document_platform.capabilities.pdf.text_extract import extract_text_and_pages_from_pdf_bytes
from app.models.toll import PDF_PROFILE_NY_TOLLS_BY_MAIL
from app.services.toll_wvpa_pdf import TollPdfIntakeError, TollPdfParseResult, TollPdfReviewParsedRow

PARSER_NAME: Final[str] = "ny_tolls_by_mail_pdf"
PARSER_VERSION: Final[str] = "1"

_TXN = re.compile(r"^\d{5}[\d?]{6}$")
_PLATE = re.compile(r"^([A-Z]{2}) ([A-Z0-9]{2,10})$")
_DATE = re.compile(r"^\d{2}/\d{2}/\d{2}$")
_TIME = re.compile(r"^\d{2}:\d{2}$")
_MONEY = re.compile(r"^\$[\d,]+\.\d{2}$")
_CLASS = re.compile(r"^\d[A-Z]$")


def is_ny_tolls_by_mail(body: bytes) -> bool:
    text, _, _ = extract_text_and_pages_from_pdf_bytes(body)
    lowered = text.lower()
    return "tolls by mail" in lowered and "toll activity detail" in lowered


def _date(value: str):
    return datetime.strptime(value, "%m/%d/%y").date()


def _money(value: str) -> Decimal:
    return Decimal(value.replace("$", "").replace(",", ""))


def parse_ny_tolls_by_mail_pdf(body: bytes) -> TollPdfParseResult:
    full_text, pages, warnings = extract_text_and_pages_from_pdf_bytes(body)
    lines = [(number, line.strip()) for number, page in enumerate(pages or [full_text], start=1)
             for line in (page or "").splitlines() if line.strip()]
    text = "\n".join(line for _, line in lines)

    def header(label: str) -> str | None:
        found = re.search(rf"{label}:?\s*\n?\s*([^\n]+)", text)
        return found.group(1).strip() if found else None

    def after(label: str) -> str | None:
        found = re.search(rf"^{re.escape(label)}\n(\$[\d,]+\.\d{{2}})$", text, re.MULTILINE)
        return found.group(1) if found else None

    rows: list[TollPdfReviewParsedRow] = []

    def add(page: int, *, day: str, time: str | None, agency: str, entry: str | None, exit_: str,
            plate: str | None, charge: str, raw: dict[str, Any]) -> None:
        rows.append(TollPdfReviewParsedRow(
            source_row_order=len(rows) + 1, source_page_number=page, post_date=None, entry_date=_date(day),
            entry_time=time, exit_date=None, exit_time=None, agency_raw=agency, entry_location=entry,
            entry_lane=None, exit_location=exit_, exit_lane=None, transponder_number=None, plate_number=plate,
            trip_charge=_money(charge), trip_charge_raw=charge, source_group_transponder=None,
            source_group_plate=None, provider_raw=raw))

    values = [line for _, line in lines]
    index = 0
    while index < len(values):
        page = lines[index][0]
        value = values[index]
        if _TXN.match(value) and index + 1 < len(values) and _PLATE.match(values[index + 1]):
            end = index + 2
            while end < min(index + 10, len(values)) and not _MONEY.match(values[end]):
                end += 1
            part = values[index + 2:end]  # agency, [entry], exit, class, date, time
            if (end >= len(values) or not _MONEY.match(values[end]) or len(part) not in (5, 6)
                    or not (_CLASS.match(part[-3]) and _DATE.match(part[-2]) and _TIME.match(part[-1]))):
                raise TollPdfIntakeError("TOLL_PDF_ROW_UNREADABLE", f"Toll line {value} could not be read")
            state, plate = _PLATE.match(values[index + 1]).groups()
            add(page, day=part[-2], time=part[-1], agency=part[0], entry=part[1] if len(part) == 6 else None,
                exit_=part[-4], plate=plate, charge=values[end],
                raw={"lane_txn_id": value, "plate_state": state, "vehicle_class": part[-3],
                     "license_plate_raw": values[index + 1]})
            index = end + 1
            continue
        if (value == "Toll Admin. Surcharge" and index + 2 < len(values) and _DATE.match(values[index + 1])
                and _MONEY.match(values[index + 2])):
            add(page, day=values[index + 1], time=None, agency=values[index - 1], entry=None, exit_=value,
                plate=None, charge=values[index + 2], raw={"line_type": value})
            index += 3
            continue
        index += 1
    if not rows:
        raise TollPdfIntakeError("TOLL_PDF_NO_DATA_ROWS", "Tolls by Mail bill has no readable toll lines")

    declared = after("Total Tolls")
    source_total = _money(declared) if declared else None
    parsed_total = sum((row.trip_charge for row in rows), Decimal("0.00"))
    total_ok = source_total is not None and source_total == parsed_total
    bill_date = header("BILL DATE")
    currency_raw = "US$" if "US$" in text else None
    days = [row.entry_date for row in rows if row.plate_number]
    return TollPdfParseResult(
        profile_code=PDF_PROFILE_NY_TOLLS_BY_MAIL, parser_name=PARSER_NAME, parser_version=PARSER_VERSION,
        encoding_warnings=tuple(warnings), source_page_count=len(pages),
        statement_date=_date(bill_date) if bill_date and _DATE.match(bill_date) else None,
        account_number=header("ACCOUNT No"), period_start=min(days, default=None),
        period_end=max(days, default=None), start_balance=None, end_balance=None, total_payment_amount=None,
        total_payment_count=None, source_total_trip_count=None, source_total_trip_charge=source_total,
        rows=tuple(rows), parsed_trip_count=len(rows), parsed_total_trip_charge=parsed_total,
        trip_count_matches=True, trip_total_matches=total_ok, reconciliation_ok=total_ok,
        source_metadata={
            "statement_issuer": "NY_TOLLS_BY_MAIL",
            "toll_bill_number": header("TOLL BILL No"),
            "currency_raw": currency_raw,
            "currency": "USD" if currency_raw else None,
            "late_or_other_fees": after("Late/Other Fees"),
            "total_past_due_amount": after("Total Past Due Amount"),
            "extraction_warnings": list(warnings),
        },
        byte_size=len(body),
    )
