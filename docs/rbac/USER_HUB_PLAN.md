# User Hub — read-only inventory (Dispatch worktree)

**Purpose:** Support a future **User hub** page: click a workspace **login user**, deep-link into each owning module’s read APIs—**no second copy** of domain data.

**Scope of this document:** Code and schema inventory only (no implementation). Paths are under repo root `C:\ERP\trucking-erp-local` unless noted.

**Investigation date:** 2026-11-04.

---

## 1. Person kinds in the product today

TruckERP mixes three related identities:

| Layer | Meaning | Primary storage |
|-------|---------|-----------------|
| **Platform login** | Email/password (or tenant-local auth) workspace access | Platform DB: `platform_users`, `platform_tenant_members` |
| **Tenant person (HR)** | Canonical person row for HR/onboarding/compensation | Tenant DB: `people`, `person_roles`, … |
| **Operational driver** | Dispatch roster / loads / trips / fuel hooks | Tenant DB: `drivers` (legacy projection; `person_id` when people-first) |

**Person role codes** (HR / onboarding approval) are defined on `PersonApplication` / `PersonRole`:  
`DRIVER`, `DISPATCHER`, `HR`, `MECHANIC`, `PAYROLL`, `SAFETY`, `OFFICE_ADMIN`, `OTHER`  
(`app/models/person_application.py`, `APPLICATION_TYPES`).

**Workspace membership role** (login gate, JWT / `CurrentUser.role`) is stored separately on `platform_tenant_members.role` or `tenant_users.workspace_role` (`app/deps/admin.py`: `TENANT_OWNER`, `TENANT_ADMIN`, `TENANT_MEMBER`, plus test/custom strings like `DISPATCHER` in RBAC tests—not the full HR role catalog).

The sections below map **data by person kind**. Non-drivers still get `people` + `person_roles`; only **DRIVER workflow + DRIVER approval role** materialize `driver_profiles`, `drivers`, and driver-document surfaces (`app/routers/driver_onboarding.py`, `_ensure_person_entities_for_application`).

---

## 2. Cross-cutting: tenant scoping

- **Platform DB** (`get_db`): tenants, users, memberships, invites, sign-in lockout tables, `platform_tenant_user_map`.
- **Tenant DB** (`get_tenant_db`, `tenant_id` on virtually every business row): people, drivers, trips, fuel, payroll, documents, RBAC policy attachments, audit.

All routes below assume **Host / tenant context** resolves `request.state.tenant_id` (standard TruckERP tenant middleware).

---

## 3. Inventory by domain (all person kinds where applicable)

### 3.1 Profile, address, contact

| Data | Owning module | Table(s) | Read API(s) | Tenant scope | RBAC matrix (target) | Gaps |
|------|---------------|----------|-------------|--------------|----------------------|------|
| Core name, phone, email, address, notes | People workspace | `people` | `GET /api/v1/people`, `GET /api/v1/people/{person_id}` | `tenant_id` | **p_names** → `people.directory` view/edit; **p_prof** → `people.drivers` view / `people.driver_profile` manage | List/detail require **tenant admin** + entitlement `admin_sensitive` (`app/routers/people_workspace.py`), not matrix-enforced yet |
| HR role attachments | People | `person_roles` | Included in people detail (`roles[]`) | composite FK `(tenant_id, person_id)` | **p_prof** / **p_names** | No standalone “roles only” API |
| Driver license (maintained) | People | `driver_profiles` | People detail `driver_profile`; patch via `PATCH …/driver-profile` | same | **p_prof** | — |
| Emergency contact | Onboarding intake | `person_applications.intake_payload` / columns on application | Admin UI reads intake on `GET /api/v1/driver-onboarding/applications/{id}` | `tenant_id` | **p_prof** (onboarding) | **Not copied to `people` on approval**; **no field on `GET /api/v1/people/{id}`** — hub must link to onboarding app or new read aggregator |
| Operational name/contact (dispatch copy) | Drivers (projection) | `drivers` | `GET /drivers`, `GET /drivers/{driver_id}` | `tenant_id` | **p_names** → `people.drivers` view | PATCH blocked for canonical fields when `person_id` set (`people_first_operational_projection`) |
| Login profile (username display) | People account | `platform_users` (+ membership) | `GET /api/v1/people/{person_id}/account` | platform + `tenant_id` filter on members | **a_users** → `tenant.users` list | Person-scoped account payload |

