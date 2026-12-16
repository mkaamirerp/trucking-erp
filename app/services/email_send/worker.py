"""Send worker: claim (throttled, fenced), hand-over marker, per-recipient outcomes, reaper, payload sweep.

Statement discipline (design notes N-1 / N-2): the database cannot enforce the fence or the throttle by itself, so EVERY write
below carries ``claim_seq = fence AND claimed_by = worker`` and a row count is checked. A stale worker writes 0 rows and stops.
The hand-over marker is committed before the first message byte (DATA). After that point nothing is ever retried automatically:
an unfinished handed-over attempt becomes ``uncertain`` and waits for a person (owner decision O-6).
"""
from __future__ import annotations

import asyncio
import logging
import socket
import uuid
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr, formatdate
from typing import Callable, Protocol

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .payload_crypto import decrypt_payload
from .render import render_template
from .oauth_transport import OAuthSession, make_session
from .mailbox_setup import persist_rotation
from .transport import DataResult, PreSendError, SmtpSession, SmtpSettings

log = logging.getLogger("email_send.worker")

LEASE_SECONDS = 120
HANDOVER_MARGIN_SECONDS = 60
MAX_ATTEMPTS = 5
BACKOFF_SECONDS = (60, 300, 900, 3600)


class CredentialStore(Protocol):
    def get(self, ssm_name: str, ssm_version: int) -> dict: ...


@dataclass
class Claim:
    request_id: int
    fence: int
    attempt_id: int
    attempt_no: int
    config_id: int
    generation_id: int
    header_message_id: str


def new_worker_id() -> str:
    return f"{socket.gethostname()[:30]}:{uuid.uuid4().hex[:8]}"


def _backoff(attempt_no: int) -> int:
    return BACKOFF_SECONDS[min(attempt_no - 1, len(BACKOFF_SECONDS) - 1)]


