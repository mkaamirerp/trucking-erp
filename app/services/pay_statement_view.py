"""Pay statement pages, copied from the approved mockups (docs/payroll/pay-statements-v1.html, owner 2026-12-06).

A = owner-operator, B = company driver, C = Driver Inc./LLC. The HTML structure and the `.tx` stylesheet are the mockup's,
unchanged. Only sample values are replaced by the figures the pay-run service calculated. Nothing here changes a figure.
"""
from __future__ import annotations

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from html import escape

# The mockup's stylesheet, unchanged.
_CSS = """
body{margin:0;padding:24px;background:#0b1422;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#dbe4f0}
.wrap{max-width:860px;margin:0 auto}
.tx{background:#0f1b2d;border-radius:12px;padding:16px;color:#dbe4f0;font-size:12px;margin-bottom:36px}
.tx .c{background:#16253b;border:0.5px solid #2a3d5a;border-radius:8px;padding:10px 12px;margin-bottom:10px}
.tx .l{color:#8ea3bf;font-size:11px}.tx .h{color:#8ea3bf;font-size:11px;margin:0 0 6px}
.tx table{width:100%;border-collapse:collapse;table-layout:fixed}
.tx td,.tx th{padding:4px;border-bottom:0.5px solid #24364f;text-align:left;font-weight:400}
.tx th{color:#8ea3bf;font-size:11px}.tx .r{text-align:right}.tx .neg{color:#f09595}.tx .lk{color:#85b7eb}.tx .cv{background:#2a2410}
.tx .cur{font-size:11px;padding:1px 6px;border-radius:5px;background:#24364f;color:#b5d4f4}
.tx .draft{margin-left:8px;background:#633806;color:#fac775;font-size:11px;padding:2px 8px;border-radius:6px}
.tx .top{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}
.tx .ttl{font-size:15px;font-weight:500}
.tx .hdr{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}
.tx .trip{display:flex;justify-content:space-between;align-items:center;margin-bottom:4px}
.tx .tn{font-size:13px;font-weight:500;color:#85b7eb}.tx .tm{color:#8ea3bf}
.tx button{background:transparent;color:#dbe4f0;border:0.5px solid #3b5272;font-size:12px;padding:5px 10px;border-radius:6px}
.tx button.pri{background:#378add;border-color:#378add;color:#fff}
.tx .b{font-weight:500}.tx .pay{font-weight:500;color:#97c459;font-size:15px}.tx .zero{font-weight:500;color:#8ea3bf;font-size:15px}
.tx .foot{color:#8ea3bf;font-size:11px}
"""

_Q = Decimal("0.01")
_MINUS = "−"
_DOT = " · "
_DASH = "–"
_FOOT = ("Read-only. Fix at the source; a draft picks up the change. Once approved, the statement is locked "
         "and later fixes go on the next statement.")
_STOP_HEAD = ('<tr><th style="width:8%"></th><th style="width:48%">Stop</th><th style="width:18%">Date</th>'
              '<th class="r" style="width:13%">Miles</th><th class="r" style="width:13%">Empty</th></tr>')


def _d(value) -> Decimal:
    return Decimal(str(value if value is not None else 0))


def _m(value) -> str:
    return f"{_d(value).quantize(_Q, ROUND_HALF_UP):,.2f}"


def _neg(value) -> str:
    return _m(value) if not _d(value) else f"{_MINUS}{_m(value)}"


def _as_date(value) -> date | None:
    if not value:
        return None
    return value if isinstance(value, date) else date.fromisoformat(str(value)[:10])


def _day(value) -> str:
    d = _as_date(value)
    return d.strftime("%b %-d") if d else ""


def _period(start, end) -> str:
    a, b = _as_date(start), _as_date(end)
    if a == b:
        return a.strftime("%b %-d, %Y")
    return f"{a.strftime('%b %-d')} {_DASH} {b.strftime('%b %-d, %Y')}"


