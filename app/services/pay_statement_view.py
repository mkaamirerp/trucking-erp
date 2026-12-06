"""Pay statement page in the approved Payroll design (docs/payroll/oo-settlement-statement-v1.html).

Presentation only: it reads the statement the pay-run service already calculated and changes no figure. Each
arrangement shows only what concerns that Person (a company employee sees no fuel, tolls or company expenses).
"""
from __future__ import annotations

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from html import escape

# The approved stylesheet, unchanged.
_CSS = """
body{margin:0;padding:24px;background:#0b1422;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
.tx{max-width:820px;margin:0 auto;background:#0f1b2d;border-radius:12px;padding:16px;color:#dbe4f0;font-size:12px}
.c{background:#16253b;border:0.5px solid #2a3d5a;border-radius:8px;padding:10px 12px;margin-bottom:10px}
.l{color:#8ea3bf;font-size:11px}.h{color:#8ea3bf;font-size:11px;margin:0 0 6px}
table{width:100%;border-collapse:collapse;table-layout:fixed}
td,th{padding:4px;border-bottom:0.5px solid #24364f;text-align:left;font-weight:400}
th{color:#8ea3bf;font-size:11px}.r{text-align:right}.neg{color:#f09595}.lk{color:#85b7eb}.cv{background:#2a2410}
.cur{font-size:11px;padding:1px 6px;border-radius:5px;background:#24364f;color:#b5d4f4}
button{background:transparent;color:#dbe4f0;border:0.5px solid #3b5272;font-size:12px;padding:5px 10px;border-radius:6px}
"""

_Q = Decimal("0.01")
_MINUS = "\u2212"
_DOT = " \u00b7 "


def _d(value) -> Decimal:
    return Decimal(str(value or 0))


def _m(value) -> str:
    return f"{_d(value).quantize(_Q, ROUND_HALF_UP):,.2f}"


def _neg(value) -> str:
    return f"{_MINUS}{_m(value)}"


def _day(value) -> str:
    if not value:
        return ""
    try:
        return (value if isinstance(value, date) else date.fromisoformat(str(value)[:10])).strftime("%b %-d")
    except ValueError:
        return ""


def _period(start: str, end: str) -> str:
    a, b = (x if isinstance(x, date) else date.fromisoformat(str(x)) for x in (start, end))
    if a == b:
        return a.strftime("%b %-d, %Y")
    return f"{a.strftime('%b %-d')} \u2013 {b.strftime('%b %-d, %Y')}"


def _payday(value) -> str:
    d = value if isinstance(value, date) else date.fromisoformat(str(value))
    return d.strftime("%a %b %-d, %Y")


def _range(days: list[str]) -> str:
    days = sorted({x for x in days if x})
    if not days:
        return ""
    return _day(days[0]) if days[0] == days[-1] else f"{_day(days[0])}\u2013{_day(days[-1])}"


def _agreement(terms: dict) -> str:
    kind = {"EMPLOYEE": "Employee", "DRIVER_INC": "Driver Inc.", "OWNER_OPERATOR": "Owner-operator"}.get(terms["worker_type"], "")
    method = terms["method"]
    if method == "HOURLY":
        what = "Hourly"
    elif method == "CPM":
        what = "Per mile, loaded and empty"
    elif method == "PERCENT_REVENUE":
        what = f"Company Commission {_commission_pct(terms)}%"
    else:
        what = ""
    return f"{kind}{_DOT}{what}"


def _commission_pct(terms: dict) -> str:
    pct = (Decimal(1) - _d(terms.get("percent_paid"))) * 100
    return f"{pct.normalize():f}"


def _td(text: str = "", cls: str = "", style: str = "") -> str:
    attrs = (f' class="{cls}"' if cls else "") + (f' style="{style}"' if style else "")
    return f"<td{attrs}>{text}</td>"


def _stops(loads: list[dict]) -> list[tuple[str, str, str]]:
    rows = []
    for load in loads:
        for sp in load["stops"]:
            place = " ".join(x for x in ((sp.get("city") or ""), (sp.get("state") or "")) if x)
            name = _DOT.join(x for x in ((sp.get("facility") or ""), place) if x)
            rows.append(((sp.get("type") or "")[:1].upper(), escape(name), _day(sp.get("date") or sp.get("appointment"))))
    return rows


