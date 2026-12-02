# Platform — MASTER

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../architecture/GOLDEN_RULES.md).

> **TruckERP constitutional compliance:** This MASTER is governed by the [Six Golden Rules](../architecture/GOLDEN_RULES.md): Single Source of Truth, Domain Ownership, Centralized Authorization, Workflow Eligibility, Immutable History. The [DB integrity register](../reports/db-integrity/MASTER.md) is investigation evidence, **not fix authorization**. No module-specific rules may override the constitution.
>
> **Module-specific application:** Platform owns platform identity, billing/membership and tenant provisioning metadata; individual tenant operational records/auth stay isolated in each tenant database except specifically approved billing profile fields. Verify platform vs tenant DB routes, source ownership, tenant creation seeds, audited changes and destructive operations.



**Authority:** Sole current Platform documentation under `docs/platform/`. Reconciled against repository code, 2026-11-15. "Implemented" means code exists, **not** proof of deployment, applied migrations or live acceptance. Keep completed work brief; explain unfinished requirements. This file does not authorize code or data changes.

## 1. Owner's governing isolation rule

**Platform, Platform Admin, and platform users are isolated within Platform. Every tenant has its own database, People, users, passwords, authentication, permissions, operations and tenant-local audit. No tenant operational data or user-directory details are copied to Platform.** Approved Platform exceptions are the designated tenant administrator's billing/membership profile **and centrally managed authentication security metadata** (signup tokens/OTP; existing tenant login failures, challenges, security throttling and support unlock state). Tenant login passwords and primary identity records stay in the tenant database. Platform credentials do not grant tenant access; tenant credentials do not grant Platform Admin access.

Platform maintains its own tenant registry, provisioning/routing metadata, plans, subscriptions, billing/membership records, and pre-tenant signup verification. **Centralized login-security state is intentional** so Platform support can diagnose sign-in problems and unlock a tenant account's security lock when authorized; it does not become the tenant's primary user database or replace the tenant's own audit trail. Other cross-boundary data flows remain reconciliation work. Never disable security controls merely to claim compliance.

## 2. Implemented — short definitions

| Component | Current code |
|---|---|
| Platform registry | `platform_tenants`: slug, state, database location/provisioning, plan and selected configuration |
| Platform users/admins | `platform_users` and `platform_admins`, independent of tenant `tenant_users` |
| Admin authentication | Password → mandatory emailed code → separate HTTP-only signed `platform_admin_session`; login/resend/verify/logout/me routes |
| Admin console | Apex-only `/platform` shell; tenant list/detail, provisioning actions, login-failure diagnostics, testing/unlock and booking-broker screens |
| Owner billing profile | `platform_owner_profiles` stores contact fields with **no tenant login password**; `platform_subscriptions` stores plan/status |
| Tenant provisioning | Creates isolated tenant database, runs tenant migrations, seeds first tenant Person/user and company profile; records READY/ERROR; retry endpoints |
| Signup and login security | Platform-side pre-tenant signup tokens/OTP and centrally managed existing-tenant login challenges, failed-attempt monitoring, throttling and authorized support unlock; tenant passwords/users remain tenant-local |
| Cleanup | Expiry cleanup for certain Platform signup/login scratch records |
| Additional existing features | Platform-wide broker reference/merge, sanitized extraction patterns, integration-secret storage and mailbox index; review these separately against the isolation rule |

**Code anchors:** `app/models/platform.py`, `platform_admin.py`, `platform_integration.py`, `platform_extraction_learning.py`; `app/routers/platform_tenants.py`, `platform_admin_auth.py`, `platform_diagnostics.py`, `platform_testing.py`, `platform_global_booking_brokers.py`, `platform_extraction_learning.py`; `app/services/tenant_provisioning.py`, `owner_profile_sync.py`, `platform_admin_session.py`; `apps/web/src/lib/platformAdminFetch.ts`; `apps/web/src/pages/Platform*Page.tsx`.

**Retired architecture:** Platform-wide company-user mappings and memberships were dropped in `alembic_platform/versions/0049_drop_legacy_platform_login_tables.py`; the old platform company profile was removed in `0048_drop_platform_company_profiles.py`. Company login must not be reconstructed through `platform_users`. Historical `X-Platform-Admin-Key` browser guidance is superseded by the session-based login code.

