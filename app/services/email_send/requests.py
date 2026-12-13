"""Create and resend send requests. The request pins the mailbox, the connection and the SENDER ADDRESS at creation (owner
decision 2026-12-13: never silently switch mailbox or sender). The config used is chosen at claim time (worker) and recorded on
the attempt. A resend is an explicit new request by a person and re-resolves the mailbox (so a fixed configuration can be used)."""
from __future__ import annotations

import json
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .payload_crypto import encrypt_payload

IN_FLIGHT = ("queued", "sending", "deferred")


@dataclass
class Recipient:
    kind: str                      # to | cc | bcc
    address: str
    source: str = "business_record"
    person_id: int | None = None
    required: bool | None = None   # default: To is required, Cc/Bcc optional


class SendRequestError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass
class Resolved:
    mailbox_id: int | None
    connection_id: int | None
    sender_address: str
    route_source: str | None
    block_reason: str | None


async def _usable(db: AsyncSession, tenant_id: int, mailbox_id: int, src: str) -> Resolved:
    """One account's state -> sender or the reason it cannot send. Disabled is handled by the caller (department accounts fall back)."""
    conn = (await db.execute(text("""SELECT k.id, k.active_config_id, g.sender_address, k.health, m.lifecycle FROM public.tenant_email_mailboxes m
        JOIN public.mailbox_connections k ON k.tenant_id = m.tenant_id AND k.mailbox_id = m.id AND k.direction='out' AND k.retired_at IS NULL
        LEFT JOIN public.mailbox_connection_configs g ON g.tenant_id = k.tenant_id AND g.id = k.active_config_id
        WHERE m.tenant_id=:t AND m.id=:m"""), {"t": tenant_id, "m": mailbox_id})).first()
    if conn is None or conn[1] is None:
        return Resolved(mailbox_id, conn[0] if conn else None, "(none)", src, "no_active_config")
    if conn[4] != "active":
        return Resolved(mailbox_id, conn[0], conn[2], src, "mailbox_not_active")
    if conn[3] == "failed":                      # the last test failed: that account's mail is ON HOLD (never switched to another mailbox)
        return Resolved(mailbox_id, conn[0], conn[2], src, "account_on_hold")
    return Resolved(mailbox_id, conn[0], conn[2], src, None)


async def resolve_mailbox(db: AsyncSession, tenant_id: int, module: str, mailbox_override: int | None = None) -> Resolved:
    """Owner-approved rules (company_email_settings.html section 5, 2026-12-13), by the work being done and never by who is logged in:
    the department's own account if it is connected and enabled; a DISABLED department account sends from the master email while it is
    disabled; a FAILED account (last test failed) holds its mail and never switches to the master; no department account: the master.
    No usable master: blocked. ``mailbox_override`` (an admin proving one specific mailbox) uses exactly that mailbox."""
    paused = (await db.execute(text("SELECT tenant_mail_paused FROM public.tenant_email_settings WHERE tenant_id=:t"), {"t": tenant_id})).scalar()
    if mailbox_override is not None:
        r = await _usable(db, tenant_id, int(mailbox_override), "override")
        return Resolved(r.mailbox_id, r.connection_id, r.sender_address, r.route_source, r.block_reason or ("tenant_paused" if paused else None))
    master = (await db.execute(text("SELECT id FROM public.tenant_email_mailboxes WHERE tenant_id=:t AND is_master AND lifecycle IN ('active','suspended')"), {"t": tenant_id})).scalar()
    route = (await db.execute(text("""SELECT m.id, m.lifecycle FROM public.mailbox_module_routes r JOIN public.tenant_email_mailboxes m ON m.tenant_id = r.tenant_id AND m.id = r.mailbox_id
        WHERE r.tenant_id=:t AND r.module=:mod AND NOT m.is_master AND m.lifecycle IN ('active','suspended')"""), {"t": tenant_id, "mod": module})).first()
    chosen: Resolved | None = None
    if route is not None and route[1] == "active":
        chosen = await _usable(db, tenant_id, int(route[0]), "override")
    elif master is not None:                     # no department account, or it is disabled: the master email
        chosen = await _usable(db, tenant_id, int(master), "master")
    if chosen is None:
        return Resolved(None, None, "(none)", None, "no_mailbox")
    if chosen.block_reason is None and paused:
        return Resolved(chosen.mailbox_id, chosen.connection_id, chosen.sender_address, chosen.route_source, "tenant_paused")
    return chosen