def _range(days: list[str]) -> str:
    days = sorted({x for x in days if x})
    if not days:
        return ""
    return _day(days[0]) if days[0] == days[-1] else f"{_day(days[0])}{_DASH}{_day(days[-1])}"


def _td(text: str = "", cls: str = "", style: str = "") -> str:
    attrs = (f' class="{cls}"' if cls else "") + (f' style="{style}"' if style else "")
    return f"<td{attrs}>{text}</td>"


def _kind(terms: dict) -> str:
    """Which approved mockup applies: A owner-operator, B company driver, C Driver Inc./LLC."""
    return {"OWNER_OPERATOR": "A", "EMPLOYEE": "B", "DRIVER_INC": "C"}[terms["worker_type"]]


def _commission_pct(terms: dict) -> str:
    return f"{((Decimal(1) - _d(terms.get('percent_paid'))) * 100).normalize():f}"


def _agreement(terms: dict) -> str:
    who = {"A": "Owner-operator", "B": "Company driver", "C": "Driver Inc./LLC"}[_kind(terms)]
    if terms["method"] == "HOURLY":
        what = f"${_m(terms.get('hourly_rate'))} per hour"
    elif terms["method"] == "CPM":
        what = f"${_m(terms.get('cpm_loaded'))} loaded / ${_m(terms.get('cpm_empty'))} empty per mile"
    elif terms["method"] == "PERCENT_REVENUE":
        what = f"Company Commission {_commission_pct(terms)}%"
    else:
        what = ""
    return f"{who}{_DOT}{what}"


def _pay_to(statement: dict) -> str:
    terms = statement["terms"]
    name = (terms.get("corporation") if _kind(terms) == "C" else None) or statement["name"]
    number = statement.get("employee_number")
    prefix = "E" if _kind(terms) == "B" else "O"
    return escape(name) + (f"{_DOT}{prefix}{number}" if number else "")


def _payday(value) -> str:
    d = _as_date(value)
    return d.strftime("%a %b %-d, %Y") if d else "Not scheduled yet"


# ---- 1 · Trips ---------------------------------------------------------------------------------------------------

def _trip_cards(statement: dict, kind: str, hourly: bool) -> str:
    commission = statement["terms"]["method"] == "PERCENT_REVENUE"
    out = []
    for trip in statement["records"]["trips"]:
        truck = f"Truck {escape(str(trip['truck_unit']))}" if trip.get("truck_unit") else ""
        if truck and trip.get("trailer_unit"):
            truck += f" / Trailer {escape(str(trip['trailer_unit']))}"
        # Owner-operator on commission: one card per Load (as mockup A); everyone else: one card per Trip.
        groups = [[x] for x in trip["loads_detail"]] if kind == "A" else [trip["loads_detail"]]
        empty_total = sum((_d(m["miles"]) for m in trip["miles_detail"] if m["movement"] != "loaded"), Decimal(0))
        loaded_total = sum((_d(m["miles"]) for m in trip["miles_detail"] if m["movement"] == "loaded"), Decimal(0))
        for idx, loads in enumerate(groups):
            bits = []
            for ld in loads:
                bits.append(f"Load {escape(ld['load_number'])}")
                if kind == "A" and ld.get("broker_ref"):
                    bits.append(f"Broker # {escape(ld['broker_ref'])}")
            if truck:
                bits.append(truck)
            if kind == "A" and loads and loads[0].get("customer_rate") is not None:
                right = (f'<div><span class="cur">{escape(loads[0].get("currency") or "")}</span> '
                         f'<span class="b" style="margin-left:6px">{_m(loads[0]["customer_rate"])}</span></div>')
            elif hourly:
                right = f'<div class="b">{_m(trip["hours"])} h</div>'
            else:
                right = f'<div class="b">{_m(loaded_total)} mi{_DOT}{_m(empty_total)} empty</div>'
            stops = [(ld, sp) for ld in loads for sp in ld["stops"]]
            rows = []
            first_pickup_seen = False
            for pos, (ld, sp) in enumerate(stops):
                is_pickup = (sp.get("type") or "").upper().startswith("P")
                last_of_load = pos == max(i for i, (l2, _s) in enumerate(stops) if l2 is ld)
                loaded = Decimal(0)
                if last_of_load and not is_pickup:
                    loaded = sum((_d(m["miles"]) for m in trip["miles_detail"]
                                  if m["movement"] == "loaded" and m["load_id"] == ld["id"]), Decimal(0))
                empty = Decimal(0)
                if is_pickup and not first_pickup_seen and idx == 0:
                    empty = empty_total  # deadhead to the first pickup
                first_pickup_seen = first_pickup_seen or is_pickup
                place = " ".join(x for x in ((sp.get("city") or ""), (sp.get("state") or "")) if x)
                name = _DOT.join(x for x in ((sp.get("facility") or ""), place) if x)
                cells = "" if hourly else _td(_m(loaded), "r") + _td(_m(empty), "r")
                rows.append(f"<tr>{_td((sp.get('type') or '')[:1].upper())}{_td(escape(name))}"
                            f"{_td(_day(sp.get('date') or sp.get('appointment')))}{cells}</tr>")
            head = ('<tr><th style="width:8%"></th><th style="width:72%">Stop</th><th style="width:20%">Date</th></tr>'
                    if hourly else _STOP_HEAD)
            out.append(
                f'<div class="c"><div class="trip"><div><span class="tn">Trip {escape(trip["trip_number"])}</span>'
                f'<span class="tm">{_DOT}{_DOT.join(bits)}</span></div>{right}</div>'
                f"<table>{head}{''.join(rows)}</table></div>")
    return "".join(out)