### 3.2 Documents (DL, medical, MVR, etc.)

| Data | Owning module | Table(s) | Read API(s) | Tenant scope | RBAC matrix | Gaps |
|------|---------------|----------|-------------|--------------|-------------|------|
| Compliance docs (typed, expiry) | Driver documents | `driver_documents`, `driver_document_files` | `GET /api/v1/driver-documents`, `GET /api/v1/driver-documents/{driver_id}`, file lists under `…/{document_id}/files` | `tenant_id`; keyed by **`driver_id`** | **p_docs** → `people.driver_documents` view/manage | **Not keyed by `person_id`**; hub must resolve `people` → `drivers.id`. Entitlement `driver_documents` on router |
| Onboarding uploads (CDL sides, dot_medical, mvr, drug_test, psp_report, ss_card, employment_verification, certificates, void_cheque) | Driver onboarding | `person_applications.intake_payload` (+ storage keys) | Applicant/admin file routes e.g. `GET …/applications/{id}/file`, `GET …/applicant/application/file`; admin detail via `GET /api/v1/driver-onboarding/applications/{application_id}` | `tenant_id` | **p_prof** | **Not automatically promoted to `driver_documents` on approve** (workflow storage); separate from compliance table |
| DL capture pipeline | Onboarding | intake JSON `CDL_FRONT` / `CDL_BACK` | Applicant routes under `/api/v1/driver-onboarding/applicant/…` | same | **p_prof** | — |

Allowed onboarding doc type keys: `app/routers/driver_onboarding.py` `_ALLOWED_DOC_TYPES` and CDL sides in applicant upload handlers.

### 3.3 ELD

| Data | Owning module | Table(s) | Read API | RBAC | Gaps |
|------|---------------|----------|----------|------|------|
| ELD integration | Admin UI placeholder | **None found** | **None** — `AdminIntegrationsPage.tsx` → `AdminPlaceholderPage` for `/admin/integrations/eld` | **a_set** (workspace settings) at best | **No backend ELD model or person link** |

### 3.4 Assigned truck / trailer (equipment)

| Data | Owning module | Table(s) | Read API(s) | RBAC | Gaps |
|------|---------------|----------|-------------|------|------|
| Current hook / driver / placement read model | Fleet / equipment | `trailers` placement fields, equipment writers (`equipment_state.py` per matrix comments) | `GET /trucks/{truck_id}/equipment-state`, `GET /drivers/{driver_id}/assignment-hints` | **d_equip** → `assets.trucks` view; confirm uses `assets.trucks` manage (**Gap B** in `docs/authz/RBAC_KNOWN_GAPS.md`) | **No `GET /people/{id}/equipment`**. Trip assignment is on trip, not person |
| Trip-level assignment | Trips | `trips.driver_id`, `trips.truck_id`, `trips.trailer_id` | `GET /api/v1/trips/{trip_id}` | **t_assign**, **t_sched** | List trips **has no `driver_id` filter** (`GET /api/v1/trips` — search/status only) |
| Owner-operator assets | Fleet | `trucks.owner_person_id`, `trailers` (similar pattern) | Truck/trailer fleet routes under `/trucks`, `/trailers` | **d_equip** / fleet list items | **No API “assets for person_id”** found |

### 3.5 Trips, miles, hours

