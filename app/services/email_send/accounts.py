"""The Company Email Settings page's one-line save (owner-approved page, 2026-12-13): create or edit the master or a department account
with a real connection test (login AND a test message to the account itself), then activate. A failed test never replaces a working
configuration. Built on mailbox_setup / settings (same tables, same queue); no second mailbox system."""
from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from . import mailbox_setup as ms, settings as es
from .oauth_transport import OAuthSession
from .transport import SmtpSession


async def _account(db: AsyncSession, tenant_id: int, mailbox_id: int):
    return (await db.execute(text("""SELECT m.id, m.email_address, m.is_master, m.lifecycle, k.active_config_id, g.transport, g.host, g.port, g.security, g.username, c.ssm_name, c.ssm_version
        FROM public.tenant_email_mailboxes m
        LEFT JOIN public.mailbox_connections k ON k.tenant_id=m.tenant_id AND k.mailbox_id=m.id AND k.direction='out' AND k.retired_at IS NULL
        LEFT JOIN public.mailbox_connection_configs g ON g.tenant_id=k.tenant_id AND g.id=k.active_config_id
        LEFT JOIN public.mailbox_credential_generations c ON c.tenant_id=g.tenant_id AND c.id=g.credential_generation_id
        WHERE m.tenant_id=:t AND m.id=:m AND m.lifecycle IN ('active','suspended')"""), {"t": tenant_id, "m": mailbox_id})).mappings().first()


async def precheck(db: AsyncSession, tenant_id: int, *, mailbox_id: int | None, email: str, departments: list[str], is_master: bool):
    """Validation shared by the password and the OAuth save. Returns (normalised email, existing account row or None)."""
    email, _ = ms.split_address(email)
    if not is_master:
        bad = set(departments) - {c for c, _ in es.MODULES}
        if bad:
            raise ValueError("Unknown department.")
        if mailbox_id is None and not departments:
            raise ms.SetupError("no_departments", "Choose at least one department.")
    acct = await _account(db, tenant_id, mailbox_id) if mailbox_id is not None else None
    if mailbox_id is not None and acct is None:
        raise ms.SetupError("not_found", "Account not found.")
    if acct is None:
        clash = await db.scalar(text("SELECT 1 FROM public.tenant_email_mailboxes WHERE tenant_id=:t AND lower(email_address)=lower(:a) AND lifecycle IN ('active','suspended')"), {"t": tenant_id, "a": email})
        if clash:
            raise ms.SetupError("already_connected", "That email address is already connected. Use Edit on its row.")
        if is_master and await db.scalar(text("SELECT 1 FROM public.tenant_email_mailboxes WHERE tenant_id=:t AND is_master AND lifecycle IN ('active','suspended')"), {"t": tenant_id}):
            raise ms.SetupError("master_exists", "A master email is already connected. Use Edit on its row.")
    elif acct["is_master"] != is_master:
        raise ms.SetupError("bad_role", "An account cannot change between master and department.")
    return email, acct


