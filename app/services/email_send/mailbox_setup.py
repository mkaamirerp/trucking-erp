"""Configure -> discover -> credentials -> test -> activate one company mailbox (outbound SMTP, password auth).

Lifecycle follows the design: a NEW immutable config (candidate) is created, tested with the real transport, and only a verified
config is activated; the old active config is superseded in the same transaction. The request path never sees a candidate.
Credentials are written to a ``CredentialStore`` (secret manager); the database keeps only a reference (name + version).
"""
from __future__ import annotations

import asyncio
import re
import uuid
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .oauth_transport import OAuthSession, make_session
from .transport import PreSendError, SmtpSession, SmtpSettings

_ADDRESS = re.compile(r"^[^@\s]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})$")

# domain suffix of the MX host (or of the address domain) -> settings
KNOWN = {
    "google.com": ("Google Workspace / Gmail", "smtp.gmail.com", 587, "starttls", "Use an App Password (2-Step Verification must be on), not your normal password."),
    "googlemail.com": ("Google Workspace / Gmail", "smtp.gmail.com", 587, "starttls", "Use an App Password."),
    "gmail.com": ("Google Workspace / Gmail", "smtp.gmail.com", 587, "starttls", "Use an App Password."),
    "outlook.com": ("Microsoft 365 / Outlook", "smtp.office365.com", 587, "starttls", "SMTP AUTH must be enabled for the mailbox; use an app password if MFA is on."),
    "protection.outlook.com": ("Microsoft 365 / Outlook", "smtp.office365.com", 587, "starttls", "SMTP AUTH must be enabled for the mailbox."),
    "hotmail.com": ("Microsoft 365 / Outlook", "smtp.office365.com", 587, "starttls", ""),
    "yahoodns.net": ("Yahoo Mail", "smtp.mail.yahoo.com", 465, "tls", "Use a Yahoo app password."),
    "yahoo.com": ("Yahoo Mail", "smtp.mail.yahoo.com", 465, "tls", "Use a Yahoo app password."),
    "ionos.com": ("IONOS", "smtp.ionos.com", 587, "starttls", "Login is the full email address and the mailbox password."),
    "kundenserver.de": ("IONOS", "smtp.ionos.com", 587, "starttls", "Login is the full email address and the mailbox password."),
    "1and1.com": ("IONOS", "smtp.ionos.com", 587, "starttls", "Login is the full email address and the mailbox password."),
    "zoho.com": ("Zoho Mail", "smtp.zoho.com", 587, "starttls", ""),
    "zohomail.com": ("Zoho Mail", "smtp.zoho.com", 587, "starttls", ""),
    "secureserver.net": ("GoDaddy", "smtpout.secureserver.net", 465, "tls", "Login is the full email address and the mailbox password."),
}


@dataclass
class Discovery:
    provider: str
    host: str
    port: int
    security: str
    hint: str
    source: str            # 'known_domain' | 'mx' | 'guess'


class SetupError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def split_address(address: str) -> tuple[str, str]:
    m = _ADDRESS.match((address or "").strip())
    if not m:
        raise SetupError("bad_address", "Enter a full email address such as payroll@yourcompany.com.")
    return address.strip(), m.group(1).lower()


def _match(host: str):
    host = host.rstrip(".").lower()
    for suffix, v in KNOWN.items():
        if host == suffix or host.endswith("." + suffix):
            return v
    return None


def discover_provider(address: str, *, mx_lookup=None) -> Discovery:
    _, domain = split_address(address)
    v = _match(domain)
    if v:
        return Discovery(v[0], v[1], v[2], v[3], v[4], "known_domain")
    try:
        if mx_lookup is None:
            import dns.resolver
            mx_lookup = lambda d: [str(r.exchange) for r in dns.resolver.resolve(d, "MX", lifetime=4)]
        for mx in mx_lookup(domain):
            v = _match(mx)
            if v:
                return Discovery(v[0], v[1], v[2], v[3], v[4], "mx")
    except Exception:
        pass
    return Discovery("Other (company mail server)", f"smtp.{domain}", 587, "starttls", "Ask your email host for the SMTP server, port and login.", "guess")