# ------------------------------------------------------------------------------------------------------------------ claim
async def claim_batch(db: AsyncSession, tenant_id: int, connection_id: int, worker: str, want: int = 10, *, only: list[int] | None = None,
                      domain: str | None = None) -> list[Claim]:
    """Reservation (rate limits, concurrency) and claim in ONE transaction under a row lock on the connection."""
    await db.execute(text("SELECT id FROM public.mailbox_connections WHERE tenant_id=:t AND id=:c FOR UPDATE"), {"t": tenant_id, "c": connection_id})
    await db.execute(text("""UPDATE public.mailbox_connections SET
        minute_count = CASE WHEN minute_window_start IS NULL OR minute_window_start < date_trunc('minute', now()) THEN 0 ELSE minute_count END,
        minute_window_start = CASE WHEN minute_window_start IS NULL OR minute_window_start < date_trunc('minute', now()) THEN date_trunc('minute', now()) ELSE minute_window_start END,
        day_count = CASE WHEN day_window_start IS NULL OR day_window_start < date_trunc('day', now()) THEN 0 ELSE day_count END,
        day_window_start = CASE WHEN day_window_start IS NULL OR day_window_start < date_trunc('day', now()) THEN date_trunc('day', now()) ELSE day_window_start END
        WHERE tenant_id=:t AND id=:c"""), {"t": tenant_id, "c": connection_id})
    row = (await db.execute(text("""SELECT cfg.id, cfg.credential_generation_id, GREATEST(0, LEAST(cfg.max_concurrent -
            (SELECT count(*) FROM public.email_send_requests r WHERE r.tenant_id=c.tenant_id AND r.connection_id=c.id AND r.state='sending' AND r.lease_until > now()),
            cfg.max_per_minute - c.minute_count, cfg.max_per_day - c.day_count))
        FROM public.mailbox_connections c JOIN public.mailbox_connection_configs cfg ON cfg.tenant_id=c.tenant_id AND cfg.id=c.active_config_id
        WHERE c.tenant_id=:t AND c.id=:c"""), {"t": tenant_id, "c": connection_id})).first()
    if row is None:
        await db.commit()
        return []
    cfg, gen, allowed = row
    if not domain:   # Message-ID uses the sender's own domain (a made-up domain such as *.invalid hurts deliverability)
        sender = (await db.execute(text("SELECT sender_address FROM public.mailbox_connection_configs WHERE tenant_id=:t AND id=:c"), {"t": tenant_id, "c": cfg})).scalar() or ""
        domain = sender.rsplit("@", 1)[-1].lower() or "localhost"
    n = min(int(allowed), want)
    out: list[Claim] = []
    if n > 0:
        ids = [r[0] for r in (await db.execute(text("""SELECT id FROM public.email_send_requests WHERE tenant_id=:t AND connection_id=:c
            AND state IN ('queued','deferred') AND next_attempt_at <= now()
            AND lower(sender_address) = (SELECT lower(g.sender_address) FROM public.mailbox_connection_configs g WHERE g.tenant_id=:t AND g.id=:cfg)
            AND (CAST(:only AS bigint[]) IS NULL OR id = ANY(CAST(:only AS bigint[])))
            ORDER BY next_attempt_at, id LIMIT :n FOR UPDATE SKIP LOCKED"""), {"t": tenant_id, "c": connection_id, "cfg": cfg, "only": only, "n": n})).all()]
        for rid in ids:
            fence, ac = (await db.execute(text("""UPDATE public.email_send_requests SET state='sending', claim_seq=claim_seq+1, attempt_count=attempt_count+1,
                claimed_by=:w, lease_until=now() + make_interval(secs => :lease), next_attempt_at=NULL
                WHERE tenant_id=:t AND id=:r AND state IN ('queued','deferred') RETURNING claim_seq, attempt_count"""),
                {"w": worker, "t": tenant_id, "r": rid, "lease": LEASE_SECONDS})).one()
            msgid = f"<{tenant_id}.{rid}.{fence}.{uuid.uuid4().hex[:12]}@{domain}>"
            aid = (await db.execute(text("""INSERT INTO public.email_send_attempts (tenant_id, request_id, attempt_no, fence, idempotency_key,
                connection_config_id, credential_generation_id, worker_id, header_message_id)
                VALUES (:t, :r, :ac, :f, :ik, :cfg, :gen, :w, :mid) RETURNING id"""),
                {"t": tenant_id, "r": rid, "ac": ac, "f": fence, "ik": f"{tenant_id}:{rid}:{ac}", "cfg": cfg, "gen": gen, "w": worker, "mid": msgid})).scalar_one()
            out.append(Claim(rid, fence, aid, ac, cfg, gen, msgid))
        if ids:
            await db.execute(text("UPDATE public.mailbox_connections SET minute_count=minute_count+:n, day_count=day_count+:n WHERE tenant_id=:t AND id=:c"),
                             {"n": len(ids), "t": tenant_id, "c": connection_id})
    await db.commit()
    return out


async def hand_over(db: AsyncSession, tenant_id: int, c: Claim, worker: str) -> bool:
    """Commit the hand-over marker. Refused (False) when the lease is too short, the fence is stale or another worker holds the row."""
    res = await db.execute(text("""UPDATE public.email_send_attempts a SET phase='handed_over', handed_over_at=now() FROM public.email_send_requests r
        WHERE a.id=:a AND a.fence=:f AND a.outcome IS NULL AND r.tenant_id=a.tenant_id AND r.id=a.request_id AND r.state='sending'
          AND r.claim_seq=:f AND r.claimed_by=:w AND r.lease_until > now() + make_interval(secs => :margin)"""),
        {"a": c.attempt_id, "f": c.fence, "w": worker, "margin": HANDOVER_MARGIN_SECONDS})
    if res.rowcount == 1:
        await db.execute(text("UPDATE public.email_send_requests SET lease_until=now() + make_interval(secs => :lease) WHERE tenant_id=:t AND id=:r AND claim_seq=:f AND claimed_by=:w"),
                         {"lease": LEASE_SECONDS, "t": tenant_id, "r": c.request_id, "f": c.fence, "w": worker})
    await db.commit()
    return res.rowcount == 1