async def save_account(db: AsyncSession, tenant_id: int, user_id: int, store, *, mailbox_id: int | None, email: str, password: str, host: str, port: int,
                       security: str, departments: list[str], is_master: bool, transport_factory=SmtpSession, oauth_factory=OAuthSession) -> dict:
    """Returns {ok, error_class, mailbox_id, moved}. ``moved`` = departments taken over from another account. Raises SetupError/ValueError for bad input."""
    email, acct = await precheck(db, tenant_id, mailbox_id=mailbox_id, email=email, departments=departments, is_master=is_master)
    changed_identity = acct is not None and email.lower() != acct["email_address"].lower()
    is_oauth = acct is not None and acct["transport"] != "smtp"
    if is_oauth and not changed_identity and not password and not host.strip():
        same_connection = True                            # edit of a signed-in (Gmail API / Graph) account: departments only, connection retested
    elif is_oauth and not password:
        raise ms.SetupError("password_required", "Enter the password, or sign in again with Google or Microsoft.")
    else:
        same_connection = (acct is not None and not changed_identity and not password and acct["host"] == host and acct["port"] == port and acct["security"] == security)
    was_off = acct is not None and acct["lifecycle"] == "suspended"

    if same_connection:                                   # nothing about the connection changed: test the stored credentials again
        if was_off:
            return await _finish_edit_only(db, tenant_id, user_id, acct, departments, is_master, was_off)
        ok, err = await ms.retest_active(db, tenant_id, acct["id"], store, send_to=email, transport_factory=transport_factory, oauth_factory=oauth_factory)
        if not ok:
            return {"ok": False, "error_class": err, "mailbox_id": acct["id"], "moved": []}
        return await _finish_edit_only(db, tenant_id, user_id, acct, departments, is_master, was_off)

    if not password:                                      # server settings changed: reuse the stored password (never sent to the browser)
        if acct is None or changed_identity or not acct["ssm_name"]:
            raise ms.SetupError("password_required", "Enter the password for this email address.")
        password = store.get(acct["ssm_name"], acct["ssm_version"]).get("password") or ""
    mid = acct["id"] if acct else await ms.create_mailbox(db, tenant_id, email, email, user_id)
    cfg = await ms.create_candidate(db, tenant_id, mid, user_id, store=store, host=host, port=port, security=security, username=email, password=password, sender_address=email)
    ok, err = await ms.test_candidate(db, tenant_id, cfg, store, send_to=email, transport_factory=transport_factory)
    if not ok:
        return {"ok": False, "error_class": err, "mailbox_id": mid, "moved": []}
    if changed_identity:
        await db.execute(text("UPDATE public.tenant_email_mailboxes SET email_address=:a, display_name=:a WHERE tenant_id=:t AND id=:m"), {"a": email, "t": tenant_id, "m": mid})
    await ms.activate(db, tenant_id, cfg, make_master=is_master)
    if was_off:                                           # editing a disabled account keeps it disabled
        await ms.set_enabled(db, tenant_id, mid, False)
    moved = [] if is_master else [c["module"] for c in await es.department_conflicts(db, tenant_id, mid, departments)]
    if not is_master:
        await es.set_departments(db, tenant_id, mid, departments, user_id)
    return {"ok": True, "error_class": None, "mailbox_id": mid, "moved": moved}


async def _finish_edit_only(db, tenant_id, user_id, acct, departments, is_master, was_off) -> dict:
    moved = [] if is_master else [c["module"] for c in await es.department_conflicts(db, tenant_id, acct["id"], departments)]
    if not is_master:
        await es.set_departments(db, tenant_id, acct["id"], departments, user_id)
    return {"ok": True, "error_class": None, "mailbox_id": acct["id"], "moved": moved}


async def save_oauth_account(db: AsyncSession, tenant_id: int, user_id: int, store, *, provider: str, refresh_token: str, mailbox_id: int | None, email: str,
                             departments: list[str], is_master: bool, transport_factory=SmtpSession, oauth_factory=OAuthSession) -> dict:
    """Same lifecycle as ``save_account`` for an account the person signed in to with Google or Microsoft: new candidate config (Gmail API / Graph),
    real login AND a real test message to the account itself, then activate. A failed test never replaces a working configuration."""
    email, acct = await precheck(db, tenant_id, mailbox_id=mailbox_id, email=email, departments=departments, is_master=is_master)
    changed_identity = acct is not None and email.lower() != acct["email_address"].lower()
    was_off = acct is not None and acct["lifecycle"] == "suspended"
    mid = acct["id"] if acct else await ms.create_mailbox(db, tenant_id, email, email, user_id)
    cfg = await ms.create_oauth_candidate(db, tenant_id, mid, user_id, store=store, provider=provider, refresh_token=refresh_token, sender_address=email)
    ok, err = await ms.test_candidate(db, tenant_id, cfg, store, send_to=email, transport_factory=transport_factory, oauth_factory=oauth_factory)
    if not ok:
        return {"ok": False, "error_class": err, "mailbox_id": mid, "moved": []}
    if changed_identity:
        await db.execute(text("UPDATE public.tenant_email_mailboxes SET email_address=:a, display_name=:a WHERE tenant_id=:t AND id=:m"), {"a": email, "t": tenant_id, "m": mid})
    await ms.activate(db, tenant_id, cfg, make_master=is_master)
    if was_off:
        await ms.set_enabled(db, tenant_id, mid, False)
    moved = [] if is_master else [c["module"] for c in await es.department_conflicts(db, tenant_id, mid, departments)]
    if not is_master:
        await es.set_departments(db, tenant_id, mid, departments, user_id)
    return {"ok": True, "error_class": None, "mailbox_id": mid, "moved": moved}