| Data | Owning module | Table(s) | Read API(s) | RBAC | Gaps |
|------|---------------|----------|-------------|------|------|
| Trips as driver | Trips + Drivers | `trips`, `drivers` | `GET /api/v1/trips/{id}`; **no driver-scoped trip list** | **t_view** / dispatch items | **GAP: `GET /api/v1/trips?driver_id=`** |
| Load miles / revenue snapshot (driver) | Drivers (aggregate) | `loads` via `Load.driver_id` | `GET /drivers/{driver_id}/summary` (week miles, revenue, upcoming loads) | **p_names**, load commercial via loads module | Uses **loads** status/miles—not trip engine exclusively |
| Pay entries (hours/miles lines) | Payroll | `pay_entries` | `GET /api/v1/payroll/pay-entries?pay_period_id=&driver_id=` | **y_mile** → `payroll.entries` view (**Gap C**) | Requires **pay_period_id**; not a single “all periods for driver” hub endpoint |

### 3.6 Payroll, settlements, driver pay

| Data | Owning module | Table(s) | Read API(s) | RBAC | Gaps |
|------|---------------|----------|-------------|------|------|
| Compensation setup (people-maintained) | People + payee | `driver_compensation_setups` (via service), `payees`, link on `drivers.payee_id` | `GET /api/v1/people/{person_id}/compensation-setup` | **y_comp** → `people.compensation` + `payroll.profiles` | Admin-only gate today |
| Pay profiles | Payroll | `pay_profiles` | `GET /api/v1/payroll/pay-profiles?driver_id=` | **y_comp** | Needs operational `driver_id` |
| Pay periods / runs / settlement docs | Payroll | `pay_periods`, pay run tables | `GET /api/v1/payroll/pay-periods`, `GET /api/v1/payroll/pay-runs`, `GET /api/v1/payroll/documents`, `GET /api/v1/payroll/loads/{load_id}/settlement` | **y_runs** | **No “settlements for driver/person” list**—load-scoped settlement only |
| Driver pay stub documents | Payroll | pay document storage | `GET /api/v1/payroll/documents`, download route | **y_runs** | Filter by payee/driver not verified in this inventory—hub may need query params |

### 3.7 Fuel and tolls (including owner-operator)

| Data | Owning module | Table(s) | Read API(s) | RBAC | Gaps |
|------|---------------|----------|-------------|------|------|
| Fuel batches / review / reconciliation | Fuel | `fuel_*` tables (`FuelPurchase` etc. with `driver_id` on rows—`app/models/fuel.py`) | Module prefix `/fuel/…` (e.g. review queue, processed batches) | **f_fuel**, **f_setup** | **No person-scoped fuel list API** in `app/routers/fuel.py` (no `driver_id` query on GET routes searched) |
| Fuel discount / compensation flag | People / compensation | compensation setup fields | People compensation endpoints | **y_comp** | — |
| Tolls | Tolls | toll review / import tables | `/tolls/…` router | **f_tolls**, **f_tollimp** | **No driver_id-centric toll list** found in router grep; matching is trip/load oriented |
| Owner-operator fuel/toll attribution | Fuel/Tolls + People extension | `driver_person_extensions.provides_own_truck/trailer`, truck `ownership_type` | Indirect via reconciliation UIs | **f_fuel**, **f_tolls**, **y_comp** | Hub must chain **person → driver → payee → allocations**; no unified read model |

### 3.8 Onboarding record (after approval)

| Data | Owning module | Table(s) | Read API(s) | RBAC | Gaps |
|------|---------------|----------|-------------|------|------|
| Application workflow state | Driver onboarding | `person_applications` (+ JSON payloads) | `GET /api/v1/driver-onboarding/applications`, `GET …/applications/{id}` | **p_prof** | Approved apps **retain** `intake_payload`, `intake_submitted_snapshot`, `intake_review_audit` |
| Link person ↔ application | People | `person_applications.person_id` | People list/detail `latest_application` summary | **p_prof** | Full intake still only on onboarding GET |
| Post-approval materialization | Onboarding → People/Drivers | `people`, `person_roles`, `driver_profiles`, `drivers` | People detail shows operational driver ids | **p_prof** | See §5 |

### 3.9 Sign-in security and audit trail