# ---- 2 · Gross ---------------------------------------------------------------------------------------------------

def _currencies(statement: dict) -> list[str]:
    seen: list[str] = []
    for line in statement["lines"]:
        if line["currency"] and line["currency"] not in seen:
            seen.append(line["currency"])
    for cv in statement["settlement"]["conversions"]:
        for c in (cv["from"], cv["to"]):
            if c not in seen:
                seen.append(c)
    return sorted(seen or [statement["terms"].get("currency") or "CAD"], key=lambda c: c != "USD")  # USD first, as in A


def _heads(currencies: list[str]) -> str:
    w = f"{50 // len(currencies)}%"
    return '<tr><th style="width:50%"></th>' + "".join(f'<th class="r" style="width:{w}">{c}</th>' for c in currencies) + "</tr>"


def _gross_commission(statement: dict, currencies: list[str]) -> tuple[str, dict]:
    gross = {c: Decimal(0) for c in currencies}
    net = {c: Decimal(0) for c in currencies}
    for line in statement["lines"]:
        if line["kind"] == "earning":
            gross[line["currency"]] += _d(line["quantity"])
            net[line["currency"]] += _d(line["amount"])

    def row(label, value, cls="", bold=False):
        first = ' class="b"' if bold else ""
        cell = ("r" + (f" {cls}" if cls else "") + (" b" if bold else ""))
        return f"<tr><td{first}>{label}</td>" + "".join(
            f'<td class="{cell}">{value(c) if gross[c] else ""}</td>' for c in currencies) + "</tr>"

    html = ('<div class="h">2 · Gross, commission and net</div><div class="c"><table>' + _heads(currencies)
            + row("Gross", lambda c: _m(gross[c]))
            + row(f"Company commission {_commission_pct(statement['terms'])}%", lambda c: _neg(gross[c] - net[c]), "neg")
            + row("Net", lambda c: _m(net[c]), bold=True) + "</table></div>")
    return html, net


