# Tenant Auth Events — Sign-in & Account Activity Log (Design)

**Status:** DESIGN — owner-approved field set (2026-11-12). **Not implemented.** No code, migration or deploy is authorized by this document; each phase in §14 needs its own owner GO.
**Owner:** Amir. **Module:** Auth / People (tenant side).
**Depends on:** tenant login isolation (B1–B5, B7) being merged and verified first — see [`docs/signup/PLATFORM_OWNER_IDENTITY.md`](../signup/PLATFORM_OWNER_IDENTITY.md) and [`LOGIN_IDENTITY_ARCHITECTURE_LOCK.md`](LOGIN_IDENTITY_ARCHITECTURE_LOCK.md).
**Tracked in:** root [`TODO.md`](../../TODO.md) → *Tenant Auth Events*.

---

## 1. Purpose

Give every company a complete, trustworthy history of **who accessed the account, when, from where, on what device, and what happened** — sign-ins, failures, password changes, invites, suspensions, role changes.

It answers questions like:
- "Did Attia sign in last night, and from where?"
- "Why is this driver locked out?" (5 wrong passwords at 02:14 from an unknown device)
- "Who suspended this dispatcher, and when?"
- "When did each person last sign in?" (People list column)

Today **nothing** records a successful sign-in anywhere. Only failed password attempts are stored, on the **platform** DB (`platform_login_failure_events`), used for lockout. The People → *Sign-in log* page and the *Last sign-in* column are hard-coded placeholders.

## 2. Industry reference (what we follow)

| Source | What we took |
|---|---|
| Microsoft Entra sign-in logs (`signIn` resource) | IP address; location (city / state / country); device detail (OS, browser); client app; status with failure reason; correlation id; interactive vs not |
| Auth0 tenant logs | One log stream, many **event type codes** (success login, failed login, password change, etc.); IP + user agent + location on each |
| OWASP Logging Cheat Sheet | Log *when / where / who / what*; log auth successes **and** failures; **never** log passwords, session ids (hash only), tokens, secrets |
| MaxMind GeoLite2 (free, offline) | Standard way to turn an IP into country / region / city — **approximate**, a hint not a fact (Auth0 itself warns of discrepancies) |