async def create_mailbox(db: AsyncSession, tenant_id: int, address: str, display_name: str, user_id: int, *, make_master: bool = True) -> int:
    address, _ = split_address(address)
    existing = (await db.execute(text("SELECT id FROM public.tenant_email_mailboxes WHERE tenant_id=:t AND lower(email_address)=lower(:a) AND lifecycle <> 'archived'"),
                                 {"t": tenant_id, "a": address})).scalar()
    if existing:
        return int(existing)
    mid = (await db.execute(text("INSERT INTO public.tenant_email_mailboxes (tenant_id, email_address, display_name, created_by_user_id) VALUES (:t,:a,:d,:u) RETURNING id"),
                            {"t": tenant_id, "a": address, "d": display_name, "u": user_id})).scalar_one()
    await db.execute(text("""INSERT INTO public.mailbox_connections (tenant_id, mailbox_id, direction) VALUES (:t,:m,'out')"""), {"t": tenant_id, "m": mid})
    await db.commit()
    return int(mid)


async def _new_candidate(db: AsyncSession, tenant_id: int, mailbox_id: int, user_id: int, *, store, kind: str, secret: dict, transport: str, auth: str,
                         host: str | None, port: int | None, security: str | None, username: str, sender_address: str,
                         max_per_minute: int, max_per_day: int, max_concurrent: int) -> int:
    """New credential generation + new draft config, pointed at by the connection as candidate. Never touches the active config."""
    conn = (await db.execute(text("SELECT id FROM public.mailbox_connections WHERE tenant_id=:t AND mailbox_id=:m AND direction='out' AND retired_at IS NULL"),
                             {"t": tenant_id, "m": mailbox_id})).scalar_one()
    # only one candidate per connection: an abandoned earlier attempt (tested but never activated) is discarded, never reused
    await db.execute(text("""UPDATE public.mailbox_connections SET candidate_config_id=NULL WHERE tenant_id=:t AND id=:c AND candidate_config_id IS NOT NULL"""), {"t": tenant_id, "c": conn})
    await db.execute(text("""UPDATE public.mailbox_connection_configs SET state='discarded', retired_at=now() WHERE tenant_id=:t AND connection_id=:c AND state IN ('draft','testing','verified','failed')"""), {"t": tenant_id, "c": conn})
    name = store.new_name(tenant_id, mailbox_id)
    version = store.put(name, secret)
    gid = (await db.execute(text("""INSERT INTO public.mailbox_credential_generations (tenant_id, mailbox_id, kind, ssm_name, ssm_version, created_by_user_id)
        VALUES (:t,:m,:k,:n,:v,:u) RETURNING id"""), {"t": tenant_id, "m": mailbox_id, "k": kind, "n": name, "v": version, "u": user_id})).scalar_one()
    cfg = (await db.execute(text("""INSERT INTO public.mailbox_connection_configs (tenant_id, mailbox_id, connection_id, transport, auth, host, port, security, username,
        sender_address, credential_generation_id, max_per_minute, max_per_day, max_concurrent, created_by_user_id)
        VALUES (:t,:m,:c,:tr,:au,:h,:p,:s,:u,:sa,:g,:mm,:md,:mc,:uid) RETURNING id"""),
        {"t": tenant_id, "m": mailbox_id, "c": conn, "tr": transport, "au": auth, "h": host, "p": port, "s": security, "u": username, "sa": sender_address, "g": gid,
         "mm": max_per_minute, "md": max_per_day, "mc": max_concurrent, "uid": user_id})).scalar_one()
    await db.execute(text("UPDATE public.mailbox_connections SET candidate_config_id=:g WHERE tenant_id=:t AND id=:c"), {"g": cfg, "t": tenant_id, "c": conn})
    await db.commit()
    return int(cfg)