def _gross_table(statement: dict, hourly: bool) -> tuple[str, Decimal]:
    loaded = empty = hours = total = Decimal(0)
    rate_loaded = rate_empty = None
    for line in statement["lines"]:
        if line["kind"] != "earning":
            continue
        total += _d(line["amount"])
        if line["description"].startswith("Hours"):
            hours += _d(line["quantity"])
            rate_loaded = line["rate"]
        elif " empty miles" in line["description"]:
            empty += _d(line["quantity"])
            rate_empty = line["rate"]
        else:
            loaded += _d(line["quantity"])
            rate_loaded = line["rate"]
    if hourly:
        head, rows = "Hours", [("Hours worked", hours, rate_loaded, True)]
    else:
        head, rows = "Miles", [("Loaded miles", loaded, rate_loaded, True), ("Empty miles", empty, rate_empty, bool(empty))]
    body = "".join(f'<tr><td>{label}</td><td class="r">{_m(q)}</td><td class="r">{_m(r)}</td><td class="r">{_m(_d(q) * _d(r))}</td></tr>'
                   for label, q, r, show in rows if show)
    html = ('<div class="h">2 · Gross</div><div class="c"><table>'
            f'<tr><th style="width:40%"></th><th class="r" style="width:20%">{head}</th><th class="r" style="width:20%">Rate</th>'
            '<th class="r" style="width:20%">Amount</th></tr>' + body
            + f'<tr><td colspan="3" class="b">Gross</td><td class="r b">{_m(total)}</td></tr></table></div>')
    return html, total


# ---- 3 · Deductions ----------------------------------------------------------------------------------------------

_SOURCE = {"fuel_transaction": ("Fuel", "Fuel card"), "toll_transaction": ("Tolls", "Tolls"), "agreement": ("", "Agreement"),
           "escrow": ("Escrow", "Agreement"), "carry_forward": ("Carried forward", "Earlier statement"),
           "charge": ("", "Payroll charge")}


def _charge_name(line: dict) -> str:
    """A Payroll charge is listed under its own type name ("Lost phone: ...")."""
    return escape(line["description"].split(":", 1)[0])


def _deductions_owner(statement: dict, currencies: list[str]) -> tuple[str, dict]:
    """Mockup A: charges by item and currency; a balance covered from the other currency sits on its own line."""
    groups: dict[tuple, dict] = {}
    for line in statement["lines"]:
        if line["kind"] != "deduction":
            continue
        module = line["source_module"]
        item = _charge_name(line) if module == "charge" else _SOURCE[module][0] or next((x for x in ("ELD", "Parking", "Insurance") if line["description"].startswith(x)), "Agreement")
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
    covers = []
    for cv in statement["settlement"]["conversions"]:  # the covered part comes off that currency's last charges
        left, label = _d(cv["to_amount"]), None
        for e in reversed([x for x in entries if x["cur"] == cv["to"]]):
            take = min(e["shown"], left)
            if take > 0:
                e["shown"] -= take
                left -= take
                label = label or e["item"]
        covers.append((label or "Charges", cv))
    totals = {c: Decimal(0) for c in currencies}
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
    if not rows:
        return '<div class="h">3 · Deductions</div><div class="c" style="color:#8ea3bf">None</div>', totals
    rows.append('<tr><td colspan="2" class="b">Total deductions</td>' + "".join(
        f'<td class="r neg b">{_neg(totals[c])}</td>' for c in currencies) + "</tr>")
    w = 40 // len(currencies)
    head = "".join(f'<th class="r" style="width:{w}%">{c}</th>' for c in currencies)
    html = ('<div class="h">3 · Deductions</div><div class="c"><table><tr><th style="width:22%">Item</th>'
            f'<th style="width:{78 - w * len(currencies)}%">Source</th>{head}</tr>' + "".join(rows) + "</table></div>")
    return html, totals