| Data | Owning module | Table(s) | Read API(s) | RBAC | Gaps |
|------|---------------|----------|-------------|------|------|
| Workspace account (per person) | People | `platform_users`, `platform_tenant_members`, `tenant_memberships` | `GET /api/v1/people/{person_id}/account` | **a_users** (`tenant.users` list) | Lives on People workspace, not `/admin/users` |
| Sign-in lockout / step-up panel | People + platform auth | `platform_login_password_fail_streaks`, `platform_login_unlock_step_up_pending`, buckets (via services) | `GET /api/v1/people/{person_id}/account/sign-in-security` | **a_set** → `tenant.signin_security` view | Platform-side; not tenant DB |
| Unlock sign-in | People | (mutates streak/buckets) | `POST /api/v1/people/{person_id}/account/unlock-sign-in` | **a_users** edit | Write |
| Login failure events | Platform auth | `platform_login_failure_events` | **No tenant admin list route found** in `tenant_admin.py` | — | **GAP for hub audit** unless ops uses platform tools |
| People maintenance audit | People | `audit_events` (module `people`), legacy `tenant_audit_log` | `GET /api/v1/people/{person_id}/audit-log` | **a_audit** → `people.audit` view | Person-scoped, not login-user-scoped |
| RBAC policy audit | RBAC admin | `audit_events` module `rbac` | `GET /api/v1/admin/rbac/audit` | **a_roles** / **a_audit** | Keyed by RBAC actions, not user hub |
| Session / password | Auth | `platform_users.password_hash`, `session_version` | Auth routes (`app/routers/auth.py`) | Admin indirect | No “login history” timeline API identified |

---

## 4. Person-kind summaries

### 4.1 Employee driver (company driver)

- **Anchor:** `people` + `person_roles(DRIVER)` + `driver_profiles` + operational `drivers` row.
- **Hub panels:** People detail, driver documents (via `driver_id`), `/drivers/{id}/summary`, trips (via trip detail + future driver filter), payroll via `driver_id` / `payee_id`, fuel/tolls via reconciliation (weak API), onboarding application link.
- **RBAC:** Primarily **p_names**, **p_docs**, **p_prof**, **y_comp**, **y_mile**, **y_runs**, **t_***, **f_fuel**, **f_tolls**, **d_equip**.

### 4.2 Owner-operator

- **Extra:** `driver_person_extensions` (own truck/trailer flags, equipment contribution, insurance approval) via `GET /api/v1/people/{id}` → `driver_person_extension` and `PATCH …/driver-role-configuration`.
- **Assets:** `trucks.owner_person_id` / ownership_type (`app/models/truck.py`).
- **Fuel/tolls/settlements:** Same as driver but settlement and card attribution rules depend on payee + extension fields—still **no single read API**.

### 4.3 Dispatcher / office staff (non-driver HR roles)

- **Anchor:** `people` + `person_roles` (e.g. `DISPATCHER`, `OFFICE_ADMIN`, `HR`) — **no** `drivers` row unless workflow incorrectly materialized as DRIVER.
- **Login:** `platform_tenant_members.role` (often `TENANT_MEMBER` / `TENANT_ADMIN` from invite—not HR `DISPATCHER` code).
- **Hub panels:** People profile, onboarding application if any, **admin user** sign-in panel; **no** trips/fuel/driver docs unless they also have a driver role.
- **RBAC:** **p_names**, **p_prof** (profile/onboarding), **a_users**; trips/fuel/payroll sections N/A.

### 4.4 Workspace admin / owner (login without driver person)

- May have `people.platform_user_id` + `person_roles(OWNER)` when provisioned (`app/services/tenant_provisioning.py` `_seed_creator_person`).
- **RBAC bypass** for owner/admin roles when policy enforcement on (`membership_has_full_matrix_access` in `app/authz/policy_resolver.py`)—hub should still **link** to person row when present.

---

## 5. Required precise answers

### 5.1 How login user links to People / HR—and logins with no person

**Platform auth mode (default demo):**