async def _finish(db: AsyncSession, tenant_id: int, c: Claim, worker: str, new_state: str, attempt_outcome: str, *, outstanding: int = 0,
                  reason: str | None = None, next_in: int | None = None, error_class: str | None = None, provider_code: str | None = None,
                  recipient_outcomes: dict[str, tuple[str, str | None]] | None = None) -> bool:
    """Recipients first (the guard needs the request in 'sending'), then the request, then the attempt, then the payload. One transaction."""
    for addr, (outcome, code) in (recipient_outcomes or {}).items():
        await db.execute(text("""UPDATE public.email_send_recipients SET outcome=:o, provider_code=:p WHERE tenant_id=:t AND request_id=:r
            AND lower(address)=lower(:a) AND outcome IN ('pending','deferred')"""), {"o": outcome, "p": code, "t": tenant_id, "r": c.request_id, "a": addr})
    res = await db.execute(text("""UPDATE public.email_send_requests SET state=CAST(:s AS text), state_reason=:why, required_outstanding=:o, claimed_by=NULL, lease_until=NULL,
            finished_at = CASE WHEN CAST(:s AS text) = 'deferred' THEN NULL ELSE now() END,
            next_attempt_at = CASE WHEN CAST(:s AS text) = 'deferred' THEN now() + make_interval(secs => CAST(:nxt AS integer)) END
        WHERE tenant_id=:t AND id=:r AND state='sending' AND claim_seq=:f AND claimed_by=:w"""),
        {"s": new_state, "why": reason, "o": outstanding, "nxt": next_in or 0, "t": tenant_id, "r": c.request_id, "f": c.fence, "w": worker})
    if res.rowcount != 1:                      # stale worker: someone else owns the request now
        await db.rollback()
        return False
    await db.execute(text("""UPDATE public.email_send_attempts SET outcome=:o, finished_at=now(), error_class=:e, provider_code=:p,
            phase=CASE WHEN handed_over_at IS NOT NULL THEN 'responded' ELSE phase END WHERE id=:a AND fence=:f AND outcome IS NULL"""),
        {"o": attempt_outcome, "e": error_class, "p": provider_code, "a": c.attempt_id, "f": c.fence})
    if new_state in ("accepted", "partial", "rejected", "uncertain", "exhausted", "blocked"):
        await db.execute(text("DELETE FROM public.email_send_payloads WHERE tenant_id=:t AND request_id=:r"), {"t": tenant_id, "r": c.request_id})
    await db.commit()
    return True


async def _refund(db: AsyncSession, tenant_id: int, connection_id: int) -> None:
    await db.execute(text("UPDATE public.mailbox_connections SET minute_count=GREATEST(0,minute_count-1), day_count=GREATEST(0,day_count-1) WHERE tenant_id=:t AND id=:c"),
                     {"t": tenant_id, "c": connection_id})


async def _attachment(db: AsyncSession, tenant_id: int, ref: dict) -> tuple[bytes, str, str]:
    """The saved fleet file a request points to. Only this company's own documents can be attached."""
    from app.models.fleet_document import FleetDocument
    from app.services.fleet_registration_document import read_document_file

    doc = await db.get(FleetDocument, int(ref["fleet_document_id"]))
    if doc is None or doc.tenant_id != int(tenant_id):
        raise LookupError("fleet document not found")
    return read_document_file(doc, str(ref["tenant_slug"]))