## 3. Unfinished — design and acceptance requirements

### A. Bring the implemented data flow into compliance with isolation (first priority)

**Audit first, then owner-approved changes in small reversible slices.** Centralized tenant-login security is **approved and must be preserved**. Examine other Platform tables/services for unapproved tenant-origin data or operations:

1. **Approved centralized authentication security.** `platform_login_password_fail_streaks`, `platform_login_failure_events`, `platform_login_otp_challenges`, relevant `platform_otp_tokens` and `platform_login_unlock_step_up_pending` are intentional Platform security/support facilities. They protect existing tenant sign-in, track lock/challenge state and enable authorized troubleshooting/unlock. **Keep them on Platform**; they are not tenant user accounts and must not be misclassified as a migration-to-tenant TODO. Store only necessary security metadata, protect access, audit support unlock actions, and never copy tenant operational records. Each tenant has a separate local audit system for its own events.
2. **Tenant integration credentials.** `tenant_integration_secrets` currently stores encrypted company integration credentials on Platform. Trace reference IDs, encryption/decryption, key rotation, API/webhook consumers and backup behavior. Tenant credentials must remain tenant-owned under the new rule; require a tested migration and secret rotation/revocation plan.
3. **Global broker and extraction learning.** Existing global booking-broker directory/merge and sanitized extraction patterns need explicit classification: independent Platform-owned public/reference data versus tenant-derived business data. Sanitizing a tenant-derived pattern alone does **not** authorize tenant-to-Platform transfer. Audit original sources, write paths and read-side effects before retaining or relocating.
4. **Onboarding token lookup and intake.** Platform carries signup intake/OTP and an onboarding token-to-tenant/application lookup. Distinguish **pre-tenant signup** (Platform business process) from an existing tenant's applicant and document records. Review payload fields, token routing, retention and security before deciding which tenant references belong outside the company DB.
5. **Tenant registry settings.** `platform_tenants` includes tenant setup modes, document-request expiry, broker auto-create, privacy/email settings and module flags along with legitimate routing/billing/provisioning facts. Identify actual owners and consumers. Keep billing/entitlement and routing facts on Platform; move company-operational preferences only through a reviewed migration.
6. **Authorized billing administrator.** `owner_profile_sync.py` currently copies selected owner People contact fields to `platform_owner_profiles` and does not automatically sync email. The new rule permits only the designated administrator's billing/membership profile. Define designation, verification, transfer, replacement and permitted fields; no general People synchronization or login linkage.
7. **Legacy login mode.** `PlatformTenant.tenant_auth_mode` still has a `platform` default/comment in ORM code. Check migrations, provisioning and actual live values; do not revive retired platform-mode company login.

**Acceptance:** inventoried table-by-table ownership, all producers/consumers and runtime revisions; centralized security state retained as an approved exception; no unapproved tenant operational/user-directory or integration-secret data stored centrally; tenant-local audit remains independent; support actions appropriately authorized/audited; owner-approved migrations (if needed) have rollback, isolation tests and no history loss.

### B. Platform Admin and platform users

**Built foundation:** separate password + emailed OTP, admin-only session cookie, failed-login protection, Platform admin auth events and basic tenant administration screens. **Deployment status remains unverified**; check platform migration `0050_platform_admin_login_tables.py`.

**Upcoming design:** Platform user/admin invitation or creation, account disable/reactivate, password recovery and mandatory security controls; roles/privileges separating super-admin, operations, support and billing; explicit authorization for sensitive tenant provisioning, unlocking, plan/billing and data-recovery actions. Admin sessions must be revoked/rotated appropriately on password or privilege changes; ensure OTP retry, expiry, Turnstile and lock protections. Platform operator activity audit must be independent of tenant user login records.

**Acceptance:** no tenant login grants platform rights, no platform account grants tenant access, every admin route is properly permission-gated and audited, and account suspension/session revocation is tested.

### C. Plans, billing, membership and tenant lifecycle

