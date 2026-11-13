#!/usr/bin/env python3
"""Real-flow check on a FRESH company against the running stack (not a pytest; no mocks).

signup (intake link + OTP emailed to a mail.tm inbox) -> verify OTP -> sign in -> /auth/me (names from People)
-> People call -> permission allowed / denied -> forgot-password + reset -> old session dead -> sign out/in again.

    python3 tests/live_flow/company_signin_flow.py            # runs against https://truckerp.me via 127.0.0.1
    BASE_DOMAIN=truckerp.me CONNECT_IP=127.0.0.1 python3 tests/live_flow/company_signin_flow.py

Creates one real throwaway company (slug flow<hex>) and prints it; the caller drops it. Exit code 0 = all steps passed.
Stdlib only. TLS is not verified (we connect to the local nginx by IP and send the right Host header).
"""
from __future__ import annotations

import http.client
import json
import os
import re
import secrets
import ssl
import sys
import time
import urllib.error
import urllib.request

BASE = os.environ.get("BASE_DOMAIN", "truckerp.me")
IP = os.environ.get("CONNECT_IP", "127.0.0.1")
CTX = ssl._create_unverified_context()
PASSWORD = "Fl0w-" + secrets.token_urlsafe(12)
NEW_PASSWORD = "N3w-" + secrets.token_urlsafe(12)
results: list[tuple[str, bool, str]] = []


def step(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""), flush=True)
    if not ok:
        finish(1)


def finish(code: int) -> None:
    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)}/{len(results)} steps passed")
    sys.exit(code)


class Client:
    def __init__(self, host: str):
        self.host = host
        self.cookies: dict[str, str] = {}

    def call(self, method: str, path: str, body: dict | None = None, *, cookies: bool = True):
        conn = http.client.HTTPSConnection(IP, 443, context=CTX, timeout=60)
        headers = {"Host": self.host, "Accept": "application/json", "User-Agent": "company-signin-flow"}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if cookies and self.cookies:
            headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        conn.request(method, path, body=data, headers=headers)
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", "replace")
        for hdr in resp.headers.get_all("Set-Cookie") or []:
            name, _, rest = hdr.split(";", 1)[0].partition("=")
            if rest == "" or "Max-Age=0" in hdr or 'expires=Thu, 01 Jan 1970' in hdr:
                self.cookies.pop(name.strip(), None)
            else:
                self.cookies[name.strip()] = rest.strip()
        try:
            js = json.loads(raw) if raw else None
        except ValueError:
            js = None
        conn.close()
        return resp.status, js, raw


# ---- mail.tm (public disposable inbox) -------------------------------------------------------------------------
def mt(method: str, path: str, body=None, token: str | None = None):
    req = urllib.request.Request(
        "https://api.mail.tm" + path,
        data=json.dumps(body).encode() if body is not None else None,
        method=method,
        headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})},
    )
    for attempt in range(8):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                txt = r.read().decode()
                return json.loads(txt) if txt else None
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt == 7:
                raise
            time.sleep(6 * (attempt + 1))  # mail.tm rate limit: back off


def new_inbox():
    domain = mt("GET", "/domains")["hydra:member"][0]["domain"]
    address = f"flow{secrets.token_hex(5)}@{domain}"
    mt("POST", "/accounts", {"address": address, "password": PASSWORD})
    token = mt("POST", "/token", {"address": address, "password": PASSWORD})["token"]
    return address, token


def wait_mail(token: str, contains: str, seen: set[str], timeout: int = 150) -> str:
    end = time.time() + timeout
    while time.time() < end:
        for m in mt("GET", "/messages", token=token)["hydra:member"]:
            if m["id"] in seen:
                continue
            full = mt("GET", f"/messages/{m['id']}", token=token)
            text = (full.get("text") or "") + " " + " ".join(full.get("html") or [])
            if contains.lower() in text.lower() or contains.lower() in (m.get("subject") or "").lower():
                seen.add(m["id"])
                return text
        time.sleep(10)
    raise TimeoutError(f"no mail containing {contains!r}")


