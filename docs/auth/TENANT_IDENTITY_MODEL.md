# TruckERP Identity Model — Person, Login, Owner (LOCKED)

**Status:** LOCKED by owner (Amir), 2026-11-12. Implementation follows the work order in §7; each step needs owner GO.
**Supersedes** any design that stores a person's name/contact on the login row. Related: [`TENANT_AUTH_EVENTS_DESIGN.md`](TENANT_AUTH_EVENTS_DESIGN.md), [`../signup/PLATFORM_OWNER_IDENTITY.md`](../signup/PLATFORM_OWNER_IDENTITY.md), [`LOGIN_IDENTITY_ARCHITECTURE_LOCK.md`](LOGIN_IDENTITY_ARCHITECTURE_LOCK.md), [`../shared/product/PEOPLE_DIRECTORY_AND_ROLES.md`](../shared/product/PEOPLE_DIRECTORY_AND_ROLES.md).

## 1. The rule

**Every fact lives in one place.** Tables refer to each other by key (FK / join) — they never copy each other's fields.
A person is the master record; a login is attached to a person; history refers to both by key.

## 2. Why (industry practice we follow)

| System | Person | Login | Duplicated name? |
|---|---|---|---|
| Odoo (ERP — closest to TruckERP) | `res.partner` (name, email, phone, address) | `res.users` (login, password, access) linked by `partner_id`; reads the name through the link | No |
| Workday (HR) | Worker record, created by Hire | Account auto-created when Hire completes; termination deactivates the account, keeps the worker | No |
| Active Directory / Entra | one object | same object | No — apps anchor to the immutable **objectGUID**, never to email/UPN |
| Keycloak | user (username, name, email) | credentials stored separately | No |
| Auth0 | profile | login | No — apps key their records by user ID, not email |