# ---------------------------------------------------------------------------------------------------------- one request
async def process_claim(db: AsyncSession, tenant_id: int, c: Claim, worker: str, creds: CredentialStore, *,
                        transport_factory: Callable[[SmtpSettings], SmtpSession] = SmtpSession, payload_master: bytes | None = None,
                        oauth_factory=OAuthSession) -> str:
    """Runs one claimed attempt to its outcome. Returns the request state written (or 'lost' when fenced out)."""
    req = (await db.execute(text("""SELECT r.*, v.subject_blocks, v.body_blocks, v.button_label FROM public.email_send_requests r
        JOIN public.email_template_versions v ON v.tenant_id=r.tenant_id AND v.id=r.template_version_id WHERE r.tenant_id=:t AND r.id=:r"""),
        {"t": tenant_id, "r": c.request_id})).mappings().one()
    cfg = (await db.execute(text("""SELECT g.transport, g.host, g.port, g.security, g.username, g.sender_address, k.id AS gen_id, k.ssm_name, k.ssm_version
        FROM public.mailbox_connection_configs g JOIN public.mailbox_credential_generations k ON k.tenant_id=g.tenant_id AND k.id=g.credential_generation_id
        WHERE g.tenant_id=:t AND g.id=:c"""), {"t": tenant_id, "c": c.config_id})).mappings().one()
    sender_name = (await db.execute(text("SELECT display_name FROM public.tenant_email_mailboxes WHERE tenant_id=:t AND id=:m"),
                                    {"t": tenant_id, "m": req["mailbox_id"]})).scalar()
    recips = (await db.execute(text("""SELECT kind, address FROM public.email_send_recipients WHERE tenant_id=:t AND request_id=:r
        AND outcome IN ('pending','deferred') ORDER BY id"""), {"t": tenant_id, "r": c.request_id})).all()
    params = dict(req["params"] or {})
    if req["edited"]:
        pl = (await db.execute(text("SELECT key_id, nonce, ciphertext FROM public.email_send_payloads WHERE tenant_id=:t AND request_id=:r"),
                               {"t": tenant_id, "r": c.request_id})).first()
        if pl is None:
            await _refund(db, tenant_id, req["connection_id"])
            ok = await _finish(db, tenant_id, c, worker, "blocked", "aborted_pre_handover", reason="payload_missing", error_class="payload_missing")
            return "blocked" if ok else "lost"
        params["__edited__"] = decrypt_payload(tenant_id, c.request_id, pl[0], pl[1], pl[2], master=payload_master)
    subject, text_body, html_body = render_template(req["subject_blocks"], req["body_blocks"], params, req["button_label"])

    msg = EmailMessage()
    msg["From"] = formataddr((sender_name or "", cfg["sender_address"]))   # the sender pinned by the config the attempt was recorded with
    msg["To"] = ", ".join(a for k, a in recips if k == "to")
    if any(k == "cc" for k, _ in recips):
        msg["Cc"] = ", ".join(a for k, a in recips if k == "cc")
    msg["Subject"], msg["Date"], msg["Message-ID"] = subject, formatdate(localtime=False), c.header_message_id
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")
    if params.get("attachment"):
        try:
            data, content_type, filename = await _attachment(db, tenant_id, params["attachment"])
        except Exception:
            logging.getLogger(__name__).exception("email_attachment_unavailable request_id=%s", c.request_id)
            await _refund(db, tenant_id, req["connection_id"])
            ok = await _finish(db, tenant_id, c, worker, "blocked", "aborted_pre_handover", reason="attachment_unavailable", error_class="attachment_unavailable")
            return "blocked" if ok else "lost"
        maintype, _, subtype = content_type.partition("/")
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=filename)
    raw = msg.as_bytes()
    all_addrs = [a for _, a in recips]

    try:
        secret = creds.get(cfg["ssm_name"], cfg["ssm_version"])
    except Exception:
        await _refund(db, tenant_id, req["connection_id"])
        ok = await _finish(db, tenant_id, c, worker, "blocked", "aborted_pre_handover", reason="credential_unavailable", error_class="credential_unavailable")
        return "blocked" if ok else "lost"
    loop = asyncio.get_running_loop()
    sess = None
    try:
        sess = make_session(dict(cfg), secret, timeout=45.0, smtp_factory=transport_factory, oauth_factory=oauth_factory)
        await loop.run_in_executor(None, sess.open)
        rc = await loop.run_in_executor(None, sess.rcpt, cfg["sender_address"], all_addrs)
    except PreSendError as e:
        if sess is not None:
            sess.close()
        await _refund(db, tenant_id, req["connection_id"])
        if e.permanent:
            ok = await _finish(db, tenant_id, c, worker, "blocked", "aborted_pre_handover", reason=e.error_class, error_class=e.error_class)
            await db.execute(text("UPDATE public.mailbox_connections SET health='failed', last_error_class=:e WHERE tenant_id=:t AND id=:c"),
                             {"e": e.error_class, "t": tenant_id, "c": req["connection_id"]})
            if e.error_class == "reauthorization_required":
                await db.execute(text("UPDATE public.mailbox_credential_generations SET health='needs_reauthorization' WHERE tenant_id=:t AND id=:g"), {"t": tenant_id, "g": cfg["gen_id"]})
            await db.commit()
            return "blocked" if ok else "lost"
        if c.attempt_no >= MAX_ATTEMPTS:
            ok = await _finish(db, tenant_id, c, worker, "exhausted", "aborted_pre_handover", reason="max_attempts", error_class=e.error_class)
            return "exhausted" if ok else "lost"
        ok = await _finish(db, tenant_id, c, worker, "deferred", "aborted_pre_handover", next_in=_backoff(c.attempt_no), error_class=e.error_class)
        return "deferred" if ok else "lost"

    if getattr(sess, "new_refresh_token", None):          # a provider-rotated refresh token (Microsoft) is stored; a failure here never fails the send
        await persist_rotation(db, tenant_id, creds, generation_id=cfg["gen_id"], ssm_name=cfg["ssm_name"], ssm_version=cfg["ssm_version"],
                               provider="google" if cfg["transport"] == "gmail_api" else "microsoft", new_refresh_token=sess.new_refresh_token)
    ok_addrs = [a for a, r in rc.items() if r.outcome == "accepted"]
    refused = {a: (r.outcome, r.code) for a, r in rc.items() if r.outcome != "accepted"}
    if not ok_addrs:                          # nothing was addressable: no DATA is sent
        sess.close()
        await _refund(db, tenant_id, req["connection_id"])
        any_temp = any(o == "deferred" for o, _ in refused.values())
        if any_temp and c.attempt_no < MAX_ATTEMPTS:
            ok = await _finish(db, tenant_id, c, worker, "deferred", "aborted_pre_handover", next_in=_backoff(c.attempt_no), recipient_outcomes=refused, error_class="recipient_deferred")
            return "deferred" if ok else "lost"
        final = {a: (("rejected" if o == "rejected" else "rejected"), cd) for a, (o, cd) in refused.items()}
        ok = await _finish(db, tenant_id, c, worker, "rejected", "rejected", recipient_outcomes=final, error_class="all_recipients_refused")
        return "rejected" if ok else "lost"

    if not await hand_over(db, tenant_id, c, worker):          # marker committed BEFORE the first message byte
        sess.close()
        await _refund(db, tenant_id, req["connection_id"])
        await db.commit()
        return "lost"
    data: DataResult = await loop.run_in_executor(None, sess.data, raw)
    sess.close()
    if data.kind == "ok":
        outcomes = {a: ("accepted", data.code) for a in ok_addrs}
        outcomes.update({a: (("rejected" if o == "rejected" else "deferred"), cd) for a, (o, cd) in refused.items()})
        return await _settle(db, tenant_id, c, worker, outcomes, "accepted")
    if data.kind == "perm_fail":
        outcomes = {a: ("rejected", data.code) for a in all_addrs}
        ok = await _finish(db, tenant_id, c, worker, "rejected", "rejected", recipient_outcomes=outcomes, provider_code=data.code, error_class="data_rejected")
        return "rejected" if ok else "lost"
    if data.kind == "temp_fail":
        outcomes = {a: ("deferred", data.code) for a in all_addrs}
        if c.attempt_no >= MAX_ATTEMPTS:
            ok = await _finish(db, tenant_id, c, worker, "exhausted", "deferred", reason="max_attempts", recipient_outcomes=outcomes, provider_code=data.code, error_class="data_temp_fail")
            return "exhausted" if ok else "lost"
        ok = await _finish(db, tenant_id, c, worker, "deferred", "deferred", next_in=_backoff(c.attempt_no), recipient_outcomes=outcomes, provider_code=data.code, error_class="data_temp_fail")
        return "deferred" if ok else "lost"
    # unknown: the message may have left. No automatic resend (O-6).
    outcomes = {a: ("unknown", None) for a in all_addrs}
    ok = await _finish(db, tenant_id, c, worker, "uncertain", "uncertain", recipient_outcomes=outcomes, error_class="no_final_reply")
    return "uncertain" if ok else "lost"


