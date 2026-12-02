# TruckERP — Login / Authentication MASTER

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../architecture/GOLDEN_RULES.md).

> **TruckERP constitutional compliance (owner decision 2026-11-21):** The [Six Golden Rules](../architecture/GOLDEN_RULES.md) govern this MASTER. No module-specific text may override Single Source of Truth, Domain Ownership, Centralized Authorization, Workflow Eligibility or Immutable History. The [DB integrity register](../reports/db-integrity/MASTER.md) contains investigation evidence, not authorization to fix.
>
> **Module-specific compliance:** Authentication owns tenant_users credentials, password hashing, sessions and login lifecycle; People owns business human identity. A Person may exist without a login, and employment status is distinct from login status. Do not assume Entra/Azure SSO is currently implemented. Verify tenant isolation, stable Person linkage, account/suspension controls and audit. AGY P1-11 flags single-column FK/uniqueness to investigate in physical tenant DB context.



**Status:** Current code-aligned tenant Login reference and approved identity rules. **Reviewed:** 2026-11-15 on `people-slice-1`. This document is not a deployment certificate or a claim that all security remediation is complete.

**Scope:** Existing company workspace login, identity-to-login linking, password reset, session/cookie lifecycle, abuse controls, and outstanding tenant sign-in logging decisions. **Outside this module:** company Signup/workspace intake (`docs/signup/MASTER.md`), People lifecycle and hiring, Casbin/RBAC policy, and the independent **platform admin** login control plane. Do not mix their credentials, tables, or sessions.

## 1. Authority and implementation boundary

- **Company person:** `people` in each tenant DB is the sole person/contact identity. A job such as DRIVER is a `person_roles` role, not a different login identity. Names and phones come from People.
- **Company login:** `tenant_users` in that company's DB holds `person_id`, normalized sign-in email, password hash, login/workspace statuses, workspace role, session version, reset-token data and theme. `person_id` has **NOT NULL + UNIQUE + FK RESTRICT** to `people.id` in `app/models/tenant_auth.py`. Sign-in email and Person contact email are distinct concepts; they may differ.
- **External vs internal IDs:** `people.user_id` is the stable 24-character external identity in user-facing data; the login JWT `sub` currently contains **`tenant_users.id`**, not `people.user_id`. Internal joins use IDs/FKs, never email matching across tenants. `app/deps/auth.py` constructs the authenticated actor by joining `tenant_users` to `people`.
- **Platform:** `platform_owner_profiles` is an owner-contact record with no login password; `platform_tenants` holds company registration/routing metadata. `platform_users` + `platform_admins` remain **for platform administration only**, not company workspace sign-in. Old company platform-user mappings, memberships and platform company profiles were retired in platform migrations 0048/0049.
- **Company profile:** current company data belongs to tenant `company_profile`. The platform holds only the limited owner profile and tenant name; owner/contact/name sync rules are governed by the approved tenant identity decisions. Never restore retired platform-wide user maps or company credential dual-write.
- **Provisioning:** onboarding/People govern who enters the company and when a person-scoped login may be invited. The token-based `tenant_user_invites` and `POST /auth/accept-invite` mechanism still exists, but its presence does **not** authorize recreating the retired Admin Users invite workflow. Temporary-access invites from People "+ Add person" are the only planned use (owner 2026-11-16; [`../people/MASTER.md`](../people/MASTER.md) §3A).

**Source files:** `app/models/tenant_auth.py`, `app/deps/auth.py`, `app/routers/auth.py`, `app/routers/public_signup.py`, `app/models/platform_admin.py`, `alembic_platform/versions/0049_drop_legacy_platform_login_tables.py`. For People business rules see `docs/people/MASTER.md`.

## 2. Company workspace login: implemented route contract

**Company login is workspace-host-only**: `https://<slug>.<base>/login`; apex `POST /api/v1/auth/login` returns 400 and directs to the workspace. Tenant context derives from the host. The tenant must exist, be `ACTIVE`, and have DB status `READY`. The same email in another company has a separate login/password and cannot be used to sign in here.