Sources: [Odoo inherited fields](https://www.dasolo.ai/en/blog/odoo-data-api-5/odoo-inherited-fields-orm-data-model-128) · [Workday worker vs account](https://www.stitchflow.com/user-management/workday/manual) · [AD identification attributes](https://learn.microsoft.com/en-us/previous-versions/tn-archive/ee198821(v=technet.10)) · [UPN vs email](https://techcommunity.microsoft.com/discussions/microsoft-entra/best-practice-when-upn-and-email-address-are-different-but-both-routable/4211956) · [Keycloak UserEntity](https://www.keycloak.org/docs-api/latest/javadocs/org/keycloak/models/jpa/entities/UserEntity.html) · [Auth0: users table in your DB](https://community.auth0.com/t/is-it-a-best-practice-to-have-a-users-table-in-my-internal-database/76543)

## 3. Company database (each company isolated)

| Table | Role | Holds | Never holds |
|---|---|---|---|
| `people` | **Master — who the person is** | `user_id` (24-char, permanent, immutable), `employee_number`, first/last name, contact email, phones, address, employment / lifecycle status | password, login state, role |
| `tenant_users` | **Login only** | `person_id` (FK → `people.id`, NOT NULL, UNIQUE), sign-in email (`email_norm`), `password_hash`, login `status`, `workspace_status`, `workspace_role`, `session_version`, reset token + expiry, `last_sign_in_at`, UI preference (`theme`) | name, phone, address, anything about the person |
| `tenant_auth_events` | **History** | `tenant_user_id`, `person_id` and the event facts (see events design) | copies of personal details |

**Rules**
1. **Screens and APIs that show a name join to `people`.** No name copy on `tenant_users`, no sync code.
2. **Only door into People = onboarding (LOCKED 2026-11-12).** A person enters through the onboarding application; once hired, a **hire package** is sent to them (instructions, compensation, truck assigned, yard address, login info). The old email-based invite (`POST /people/account/invite`, from the retired Admin Users page) is removed; a person-scoped invite on the People page comes later. The invite token / accept machinery (`tenant_user_invites`, `/auth/accept-invite`) is kept for the hire package to reuse.
   **A login is created from a person** (Workday model): Hire → *Send login invite* → `tenant_users` row created and linked. No login without a person. Employment ends → login disabled; the person record stays.
3. **Sign-in email ≠ contact email (separate fields, by design).** Like Odoo `login` vs partner `email`, and AD UPN vs `mail`. The sign-in email is pre-filled from the contact email when the invite is sent; usually equal, allowed to differ. Changing one does not change the other.
4. **The 24-char `user_id` is the external identity.** Anything that leaves the database (API payloads, logs, exports, integrations, audit) identifies a person by `user_id` — never by email or internal row id. Inside the database, joins use the integer FK (`person_id`), like Odoo's `partner_id`.
5. **The database enforces the link:** real FK `tenant_users.person_id → people.id`, NOT NULL, UNIQUE, `ON DELETE RESTRICT`. A person with a login can't be deleted — only disabled.
6. Companies are isolated: the same human in two companies has two `people` rows, two `user_id`s and two logins. No ID crosses the company boundary.

## 4. Platform database

| Table | Role |
|---|---|
| `platform_owner_profiles` | Owner billing/contact identity; one owner → many companies (`platform_tenants.owner_profile_id`). No password. |
| `platform_users` | **Platform admins only** (Amir + admins he creates), with `platform_admins`. Company people have NO row here (checkpoint B, done 2026-11-13). Nothing in the company login path reads it. |

**Company profile — LOCKED 2026-11-12:**
- **Platform = what the owner gave us at signup.** The owner profile (`platform_owner_profiles`: first/last name, email, phone, **address — collected at signup, required, written at OTP verify to this profile and to the owner's People row**) together with the **company name** of each company he owns (`platform_tenants.name`, linked by `owner_profile_id`). That is the platform's record of the customer.
- **Company database = the company's own space.** The company starts with the same name, and can change it and anything else as it likes — the **company address (its own, separate from the owner's address, and optional; never prefilled from it)**, company phone/email, USDOT, MC, CVOR, HST, W9 — in a tenant table (e.g. `company_profile`, one row). The platform never reads it.
- **One-way sync, company → platform, owner-profile fields only.** The owner's profile **is his People record**. When he changes it, the fields the platform owner profile has are pushed up: name, **phone (work first, else mobile)**, **address** (street, city, region, postal/ZIP code, country), and email only after verification. Nothing else goes up; nothing comes down. **Phones:** signup collects *Mobile phone* and *Work phone* (at least one; E.164 everywhere). Both go to the owner's `people.mobile_phone` / `work_phone` (legacy `people.phone` untouched). The platform owner profile keeps ONE phone: work if given, else mobile; the one-way sync recomputes it on any change to either People phone. The company's own phone (`company_phone`, set in company setup) is separate and never synced. Postal code and ZIP share one column; label and format follow the country (CA postal code `A1A 1A1`, US ZIP `12345[-6789]`; region = Province/State).
- **Company rename syncs up too (decided 2026-11-12):** when the company renames itself inside its workspace, `platform_tenants.name` is updated (one-way, company → platform). Only the name — no other company field goes to the platform. `platform_company_profiles` is retired after the move. Current readers to switch: `services/company_contact.py` (documents), `services/load_parser_tenant_identity_exclusion.py`, `routers/me.py` + `routers/auth.py` + `deps/auth.py` (account-setup check), `routers/public_signup.py` (`/company-setup`), `routers/tenant_admin.py`, `routers/admin_onboarding.py`, frontend `api.ts` / `SignupPage.tsx` / Company setup page.

**The one deliberate copy:** the owner's name and phone exist on his company `people` row (master) **and** on `platform_owner_profiles` (billing/contact), because the platform must never read a company database. Direction is one-way: company `people` → platform profile; email only after verification. No other cross-table copies are allowed.

## 5. Known current deviations (to remove — §7)

- `tenant_users.first_name` / `last_name` duplicate `people` names. Readers today: `auth.py /me`, `rbac_admin_service.py` (~474), `deps/load_audit_actor.py` (~12, Load module). Writers: `_seed_tenant_creator`, invites, `tenant_auth_sync_core` (platform mode), and the name-sync block in `PATCH /people/{id}` added in `9b12897` (to be removed).
- `tenant_users.person_id` is nullable, without a DB foreign key.
- ~~Company people still get a `platform_users` stub + map + membership rows~~ — **removed (checkpoint B, 2026-11-13)**. The signed-in user is built from `tenant_users` + `people` (`deps/auth.py`: `TenantActor`; `id` = `people.user_id`; `member_id` = `tenant_users.id`). Signup, add-company (`POST /auth/workspaces`, owner only) and provisioning create no platform user/map/membership rows. **Legacy platform login mode removed (2026-11-13, owner approved):** platform revision `0049_drop_legacy_platform_login` dropped `platform_tenant_user_map`, `tenant_memberships`, `platform_tenant_members` and `user_invites`; the platform-mode branches (login / refresh / forgot / reset / accept-invite / People account actions / last-admin guard / RBAC member list / middleware membership gate), the dual-write / sync / cutover tooling and their tests are gone. `platform_users` + `platform_admins` remain for platform admins only. `platform_tenants.tenant_auth_mode` stays (always `tenant`); `people.platform_user_id` (company DB) is unused by new people.

## 6. What this changes for features

- **Header / "who am I"**: name from `people` via `person_id`.
- **People list / detail**: unchanged (already `people`).
- **Roles & access, audit "changed by"**: name from `people`; external references by `user_id`.
- **Sign-in log** (`tenant_auth_events`): stores keys, shows names by join.
- **Owner edits his name/phone in People** → company `people` updated; one-way push to `platform_owner_profiles`.

## 7. Work order (each step: owner GO)

1. Readers take names from `people`; remove the name-sync block from `PATCH /people/{id}` (`9b12897`). Load audit actor (`load_audit_actor.py`) is Load module → separate approval.
2. Report every column duplicated between `people` and `tenant_users`, with all readers/writers and tests.
3. Tenant migration (both lineages, x5 + fmp; pin update): drop `tenant_users.first_name`/`last_name`; backfill then enforce `person_id` NOT NULL + UNIQUE + FK RESTRICT.
4. Checkpoint B: company logins no longer need `platform_users` / map / membership rows. **DONE 2026-11-13**, including removal of legacy platform mode and its tables (§5).
5. Owner one-way sync to `platform_owner_profiles`.
6. `tenant_auth_events` (see events design).
