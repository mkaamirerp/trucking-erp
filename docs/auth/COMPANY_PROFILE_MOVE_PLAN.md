# Company profile → company database: plan (TODO identity step 7)

Status: **PLAN ONLY, 2026-11-13. No code. Needs owner approval before any build.**
Rule being implemented: `docs/auth/TENANT_IDENTITY_MODEL.md` §4 "Company profile — LOCKED 2026-11-12".

Platform keeps: owner profile (`platform_owner_profiles`) + company name (`platform_tenants.name`).
Company DB owns: the company's own address (**separate from the owner's address and optional** — see below), company phone/email, USDOT, MC, CVOR, operator licence, HST, W9, and the (editable) company name.
Sync is one-way company → platform: rename → `platform_tenants.name`; owner's own name/phone → `platform_owner_profiles` (email only after verification).

Starting state (after signup change, `cac586e`): signup writes **no** `platform_company_profiles` row. Company setup creates it. Live data: 2 rows (`lived39286`, `liveaae740`), both `setup_completed_at IS NULL`; no completed profile exists anywhere.

## 1. Every reader / writer of `platform_company_profiles`

| Where (file:function) | R/W | What it needs from the profile | Switch to |
|---|---|---|---|
| `routers/public_signup.py:company_setup` | W (create/update, sets `setup_completed_at`, calls `provision_tenant_db`) | all fields; tenant.country_code | tenant `company_profile` upsert (see §3) |
| `routers/public_signup.py:company_setup_prefill` | R | name, owner email/phone, address if row exists | tenant row (+ platform owner profile for owner email/phone) |
| `routers/public_signup.py:upload_w9_document` / `download_company_setup_document` | R/W `w9_storage_key` (also `PlatformOnboardingPayload`) | W9 key, ownership check of the key | tenant row only; payload fallback dies with the payloads table |
| `routers/me.py:_account_setup_missing`, `get_me` | R | address complete? USDOT for US; `company_profile` block | tenant row (me already has a tenant session for tenant-mode) |
| `routers/auth.py` (~310 login payload, ~618 invite accept, ~940 login) | R (`selectinload(company_profile)`, `company_profile` block in response) | legal name + address for the session payload | tenant row for the payload block; drop the eager load |
| `deps/auth.py:get_current_user` (~114) | R (eager load on **every authenticated request**) | nothing real (only loaded to feed `/me`) | drop the eager load (perf win) |
| `routers/tenant_admin.py:get_company_profile` (+ fallback that builds a row from an onboarding payload, ~150-167) | R/W | all fields, completeness flags, `has_w9_file` | tenant row; remove payload fallback |
| `routers/admin_onboarding.py` (~300) | R | `address_country`, `address_region` (applicant tax/region defaults) | tenant row (it already has a tenant session) |
| `services/company_contact.py:get_canonical_company_contact_for_documents` | R | legal name, address, phone, email → `DocumentContactResult` (no app callers today; contract for invoices/pay stubs/PDFs) | tenant row, same result type |
| `services/load_parser_tenant_identity_exclusion.py` (`load_platform_tenant_with_company_profile`, `build_..._for_tenant`, cache) — **Load module** | R | names, MC, USDOT, phones, emails, address street/city/postal → exclusion lists for the rate-con parser; also tenant name | tenant row + `platform_tenants.name`; callers `load_document_parse_rate_con._load_tenant_identity_exclusion` and `load_parser_openai_handoff_v2` |
| `models/platform.py:PlatformCompanyProfile`, `PlatformTenant.company_profile` | model | — | removed last (§6) |
| Frontend: `api.ts` (`/company-setup*`, `/me.company_profile`, `getCompanyProfile`), `CompanySetupPage`, `AdminCompanyProfilePage`, `useMe`, `App.tsx` (setup redirect), `SignupPage` | R/W via the endpoints above | response shapes unchanged | **No contract change**: endpoints keep their paths and shapes; only the data source moves |

Alembic references: platform `0011/0012/0023` (table + phone/email), legacy `alembic/versions` (history only).

## 2. Proposed tenant table `company_profile` (exactly one row)

One tenant revision on the single line, after `f03_custody_event_corrections_x5` (`pc01_payee_compensation` stays parked in `pending/` and is re-parented after this one when both are approved). Update the pin in `app/core/config.py`. No sibling revisions (FMP line is retired).

Columns, 1:1 from `platform_company_profiles`: `id` PK, `tenant_id` (NOT NULL, unique → one row), `legal_name` (255, NOT NULL), `address_street/city/region/postal/country` (**nullable** here: the row exists from provisioning, before setup), `company_phone`, `company_email`, `usdot_number`, `mc_number`, `cvor_number`, `operator_license`, `hst_number`, `w9_storage_key`, `w9_original_filename`, `setup_completed_at`, `created_at`, `updated_at`. Plus a check/unique constraint so a second row is impossible.

Row lifecycle: created at tenant provisioning with `legal_name = platform_tenants.name`, address NULL, `setup_completed_at` NULL. `/me` "setup required" = address missing (or USDOT missing for US) — same rule as today.