def _trip_cards(statement: dict, commission: bool, show_miles: bool) -> str:
    out = []
    for trip in statement["records"]["trips"]:
        truck = f"Truck {escape(str(trip['truck_unit']))}" if trip.get("truck_unit") else ""
        if truck and trip.get("trailer_unit"):
            truck += f" / Trailer {escape(str(trip['trailer_unit']))}"
        # A commission statement has one card per Load, as in the approved design; the others one card per Trip.
        groups = [[x] for x in trip["loads_detail"]] if commission else [trip["loads_detail"]]
        for idx, loads in enumerate(groups):
            bits = []
            for ld in loads:
                bits.append(f"Load {escape(ld['load_number'])}")
                if ld.get("broker_ref") and statement["terms"]["worker_type"] != "EMPLOYEE":
                    bits.append(f"Broker # {escape(ld['broker_ref'])}")
            if truck:
                bits.append(truck)
            right = ""
            if commission and loads and loads[0].get("customer_rate") is not None:
                right = (f'<span class="cur">{escape(loads[0].get("currency") or "")}</span> '
                         f'<span style="font-weight:500;margin-left:6px">{_m(loads[0]["customer_rate"])}</span>')
            elif trip.get("hours") and not show_miles:
                right = f'<span style="font-weight:500">{_m(trip["hours"])} h</span>'
            if show_miles:
                cols = ('<th style="width:8%"></th><th style="width:48%">Stop</th><th style="width:18%">Date</th>'
                        '<th class="r" style="width:13%">Miles</th><th class="r" style="width:13%">Empty</th>')
            else:
                cols = '<th style="width:8%"></th><th style="width:72%">Stop</th><th style="width:20%">Date</th>'
            rows = []
            for kind, name, when in _stops(loads):
                rows.append(f"<tr>{_td(kind)}{_td(name)}{_td(when)}" + (_td('', 'r') * 2 if show_miles else "") + "</tr>")
            if show_miles and idx == 0:
                for mv in trip["miles_detail"]:
                    loaded = mv["movement"] == "loaded"
                    where = f"{escape(mv['origin'] or '')} \u2192 {escape(mv['destination'] or '')}"
                    rows.append(f"<tr>{_td('')}{_td(('Loaded' if loaded else 'Empty') + _DOT + where)}{_td('')}"
                                f"{_td(_m(mv['miles']) if loaded else '', 'r')}{_td('' if loaded else _m(mv['miles']), 'r')}</tr>")
            out.append(
                '<div class="c"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px">'
                f'<div><span class="lk" style="font-size:13px;font-weight:500">Trip {escape(trip["trip_number"])}</span>'
                f'<span style="color:#8ea3bf">{_DOT}{_DOT.join(bits)}</span></div><div>{right}</div></div>'
                f"<table><tr>{cols}</tr>{''.join(rows)}</table></div>")
    return "".join(out)


def _currencies(statement: dict, own: str | None) -> list[str]:
    seen: list[str] = []
    for line in statement["lines"]:
        if line["currency"] and line["currency"] not in seen:
            seen.append(line["currency"])
    for cv in statement["settlement"]["conversions"]:
        for c in (cv["from"], cv["to"]):
            if c not in seen:
                seen.append(c)
    if not seen and own:
        seen.append(own)
    return sorted(seen, key=lambda c: c != "USD")  # USD column first, as in the approved design


def _heads(first: str, currencies: list[str]) -> str:
    w = f"{50 // len(currencies)}%"
    return '<tr><th style="width:50%">' + first + "</th>" + "".join(f'<th class="r" style="width:{w}">{c}</th>' for c in currencies) + "</tr>"


def _earnings_commission(statement: dict, currencies: list[str]) -> tuple[str, dict]:
    gross = {c: Decimal(0) for c in currencies}
    net = {c: Decimal(0) for c in currencies}
    for line in statement["lines"]:
        if line["kind"] == "earning":
            gross[line["currency"]] += _d(line["quantity"])
            net[line["currency"]] += _d(line["amount"])

    def row(label, value, cls="", bold=False):
        w = ' style="font-weight:500"' if bold else ""
        return f"<tr><td{w}>{label}</td>" + "".join(
            f'<td class="r {cls}"{w}>{value(c) if gross[c] else ""}</td>' for c in currencies) + "</tr>"

    html = ('<div class="h">2 \u00b7 Gross, commission and net</div><div class="c"><table>' + _heads("", currencies)
            + row("Gross", lambda c: _m(gross[c]))
            + row(f"Company commission {_commission_pct(statement['terms'])}%", lambda c: _neg(gross[c] - net[c]), "neg")
            + row("Net", lambda c: _m(net[c]), bold=True) + "</table></div>")
    return html, net