| Route | Code-backed responsibility |
|---|---|
| `POST /api/v1/auth/login` | Rate-limit IP and tenant/email; load tenant-local `TenantUser`; check active account/workspace membership; validate password; require configured human check/OTP step-up when armed; issue access and refresh cookies on complete login |
| `POST /api/v1/auth/login-step-up/issue` | Issue email code for an existing password-verified, tenant-bound login challenge |
| `POST /api/v1/auth/login-step-up/verify` | Verify tenant-bound challenge OTP; client then completes `POST /login` using its challenge ID |
| `POST /api/v1/auth/refresh` | Validate refresh-token type, tenant, tenant-user ID, session version and active membership; issue fresh cookies |
| `POST /api/v1/auth/logout` | Clear access, refresh and device-trust cookies; currently **does not** revoke every device's token server-side |
| `GET /api/v1/auth/me` | Use authenticated tenant actor/Person and return user, company and role metadata |
| `POST /api/v1/auth/forgot-password` | Generic response even when account does not exist; tenant-host lookup; rate limits; issue tenant-local hashed reset token and emailed link |
| `POST /api/v1/auth/reset-password` | Validate tenant-local reset token and expiry; change password and bump session version |
| `POST /api/v1/auth/accept-invite` | Consume tenant-user invite token, set password, activate workspace membership and issue cookies; see security caveat below |

**Cookies:** access and refresh are HTTP-only; `secure` is controlled by `settings.secure_cookies`; `SameSite` by `settings.jwt_same_site`. Access cookie path `/`, refresh path `/api/v1/auth/refresh`; domain is computed by the cookie-domain helper. **Do not infer production cookie security configuration from source defaults.** JWTs bind tenant and session version; host/tenant mismatch is rejected.

**Abuse controls implemented:** `app/services/login_password_abuse.py` maintains a **one-hour** password failure streak per tenant/email fingerprint in platform security storage. After **3** verified password failures, configured Cloudflare Turnstile is required before password verification; after **5**, a correct password requires challenge-bound email OTP step-up. Per-IP and per-tenant/email rate limits are separate and live in `app/utils/rate_limit.py`. Success clears the streak. The backend supplies the public Turnstile site key through the tenant public endpoint when configured. No Google sign-in is part of current company authentication.

**Relevant UI:** `apps/web/src/pages/LoginPage.tsx`, `ForgotPasswordPage.tsx`, `ResetPasswordPage.tsx`; `apps/web/src/contexts/AuthContext.tsx`.

## 3. Platform administrator login is separate, not a tenant login mode

Current `app/routers/platform_admin_auth.py` implements `/api/v1/platform/auth/login` (password then email code), `/resend-code`, `/verify-code`, `/logout`, and `/me`. The code always requires the email code before issuing the platform session, uses a **10-minute** code lifetime and **5 wrong-code attempts**, applies throttling and optional Turnstile after password failures, and writes best-effort platform admin security events. `app/services/platform_admin_session.py` issues a separate signed **8-hour** `platform_admin_session` cookie; it is not a tenant access/refresh JWT. Code/table anchors: `app/models/platform_admin.py`, `app/services/platform_admin_login.py`, platform migration `0050_platform_admin_login_tables.py`.

**Code exists ≠ deployed or migration applied.** Platform Admin deployment/SSM/live status is outside this documentation review. Historical `docs/platform/PLATFORM_ADMIN_WEB_SHELL.md` describes an older X-Platform-Admin-Key UI and **must not override the current session-based router**. Do not restore platform API-key login or platform-linked company users.

## 4. Tenant sign-in audit — approved future design, NOT implemented

The separately proposed `tenant_auth_events` company log and `tenant_users.last_sign_in_at` **are not present in the reviewed tenant-auth model/migration tree**. Platform login-failure security events and `platform_admin_auth_events` **are not** a substitute for company-owned sign-in history. Do not present the future tenant event screen as shipped.