async def create_candidate(db: AsyncSession, tenant_id: int, mailbox_id: int, user_id: int, *, store, host: str, port: int, security: str,
                           username: str, password: str, sender_address: str, max_per_minute: int = 30, max_per_day: int = 1000, max_concurrent: int = 2) -> int:
    """SMTP + password candidate."""
    return await _new_candidate(db, tenant_id, mailbox_id, user_id, store=store, kind="password", secret={"password": password}, transport="smtp", auth="password",
                                host=host, port=port, security=security, username=username, sender_address=sender_address,
                                max_per_minute=max_per_minute, max_per_day=max_per_day, max_concurrent=max_concurrent)


# Gmail API / Graph limits sit well below the providers' own (about 500 a day for a consumer Gmail account); the per-minute figure keeps bursts polite.
_OAUTH_LIMITS = {"google": (20, 450, 2), "microsoft": (20, 1000, 2)}


async def create_oauth_candidate(db: AsyncSession, tenant_id: int, mailbox_id: int, user_id: int, *, store, provider: str, refresh_token: str, sender_address: str) -> int:
    """Gmail API / Microsoft Graph candidate: the refresh token goes to the credential store like a password; the config has no host or port."""
    mm, md, mc = _OAUTH_LIMITS[provider]
    return await _new_candidate(db, tenant_id, mailbox_id, user_id, store=store, kind="oauth_refresh_token", secret={"refresh_token": refresh_token, "provider": provider},
                                transport="gmail_api" if provider == "google" else "graph", auth="oauth2", host=None, port=None, security=None, username=sender_address,
                                sender_address=sender_address, max_per_minute=mm, max_per_day=md, max_concurrent=mc)


async def persist_rotation(db: AsyncSession, tenant_id: int, store, *, generation_id: int, ssm_name: str, ssm_version: int, provider: str, new_refresh_token: str | None) -> None:
    """Store a refresh token the provider rotated (Microsoft). Failure here never fails a send: the previous token stays valid until it expires."""
    if not new_refresh_token or not hasattr(store, "put_new_version"):
        return
    try:
        version = store.put_new_version(ssm_name, {"refresh_token": new_refresh_token, "provider": provider})
        await db.execute(text("""UPDATE public.mailbox_credential_generations SET ssm_version=:v, rotation_seq=rotation_seq+1, last_refresh_at=now()
            WHERE tenant_id=:t AND id=:g AND ssm_version < :v"""), {"v": version, "t": tenant_id, "g": generation_id})
        await db.commit()
    except Exception:
        await db.rollback()


async def _probe(loop, sess, sender_address: str, display_name: str | None, send_to: str | None) -> str | None:
    """Real login + sender check and, with ``send_to``, a real test message. Returns an error class or None; PreSendError propagates."""
    await loop.run_in_executor(None, sess.open)
    rc = await loop.run_in_executor(None, sess.rcpt, sender_address, [send_to] if send_to else [])
    if not send_to:
        return None
    if rc[send_to].outcome != "accepted":
        return "recipient_refused"
    from email.message import EmailMessage
    from email.utils import formataddr, formatdate
    msg = EmailMessage()
    msg["From"] = formataddr((display_name or "", sender_address)); msg["To"] = send_to
    msg["Subject"] = "TruckERP connection test"; msg["Date"] = formatdate()
    msg["Message-ID"] = f"<test.{uuid.uuid4().hex[:16]}@{sender_address.rsplit('@', 1)[-1].lower()}>"
    msg.set_content(f"This message confirms that {sender_address} is connected to TruckERP and can send email.\n\nNo action is needed.")
    res = await loop.run_in_executor(None, sess.data, msg.as_bytes())
    return None if res.kind == "ok" else "test_send_failed"