def _earnings_simple(statement: dict, currency: str) -> tuple[str, dict]:
    rows, total = [], Decimal(0)
    for line in statement["lines"]:
        if line["kind"] != "earning":
            continue
        desc = line["description"]
        hours = re.search(r"(\d{4}-\d{2}-\d{2}) (\d\d:\d\d) to (\d\d:\d\d)", desc)
        if hours:
            item, detail, unit = "Hours worked", f"{_day(hours.group(1))}{_DOT}{hours.group(2)}\u2013{hours.group(3)}", "h"
        else:
            trip = re.match(r"(\S+)", desc)
            load = re.search(r"Load (\S+)", desc)
            item = "Empty miles" if " empty miles" in desc else "Loaded miles"
            detail = f"Trip {escape(trip.group(1))}" + (f"{_DOT}Load {escape(load.group(1))}" if load else "")
            unit = "mi"
        qty = f"{_m(line['quantity'])} {unit}"
        rows.append(f"<tr>{_td(item)}{_td(detail, 'lk')}{_td(qty, 'r')}{_td(_m(line['rate']), 'r')}{_td(_m(line['amount']), 'r')}</tr>")
        total += _d(line["amount"])
    rows.append('<tr><td colspan="4" style="font-weight:500">Total earnings</td>'
                f'<td class="r" style="font-weight:500">{_m(total)}</td></tr>')
    html = ('<div class="h">2 \u00b7 Earnings</div><div class="c"><table>'
            '<tr><th style="width:20%">Item</th><th style="width:34%">Source</th><th class="r" style="width:16%">Quantity</th>'
            f'<th class="r" style="width:14%">Rate</th><th class="r" style="width:16%">{currency}</th></tr>' + "".join(rows)
            + "</table></div>")
    return html, {currency: total}


_SOURCE = {"fuel_transaction": ("Fuel", "Fuel card"), "toll_transaction": ("Tolls", "Tolls"), "agreement": ("", "Agreement"),
           "escrow": ("Escrow", "Agreement"), "carry_forward": ("Carried forward", "Earlier statement")}


def _deductions(statement: dict, currencies: list[str], number: int) -> tuple[str, dict]:
    """Charges by item and currency; a balance covered from the other currency is shown as in the approved design."""
    groups: dict[tuple, dict] = {}
    for line in statement["lines"]:
        if line["kind"] != "deduction":
            continue
        module = line["source_module"]
        item = _SOURCE[module][0] or next((x for x in ("ELD", "Parking", "Insurance") if line["description"].startswith(x)), "Agreement")
        g = groups.setdefault((module, item, line["currency"]), {"amount": Decimal(0), "n": 0, "days": []})
        g["amount"] += _d(line["amount"])
        g["n"] += 1
        g["days"] += re.findall(r"\d{4}-\d{2}-\d{2}", line["description"])[:1]
    entries = []
    for (module, item, cur), g in groups.items():
        src = _SOURCE[module][1]
        if module in ("fuel_transaction", "toll_transaction"):
            src += f"{_DOT}{g['n']} txn{'s' if g['n'] != 1 else ''}" + (f"{_DOT}{_range(g['days'])}" if g["days"] else "")
        elif module == "agreement":
            src += f"{_DOT}monthly"
        entries.append({"item": item, "src": src, "cur": cur, "full": g["amount"], "shown": g["amount"]})
    totals = {c: Decimal(0) for c in currencies}
    covers = []
    # A balance covered from the other currency reduces that currency's last charges, as in the approved design.
    for cv in statement["settlement"]["conversions"]:
        left, label = _d(cv["to_amount"]), None
        for e in reversed([x for x in entries if x["cur"] == cv["to"]]):
            take = min(e["shown"], left)
            if take > 0:
                e["shown"] -= take
                left -= take
                label = label or e["item"]
        covers.append((label or "Charges", cv))
    rows = []
    for e in entries:
        item = e["item"] if e["shown"] == e["full"] else f"{e['item']}{_DOT}{e['cur']} {_m(e['full'])}"
        cells = "".join(_td(_neg(e["shown"]) if e["shown"] else "", "r neg") if c == e["cur"] else _td("") for c in currencies)
        rows.append(f"<tr>{_td(item)}{_td(escape(e['src']), 'lk')}{cells}</tr>")
        totals[e["cur"]] += e["shown"]
    for label, cv in covers:
        cells = "".join(_td(_neg(cv["from_amount"]), "r neg") if c == cv["from"] else _td("") for c in currencies)
        totals[cv["from"]] += _d(cv["from_amount"])
        rows.append(f'<tr class="cv"><td colspan="2"><span style="color:#fac775">{label} balance from {cv["from"]}</span>'
                    f'{_DOT}{cv["to"]} {_m(cv["to_amount"])} = {cv["from"]} {_m(cv["from_amount"])}</td>{cells}</tr>')
    rows.append('<tr><td colspan="2" style="font-weight:500">Total deductions</td>' + "".join(
        f'<td class="r neg" style="font-weight:500">{_neg(totals[c])}</td>' for c in currencies) + "</tr>")
    w = 40 // len(currencies)
    head = "".join(f'<th class="r" style="width:{w}%">{c}</th>' for c in currencies)
    html = (f'<div class="h">{number} \u00b7 Deductions</div><div class="c"><table><tr><th style="width:22%">Item</th>'
            f'<th style="width:{78 - w * len(currencies)}%">Source</th>{head}</tr>' + "".join(rows) + "</table></div>")
    return html, totals


