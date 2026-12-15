"""Billing → Overview and Finance queue (owner 2026-12-15, follows docs/mockups/Platform_Billing_Mockup_v1.html). Read only. All amounts integer cents CAD.
Every number is computed from invoices, payments, terms and subscriptions; nothing is stored here."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform import (
    BillingNotice, BillingSeller, Invoice, Payment, PlatformSubscription, PlatformTenant, SubscriptionTerms,
)
from app.services import manual_billing as mb
from app.services.subscription_state import views_for_tenants

STATE_ORDER = ("paid", "past_due", "payment_overdue", "trial", "trial_expired", "trial_ended", "internal", "other", "none")
BUCKETS = (("current", "Current", None, 0), ("1-30", "1–30", 1, 30), ("31-60", "31–60", 31, 60), ("61-90", "61–90", 61, 90), ("91+", "91+", 91, 10**6))


def _monthly_net(t: SubscriptionTerms | None) -> int:
    if t is None:
        return 0
    net = mb.amounts(t.base_cents, t.discount_bps, t.discount_cents, t.tax_rate_bps).net_cents
    return net if t.billing_interval == "MONTHLY" else round(net / 12)


async def build(db: AsyncSession, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    today = now.date()
    tenants = (await db.execute(select(PlatformTenant).order_by(PlatformTenant.id))).scalars().all()
    ids = [t.id for t in tenants]
    views = await views_for_tenants(db, ids)
    subs: dict[int, PlatformSubscription] = {}
    for s in (await db.execute(select(PlatformSubscription).order_by(PlatformSubscription.tenant_id, PlatformSubscription.created_at.desc(),
                                                                      PlatformSubscription.id.desc()))).scalars().all():
        subs.setdefault(s.tenant_id, s)
    terms: dict[int, SubscriptionTerms] = {}
    for tr in (await db.execute(select(SubscriptionTerms).order_by(SubscriptionTerms.id))).scalars().all():
        terms[tr.tenant_id] = tr                                       # the last row per company is the current agreement
    invoices = (await db.execute(select(Invoice).where(Invoice.status != "VOID").order_by(Invoice.period_start, Invoice.id))).scalars().all()
    paid_by = {int(i): int(a) for i, a in (await db.execute(select(mb.PaymentAllocation.invoice_id, func.sum(mb.PaymentAllocation.amount_cents))
                                                          .group_by(mb.PaymentAllocation.invoice_id))).all()}
    cred_by = {int(i): int(a) for i, a in (await db.execute(select(mb.CreditNote.invoice_id, func.sum(mb.CreditNote.amount_cents))
                                                          .group_by(mb.CreditNote.invoice_id))).all()}
    pays = (await db.execute(select(Payment).order_by(Payment.id))).scalars().all()
    reversed_ids = {p.reverses_payment_id for p in pays if p.kind == "REVERSAL"}

    def owed(i: Invoice) -> int:
        return max(0, i.total_cents - paid_by.get(i.id, 0) - cred_by.get(i.id, 0)) if i.status == "ISSUED" else 0

    open_by_t: dict[int, list[Invoice]] = {}
    last_end: dict[int, date] = {}
    for i in invoices:
        if i.status == "ISSUED":
            open_by_t.setdefault(i.tenant_id, []).append(i)
        last_end[i.tenant_id] = max(last_end.get(i.tenant_id, i.period_end), i.period_end)
    last_method: dict[int, str] = {}
    credit_by_t: dict[int, int] = {}
    for p in pays:
        if p.kind == "PAYMENT" and p.id not in reversed_ids:
            last_method[p.tenant_id] = p.method
    for t in tenants:
        credit_by_t[t.id] = await mb.credit_cents(db, t.id)
    settings = await mb.get_settings(db)
    seller = await db.get(BillingSeller, 1)

    companies, mrr_healthy, mrr_risk = [], 0, 0
    counts: dict[str, int] = {}
    for t in tenants:
        v, s, tr = views.get(t.id, {}), subs.get(t.id), terms.get(t.id)
        state = v.get("billing_state", "none")
        due = sum(owed(i) for i in open_by_t.get(t.id, []))
        monthly = _monthly_net(tr)
        if state == "paid":
            mrr_healthy += monthly
        elif state in ("past_due", "payment_overdue"):
            mrr_risk += monthly
        counts[state] = counts.get(state, 0) + 1
        companies.append({"tenant_id": t.id, "account_no": mb.account_number(t.id), "name": t.name, "slug": t.slug, "state": state,
                          "package": (tr.package_code if tr else (v.get("package_code") or None)), "interval": tr.billing_interval if tr else None,
                          "units": tr.units if tr else None, "seats": tr.seats if tr else None, "monthly_cents": monthly,
                          "paid_through": v.get("access_through"), "grace_ends_at": v.get("grace_ends_at"), "trial_ends_at": v.get("trial_ends_at"),
                          "review_by": (v.get("internal_grant") or {}).get("review_by"), "balance_cents": due, "credit_cents": credit_by_t[t.id],
                          "pays_by": last_method.get(t.id), "cancel_at": s.cancel_at if s else None, "sub_status": s.status if s else None})

    # overdue by age
    buckets = {k: {"key": k, "label": lbl, "companies": [], "cents": 0} for k, lbl, _a, _b in BUCKETS}
    name_of = {t.id: t.name for t in tenants}
    for i in invoices:
        d = owed(i)
        if not d:
            continue
        late = (today - i.due_on).days
        key = "current" if late <= 0 else next(k for k, _l, a, b in BUCKETS if a is not None and a <= late <= b)
        b = buckets[key]
        b["cents"] += d
        if name_of[i.tenant_id] not in b["companies"]:
            b["companies"].append(name_of[i.tenant_id])
    open_cents = sum(owed(i) for i in invoices)
    open_count = sum(1 for i in invoices if owed(i))

    # received this month
    m0 = today.replace(day=1)
    month_pays = [p for p in pays if p.received_on >= m0 and (p.kind == "PAYMENT" or p.kind == "REVERSAL")]
    received = sum(p.amount_cents if p.kind == "PAYMENT" else -p.amount_cents for p in month_pays)

    # trials ending / ended-in-grace
    trials = []
    for c in companies:
        if c["state"] in ("trial", "trial_expired") and c["trial_ends_at"]:
            trials.append({"tenant_id": c["tenant_id"], "account_no": c["account_no"], "name": c["name"], "ends": c["trial_ends_at"][:10],
                           "grace_ends": (c["grace_ends_at"] or "")[:10], "state": c["state"], "package": (subs[c["tenant_id"]].package_code if c["tenant_id"] in subs else None),
                           "has_terms": c["tenant_id"] in terms})
    trials.sort(key=lambda r: r["ends"])

    # next renewals (30 days)
    renewals = []
    for c in companies:
        if c["state"] in ("paid", "past_due") and c["tenant_id"] in terms and not open_by_t.get(c["tenant_id"]):
            nxt = last_end.get(c["tenant_id"])
            if nxt and today <= nxt <= today + timedelta(days=30):
                tr = terms[c["tenant_id"]]
                cancelling = c["cancel_at"] is not None and c["cancel_at"] <= nxt
                renewals.append({"tenant_id": c["tenant_id"], "account_no": c["account_no"], "name": c["name"], "date": nxt, "cancelling": cancelling,
                                 "cents": 0 if cancelling else mb.amounts(tr.base_cents, tr.discount_bps, tr.discount_cents, tr.tax_rate_bps).total_cents,
                                 "method": c["pays_by"]})
    renewals.sort(key=lambda r: r["date"])

    # finance queue: everything that needs the owner, most urgent first
    q: list[dict] = []

    def add(sev: int, kind: str, c_or_none, text: str, cta: str, href: str):
        q.append({"severity": sev, "kind": kind, "tenant_id": c_or_none["tenant_id"] if c_or_none else None, "account_no": c_or_none["account_no"] if c_or_none else None,
                  "company": c_or_none["name"] if c_or_none else None, "text": text, "cta": cta, "href": href})

    by_id = {c["tenant_id"]: c for c in companies}
    for t_id, lst in open_by_t.items():
        c = by_id[t_id]
        for i in lst:
            d = owed(i)
            late = (today - i.due_on).days
            if d and late > 0:
                add(1 if c["state"] == "payment_overdue" else 2, "overdue", c, f"{i.invoice_no}: {mb_money(d)} was due {fd(i.due_on)} ({late} day{'s' if late != 1 else ''} late)",
                    "Record payment", f"/platform/billing/payments/new?tenant={t_id}")
    for c in companies:
        if c["state"] == "payment_overdue":
            add(0, "restricted", c, "Workspace is read-only because payment is overdue. Recording the payment restores access at once.", "Open account", f"/platform/billing/accounts/{c['tenant_id']}")
        elif c["state"] == "trial_ended":
            add(0, "restricted", c, "Trial and grace are over; the workspace is read-only. Activate a plan to restore access.", "Open account", f"/platform/billing/accounts/{c['tenant_id']}")
    for r in trials:
        left = (date.fromisoformat(r["ends"]) - today).days
        if left < 0:
            add(2, "trial_grace", by_id[r["tenant_id"]], f"Trial ended {fd(r['ends'])}; full access stops {fd(r['grace_ends'])}", "Open account", f"/platform/billing/accounts/{r['tenant_id']}")
        elif left <= 7:
            add(3, "trial_ending", by_id[r["tenant_id"]], f"Trial ends {fd(r['ends'])} ({left} day{'s' if left != 1 else ''}){'' if r['has_terms'] else '; no price set yet'}", "Open account", f"/platform/billing/accounts/{r['tenant_id']}")
    for c in companies:
        if c["state"] in ("paid", "past_due") and c["tenant_id"] in terms and not open_by_t.get(c["tenant_id"]) and c["credit_cents"] > 0:
            add(3, "credit", c, f"{mb_money(c['credit_cents'])} credit on the account (will pay the next invoice)", "Open account", f"/platform/billing/accounts/{c['tenant_id']}")
    for r in renewals:
        lead = today >= r["date"] - timedelta(days=settings.invoice_lead_days)
        if lead and not r["cancelling"] and not settings.auto_invoice:
            add(3, "invoice_due", by_id[r["tenant_id"]], f"Next invoice ({mb_money(r['cents'])}) is due to be issued for the period starting {fd(r['date'])}", "Open account", f"/platform/billing/accounts/{r['tenant_id']}")
    failed = (await db.execute(select(BillingNotice).where(BillingNotice.status == "FAILED", BillingNotice.created_at > now - timedelta(days=14))
                               .order_by(BillingNotice.id.desc()))).scalars().all()
    for n in failed:
        c = by_id.get(n.tenant_id)
        if c:
            add(3, "email_failed", c, f"Email “{n.subject}” to {n.sent_to} failed: {n.error or 'unknown error'}", "Open account", f"/platform/billing/accounts/{n.tenant_id}")
    if seller is None or not (seller.legal_name and seller.address and seller.payment_instructions):
        add(1, "seller", None, "Seller details are incomplete (legal name, address and how customers pay). Invoices need them.", "Fix", "/platform/billing/seller")
    q.sort(key=lambda r: (r["severity"], r["company"] or ""))

    return {"as_of": today.isoformat(), "currency": "CAD",
            "kpis": {"mrr_healthy_cents": mrr_healthy, "mrr_risk_cents": mrr_risk, "mrr_healthy_companies": counts.get("paid", 0),
                     "mrr_risk_past_due": counts.get("past_due", 0), "mrr_risk_restricted": counts.get("payment_overdue", 0),
                     "received_month_cents": received, "received_month_entries": len(month_pays), "open_balance_cents": open_cents,
                     "open_invoices": open_count, "trials": counts.get("trial", 0) + counts.get("trial_expired", 0)},
            "aging": list(buckets.values()), "trials": trials, "renewals": renewals, "companies": companies, "counts": counts, "queue": q,
            "settings": mb.settings_out(settings)}


def fd(d) -> str:
    """Date for a sentence: Dec 5, 2026. Accepts a date or an ISO string."""
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def mb_money(cents: int) -> str:
    return f"${cents / 100:,.2f}"
