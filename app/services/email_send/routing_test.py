"""Test department routing (owner 2026-12-14): one shared function that proves which account a department really sends from.

Nothing here decides a sender. The preview and the send both use ``requests.resolve_mailbox`` (the one routing engine), the
message goes through ``department.queue_department_email`` (same queue, worker and delivery history as business mail), and
no mailbox, route, person, application or other business record is created or changed. The only rows written are the normal
email request, recipient and attempt rows of the test message itself (source_type ``routing_test``).

Delivery honesty: ``accepted`` means the mail provider accepted the message (SMTP 250 / Gmail API / Graph). TruckERP has no
inbound or delivery receipt, so delivery to the inbox is never reported as confirmed."""
from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from . import dashboard
from .department import queue_department_email, unique
from .requests import resolve_mailbox
from .settings import MODULES

# The six departments of the owner's list (Onboarding is kept as a module/history label only; HR owns hiring mail).
DEPARTMENTS = ("hr", "payroll", "dispatch", "accounting", "management", "general")
LIMIT_PER_MINUTE = 10
LIMIT_PER_HOUR = 30
WINDOWS = ((60, LIMIT_PER_MINUTE, "minute"), (3600, LIMIT_PER_HOUR, "hour"))
SOURCE_TYPE = "routing_test"
_EMAIL = re.compile(r"^[^@\s,;<>()]{1,64}@[^@\s,;<>()]{1,255}\.[A-Za-z]{2,}$")

_REASONS = {
    "department_account": "Department account: this department has its own connected email account.",
    "master_no_account": "Master email: this department has no account of its own.",
    "master_disabled": "Master email: this department's own account is disabled, so it sends from the master while it is disabled.",
}
_BLOCKS = {
    "account_on_hold": "On hold: this department's account failed its last test. Its mail is held and never switches to another account. Run Test on that account to clear the hold.",
    "mailbox_not_active": "This department's account is not active.",
    "no_active_config": "This department's account has no working connection yet.",
    "no_mailbox": "Company email is not set up for this department and there is no usable master email.",
    "tenant_paused": "Company email sending is paused.",
}
STATE_LABELS = {
    "queued": "Queued", "sending": "Sending", "deferred": "Temporarily delayed, will retry", "accepted": "Accepted by the mail provider",
    "partial": "Partly accepted", "rejected": "Rejected by the mail provider", "exhausted": "Failed after retries", "uncertain": "Outcome uncertain",
    "blocked": "Blocked: no usable email account", "cancelled": "Cancelled",
}
FAILED_STATES = ("rejected", "exhausted", "uncertain", "blocked", "partial")


class RoutingTestError(Exception):
    def __init__(self, code: str, message: str, **extra):
        super().__init__(message)
        self.code, self.extra = code, extra


@dataclass
class Preview:
    department: str
    label: str
    sender: str | None
    mailbox_id: int | None
    reason_code: str
    reason: str
    can_send: bool
    fingerprint: str

    def as_dict(self) -> dict:
        return dict(self.__dict__)


def _label(dept: str) -> str:
    return dict(MODULES)[dept]


def check_department(dept: str) -> str:
    if dept not in DEPARTMENTS:
        raise RoutingTestError("unknown_department", "Choose one of: " + ", ".join(_label(d) for d in DEPARTMENTS) + ".")
    return dept


def check_recipient(to: str) -> str:
    to = (to or "").strip()
    if not _EMAIL.match(to):
        raise RoutingTestError("bad_recipient", "Enter one valid email address for the test recipient.")
    return to


async def preview(db: AsyncSession, tenant_id: int, department: str) -> Preview:
    """What a message for this department would use right now, from the single routing engine."""
    check_department(department)
    r = await resolve_mailbox(db, tenant_id, department)
    if r.block_reason is not None:
        code, msg, sender, can = r.block_reason, _BLOCKS.get(r.block_reason, "Email cannot be sent for this department right now."), None, False
    else:
        sender, can = r.sender_address, True
        if r.route_source == "master":      # the engine chose the master: say why (no account, or the account is disabled)
            disabled = await db.scalar(text("""SELECT 1 FROM public.mailbox_module_routes x JOIN public.tenant_email_mailboxes m ON m.tenant_id=x.tenant_id AND m.id=x.mailbox_id
                WHERE x.tenant_id=:t AND x.module=:m AND NOT m.is_master AND m.lifecycle='suspended'"""), {"t": tenant_id, "m": department})
            code = "master_disabled" if disabled else "master_no_account"
        else:
            code = "department_account"
        msg = _REASONS[code]
    return Preview(department, _label(department), sender, r.mailbox_id, code, msg, can, f"{r.mailbox_id}|{sender}|{code}")