Sources: [Microsoft Graph signIn](https://learn.microsoft.com/en-us/graph/api/resources/signin) · [Entra sign-in log schema](https://learn.microsoft.com/en-ca/entra/identity/monitoring-health/reference-azure-monitor-sign-ins-log-schema) · [Auth0 logs API](https://auth0.com/docs/api/management/v2/logs) · [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) · [MaxMind GeoLite2](https://dev.maxmind.com/geoip/geolite2-free-geolocation-data) · [Auth0 GeoIP accuracy](https://support.auth0.com/center/s/article/geoip-accuracy-and-location-discrepancies)

## 3. Locked decisions

1. **New table** `tenant_auth_events` — not `people` (who the person is), not `tenant_users` (current login state), not `tenant_audit_logs` (data/field changes).
2. **One general log** with an `event_type` column — sign-in is one type among many; new types are added without schema change.
3. Lives in **each company's own database** (company isolation). Nothing about a company's sign-ins is stored on the platform.
4. **Append-only.** Rows are never updated or deleted by the application; only a retention purge (§11) removes old rows.
5. `tenant_users.last_sign_in_at` — one cached timestamp for the People list.
6. Location is **approximate** and always shown as "approx." in the UI.

## 4. Isolation rules

- Each company writes and reads only its own `tenant_auth_events`. No platform copy, no cross-company query.
- An email typed at company A's login never produces a row in company B.
- The platform keeps only what it needs for platform security (rate-limit buckets). Failed-login history moves from the platform to the company log in Phase 4 (§14).
- Platform admin login events (Amir + platform admins) go to a **separate platform table** later (`platform_admin_auth_events`, same shape) — never mixed with company logs. Out of scope here.

## 5. Table — `tenant_auth_events` (company DB)

| Group | Column | Type | Null | Notes / example |
|---|---|---|---|---|
| Key | `id` | BIGSERIAL PK | no | |
| | `tenant_id` | INTEGER | no | redundant safety, like `tenant_audit_logs` |
| When | `occurred_at` | TIMESTAMPTZ | no | UTC, set by server (`now()`), never by the client |
| Who | `tenant_user_id` | BIGINT | yes | NULL when the email typed has no account here. No FK (rows must survive account removal) |
| | `person_id` | BIGINT | yes | from `tenant_users.person_id` at event time. No FK (same reason) |
| | `email_entered` | VARCHAR(255) | yes | normalized email as typed; kept even for unknown emails (needed to see attacks) |
| What | `event_type` | VARCHAR(48) | no | catalog §6 |
| | `outcome` | VARCHAR(12) | no | `success` / `failure` / `info` |
| | `failure_reason` | VARCHAR(48) | yes | catalog §7; required when `outcome = failure` |
| | `auth_method` | VARCHAR(24) | yes | `password`, `password_otp`, `trusted_device`, `invite_link`, `reset_link`, `refresh`, `google` (later) |
| From where | `ip_address` | INET | yes | real client IP (§8.1) |
| | `ip_country` | CHAR(2) | yes | `CA` |
| | `ip_region` | VARCHAR(100) | yes | `ON` |
| | `ip_city` | VARCHAR(100) | yes | `Mississauga` (approx.) |
| Device | `browser` | VARCHAR(64) | yes | `Chrome 131` |
| | `os` | VARCHAR(64) | yes | `Windows 11` |
| | `device_type` | VARCHAR(16) | yes | `desktop` / `mobile` / `tablet` / `bot` / `unknown` |
| | `user_agent` | VARCHAR(512) | yes | full header, truncated to 512 — for disputes |
| | `trusted_device` | BOOLEAN | yes | valid device-trust cookie present |
| Session | `session_ref` | CHAR(16) | yes | first 16 hex of SHA-256 of the refresh token's unique id — links sign-in → refresh → sign-out without storing the token |
| Context | `host` | VARCHAR(255) | yes | `demo.truckerp.me` |
| | `request_id` | VARCHAR(64) | yes | correlation id from the request, if present |
| | `actor_tenant_user_id` | BIGINT | yes | who performed it when it isn't the person themself (admin suspends, changes role, sends invite) |
| | `details` | JSONB | yes | small per-type extras only (§6). Never secrets |

**Constraints**
- `CHECK (outcome IN ('success','failure','info'))`
- `CHECK (outcome <> 'failure' OR failure_reason IS NOT NULL)`
- `CHECK (event_type ~ '^[a-z_]+$')` (catalog enforced in code, not DB, so new types need no migration)

**Indexes**
- `(tenant_id, occurred_at DESC)` — company-wide log page
- `(tenant_user_id, occurred_at DESC)` — a person's Account & security panel
- `(email_entered, occurred_at DESC)` — attacks on unknown/known emails
- `(event_type, occurred_at DESC)` — filter by type
- `(ip_address, occurred_at DESC)` — "everything from this IP"

**Append-only protection:** trigger rejecting `UPDATE`; `DELETE` allowed only for the retention job role (or rejected entirely and purge done by partition drop — decide in Phase 1; partitioning by month is an option once volume justifies it).

**Plus on `tenant_users`:** `last_sign_in_at TIMESTAMPTZ NULL` — updated on `sign_in` success only (same transaction as the event write where possible).

## 6. Event type catalog

| `event_type` | Outcome(s) | Emitted from (today's code) | `details` |
|---|---|---|---|
| `sign_in` | success / failure | `auth.py` `login` (password step) | — |
| `sign_in_otp_sent` | info | `login-step-up/issue` | — |
| `sign_in_otp` | success / failure | `login-step-up/verify` | — |
| `sign_out` | info | `auth.py` `logout` | — |
| `session_refreshed` | success / failure | `auth.py` `/refresh` | **sampled/optional** — see §12 |
| `session_revoked` | info | session_version bump (password change, suspend) | `{"reason": "password_changed"}` |
| `account_locked` | info | password fail streak reaches lock | `{"failures": 5}` |
| `account_unlocked` | info | admin unlock tool / step-up unlock | — |
| `password_reset_requested` | info | `forgot-password` (account exists) | — (unknown email → no row, see §7 note) |
| `password_reset` | success / failure | `reset-password` | — |
| `password_changed` | success / failure | change-password (self) | — |
| `password_set_by_admin` | success | people_account admin paths, if any | — |
| `invite_sent` | info | people_account invite | `{"role": "DISPATCH"}` |
| `invite_accepted` | success / failure | `auth.py` accept-invite | — |
| `account_suspended` | info | people_account suspend | — |
| `account_reactivated` | info | people_account reactivate | — |
| `role_changed` | info | role/RBAC change for a login | `{"from": "DRIVER", "to": "DISPATCH"}` |
| `trusted_device_added` | info | login with `trust_this_device` | — |
| `trusted_device_cleared` | info | logout clears trust cookie / admin clears | — |
| `account_created` | info | owner seed at provisioning; invite creates login | `{"source": "signup"}` / `{"source": "invite"}` |

Later (not now): `google_sign_in`, `mfa_enrolled`, `api_token_created`.

## 7. Failure reason catalog

`wrong_password` · `unknown_email` · `account_locked` · `account_suspended` · `account_disabled` · `workspace_inactive` · `no_password_set` · `otp_wrong` · `otp_expired` · `rate_limited` · `human_check_failed` · `token_invalid` · `token_expired` · `invite_expired` · `password_policy` · `internal_error`

Note on `unknown_email`: the **login page response** stays generic (no "this email doesn't exist" to the visitor). The log row is for the company's admins only.
Forgot-password for an unknown email: write **no** row (prevents inbox-spam noise); rate limits already cover abuse.

## 8. How each field is captured

### 8.1 IP address — real client, not nginx
- nginx already sends `X-Real-IP` and `X-Forwarded-For` (`nginx.conf`).
- **Current gap (existing bug, affects rate limits today):** uvicorn runs without `--proxy-headers`/`--forwarded-allow-ips` for the nginx container (`Dockerfile` CMD), so `request.client.host` is nginx's container IP. `app/utils/rate_limit.py::_client_ip` uses it → every visitor shares one IP rate-limit bucket.
- Fix without touching Dockerfile/compose (protected config): one app helper `client_ip(request)` that trusts `X-Real-IP` **only when** `request.client.host` is in a configured trusted-proxy list (the docker network range), else uses `request.client.host`. Used by rate limits and the event log alike.

### 8.2 Browser / OS / device type
- From the `User-Agent` header. Parse to `browser` (name + major version), `os`, `device_type`.
- Library choice is a **requirements change** (e.g. `ua-parser` / `user-agents`) → needs owner approval. Fallback if not approved: a small in-house parser for the common cases (Chrome, Edge, Firefox, Safari; Windows, macOS, iOS, Android, Linux; mobile/tablet hint), everything else `unknown`. Full `user_agent` is always stored, so data can be re-parsed later.

### 8.3 Location
- From `ip_address` using **MaxMind GeoLite2-City** (free, offline file, no per-request external call, no IP sent to a third party).
- Needs: the `maxminddb`/`geoip2` package (**requirements change**), a free MaxMind licence key, and a monthly refresh of the `.mmdb` file (where it is stored is a deploy decision → owner approval).
- Lookup failure / private IP → columns NULL. Never blocks a sign-in.
- Until approved, Phase 1 ships with location columns present but NULL.

### 8.4 Session reference
- `session_ref` = first 16 hex of SHA-256 of the refresh token's unique id (`jti`; add one if the token has none). Lets the UI group sign-in → refresh → sign-out. The token itself is never stored.

### 8.5 Trusted device
- `trusted_device = verify_login_trust_cookie(...)` result (already computed in `login`).

## 9. Write path

- One service: `app/services/tenant_auth_events.py` → `record_auth_event(tdb, *, request, event_type, outcome, ...)`. It builds IP / UA / host / request_id itself from `request`, so callers pass only the business facts.
- **Never blocks auth.** Event write failure → log a warning, sign-in continues. (A missing log row is better than a locked-out user.) Exception: none in Phase 1.
- Same tenant DB session as the auth action where one exists; otherwise its own short session.
- Sign-in failure for an unknown email: still writes (with `tenant_user_id` NULL) — that's how attacks become visible.
- Must not add noticeable latency: one INSERT; geo lookup is in-memory from the mmdb reader.
- Platform-mode legacy tenants (if any remain): same writes into their tenant DB — the log is tenant-side regardless of auth mode.

## 10. Read side (UI + API)

**API (tenant, authenticated, permission-gated — §10.4):**
- `GET /api/v1/people/auth-events` — company-wide; filters: date range, person, email, event_type, outcome, IP; paged (cursor by `occurred_at,id`).
- `GET /api/v1/people/{person_id}/auth-events` — one person.
- Export CSV (Phase 3).

**10.1 People → Monitor → Sign-in log** (page exists, placeholder today)
Columns: When · Person (or email typed) · Event · Result (+ reason) · Method · IP · Location (approx.) · Browser / OS · Device. Default filter: last 7 days, all sign-in-type events. Row click → detail drawer with every field incl. full user agent and `details`.

**10.2 Person page → Account & security**
That person's last 50 events + "Last sign-in" + current lock state (existing panel).

**10.3 People list → Last sign-in column** from `tenant_users.last_sign_in_at` ("—" if never).

**10.4 Who can see it** (RBAC — decide in Phase 2)
- Owner / admins: everything.
- HR / managers: maybe sign-in only, no IP? (decision)
- Everyone: their own sign-in history ("was this you?") — recommended.

## 11. Privacy & retention

- In Canada (PIPEDA) an IP address is personal information; the log is personal data.
- **Retention:** proposed 12 months, then purge (decision). Purge job deletes `occurred_at < now() - retention`.
- Never stored: passwords, OTP codes, tokens, reset/invite links, session ids, cookies.
- `details` JSON reviewed per event type — no free text from users.
- A person's rows are kept after their account is removed (history), until retention purges them.

## 12. Volume & performance

- Sign-ins are low volume. `session_refreshed` is not: one per access-token refresh per open tab. Options: (a) don't log refreshes; (b) log only refresh **failures**; (c) log successes at most once per session per hour. **Recommended: (b)** in Phase 1.
- Indexes in §5 cover all list filters. Monthly partitioning only if a company exceeds ~ millions of rows.

## 13. Migration notes

- Tenant migration, both lineages per project rule: DDL module `alembic_tenant/tenant_auth_events_ddl.py` + sibling revisions `tenant_auth_events_x5` (new-tenant line) and `tenant_auth_events_fmp` (legacy line) — **never apply both** to one DB. Update `settings.tenant_alembic_target_rev` pin to the new x5 revision for new tenants.
- Includes `ALTER TABLE tenant_users ADD COLUMN last_sign_in_at TIMESTAMPTZ NULL`.
- No backfill (no history exists). Existing tenants migrate one at a time with backup first (standard tenant migration procedure).

## 14. Phases (each needs owner GO)

| Phase | Scope | Needs |
|---|---|---|
| **0** | Fix real client IP (`client_ip` helper, trusted proxy) — also fixes shared rate-limit bucket | app code only |
| **1** | Table + `last_sign_in_at` migration; `record_auth_event` service; emit `sign_in`, `sign_in_otp*`, `sign_out`, `account_locked/unlocked`, `password_reset*`, `password_changed`, `invite_*`, `account_suspended/reactivated`, `account_created`; in-house UA parsing; location NULL | tenant migration approval |
| **2** | Sign-in log page, person panel, Last sign-in column, read API, RBAC rules | UI + RBAC decisions |
| **3** | GeoLite2 location; UA library (if approved); CSV export; retention purge job | requirements + deploy approval |
| **4** | Move failed-login history from platform (`platform_login_failure_events`) into the company log; lockout reads company data | auth change approval |
| **5** | Alerts (new device / new country sign-in email to the user), "was this you?" | product decision |

## 15. Test plan

- Unit: each event type writes the right row; failure reasons; no secret ever in any column (assert on password/token/OTP strings); event-write failure doesn't break login.
- Isolation: same email in companies A and B — a sign-in at A writes only to A's DB; B's log unchanged.
- IP: behind nginx, logged IP = the browser's real IP, not the nginx container's; spoofed `X-Forwarded-For` from outside is ignored.
- Real browser on playground: sign in, wrong password ×N (lock), unlock, reset password, invite accept, suspend → every row visible on the Sign-in log page with correct person, IP, browser, device; People list shows Last sign-in.
- Retention purge removes only rows older than the limit.

## 16. Open decisions (owner)

1. Retention period (proposed 12 months).
2. Who sees the log (owner/admins only? HR? each person sees their own?).
3. Refresh logging option (proposed: failures only).
4. UA parsing library vs in-house; GeoLite2 adoption (both are requirements/deploy changes).
5. Phase 0 (real IP fix) — do it first, independent of the rest?