**Approved design direction:** company-isolated append-only general event log; one row per event with `event_type`, `outcome`, failure reason, occurred_at, nullable tenant-user/person identifiers, normalized entered email, auth method, IP, client/device/context metadata, optional session correlation, and strictly secret-free structured details. Unknown-email failures may be represented without a Person FK. History is not the `people` master and is not an authorization source. Audit-write failure must not block legitimate sign-in. The UI concept includes company log, Person security history, and a last-sign-in indicator. Preserve historical identities and company isolation.

**Future work (requires separate owner GO):** verify trusted-proxy client-IP extraction; approve table/indices/migration and event emitters; determine RBAC read permissions, retention (12 months was a proposal, not an approved value), whether to record only refresh failures, optional user-agent parsing and approximate location/GeoLite2, exports, purge/alerts and read-side UI. Do not resurrect retired FMP dual-lineage migration instructions or a platform-mode tenant login. The complete old design is recoverable in the Git history of `docs/auth/TENANT_AUTH_EVENTS_DESIGN.md`; this section preserves its business intent without claiming completion.

## 5. Security findings — review queue, NOT implementation authority

Older `AUTH_SECURITY_REVIEW_BACKLOG.md` reviewed an earlier `main` commit and called for work under an **obsolete** platform-linked credential model. That model is retired; **do not execute A3 platform/tenant password-sync work**. Re-evaluate all unresolved security issues against current code before accepting them as confirmed defects.

| Earlier finding | First-pass reconciliation against current code |
|---|---|
| A1 Cookies / logging | **Check effective production settings**; `auth.py` still conditionally logs a dev reset URL when `secure_cookies` is false. Never print tokens in reports |
| A2 Reset-token atomicity | `auth.py` selects hashed token then invokes password update; concurrent single-use safety **needs a focused code/DB test**; not declared fixed |
| A3 Credential synchronization | **OBSOLETE architecture**: company password authority is tenant-local, not dual-written to platform `platform_users` |
| A4 Reset host routing | Tenant-host requirements exist in router; end-to-end middleware/allowlist routing **not validated in this doc pass** |
| A5 Logout/revocation | Current logout clears browser cookies; single-device vs all-device revocation policy and token family handling remain separate owner decisions |
| A6 bcrypt byte length | Investigate real password encoder/validation before changing policy or hashes |
| A7 JWT claims | Current `refresh` and `get_current_user` enforce tenant/session details; complete malformed-token test coverage not verified |
| A8 Invite reactivation | Current `accept-invite` explicitly sets `workspace_status=active`; confirm suspended-user eligibility policy before any adjustment |

No finding here authorizes automatic auth code changes. Fixes require focused evidence, scope and approval. Preserve secure cookie settings and do not weaken tenant isolation to simplify flows.

## 6. Explicitly retired guidance — DO NOT IMPLEMENT

- August 2026 platform-linked identity architecture, `platform_tenant_user_map`, `platform_tenant_members`, cross-tenant credential authority decisions.
- March 2026 `IDENTITY_AUTH_MODEL_REPORT.md` calling `platform_users` the company login master.
- Old Admin Users membership-level invite/username proofs and 0025 username implementation as company onboarding policy.
- Tenant-auth mode cutover operator instructions, `sync_tenant_auth_from_platform`, platform↔tenant password replication/rollback. The associated old runbook contains dangerous obsolete operational steps.
- Historical one-off company profile move plan (steps already completed) and duplicate security audit alias.
- Any old claim that platform administrators use the tenant login endpoint or that browser platform admin calls need the retired `X-Platform-Admin-Key`.

Source-history is retained by Git; historical paths are **not** current implementation instructions.

## 7. Rules for AI agents

1. Read **this MASTER**, current auth code and tests. `AGENTS.md` / `CLAUDE.md` still govern repository scope and work approval.
2. An old report, commit, README or historical design is **evidence only**, never implementation authority. Do not re-create it because a link is broken.
3. If this document conflicts with current code, classify it as *approved target versus shipped behaviour* and **STOP/report**; do not silently change shared authentication, Signup, People, RBAC, Platform Admin, migration or deployment configuration.
4. All authentication changes require explicit owner approval. This first pass is **documentation-only**; no rollout/testing claims.