1. JWT `sub` = `platform_users.id`.
2. `CurrentUser.member_id` = `platform_tenant_members.id` (`app/deps/auth.py`).
3. Optional link to HR person: `people.platform_user_id` **may** equal `platform_users.id` (column on `Person`, `app/models/person.py`). Populated for **tenant creator** during provisioning (`tenant_provisioning.py` SQL insert). **Not automatically set for every invited admin user** in paths reviewed—**do not assume** all logins have `platform_user_id`.
4. **No API** `GET /api/v1/admin/users/{id}/person` found. Practical hub resolution options today:
   - Match `people.platform_user_id = user_id`, else
   - Heuristic **email match** (`people.email` vs `platform_users.email`) — **not implemented as a dedicated contract** (unsure / product decision).
5. **Tenant-local auth mode:** `tenant_users.person_id` FK to `people` (`app/models/tenant_auth.py`); mapped platform user via `platform_tenant_user_map`. Stronger person link when this mode is enabled.

**Logins with no person:**

- Invited workspace members with only `platform_tenant_members` + `platform_users` (no row in `people`).
- Service accounts / test users.
- Applicants **before** person materialization (application without `person_id`).

### 5.2 What exists today to change a user’s role—and where

Two parallel systems:

| Mechanism | What it changes | Where |
|-----------|-----------------|--------|
| **Workspace access level** | `platform_tenant_members.role`: `TENANT_ADMIN` vs `TENANT_MEMBER` via `access_level_to_role` | `POST /api/v1/people/account/invite`, `PATCH /api/v1/people/{person_id}/account/access-level` (`app/routers/people_account.py`) |
| **RBAC stored policies** | `rbac_member_policies` for platform member | `PUT /api/v1/admin/rbac/members/platform/{member_id}/policies` (`app/routers/rbac_admin.py`) — **matrix policies**, not HR `person_roles` |
| **HR person role** | `person_roles.role_code` | Onboarding approval (`requested_role_code`); People workspace does not expose a simple “change role code” route in grep—maintenance likely admin/onboarding flows |

JWT role claim comes from membership role at login (`app/deps/auth.py`); changing `platform_tenant_members.role` affects **next token**, not HR job title.

### 5.3 Data movement after onboarding approval

Source: `POST /api/v1/driver-onboarding/applications/{application_id}/approve` → `_ensure_person_entities_for_application(..., activate=True)` (`app/routers/driver_onboarding.py`).

| Step | Action |
|------|--------|
| Person | Create or update `people` from canonical application fields (`_person_application_canonical_data` / `_payload_to_people_fields`); set `is_active=True` on approve |
| Person role | Upsert `person_roles` with `requested_role_code` |
| Driver profile | If DRIVER workflow + DRIVER role: create/update `driver_profiles` (license fields from intake) |
| Operational driver | `_upsert_operational_driver_for_person` → **`drivers` row** for dispatch (`GET /drivers`) |
| Application | Status/approval timestamps; **`intake_payload` retained** (not deleted) |
| **Not copied on approve (confirmed gaps)** | Emergency contact and other intake-only JSON fields **stay on application**; **not merged into `people` columns** in code reviewed |
| Driver compliance docs in `driver_documents` | **Separate** from onboarding storage; promotion from onboarding docs to compliance table **not described** in approve handler |

Combined setup mode can materialize person **before** approve via `POST …/materialize-person-for-combined-setup` with `activate=False` (inactive operational driver until approve).

### 5.4 Safe read-only endpoints today vs net-new hub needs

**Usable today (read-through, with module gates):**

- `GET /api/v1/people/{person_id}/account`, `GET /api/v1/people/{person_id}/account/sign-in-security`
- `GET /api/v1/people`, `GET /api/v1/people/{person_id}`, `GET …/compensation-setup`, `GET …/audit-log`
- `GET /api/v1/driver-onboarding/applications`, `GET …/applications/{id}`, file download routes
- `GET /api/v1/driver-documents`, `GET …/{driver_id}`, file lists
- `GET /drivers`, `GET /drivers/{driver_id}`, `GET /drivers/{driver_id}/summary`, `GET /drivers/{driver_id}/assignment-hints`
- `GET /api/v1/trips/{trip_id}`, `GET /api/v1/trips` (unfiltered)
- `GET /api/v1/payroll/pay-profiles`, `GET …/pay-entries` (with period + driver_id), pay periods/runs/documents routes
- `GET /trucks/{id}/equipment-state`
- `GET /api/v1/admin/rbac/members/{source}/{id}/effective` (RBAC effective access for **member**, not person)