async def test_candidate(db: AsyncSession, tenant_id: int, config_id: int, store, *, send_to: str | None = None,
                         transport_factory=SmtpSession, oauth_factory=OAuthSession) -> tuple[bool, str | None]:
    """Real login + sender check and, when ``send_to`` is given, a REAL test message to that address. The config becomes ``verified``
    only after both succeed (owner UI instruction 2026-12-13: Save & Activate is offered after authentication AND test sending);
    otherwise it is ``failed`` and the working configuration is untouched. The secret never leaves the store."""
    row = (await db.execute(text("""SELECT g.transport, g.host, g.port, g.security, g.username, g.sender_address, k.id AS gen_id, k.ssm_name, k.ssm_version, g.state, m.display_name
        FROM public.mailbox_connection_configs g JOIN public.mailbox_credential_generations k ON k.tenant_id=g.tenant_id AND k.id=g.credential_generation_id
        JOIN public.tenant_email_mailboxes m ON m.tenant_id=g.tenant_id AND m.id=g.mailbox_id
        WHERE g.tenant_id=:t AND g.id=:c"""), {"t": tenant_id, "c": config_id})).mappings().first()
    if row is None:
        raise SetupError("not_found", "Configuration not found.")
    if row["state"] == "draft":
        await db.execute(text("UPDATE public.mailbox_connection_configs SET state='testing', tested_at=now() WHERE tenant_id=:t AND id=:c"), {"t": tenant_id, "c": config_id})
        await db.commit()
    elif row["state"] != "testing":
        raise SetupError("bad_state", "This configuration was already tested.")
    if send_to is not None:
        split_address(send_to)
    err: str | None = None
    sess = None
    try:
        sess = make_session(dict(row), store.get(row["ssm_name"], row["ssm_version"]), timeout=20.0, smtp_factory=transport_factory, oauth_factory=oauth_factory)
        err = await _probe(asyncio.get_running_loop(), sess, row["sender_address"], row["display_name"], send_to)
    except PreSendError as e:
        err = e.error_class
    finally:
        if sess is not None:
            if getattr(sess, "new_refresh_token", None):
                await persist_rotation(db, tenant_id, store, generation_id=row["gen_id"], ssm_name=row["ssm_name"], ssm_version=row["ssm_version"],
                                       provider="google" if row["transport"] == "gmail_api" else "microsoft", new_refresh_token=sess.new_refresh_token)
            sess.close()
    if err is None:
        await db.execute(text("UPDATE public.mailbox_connection_configs SET state='verified', verified_at=now(), test_error_class=NULL WHERE tenant_id=:t AND id=:c"), {"t": tenant_id, "c": config_id})
    else:
        await db.execute(text("UPDATE public.mailbox_connection_configs SET state='failed', test_error_class=:e WHERE tenant_id=:t AND id=:c"), {"e": err, "t": tenant_id, "c": config_id})
        await db.execute(text("UPDATE public.mailbox_connections SET candidate_config_id=NULL WHERE tenant_id=:t AND candidate_config_id=:c"), {"t": tenant_id, "c": config_id})
    await db.commit()
    return err is None, err