Data copy platform → each company DB: a tenant migration cannot (and must not) read the platform DB, so a separate idempotent backfill tool (pattern of `tools/backfill_tenant_person.py`, run in the API container, one tenant at a time, upsert by `tenant_id`): for each tenant, copy its platform row if present, otherwise create the row from `platform_tenants.name`. Today that is 2 rows + the tenants without one. Backfill logs source/target counts and field-level diff; re-runnable.

## 2b. Owner profile = the owner's People record (LOCKED 2026-11-12, Amir)

Every person in a company has a profile: their `people` row. The owner is a person, so **his People record is his profile**; the platform owner profile is only a billing copy of it.

| Owner's `people` row (company, master) | → one-way | `platform_owner_profiles` (billing copy) |
|---|---|---|
| `first_name`, `last_name` | → | `first_name`, `last_name` |
| `email` | → only after verification | `email`, `email_normalized` |
| `phone` | → | `phone` |
| `street_address`, `city`, `region`, `postal_code`, `country` | → | **new columns** `address_street`, `address_city`, `address_region`, `address_postal_code`, `address_country` (nullable) |

- Needs one **platform migration**: add the 5 nullable address columns to `platform_owner_profiles`.
- **Postal code / ZIP:** one column (`postal_code`) for both. Label and validation follow the country: Canada → "Postal code", `A1A 1A1`; United States → "ZIP code", `12345` or `12345-6789`. `region` shows as "Province" (CA) / "State" (US). Same rule on the People screens.
- The company's own profile (company address, USDOT, MC, CVOR, HST, W9) is **not** the owner profile and is never synced; only the company name goes up (§3.1).

## 3. One-way sync company → platform (where the hooks go)

1. **Company rename**: the single write path for `legal_name` (the profile save used by `/company-setup` and `/admin/company-profile`) updates the tenant row, then, in the same request after the tenant commit, updates `platform_tenants.name` (platform session, name only) and calls `invalidate_load_parser_tenant_identity_cache(tenant_id)`.
2. **Owner edits his own People record (name, phone, address; email after verification)** — fields per §2b: hook in the People update path (`services/people_workspace.py`, the person update that already knows which person is the owner: `tenant_users.workspace_role`/`platform_tenant_user_map` + `platform_tenants.owner_profile_id`) → update `platform_owner_profiles.first_name/last_name/phone`. Email is pushed only after the existing email-verification flow completes, never on a plain edit.
3. Failure handling: platform write is best-effort after the tenant commit (log + retry marker); a platform outage must never fail or roll back the company's own save. A small reconcile command (compare names/owner fields, report drift) is part of the build.
4. Nothing else goes up; nothing comes down. No platform → tenant reads of profile data after the move.

## 4. Order of switching (each step independently shippable and revertable)

0. Approvals: Amir approves this plan; **Load-module owner approval for the parser change** (AGENTS.md STOP gate: shared Load consumer).
1. Tenant migration + pin bump; provisioning seeds the row; backfill tool; verify counts. Platform table still the source of truth.
2. Tenant-side profile service (read/upsert/completeness) with unit tests. Writers dual-write for the transition: `/company-setup` and `/admin/company-profile` write tenant (primary) and platform (until step 7).
3. Switch low-risk readers: `/me`, `auth.py` payload block, drop eager loads in `deps/auth.py`/`auth.py`; `/company-setup/prefill`, W9 upload/download; `/admin/company-profile`; `admin_onboarding` country/region.
4. Switch `company_contact` (documents). Must keep the "complete or not ready, never fall back to platform/owner data" rule.
5. Switch the **load parser exclusion** (Load module): read the company profile from the `tenant_db` session the parser already has, names also from `platform_tenants.name`; keep the cache + invalidation on save/rename.
6. Turn on the sync hooks (§3).
7. After a soak period and owner approval: stop dual-write, drop the `PlatformTenant.company_profile` relationship, drop table `platform_company_profiles` by its own platform migration (together with the old signup tables already queued).

## 5. Risks

| Risk | Mitigation |
|---|---|
| Documents print the wrong/blank company | `company_contact` returns `is_document_ready=False` with `missing_fields` when the tenant row is incomplete; never falls back to platform/owner data; golden tests per tenant (two tenants, assert each prints only its own name/address). Backfill diff must be clean before step 4. |
| Parser stops excluding the company's own identity (Load module) | Exclusion always includes `platform_tenants.name` even if the tenant row is missing; `_exclusion_lookup_failed` path unchanged; parser tests (`test_load_parser_tenant_identity_exclusion.py`, `..._cache.py`) run against tenant-DB fixture; cache invalidated on save/rename; switch last, behind owner approval. |
| Tenant DB unavailable breaks login/`/me` | Login payload block degrades to `company_profile: null`; setup gate fails open only for display, never grants access. |
| Public company-setup endpoints (no session) need a tenant DB session | Resolve tenant from host (existing `_tenant_from_host_for_company_setup`) then `open_tenant_session_by_id`. |
| Name drift platform vs company | One write path (§3.1) + reconcile command; platform name is only ever a copy. |
| Tenant isolation | Every query filters `tenant_id`; unique one-row constraint; tests with two tenants in one DB fixture. |
| W9 files | Storage key/location unchanged (`company_docs/<slug>`); only the owning row moves; download keeps the "key must be referenced by the profile" check. |
| Data loss on rollback of the migration | Dual-write window keeps the platform table complete until step 7; downgrade only after reverting readers. |