**Likely net-new read contracts for a cohesive User hub (do not build in this task):**

1. **`GET /api/v1/admin/users/{user_id}/person`** (or hub aggregate) — resolve platform user → `person_id` + `driver_id`(s) + `member_id` with explicit rules.
2. **`GET /api/v1/trips?driver_id=`** (or person-scoped alias).
3. **`GET /api/v1/people/{person_id}/trips`** (thin index linking trip ids).
4. **`GET /api/v1/people/{person_id}/fuel-activity`** or fuel query by `driver_id`.
5. **`GET /api/v1/people/{person_id}/toll-activity`**.
6. **`GET /api/v1/people/{person_id}/settlements`** or pay-run lines by payee/driver.
7. **`GET /api/v1/people/{person_id}/onboarding-intake`** read-only snapshot (or formalize onboarding GET as hub subsection).
8. **`GET /api/v1/people/{person_id}/emergency-contact`** — unless product copies intake to people.
9. **`GET /api/v1/people/{person_id}/equipment-current`** — wrapper over equipment policy / assignment hints.
10. **Login audit timeline** for tenant admins (platform failure events or session log)—no route found.
11. **ELD** — entire integration TBD.

---

## 6. RBAC matrix quick reference (hub-relevant)

| Matrix ID | Area | Maps to capabilities (subset) |
|-----------|------|----------------------------------|
| p_names | People | `people.directory`, `people.drivers` |
| p_docs | People | `people.driver_documents` |
| p_prof | People | `people.drivers`, `people.driver_profile` |
| y_comp | Payroll | `people.compensation`, `payroll.profiles` |
| y_mile | Payroll | `payroll.entries` (Gap C) |
| y_runs | Payroll | `payroll.runs`, `payroll.periods`, `payroll.settlement`, `payroll.documents` |
| t_* | Trips/Dispatch | trips records, assignment, schedule, custody, … |
| d_equip | Fleet | `assets.trucks` view/manage (Gap B confirm-equipment) |
| f_fuel, f_setup, f_tolls, f_tollimp | Fuel/Tolls | fuel review/reconciliation/providers; tolls records/imports |
| a_users | Admin | `tenant.users.*`, sign-in unlock |
| a_roles | Admin | `people.role_configuration`, RBAC admin UI |
| a_audit | Admin | `people.audit` |
| a_set | Admin | company profile, sign-in security view |

Enforcement: stored RBAC optional via `RBAC_POLICY_ENFORCEMENT`; many people routes still use **tenant admin** + entitlements (`app/routers/people_workspace.py`, `app/authz/modules/people.py` notes).

---

## 7. UI entry points today (for hub navigation)

| Surface | Route | API owner |
|---------|-------|-----------|
| People workspace account | `/operations/people/:personId` (`PeoplePersonAccountSections`) | `GET /api/v1/people/{person_id}/account` |
| People workspace | People module (links to `/api/v1/people/{id}`) | People router |
| Driver onboarding admin | `/admin/onboarding/…` | `/api/v1/driver-onboarding/…` |
| Roles & permissions | `/admin/roles` | `/api/v1/admin/rbac/…` |
| Driver roster | `/people` / dispatch driver lists | `/drivers` |

**User hub product intent:** From Admin Users row (`user_id`), resolve person (§5.1), then **deep-link** to existing module pages/APIs; avoid duplicating payloads.

---

## 8. Open questions (explicit uncertainty)

1. **Email-based person match** for users without `people.platform_user_id` — not codified in backend reviewed.
2. Whether **onboarding documents** should appear in User hub via onboarding GET only, or require promotion into `driver_documents`.
3. **Dispatcher** as HR `person_roles` vs workspace `TENANT_MEMBER` naming mismatch for hub labels.
4. **Fuel/toll rows** tied to `driver_id` in schema but lacking list-by-driver HTTP filters in routers searched.

---

*End of inventory.*