async def _insert_recipients(db: AsyncSession, tenant_id: int, request_id: int, recipients: list[Recipient]) -> None:
    seen = set()
    for r in recipients:
        key = (r.kind, r.address.strip().lower())
        if key in seen:
            continue
        seen.add(key)
        await db.execute(text("""INSERT INTO public.email_send_recipients (tenant_id, request_id, kind, address, address_source, person_id, required)
            VALUES (:t, :r, :k, :a, :s, :p, :req)"""),
            {"t": tenant_id, "r": request_id, "k": r.kind, "a": r.address.strip(), "s": r.source, "p": r.person_id,
             "req": (r.kind == "to") if r.required is None else bool(r.required or r.kind == "to")})


async def create_request(
    db: AsyncSession, *, tenant_id: int, module: str, business_event_key: str, source_module: str, source_type: str, source_id: str,
    template_key: str, params: dict, recipients: list[Recipient], required: bool = True, source_version: int = 1,
    actor_user_id: int | None = None, actor_system: str | None = None, subject_person_id: int | None = None,
    edited_content: dict | None = None, mode: str = "manual", payload_master: bytes | None = None, mailbox_override: int | None = None,
) -> int:
    """Idempotent per business event: an in-flight request for the same key is returned unchanged; a finished one needs resend_request."""
    if not any(r.kind == "to" for r in recipients):
        raise SendRequestError("no_to_recipient", "At least one To recipient is required.")
    existing = (await db.execute(text("SELECT id, state FROM public.email_send_requests WHERE tenant_id=:t AND business_event_key=:k AND is_latest"),
                                 {"t": tenant_id, "k": business_event_key})).first()
    if existing is not None:
        if existing[1] in IN_FLIGHT:
            return int(existing[0])
        raise SendRequestError("already_sent_use_resend", "This message was already processed; use Resend.")
    version_id = (await db.execute(text("SELECT active_version_id FROM public.email_templates WHERE tenant_id=:t AND template_key=:k"),
                                   {"t": tenant_id, "k": template_key})).scalar()
    if version_id is None:
        raise SendRequestError("no_template", f"No active template version for {template_key}.")
    res = await resolve_mailbox(db, tenant_id, module, mailbox_override)
    blocked = res.block_reason is not None
    rid = (await db.execute(text("""
        INSERT INTO public.email_send_requests (tenant_id, business_event_key, module, source_module, source_type, source_id, source_version,
            subject_person_id, required, template_key, template_version_id, params, edited, mode, requested_by_user_id, requested_by_system,
            mailbox_id, connection_id, sender_address, route_source, state, state_reason, next_attempt_at, finished_at)
        VALUES (:t, :key, :mod, :sm, :st, :sid, :sv, :sp, :req, :tk, :tv, CAST(:params AS jsonb), :ed, :mode, :uid, :sys,
            :mb, :cn, :sender, :rs, :state, :reason, CASE WHEN :blocked THEN NULL ELSE now() END, CASE WHEN :blocked THEN now() END)
        RETURNING id"""), dict(t=tenant_id, key=business_event_key, mod=module, sm=source_module, st=source_type, sid=str(source_id), sv=source_version,
                               sp=subject_person_id, req=required, tk=template_key, tv=version_id, params=json.dumps(params),
                               ed=edited_content is not None, mode=mode, uid=actor_user_id, sys=actor_system, mb=res.mailbox_id, cn=res.connection_id,
                               sender=res.sender_address, rs=res.route_source, state="blocked" if blocked else "queued",
                               reason=res.block_reason, blocked=blocked))).scalar_one()
    await _insert_recipients(db, tenant_id, rid, recipients)
    if edited_content is not None and not blocked:
        key_id, nonce, ct = encrypt_payload(tenant_id, rid, edited_content, master=payload_master)
        await db.execute(text("""INSERT INTO public.email_send_payloads (tenant_id, request_id, key_id, nonce, ciphertext, expires_at)
            VALUES (:t, :r, :k, :n, :c, now() + interval '23 hours')"""), {"t": tenant_id, "r": rid, "k": key_id, "n": nonce, "c": ct})
    await db.commit()
    return int(rid)