async def retest_active(db: AsyncSession, tenant_id: int, mailbox_id: int, store, *, send_to: str | None = None, transport_factory=SmtpSession,
                        oauth_factory=OAuthSession) -> tuple[bool, str | None]:
    """Test of the ACTIVE config: login, and with ``send_to`` a real test message. Updates connection health (and the last-success time) only; never changes configs."""
    row = (await db.execute(text("""SELECT k.id AS conn, g.transport, g.host, g.port, g.security, g.username, g.sender_address, c.id AS gen_id, c.ssm_name, c.ssm_version, m.display_name
        FROM public.mailbox_connections k JOIN public.tenant_email_mailboxes m ON m.tenant_id=k.tenant_id AND m.id=k.mailbox_id JOIN public.mailbox_connection_configs g ON g.tenant_id=k.tenant_id AND g.id=k.active_config_id
        JOIN public.mailbox_credential_generations c ON c.tenant_id=g.tenant_id AND c.id=g.credential_generation_id
        WHERE k.tenant_id=:t AND k.mailbox_id=:m AND k.direction='out' AND k.retired_at IS NULL"""), {"t": tenant_id, "m": mailbox_id})).mappings().first()
    if row is None:
        raise SetupError("no_active_config", "This mailbox has no working connection yet.")
    err = None
    sess = None
    try:
        sess = make_session(dict(row), store.get(row["ssm_name"], row["ssm_version"]), timeout=20.0, smtp_factory=transport_factory, oauth_factory=oauth_factory)
        err = await _probe(asyncio.get_running_loop(), sess, row["sender_address"], row["display_name"], send_to)
    except PreSendError as e:
        err = e.error_class
    finally:
        if sess is not None:
            if getattr(sess, "new_refresh_token", None):
                await persist_rotation(db, tenant_id, store, generation_id=row["gen_id"], ssm_name=row["ssm_name"], ssm_version=row["ssm_version"],
                                       provider="google" if row["transport"] == "gmail_api" else "microsoft", new_refresh_token=sess.new_refresh_token)
            sess.close()
    if err is None:
        await db.execute(text("UPDATE public.mailbox_connections SET health='ok', last_ok_at=now(), last_error_class=NULL WHERE tenant_id=:t AND id=:c"), {"t": tenant_id, "c": row["conn"]})
        await db.execute(text("UPDATE public.mailbox_credential_generations SET health='ok' WHERE tenant_id=:t AND id=:g AND health <> 'ok'"), {"t": tenant_id, "g": row["gen_id"]})
    else:
        await db.execute(text("UPDATE public.mailbox_connections SET health='failed', last_error_class=:e WHERE tenant_id=:t AND id=:c"), {"e": err, "t": tenant_id, "c": row["conn"]})
        if err == "reauthorization_required":
            await db.execute(text("UPDATE public.mailbox_credential_generations SET health='needs_reauthorization' WHERE tenant_id=:t AND id=:g"), {"t": tenant_id, "g": row["gen_id"]})
    await db.commit()
    return err is None, err


async def set_enabled(db: AsyncSession, tenant_id: int, mailbox_id: int, enabled: bool) -> None:
    """Disable (suspended) or re-enable (active). While a department account is disabled its departments send from the master email
    (owner spec 2026-12-13); a disabled master leaves departments without their own account unable to send (blocked, shown in Email needing action)."""
    r = await db.execute(text("""UPDATE public.tenant_email_mailboxes SET lifecycle=:n WHERE tenant_id=:t AND id=:m AND lifecycle = :o
        AND (:n <> 'active' OR EXISTS (SELECT 1 FROM public.mailbox_connections k WHERE k.tenant_id=:t AND k.mailbox_id=:m AND k.active_config_id IS NOT NULL))"""),
        {"t": tenant_id, "m": mailbox_id, "n": "active" if enabled else "suspended", "o": "suspended" if enabled else "active"})
    if r.rowcount != 1:
        raise SetupError("bad_state", "That mailbox cannot be changed in its current state.")
    await db.commit()


async def remove_mailbox(db: AsyncSession, tenant_id: int, mailbox_id: int, *, confirm: bool = False) -> list[str]:
    """Archive (history kept). The master may be deleted too (owner spec 2026-12-13): departments without their own account then have no email until a master is connected again.
    Departments assigned to a deleted department account use the master again. Without ``confirm`` the affected departments are returned and nothing changes."""
    is_master = await db.scalar(text("SELECT is_master FROM public.tenant_email_mailboxes WHERE tenant_id=:t AND id=:m AND lifecycle <> 'archived'"), {"t": tenant_id, "m": mailbox_id})
    if is_master is None:
        raise SetupError("not_found", "Mailbox not found.")
    deps = [r[0] for r in (await db.execute(text("SELECT module FROM public.mailbox_module_routes WHERE tenant_id=:t AND mailbox_id=:m ORDER BY module"), {"t": tenant_id, "m": mailbox_id})).all()]
    if (deps or is_master) and not confirm:
        return deps
    open_ = await db.scalar(text("SELECT count(*) FROM public.email_send_requests WHERE tenant_id=:t AND mailbox_id=:m AND state IN ('queued','sending','deferred')"), {"t": tenant_id, "m": mailbox_id})
    if open_:
        raise SetupError("in_flight", "Emails are still being sent from this mailbox. Try again when they finish.")
    await db.execute(text("DELETE FROM public.mailbox_module_routes WHERE tenant_id=:t AND mailbox_id=:m"), {"t": tenant_id, "m": mailbox_id})
    await db.execute(text("UPDATE public.tenant_email_mailboxes SET lifecycle='archived', is_master=false, archived_at=now() WHERE tenant_id=:t AND id=:m"), {"t": tenant_id, "m": mailbox_id})
    await db.commit()
    return deps