async def _settle(db: AsyncSession, tenant_id: int, c: Claim, worker: str, outcomes: dict[str, tuple[str, str | None]], attempt_outcome: str) -> str:
    """After a 250 reply: every required recipient accepted -> accepted; otherwise partial with required_outstanding = refused required ones.
    A recipient refused temporarily at RCPT time is recorded 'rejected' here, because the message already left: only a person's
    failed_only resend (never an automatic retry) can address them, and the accepted recipients are never sent to again."""
    outcomes = {a: (("rejected" if o == "deferred" else o), cd) for a, (o, cd) in outcomes.items()}
    required = {r[0].lower() for r in (await db.execute(text("""SELECT address FROM public.email_send_recipients
        WHERE tenant_id=:t AND request_id=:r AND required AND outcome IN ('pending','deferred')"""), {"t": tenant_id, "r": c.request_id})).all()}
    await db.rollback()
    outstanding = sum(1 for a in required if outcomes.get(a, outcomes.get(a.lower(), ("rejected", None)))[0] != "accepted")
    state = "accepted" if outstanding == 0 else "partial"
    ok = await _finish(db, tenant_id, c, worker, state, attempt_outcome if state == "accepted" else "partial", outstanding=outstanding, recipient_outcomes=outcomes)
    return state if ok else "lost"