async def _company_name(tenant_id: int) -> str:
    from app.services.company_profile import fetch_company_profile
    prof = await fetch_company_profile(tenant_id)
    name = (getattr(prof, "legal_name", None) or "").strip() if prof else ""
    return name or "your company"


async def _check_rate(db: AsyncSession, tenant_id: int) -> None:
    """Routing tests only (source_type routing_test); business email is never counted or limited."""
    for secs, cap, word in WINDOWS:
        n = await db.scalar(text("""SELECT count(*) FROM public.email_send_requests WHERE tenant_id=:t AND source_type=:s
            AND created_at > now() - make_interval(secs => :n)"""), {"t": tenant_id, "s": SOURCE_TYPE, "n": secs})
        if int(n or 0) >= cap:
            raise RoutingTestError("rate_limited", f"Routing test limit reached ({cap} per {word} per company). Try again shortly.")


async def send_test(db: AsyncSession, tenant_id: int, user_id: int, department: str, to: str, expected_fingerprint: str) -> dict:
    """Re-resolves at send time. If the sender (or its state) differs from the preview the owner saw, nothing is sent: the caller
    gets the refreshed preview and must confirm it."""
    check_department(department)
    to = check_recipient(to)
    await _check_rate(db, tenant_id)
    now = await preview(db, tenant_id, department)
    if now.fingerprint != expected_fingerprint:
        raise RoutingTestError("routing_changed", "The sending account for this department changed since you looked. Check the new sender and confirm.", preview=now.as_dict())
    if not now.can_send:
        raise RoutingTestError("cannot_send", now.reason, preview=now.as_dict())
    company = await _company_name(tenant_id)
    q = await queue_department_email(
        tenant_id=tenant_id, module=department, template_key="routing_test", to=to, params={"company": company, "department": now.label, "sender": now.sender, "reason": now.reason},
        event="routing_test", source_type=SOURCE_TYPE, source_id=department, actor_system="routing_test", actor_user_id=user_id, event_unique=unique(), required=False)
    return {"request_id": q.request_id, "state": q.state, "state_label": STATE_LABELS.get(q.state, q.state), "sender": now.sender, "department": now.label}


def _shape(r: dict) -> dict:
    st = r["state"]
    rec = (r.get("recipients") or [{}])[0]
    return {"request_id": r["id"], "department": r["module"], "department_label": _label(r["module"]) if r["module"] in dict(MODULES) else r["module"], "state": st,
            "state_label": STATE_LABELS.get(st, st), "failed": st in FAILED_STATES, "in_progress": st in ("queued", "sending", "deferred"),
            "accepted": st == "accepted", "delivery_confirmed": False, "reason": r.get("state_reason"), "error": r.get("last_error"), "sender": r.get("sender_address"),
            "to": rec.get("address"), "created_at": r["created_at"], "finished_at": r.get("finished_at"), "attempts": r.get("attempt_count")}


async def status(db: AsyncSession, tenant_id: int, request_id: int) -> dict:
    """The worker's actual outcome for one routing test, from the same delivery history business mail uses."""
    h = await dashboard.history(db, tenant_id, request_id)
    if h is None or not h["requests"] or h["requests"][-1]["source_type"] != SOURCE_TYPE:
        raise RoutingTestError("not_found", "Routing test not found.")
    out = _shape(h["requests"][-1])
    out["history"] = h
    return out


async def recent(db: AsyncSession, tenant_id: int, limit: int = 10) -> list[dict]:
    rows = (await db.execute(text(f"""SELECT {dashboard._COLS} FROM public.email_send_requests r WHERE r.tenant_id=:t AND r.source_type=:s AND r.is_latest
        ORDER BY r.created_at DESC, r.id DESC LIMIT :n"""), {"t": tenant_id, "s": SOURCE_TYPE, "n": limit})).mappings().all()
    items = [_shape(dashboard._plain(r)) for r in rows]
    # A failure is resolved by a LATER accepted test for the same department.
    ok_after: dict[str, int] = {}
    for it in reversed(items):
        if it["accepted"]:
            ok_after[it["department"]] = it["request_id"]
    for it in items:
        it["resolved"] = it["failed"] and ok_after.get(it["department"], 0) > it["request_id"]
    return items