## 6. Test plan

- Unit: tenant profile service (create/upsert/completeness, one-row constraint); sync hooks (rename, owner name/phone; email not pushed without verification; platform failure does not fail the tenant write).
- Contract: `/me`, `/company-setup/prefill`, `/company-setup`, W9 up/download, `/admin/company-profile`, login payload — response shapes identical before/after (snapshot).
- Cross-module: `company_contact` golden outputs; parser exclusion golden outputs (names/MC/USDOT/phones/emails/address) identical to today's for a seeded tenant; two-tenant isolation tests.
- Migration: build empty DB to the new pin and diff the schema dump; upgrade `lived39286`/`liveaae740` copies; downgrade/upgrade round trip.
- Backfill: idempotent re-run; counts + field diff report = zero.
- Live (curl + mail.tm): signup → company setup → `/me` clean → rename company → `platform_tenants.name` changed, nothing else on platform changed.

## 7. Rollback

Steps 1-6 are additive: revert the code commit(s) to return readers to the platform table (still complete due to dual-write). The tenant migration downgrade drops only the new table. Step 7 (drop of `platform_company_profiles`) is the only irreversible step: take a `pg_dump -Fc` of the platform DB first and run it only after owner approval and a clean soak.

## 8. Decisions needed

1. Approve the plan and the order (especially step 5, Load-module parser change).
2. Confirm: tenant row created at provisioning with the company name (address NULL) — vs created only at company setup.
3. Confirm best-effort sync with reconcile command (vs a durable outbox table in the tenant DB).


## 9. Owner address vs company address (decided 2026-11-13)

- **Owner address is collected at signup** (`/create-workspace`, required, country-aware postal/ZIP). It travels in the signed `wi_draft` cookie (nothing stored before OTP) and `/verify-otp` writes it to `platform_owner_profiles.address_*` **and** the owner's `people` row (`street_address/city/region/postal_code/country`). It is the platform owner's billing identity.
- **Company address is separate and optional.** It is the company's own address (it can differ from the owner's; a company may later have several locations). On first open of `/account-setup` (no company address saved) the form starts filled with the owner's address, read from the owner's People row via authenticated `GET /api/v1/me/owner-address` (the public prefill never returns it); all fields stay editable. Once any company address value is saved it is shown as saved and never overwritten by the owner's. Saving writes only `platform_company_profiles`; the owner's People row and platform owner profile are not touched.
- **Company setup is not a gate.** No required fields (address, USDOT, MC, tax/HST, CVOR, W9). `/company-setup` accepts partial data (blank address stored as empty strings; the platform columns stay NOT NULL, no migration) and `/me` always reports `requires_account_setup=false`.

## 10. Built 2026-11-13 (steps 1-2; owner decided: wipe all tenants, no backfill)

- Tenant revision `cp01_company_profile` (after `f03_custody_event_corrections_x5`; pin in `app/core/config.py` and `scripts/demo_clone_runner.py` updated) creates `company_profile` (one row, unique `tenant_id`, address columns nullable). Row is created at provisioning (`legal_name` = company name, rest empty).
- `/company-setup`, `/company-setup/prefill` and the admin `GET /admin/company-profile` (Company Profile page) now read/write the company database via `app/services/company_profile.py`. No owner/payload fallbacks on the admin page: the company's own values only.
- TEMPORARY: `/company-setup` also mirrors the saved values to `platform_company_profiles` so the remaining readers (login payload, `/me`, onboarding defaults, `company_contact`, load-parser identity exclusion) keep working. Step 3 switches them and removes the mirror and the legacy table. W9 upload/download still uses the platform table.
- Existing company databases created before this revision have no `company_profile` table (they are to be dropped).

## 11. Step 3 built 2026-11-13: every reader now uses the company database

- Switched to `company_profile` (company DB): `/api/v1/me` and `/auth/me` company_profile block, onboarding invite country/region defaults, `company_contact.get_canonical_company_contact_for_documents`, load-parser identity exclusion (`load_platform_tenant_with_company_profile`; same signatures, cache and tests), W9 upload/download (key must match the company row), `/company-setup` (+prefill), admin `/company-profile`. Shared reader: `app/services/company_profile.fetch_company_profile` (detached snapshot; logs and returns None if the company DB cannot be read).
- Removed: the temporary mirror to `platform_company_profiles`, the `PlatformTenant.company_profile` relationship and its eager loads, the onboarding-payload W9 path.
- Legacy table dropped 2026-11-13 (owner approved): platform revision `0048_drop_platform_company_profiles` (downgrade recreates the empty table only; downgrade not exercised), `PlatformCompanyProfile` model removed, one-off storage tool and RBAC test bootstrap adjusted. pg_dump before: `backups/pre_drop_pcp_*` (not committed).
- NOT done: step 4 (owner details duplicated in `platform_users`).