async def activate(db: AsyncSession, tenant_id: int, config_id: int, *, make_master: bool = False) -> None:
    """Verified config becomes active; the previous active config is superseded; in one transaction. Mailbox becomes active; it becomes the main mailbox only when asked and none exists yet."""
    row = (await db.execute(text("SELECT connection_id, mailbox_id, state, credential_generation_id FROM public.mailbox_connection_configs WHERE tenant_id=:t AND id=:c"),
                            {"t": tenant_id, "c": config_id})).first()
    if row is None or row[2] != "verified":
        raise SetupError("not_verified", "Test the connection successfully before activating it.")
    conn, mailbox, _, gen = row
    old = (await db.execute(text("SELECT active_config_id FROM public.mailbox_connections WHERE tenant_id=:t AND id=:c FOR UPDATE"), {"t": tenant_id, "c": conn})).scalar()
    if old:
        await db.execute(text("UPDATE public.mailbox_connection_configs SET state='superseded', retired_at=now() WHERE tenant_id=:t AND id=:c"), {"t": tenant_id, "c": old})
    for st in ("candidate", "verified"):
        await db.execute(text("UPDATE public.mailbox_credential_generations SET state=:s WHERE tenant_id=:t AND id=:g AND state IN ('pending','candidate')"), {"s": st, "t": tenant_id, "g": gen})
    await db.execute(text("UPDATE public.mailbox_credential_generations SET state='active', verified_at=now(), activated_at=now() WHERE tenant_id=:t AND id=:g"), {"t": tenant_id, "g": gen})
    await db.execute(text("UPDATE public.mailbox_connection_configs SET state='active', activated_at=now() WHERE tenant_id=:t AND id=:c"), {"t": tenant_id, "c": config_id})
    await db.execute(text("UPDATE public.mailbox_connections SET active_config_id=:c, candidate_config_id=NULL, health='ok', last_ok_at=now(), last_error_class=NULL WHERE tenant_id=:t AND id=:k"),
                     {"c": config_id, "t": tenant_id, "k": conn})
    await db.execute(text("UPDATE public.tenant_email_mailboxes SET lifecycle='active' WHERE tenant_id=:t AND id=:m"), {"t": tenant_id, "m": mailbox})
    if make_master and not (await db.execute(text("SELECT 1 FROM public.tenant_email_mailboxes WHERE tenant_id=:t AND is_master"), {"t": tenant_id})).first():
        await db.execute(text("UPDATE public.tenant_email_mailboxes SET is_master=true WHERE tenant_id=:t AND id=:m"), {"t": tenant_id, "m": mailbox})
    await db.commit()


class LocalCredentialStore:
    """Development/disposable credential store (Fernet-encrypted in memory/file). Production uses the platform secret manager
    (AWS SSM) which needs separate approval; the interface (put/get) is the same."""

    def __init__(self, fernet_key: bytes | None = None):
        from cryptography.fernet import Fernet
        self._f = Fernet(fernet_key or Fernet.generate_key())
        self._items: dict[tuple[str, int], bytes] = {}

    def new_name(self, tenant_id: int, mailbox_id: int) -> str:
        return f"/local/tenants/{tenant_id}/mail/{mailbox_id}/{uuid.uuid4().hex}"

    def put(self, name: str, value: dict) -> int:
        import json
        version = 1 + max([v for (n, v) in self._items if n == name] or [0])
        self._items[(name, version)] = self._f.encrypt(json.dumps(value).encode())
        return version

    def put_new_version(self, name: str, value: dict) -> int:
        return self.put(name, value)

    def get(self, name: str, version: int) -> dict:
        import json
        return json.loads(self._f.decrypt(self._items[(name, version)]))