def _deductions_company_driver(statement: dict, *, tax_row: bool = True) -> tuple[str, Decimal]:
    """Mockup B: Item / Source / Amount. Payroll tax tables are not built, so no tax figure is invented."""
    rows, total = [], Decimal(0)
    for line in statement["lines"]:
        if line["kind"] == "deduction":
            item, src = _SOURCE.get(line["source_module"], ("Deduction", "Agreement"))
            if line["source_module"] == "charge":
                item = _charge_name(line)
            rows.append(f'<tr>{_td(item or "Agreement")}{_td(src, "lk")}{_td(_neg(line["amount"]), "r neg")}</tr>')
            total += _d(line["amount"])
    if tax_row:
        rows.append(f'<tr>{_td("CPP, EI and income tax")}{_td("Payroll · tax tables not built yet", "lk")}{_td(_DASH, "r")}</tr>')
    rows.append(f'<tr><td colspan="2" class="b">Total deductions</td><td class="r neg b">{_neg(total) if total else _DASH}</td></tr>')
    return ('<div class="h">3 · Deductions</div><div class="c"><table><tr><th style="width:35%">Item</th>'
            '<th style="width:45%">Source</th><th class="r" style="width:20%">Amount</th></tr>' + "".join(rows)
            + "</table></div>"), total


# ---- 4 · Payout --------------------------------------------------------------------------------------------------

def _payout_owner(statement: dict, currencies: list[str], net: dict, ded: dict) -> str:
    paid = statement["settlement"]["payout"]
    cells = ""
    for c in currencies:
        amount = _d(paid.get(c, 0))
        cells += f'<td class="r {"pay" if amount > 0 else "zero"}">{_m(amount)}</td>'
    rows = ("<tr><td>Net</td>" + "".join(f'<td class="r">{_m(net.get(c, 0))}</td>' for c in currencies) + "</tr>"
            "<tr><td>Deductions</td>" + "".join(f'<td class="r neg">{_neg(ded.get(c, 0))}</td>' for c in currencies) + "</tr>"
            f'<tr><td class="b">Payout</td>{cells}</tr>')
    for cur, amount in statement["settlement"]["shortfall"].items():
        rows += f'<tr><td colspan="{1 + len(currencies)}" class="neg">{cur} {_m(amount)} not covered; carried to the next statement</td></tr>'
    return f'<div class="h">4 · Payout</div><div class="c"><table>{_heads(currencies)}{rows}</table></div>'


def _payout_single(label: str, gross: Decimal, deductions: Decimal | None) -> str:
    rows = f'<tr><td style="width:80%">Gross</td><td class="r">{_m(gross)}</td></tr>'
    if deductions is not None:
        rows += f'<tr><td>Deductions</td><td class="r neg">{_neg(deductions) if deductions else _DASH}</td></tr>'
    payout = gross - (deductions or Decimal(0))
    rows += f'<tr><td class="b">{label}</td><td class="r pay">{_m(payout)}</td></tr>'
    return f'<div class="h">4 · Payout</div><div class="c"><table>{rows}</table></div>'


# ---- pages -------------------------------------------------------------------------------------------------------

def _page(title: str, body: str) -> str:
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{escape(title)}</title>'
            f'<style>{_CSS}</style></head><body><div class="wrap">{body}</div></body></html>')