def main() -> None:
    email, token = new_inbox()
    slug = "flow" + secrets.token_hex(4)
    first, last, company = "Flow", "Tester" + secrets.token_hex(2), f"Flow Check {slug} Inc"
    seen: set[str] = set()
    print(f"company slug={slug} email={email}")

    apex = Client(BASE)
    s, js, raw = apex.call("POST", "/api/v1/public/workspace-intake", {
        "first_name": first, "last_name": last, "company_name": company, "email": email, "confirm_email": email,
        "phone_number": "+14165550142", "selected_package_code": "FREE_TRIAL"}, cookies=False)
    step("intake request accepted", s == 200, f"{s} {raw[:120]}")
    text = wait_mail(token, "http", seen)
    m = re.search(r"intake_token=([A-Za-z0-9_\-\.]+)", text) or re.search(r"[?&]token=([A-Za-z0-9_\-\.]+)", text)
    step("intake link emailed", bool(m), text[:160].replace("\n", " "))
    s, js, raw = apex.call("POST", "/api/v1/public/workspace-intake/consume", {"intake_token": m.group(1)})
    step("intake link consumed", s == 200, f"{s} {raw[:100]}")

    s, js, raw = apex.call("POST", "/api/v1/public/signup", {
        "workspace_slug": slug, "email": email, "first_name": first, "last_name": last,
        "mobile_phone": "+14165550142", "work_phone": None,
        "address": {"street": "1 Flow Way", "city": "Toronto", "region": "ON", "postal_code": "M5V 1A1", "country": "CA"}})
    step("signup (OTP requested)", s == 201, f"{s} {raw[:160]}")
    otp_text = wait_mail(token, "code", seen)
    otp = re.search(r"\b(\d{6})\b", otp_text)
    step("OTP emailed", bool(otp))
    s, js, raw = apex.call("POST", "/api/v1/public/verify-otp",
                           {"email": email, "otp": otp.group(1), "password": PASSWORD, "confirm_password": PASSWORD})
    step("verify OTP creates the company and signs in", s == 200 and "access_token" in apex.cookies, f"{s} {raw[:160]}")

    tenant = Client(f"{slug}.{BASE}")
    tenant.cookies.update({k: v for k, v in apex.cookies.items() if k in ("access_token", "refresh_token")})
    s, me, raw = tenant.call("GET", "/api/v1/auth/me")
    step("/auth/me with the signup session", s == 200, f"{s} {raw[:120]}")
    step("/auth/me names come from People", (me["first_name"], me["last_name"]) == (first, last) and me["email"] == email,
         f"{me.get('first_name')} {me.get('last_name')} {me.get('email')}")
    step("/auth/me role is workspace admin", (me.get("role") or "").upper() in ("TENANT_ADMIN", "TENANT_OWNER"), str(me.get("role")))

    s, people, raw = tenant.call("GET", "/api/v1/people")
    step("People list loads and shows the owner", s == 200 and any((p.get("email") or "").lower() == email for p in people), f"{s}")
    owner = next(p for p in people if (p.get("email") or "").lower() == email)
    s, detail, raw = tenant.call("GET", f"/api/v1/people/{owner['id']}")
    step("People detail loads", s == 200, f"{s}")

    s, js, raw = tenant.call("GET", "/api/v1/admin/rbac/members")
    step("permission ALLOWED: owner reads RBAC members", s == 200, f"{s} {raw[:100]}")
    s, js, raw = Client(f"{slug}.{BASE}").call("GET", "/api/v1/people", cookies=False)
    step("permission DENIED: no session -> 401", s == 401, str(s))
    s, js, raw = Client(f"demo.{BASE}").call("GET", "/api/v1/auth/me", cookies=False)
    step("permission DENIED: other workspace without a session -> 401/403/404", s in (401, 403, 404), str(s))

    # sign in with password
    fresh = Client(f"{slug}.{BASE}")
    s, js, raw = fresh.call("POST", "/api/v1/auth/login", {"email": email, "password": PASSWORD})
    step("sign in with the signup password", s == 200 and "access_token" in fresh.cookies, f"{s} {raw[:120]}")
    s, _, _ = fresh.call("GET", "/api/v1/auth/me")
    step("session works after sign in", s == 200, str(s))

    # forgot / reset
    s, js, raw = tenant.call("POST", "/api/v1/auth/forgot-password", {"email": email}, cookies=False)
    step("forgot-password accepted", s == 200, str(s))
    reset_text = wait_mail(token, "reset", seen)
    rm = re.search(r"token=([A-Za-z0-9_\-\.]+)", reset_text)
    step("reset link emailed", bool(rm))
    s, js, raw = tenant.call("POST", "/api/v1/auth/reset-password", {"token": rm.group(1), "new_password": NEW_PASSWORD}, cookies=False)
    step("reset-password accepted", s == 200, f"{s} {raw[:120]}")
    s, _, _ = fresh.call("GET", "/api/v1/auth/me")
    step("old session is dead after reset", s == 401, str(s))
    c_old = Client(f"{slug}.{BASE}")
    s, _, _ = c_old.call("POST", "/api/v1/auth/login", {"email": email, "password": PASSWORD})
    step("old password rejected", s == 401, str(s))
    c_new = Client(f"{slug}.{BASE}")
    s, _, raw = c_new.call("POST", "/api/v1/auth/login", {"email": email, "password": NEW_PASSWORD})
    step("sign in with the new password", s == 200 and "access_token" in c_new.cookies, f"{s} {raw[:120]}")

    # sign out / in
    s, _, _ = c_new.call("POST", "/api/v1/auth/logout")
    c_new.cookies.pop("access_token", None)
    c_new.cookies.pop("refresh_token", None)
    s, _, _ = c_new.call("GET", "/api/v1/auth/me")
    step("signed out: /auth/me -> 401", s == 401, str(s))
    s, _, raw = c_new.call("POST", "/api/v1/auth/login", {"email": email, "password": NEW_PASSWORD})
    s2, me2, _ = c_new.call("GET", "/api/v1/auth/me")
    step("sign in again after sign out", s == 200 and s2 == 200 and me2["first_name"] == first, f"{s}/{s2}")
    print(f"\nSLUG={slug}")
    finish(0)


if __name__ == "__main__":
    main()