# ------------------------------------------------------------------------------------------------------ reaper and sweep
async def reap(db: AsyncSession, tenant_id: int) -> list[tuple[int, str]]:
    """Expired leases: handed-over -> uncertain (never resent automatically); not handed over -> deferred (or exhausted)."""
    res: list[tuple[int, str]] = []
    rows = (await db.execute(text("""SELECT id, claim_seq, connection_id, attempt_count FROM public.email_send_requests
        WHERE tenant_id=:t AND state='sending' AND lease_until < now() FOR UPDATE SKIP LOCKED"""), {"t": tenant_id})).all()
    for rid, fence, conn_id, ac in rows:
        aid, phase = (await db.execute(text("SELECT id, phase FROM public.email_send_attempts WHERE tenant_id=:t AND request_id=:r AND fence=:f"),
                                       {"t": tenant_id, "r": rid, "f": fence})).one()
        if phase in ("handed_over", "responded"):
            await db.execute(text("UPDATE public.email_send_recipients SET outcome='unknown' WHERE tenant_id=:t AND request_id=:r AND outcome IN ('pending','deferred')"), {"t": tenant_id, "r": rid})
            await db.execute(text("UPDATE public.email_send_requests SET state='uncertain', claimed_by=NULL, lease_until=NULL, finished_at=now() WHERE tenant_id=:t AND id=:r"), {"t": tenant_id, "r": rid})
            await db.execute(text("UPDATE public.email_send_attempts SET outcome='uncertain', finished_at=now() WHERE id=:a"), {"a": aid})
            await db.execute(text("DELETE FROM public.email_send_payloads WHERE tenant_id=:t AND request_id=:r"), {"t": tenant_id, "r": rid})
            res.append((rid, "uncertain"))
        elif ac >= MAX_ATTEMPTS:
            await db.execute(text("UPDATE public.email_send_requests SET state='exhausted', state_reason='max_attempts', claimed_by=NULL, lease_until=NULL, finished_at=now() WHERE tenant_id=:t AND id=:r"), {"t": tenant_id, "r": rid})
            await db.execute(text("UPDATE public.email_send_attempts SET outcome='aborted_pre_handover', finished_at=now() WHERE id=:a"), {"a": aid})
            await db.execute(text("DELETE FROM public.email_send_payloads WHERE tenant_id=:t AND request_id=:r"), {"t": tenant_id, "r": rid})
            res.append((rid, "exhausted"))
        else:
            await db.execute(text("UPDATE public.email_send_requests SET state='deferred', claimed_by=NULL, lease_until=NULL, next_attempt_at=now() WHERE tenant_id=:t AND id=:r"), {"t": tenant_id, "r": rid})
            await db.execute(text("UPDATE public.email_send_attempts SET outcome='aborted_pre_handover', finished_at=now() WHERE id=:a"), {"a": aid})
            await _refund(db, tenant_id, conn_id)
            res.append((rid, "deferred"))
    await db.commit()
    return res