async def resend_request(db: AsyncSession, *, tenant_id: int, request_id: int, reason: str, user_id: int, scope: str = "all") -> int:
    """New request linked to the latest one. scope 'failed_only' addresses ONLY the required recipients still not accepted, so a
    recipient who already received the message is never sent to again."""
    parent = (await db.execute(text("""SELECT * FROM public.email_send_requests WHERE tenant_id=:t AND id=:i FOR UPDATE"""),
                               {"t": tenant_id, "i": request_id})).mappings().first()
    if parent is None:
        raise SendRequestError("not_found", "Request not found.")
    if not parent["is_latest"]:
        raise SendRequestError("not_latest", "Only the latest request of an event can be resent.")
    if parent["state"] in IN_FLIGHT:
        raise SendRequestError("in_flight", "This email is still being processed.")
    if parent["edited"]:
        raise SendRequestError("edited_not_resendable", "An edited email must be recreated; its text is not kept.")
    if scope == "failed_only":
        recs = (await db.execute(text("""SELECT address, person_id, address_source FROM public.email_send_recipients
            WHERE tenant_id=:t AND request_id=:r AND required AND outcome <> 'accepted' ORDER BY id"""), {"t": tenant_id, "r": request_id})).all()
        if not recs:
            raise SendRequestError("nothing_outstanding", "Every required recipient already received this email.")
        new_recipients = [Recipient("to", a, s, p) for a, p, s in recs]
    else:
        recs = (await db.execute(text("""SELECT kind, address, person_id, address_source, required FROM public.email_send_recipients
            WHERE tenant_id=:t AND request_id=:r ORDER BY id"""), {"t": tenant_id, "r": request_id})).all()
        new_recipients = [Recipient(k, a, s, p, rq) for k, a, p, s, rq in recs]
    res = await resolve_mailbox(db, tenant_id, parent["module"])
    blocked = res.block_reason is not None
    carry = parent["required_outstanding"] if scope == "failed_only" else 0
    rid = (await db.execute(text("""
        INSERT INTO public.email_send_requests (tenant_id, business_event_key, resend_seq, resend_of_request_id, resend_reason, module, source_module,
            source_type, source_id, source_version, subject_person_id, required, template_key, template_version_id, params, mode, requested_by_user_id,
            mailbox_id, connection_id, sender_address, route_source, recipient_scope, state, state_reason, next_attempt_at, finished_at, required_outstanding)
        VALUES (:t, :key, :seq, :parent, :reason, :mod, :sm, :st, :sid, :sv, :sp, :req, :tk, :tv, CAST(:params AS jsonb), 'manual', :uid,
            :mb, :cn, :sender, :rs, :scope, :state, :sreason, CASE WHEN :blocked THEN NULL ELSE now() END, CASE WHEN :blocked THEN now() END, 0)
        RETURNING id"""), dict(t=tenant_id, key=parent["business_event_key"], seq=parent["resend_seq"] + 1, parent=request_id, reason=reason,
                               mod=parent["module"], sm=parent["source_module"], st=parent["source_type"], sid=parent["source_id"],
                               sv=parent["source_version"], sp=parent["subject_person_id"], req=parent["required"], tk=parent["template_key"],
                               tv=parent["template_version_id"], params=json.dumps(parent["params"]), uid=user_id, mb=res.mailbox_id,
                               cn=res.connection_id, sender=res.sender_address, rs=res.route_source, scope=scope,
                               state="blocked" if blocked else "queued", sreason=res.block_reason, blocked=blocked))).scalar_one()
    await _insert_recipients(db, tenant_id, rid, new_recipients)
    await db.commit()
    _ = carry
    return int(rid)