def _payout(statement: dict, currencies: list[str], net: dict, ded: dict, number: int, has_deductions: bool) -> str:
    paid = statement["settlement"]["payout"]
    rows = ['<tr><td>' + ("Net" if has_deductions else "Earnings") + "</td>"
            + "".join(f'<td class="r">{_m(net.get(c, 0))}</td>' for c in currencies) + "</tr>"]
    if has_deductions:
        rows.append("<tr><td>Deductions</td>" + "".join(f'<td class="r neg">{_neg(ded.get(c, 0))}</td>' for c in currencies) + "</tr>")
    cells = ""
    for c in currencies:
        amount = _d(paid.get(c, 0))
        colour = "#97c459" if amount > 0 else "#8ea3bf"
        cells += f'<td class="r" style="font-weight:500;color:{colour};font-size:15px">{_m(amount)}</td>'
    rows.append(f'<tr><td style="font-weight:500">Payout</td>{cells}</tr>')
    for cur, amount in statement["settlement"]["shortfall"].items():
        rows.append(f'<tr><td colspan="{1 + len(currencies)}" class="neg">{cur} {_m(amount)} not covered; carried to the next statement</td></tr>')
    return f'<div class="h">{number} \u00b7 Payout</div><div class="c"><table>{_heads("", currencies)}{"".join(rows)}</table></div>'


_GENERIC = ("Rates are not recorded as owner-confirmed", "Employee source deductions")


def render_statement_html(statement: dict, run: dict) -> str:
    terms = statement["terms"]
    wt = terms["worker_type"]
    commission = terms["method"] == "PERCENT_REVENUE"
    miles_shown = commission or any(t["miles_detail"] for t in statement["records"]["trips"])
    dual = commission or wt == "OWNER_OPERATOR"
    currencies = _currencies(statement, terms.get("currency")) if dual else [terms.get("currency") or "CAD"]
    has_charges = wt != "EMPLOYEE" and any(x["kind"] == "deduction" for x in statement["lines"])  # employees carry none

    parts = [
        '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px"><div>'
        f'<span style="font-size:15px;font-weight:500">Pay statement ST-{statement["id"]:04d}</span>'
        '<span style="margin-left:8px;background:#633806;color:#fac775;font-size:11px;padding:2px 8px;border-radius:6px">Draft</span>'
        "</div>"
        '<div style="display:flex;gap:6px"><button onclick="window.print()">PDF</button>'
        '<button disabled title="Approval is not built yet" style="background:#378add;border-color:#378add;color:#fff;opacity:.5">Approve</button></div></div>'
        '<div class="c" style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px">'
        f'<div><div class="l">Pay to</div>{escape(statement["name"])}</div>'
        f'<div><div class="l">Agreement</div>{escape(_agreement(terms))}</div>'
        f'<div><div class="l">Period</div>{_period(run["period_start"], run["period_end"])}</div>'
        + f'<div><div class="l">Payday</div>{_payday(terms["payday"]) if terms.get("payday") else "Not scheduled yet"}</div></div>',
        '<div class="h">1 \u00b7 Trips</div>' + _trip_cards(statement, commission, miles_shown),
    ]
    html, net = _earnings_commission(statement, currencies) if commission else _earnings_simple(statement, currencies[0])
    parts.append(html)
    number, ded = 3, {}
    if has_charges:
        html, ded = _deductions(statement, currencies, number)
        parts.append(html)
        number += 1
    parts.append(_payout(statement, currencies, net, ded, number, has_charges))

    notes = [b for b in statement["blockers"] if not b.startswith(_GENERIC)]
    if wt == "OWNER_OPERATOR":
        notes.append("Payment is on hold until the company's receipt of the customer's payment is recorded.")
    taxes = "Payroll taxes, CPP/EI and vacation pay are not part of this draft. " if wt == "EMPLOYEE" else ""
    parts.append('<div style="color:#8ea3bf;font-size:11px">' + taxes + "".join(escape(n) + " " for n in notes) + "Read-only. Fix at the source; a draft picks up the change. "
                 "Once approved, the statement is locked and later fixes go on the next statement.</div>")
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Pay statement '
            f'ST-{statement["id"]:04d}</title><style>{_CSS}</style></head><body><div class="tx">' + "".join(parts) + "</div></body></html>")