def render_statement_html(statement: dict, run: dict) -> str:
    terms = statement["terms"]
    kind = _kind(terms)
    hourly = terms["method"] == "HOURLY"
    commission = terms["method"] == "PERCENT_REVENUE"
    number = f"ST-{statement['id']:04d}"

    parts = [
        f'<div class="top"><div><span class="ttl">Pay statement {number}</span><span class="draft">Draft</span></div>'
        '<div style="display:flex;gap:6px"><button onclick="window.print()">PDF</button><button class="pri">Approve</button></div></div>',
        '<div class="c hdr">'
        f'<div><div class="l">Pay to</div>{_pay_to(statement)}</div>'
        f'<div><div class="l">Agreement</div>{escape(_agreement(terms))}</div>'
        f'<div><div class="l">Period</div>{_period(run["period_start"], run["period_end"])}</div>'
        f'<div><div class="l">Payday</div>{_payday(terms.get("payday"))}</div></div>',
        '<div class="h">1 · Trips</div>' + _trip_cards(statement, kind, hourly),
    ]
    if kind == "A":
        currencies = _currencies(statement)
        if commission:
            html, net = _gross_commission(statement, currencies)
        else:
            html, gross = _gross_table(statement, hourly=False)
            net = {terms.get("currency") or currencies[0]: gross}
        parts.append(html)
        html, ded = _deductions_owner(statement, currencies)
        parts += [html, _payout_owner(statement, currencies, net, ded)]
    elif kind == "B":
        html, gross = _gross_table(statement, hourly)
        parts.append(html)
        html, ded = _deductions_company_driver(statement)
        parts += [html, _payout_single("Payout", gross, ded)]
    else:
        html, gross = _gross_table(statement, hourly=False)
        corporation = escape(terms.get("corporation") or statement["name"])
        parts.append(html)
        ded = None
        if any(x["kind"] == "deduction" for x in statement["lines"]):  # only a charge Payroll added; the agreement has none
            html, ded = _deductions_company_driver(statement, tax_row=False)
        else:
            html = ('<div class="h">3 · Deductions</div><div class="c" style="color:#8ea3bf">'
                    "None · Driver Inc./LLC agreement has no deductions</div>")
        parts += [html, _payout_single(f"Payout to {corporation}", gross, ded)]
    parts.append(f'<div class="foot">{_FOOT}</div>')
    return _page(f"Pay statement {number}", '<div class="tx">' + "".join(parts) + "</div>")


def render_run_html(run: dict) -> str:
    """The pay run: draft warnings once at the top, then the people; opening one shows that person's statement."""
    warnings: list[str] = []
    for st in run["statements"]:
        tolls = [x for x in st["blockers"] if x.startswith("Toll ") and "who pays tolls" in x]
        if tolls:
            warnings.append(f"{st['name']}: {len(tolls)} toll charge{'s' if len(tolls) != 1 else ''} not deducted, "
                            "because who pays tolls was not recorded at hiring.")
        for text in st["blockers"]:
            if text not in warnings and text not in tolls:
                warnings.append(text)
        if st["terms"]["worker_type"] == "OWNER_OPERATOR":
            hold = "Owner-operator payment is on hold until the company's receipt of the customer's payment is recorded."
            if hold not in warnings:
                warnings.append(hold)
    rows = []
    for st in run["statements"]:
        t = st["terms"]
        if t["worker_type"] == "OWNER_OPERATOR":
            payout = " · ".join(f"{c} {_m(v)}" for c, v in st["settlement"]["payout"].items()) or _DASH
        else:
            gross = sum((_d(x["amount"]) for x in st["lines"] if x["kind"] == "earning"), Decimal(0))
            ded = sum((_d(x["amount"]) for x in st["lines"] if x["kind"] == "deduction"), Decimal(0))
            payout = _m(gross - ded)
        link = f"/payroll/runs/{run['id']}/statements/{st['id']}"
        number = f"ST-{st['id']:04d}"
        rows.append(f'<tr>{_td(f"<a class=lk target=_top href={link}>" + escape(st["name"]) + "</a>")}{_td(escape(_agreement(t)))}'
                    f'{_td(number)}{_td(payout, "r")}</tr>')
    status = "Voided" if run.get("voided") else "Draft"
    warn = ('<div class="c"><div class="l" style="margin-bottom:4px">Draft warnings</div>'
            + "".join(f"<div>{escape(w)}</div>" for w in warnings) + "</div>") if warnings else ""
    body = (f'<div class="tx"><div class="top"><div><span class="ttl">Pay run {run["id"]}</span><span class="draft">{status}</span></div></div>'
            f'<div class="c hdr"><div><div class="l">Period</div>{_period(run["period_start"], run["period_end"])}</div></div>'
            f'{warn}<div class="h">People</div><div class="c"><table><tr><th style="width:26%">Pay to</th>'
            '<th style="width:40%">Agreement</th><th style="width:16%">Statement</th><th class="r" style="width:18%">Payout</th></tr>'
            + "".join(rows) + f'</table></div><div class="foot">{_FOOT}</div></div>')
    return _page(f"Pay run {run['id']}", body)