async def sweep_payloads(db: AsyncSession, tenant_id: int) -> int:
    """Deletes expired payloads and payloads whose request is finished (design note N-3: the database does not do this itself)."""
    r = await db.execute(text("""DELETE FROM public.email_send_payloads p WHERE p.tenant_id=:t AND (p.expires_at < now() OR EXISTS (
        SELECT 1 FROM public.email_send_requests r WHERE r.tenant_id=p.tenant_id AND r.id=p.request_id AND r.state NOT IN ('queued','sending','deferred')))"""), {"t": tenant_id})
    await db.commit()
    return r.rowcount or 0


async def run_once(db: AsyncSession, tenant_id: int, worker: str, creds: CredentialStore, *, want: int = 10,
                   transport_factory: Callable[[SmtpSettings], SmtpSession] = SmtpSession, payload_master: bytes | None = None,
                   oauth_factory=OAuthSession) -> dict[int, str]:
    """One worker pass for one tenant: reap, sweep, then claim and process every active outbound connection."""
    await reap(db, tenant_id)
    await sweep_payloads(db, tenant_id)
    conns = [r[0] for r in (await db.execute(text("SELECT id FROM public.mailbox_connections WHERE tenant_id=:t AND direction='out' AND retired_at IS NULL AND active_config_id IS NOT NULL"), {"t": tenant_id})).all()]
    # a queued request whose pinned sender no longer matches the active config is blocked and shown, never sent from another address
    await db.execute(text("""UPDATE public.email_send_requests r SET state='blocked', state_reason='sender_changed', next_attempt_at=NULL, finished_at=now()
        FROM public.mailbox_connections k JOIN public.mailbox_connection_configs g ON g.tenant_id=k.tenant_id AND g.id=k.active_config_id
        WHERE r.tenant_id=:t AND r.state='queued' AND k.tenant_id=r.tenant_id AND k.id=r.connection_id AND lower(g.sender_address) <> lower(r.sender_address)"""), {"t": tenant_id})
    await db.commit()
    done: dict[int, str] = {}
    for conn in conns:
        try:
            claims = await claim_batch(db, tenant_id, conn, worker, want)
        except Exception as exc:        # e.g. the guard refuses a claim whose pinned sender no longer matches the active config
            await db.rollback()
            log.warning("claim refused on connection %s: %s", conn, str(exc).splitlines()[0][:200])
            continue
        for c in claims:
            done[c.request_id] = await process_claim(db, tenant_id, c, worker, creds, transport_factory=transport_factory, payload_master=payload_master,
                                                     oauth_factory=oauth_factory)
    return done