`platform_subscriptions`, plan fields and owner profiles are **schema foundations**, not evidence of a complete billing product. Define the actual plan catalogue, package/module entitlements, billing accounts, trial lifecycle, renewal, invoice/payment integration, failures, cancellation, downgrade, suspension, reactivation and audit. Each tenant has **one designated billing/membership administrator profile** under the approved exception; define whether multiple companies share a billing contact and how verified handover works.

Keep platform **commercial membership** separate from company **employee/People membership**. A billing contact's Platform record never becomes a tenant credential or grants roles. Changes to company local People/profile remain tenant-side; only approved billing fields are exchanged under a controlled interface.

**Acceptance:** predictable trial/expiry and entitlement enforcement without copying People, correct billing administrator handover, no tenant data visibility from a Platform subscription record, reversible subscription state changes and audit.

### D. Tenant creation, migrations and production operations

**Two independent Alembic tracks:** `alembic_platform.ini` (Platform) and `alembic_tenant.ini` (each isolated company). Verify target and deployed heads/schema before changes. Never assume legacy reports, generated snapshots or database stamps reflect live truth. No unverified `stamp head`, ad hoc `DROP`, schema repair or cleanup against customer/demo data.

**Provisioning target:** unique slug/DB, safe credentials, database creation and tenant migration, strict schema validation, first tenant Person/login + company profile, READY only on success, and idempotent retry/resume/cleanup after partial failure. The current router can fall back to admin DB credentials if tenant app credentials are absent: review and remove unsafe production reliance only by approved change. Test fresh database and upgrade from supported old revisions in a disposable environment; retain backups/rollback evidence.

**Migration safety:** one verified migration head per track (or intentionally controlled branches), no missing dependencies, duplicate migrations, reintroduced legacy tables or out-of-order tenant upgrades. Operators must validate the maintained `scripts/tenant_upgrade_head.sh` wrapper and `ALEMBIC_TENANT_DATABASE_URL` before a tenant upgrade; do not blindly run historical Alembic commands from removed runbooks.

**Secrets & deployment:** production DB secrets use reviewed AWS SSM startup procedure (`scripts/start_api_with_ssm.sh`); never include secret values in docs/logs. Nginx frontend assets are copied from built `apps/web/dist` into the image: restarting nginx without rebuilding may serve old JS. Verify the current web reload/rebuild script and deployed artifact before declaring success.

**Acceptance:** no cross-DB migration or credential leakage, reproducible provisioning + retry, deployed schema verification, recoverable partial failures and correct UI image version.

### E. Tenant safety, audit, storage and route boundaries

Tenant audit is **tenant-local**, separate from Platform Admin audit and the Platform's approved centralized login-security diagnostics. Preserve existing `tenant_audit_logs` until a read-only audit proves the need for a tenant-wide append-only contract, safe writer, actor/correlation, redaction, RBAC read access, retention and compatible migration. Do **not** copy tenant audit trails into Platform.

Tenant records must remain tenant-scoped in read/write/delete paths and FK integrity. Old composite-FK and driver/load/payroll safety findings are *historical investigation leads*; re-check current code and DB before migrations. Use source-owned tenant document storage and immutable original evidence; approved durable committed files use tenant/module-scoped S3 keys, while uncommitted staging is ephemeral. Complete any remaining Fuel/Load routing only with owner approval.

`/platform` is Platform Admin control plane, `/admin` is tenant company settings and `/operations` is tenant business workflow. Similar UI labels do not grant access across those boundaries.

### F. New Platform capabilities

Keep future Platform products in **this master**, with detailed acceptance criteria until code/owner decisions establish them and only a brief definition afterward. Do not create separate competing architecture plans, migrations or integrations based solely on this document.

**Visual material:** non-Markdown artifacts such as existing security proof text may remain as supporting evidence; they never override this master.

## 4. Scope and change rules

This reconciliation retires older Platform plans, reports, migration runbooks, database snapshots and security guidance as **active architecture authorities**. Their full text remains retrievable in Git history. A deleted historical runbook is **not** permission to run destructive commands reconstructed from it.

Owner-approved architecture is the target; existing code is evidence of current implementation. On conflicts, identify exact source, classify as done/not done/contradiction, and obtain owner approval for code, schema or deployment changes. `AGENTS.md`, `GPTMASTER.md` and module masters remain distinct repository/functional scopes.
