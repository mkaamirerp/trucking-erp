# TruckERP Directory — target schema

**Date:** 2026-11-06 · **Author:** @Amir  
**Status:** **Locked slice (2026-11-06 evening)** — see **Owner lock — people-only scalars** below. Earlier `person_credentials` / `person_documents` sections remain **deferred** until a separate owner decision.

### Owner lock — people-only scalars (2026-11-06)

| Rule | Decision |
|------|----------|
| **Onboarding** | **`person_applications`** columns + **`intake_payload` JSON** — **no DDL changes** in this slice. |
| **Directory person** | Every **scalar** fact from onboarding / extensions lives on **`people`** (migration `people_directory_scalar_columns_{fmp,x5}`). |
| **Driver** | **Mohammad Amir** = one **`people`** row; **DRIVER** = **`person_roles.role_code`**, not a parallel driver identity table. |
| **Deferred** | **`person_credentials`**, **`person_documents`**, renaming uploads — **not** in this slice; licence/medical scalars are on **`people`** for now. |
| **Legacy tables** | **`drivers`**, **`driver_profiles`**, **`driver_person_extensions`** may still exist; writers re-point in a **later** checkpoint — **not** dropped here. |

**Navigation:** [`PEOPLE_SOT_MASTER_PLAN.md`](./PEOPLE_SOT_MASTER_PLAN.md) (delivery checkpoints) · [`PHYSICAL_DEDUPE_PHASE.md`](./PHYSICAL_DEDUPE_PHASE.md) (column/table drop order).

---

## At a glance

Everyone is a **person**. A **role** is something a person has. Everything attached to a person lives in the **Directory**: one **`people`** row for single-value facts, and small lists for things a person can have many of.

- **No table besides `people`** stores name, phone, or address.
- The four driver-centric tables are **gone** in the end state; **being a driver** is a row in **`person_roles`** with code **`DRIVER`**.
- **Onboarding** is **`person_applications`** (workflow + JSON only); **approval** writes once into the Directory.

---

## `people`

One row per human in the company. Holds every fact that has **one value per person**. **Never hard-deleted** — lifecycle is **ACTIVE**, **SUSPENDED**, or **DISABLED** only. Every edit is audited (old → new, who, when), including employment type, hire date, and related single-value fields.

| Column | Type | Rule | Note |
|--------|------|------|------|
| `id` | `bigint` | primary key | |
| `tenant_id` | `int` | required | |
| `status` | `varchar(16)` | `ACTIVE` / `SUSPENDED` / `DISABLED` | exists (`ck_people_status_lifecycle`) |
| `platform_user_id` | `varchar(36)` | unique per company when set | login link; exists |
| `first_name`, `last_name` | `varchar(100)` | required | exist |
| `middle_name` | `varchar(100)` | | **added** (`people_directory_scalar_columns_*`) |
| `nationality` | `varchar(100)` | | **added** (on `people`, not application-only) |
| `driver_license_number`, `license_region`, `license_issue_date`, `license_expiry`, `cdl_class`, `endorsements`, `restrictions`, `conditions`, `dot_medical_card_expiry` | various | | **added on `people`** (defer separate cred table) |
| `years_experience`, `total_miles`, `equipment_types`, `accidents_last_3_years`, `violations_last_3_years` | varchar/text | | **added** |
| `employment_relationship_type`, `driver_operating_subtype`, team/O-O/insurance flags | per extension names | | **added** (from `driver_person_extensions` target) |
| `date_of_birth` | `date` | | **new** |
| `sex` | `varchar(20)` | | **new** (optional — drop if not needed) |
| `height` | `varchar(20)` | | **new** (optional — drop if not needed) |
| `email` | `varchar(255)` | unique per company when not empty | exists |
| `mobile_phone` | `varchar(50)` | | **new**; replaces `phone` |
| `home_phone`, `work_phone` | `varchar(50)` | | **new** |
| `street_address`, `city`, `region`, `country` | `text` / `varchar` | | exist |
| `postal_code` | `varchar(20)` | | exists; **absorbs `zip_code`** |
| `emergency_contact_name` | `varchar(200)` | | **new** |
| `emergency_contact_relationship` | `varchar(50)` | | **new** |
| `emergency_contact_phone` | `varchar(50)` | | **new** |
| `tax_id_encrypted` | `bytea` | encrypted; never returned in full | **new**; US SSN and CA SIN share this column |
| `tax_id_last4` | `varchar(4)` | display only | **new** |
| `tax_id_type` | `varchar(10)` | `SSN` / `SIN` | **new** |
| `tax_id_country` | `varchar(10)` | | **new** |
| `employment_relationship_type`, `driver_operating_subtype` | `varchar(50)` | | **added** (replaces interim `employment_type` label; same as `driver_person_extensions` today) |
| `hire_date`, `termination_date` | `date` | current work period only | **new**; from `drivers`; **overwritten on rehire**; past periods in audit until engagements table |
| `provides_own_truck`, `provides_own_trailer` | `boolean` | default false | **new**; from extensions |
| `equipment_contribution_type` | `varchar(50)` | | **new**; from extensions |
| `commercial_insurance_approved` | `boolean` | default false | **new**; from extensions |
| `is_team_driver` | `boolean` | default false | **new**; from extensions |
| `team_role_type` | `varchar(50)` | | **new**; from extensions |
| `notes` | `text` | | exists |
| `created_at`, `updated_at` | `timestamptz` | | exist |

**Removed from `people`:** `phone` (→ `mobile_phone`), `zip_code` (→ `postal_code`).

**Personal tax number:** `tax_id_encrypted` + `tax_id_last4` + `tax_id_type` + `tax_id_country`. Encrypted with a **dedicated key** (not email-integration keys). View/retention policy before production use.

---

## `person_roles`

What the person **does**. A person can hold several roles. Table **exists today**; two rules added.

| Column | Type | Rule |
|--------|------|------|
| `id` | `bigint` | primary key |
| `tenant_id`, `person_id` | `int`, `bigint` | link to `people`; delete blocked |
| `role_code` | `varchar(50)` | one of: `ACCOUNTING`, `DISPATCHER`, `DRIVER`, `HR`, `MANAGER`, `MECHANIC`, `OFFICE_ADMIN`, `OTHER`, `PAYROLL`, `SAFETY` |
| `is_active` | `boolean` | |
| `is_primary` | `boolean` | |
| `created_at`, `updated_at` | `timestamptz` | |

**New rules:**

- **Unique** `(tenant_id, person_id, role_code)` — same role cannot be assigned twice; **rehire reactivates the same row** (`is_active`); **audit log** holds history — **never** a second row.
- **`role_code`** must be from the list above. **`OWNER` is not a role**; workspace ownership lives on **membership**. **`OWNER_OPERATOR` is `employment_type` on `people`, not a role.**
- Migration: any existing **`OWNER`** (or other invalid) `role_code` **fails the check**; migration **stops and reports**; owner cleans data before retry.

---

## `person_credentials` (new) — **built 2026-11-10**

Licences and certificates for **any** role. Replaces **`driver_profiles`** and licence columns that were on **`drivers`** and **`people`** (licence/medical scalars removed from `people` on laptop line `drop_people_licence_columns_*`).

| Column | Type | Rule |
|--------|------|------|
| `id` | `bigint` | primary key |
| `tenant_id`, `person_id` | `int`, `bigint` | link to `people`; delete blocked |
| `credential_type` | `varchar(30)` | `CDL`, `DOT_MEDICAL_CARD`, `MECHANIC_CERT`, `FORKLIFT`, `TDG`, `OTHER` |
| `number` | `varchar(100)` | |
| `class` | `varchar(20)` | e.g. AZ, Class A |
| `region`, `country` | `varchar` | issuing province/state and country |
| `endorsements`, `restrictions`, `conditions` | `text` | |
| `issue_date`, `expiry_date` | `date` | |
| `is_current` | `boolean` | default true |
| `created_at`, `updated_at` | `timestamptz` | |

**Rules:**

- **No exact duplicates** for `(credential_type, number, region, country)` compared **trimmed and uppercased**.
- **Only one current `CDL` per person** (one legal CDL at a time). Other types may have **several current** rows (e.g. certificates from two provinces).
- **Renewal:** insert a new row; mark the previous row `is_current = false` (history retained).

**D2 (`092c296`):** interim use of **`driver_profiles`** for three licence fields is **superseded** by this table long term.

---

## `people_documents` and `people_document_files`

Renamed from **`driver_documents`** / **`driver_document_files`**. Linked to **`person_id`**, not **`driver_id`**.

### `person_documents`

| Column | Type | Rule |
|--------|------|------|
| `id` | `bigint` | primary key |
| `tenant_id`, `person_id` | `int`, `bigint` | link to `people`; delete blocked (was `driver_id`) |
| `credential_id` | `bigint` | optional; credential this file proves |
| `doc_type`, `doc_subtype`, `title` | `varchar` | |
| `document_date` | `date` | date on document (e.g. test date); renamed from `issue_date` |
| `expiry_date` | `date` | kept |
| `status`, `notes` | `varchar`, `text` | |
| `is_current`, `is_active` | `boolean` | |
| `deactivated_at`, `deactivated_reason` | | |
| `created_at`, `updated_at` | `timestamptz` | |

- **`expiry_date` on documents** remains for insurance, contracts, and other compliance docs that are **not** credentials.
- For a document that **proves a credential** (scanned CDL), the **credential’s `expiry_date`** is authoritative.
- **Removed:** `issuing_country_snapshot` (country on **credential**).

### `person_document_files`

Unchanged except **`driver_document_id`** → **`person_document_id`**.

---

## `person_applications` (onboarding)

**Workflow only.** The full application lives in **JSON**; nothing here is the master Directory record.

| Column | Type | Rule |
|--------|------|------|
| `id` | `bigint` | primary key |
| `tenant_id`, `person_id` | `int`, `bigint` | link to `people` once approved; delete blocked |
| `application_type` | `varchar(50)` | **which form** the applicant sees | **kept** |
| `requested_role_code` | `varchar(50)` | role granted on approval → `person_roles` |
| `status` | `varchar(20)` | `DRAFT` / `SUBMITTED` / `APPROVED` / `REJECTED` |
| `setup_status`, `current_workflow_lane` | `varchar(32)` | kept for now |
| `source` | `varchar(30)` | |
| `submitted_at`, `reviewed_at`, `approved_at`, `onboarded_at` | `timestamptz` | |
| `reviewed_by_user_id`, `approved_by_user_id`, `onboarded_by_user_id` | `bigint` | |
| `rejection_reason` | `text` | |
| `tax_id_encrypted`, `tax_id_last4` | `bytea`, `varchar(4)` | intake only; moves to `people` on approval (with `tax_id_type`, `tax_id_country`) |
| `intake_payload` | `jsonb` | form in progress; **no tax id** |
| `intake_submitted_snapshot` | `jsonb` | frozen at submit; **no tax id** |
| `intake_review_audit` | `jsonb` | admin corrections log |
| `created_at`, `updated_at` | `timestamptz` | |

**Removed (denormalized copies — JSON is source during workflow):**  
`first_name`, `last_name`, `phone`, `email`, `street_address`, `city`, `region`, `postal_code`, `zip_code`, `country`, `notes`.

**`application_type` vs `requested_role_code`:** form track vs occupational role on approve (both retained).

---

## What approval moves

**Full field list:** [`PEOPLE_SOT_MASTER_PLAN.md`](./PEOPLE_SOT_MASTER_PLAN.md) — **Target schema → Part 3: Onboarding field map**.

**Rules:**

1. Approval writes into the Directory **once**, at approve time.
2. After approval, **no bidirectional sync** — People edits never change the application; the application keeps its **frozen snapshot** (compliance record for work history, violations, etc.; **Payroll does not** copy those onto `people`).

**Phone mapping (locked):** JSON **`phone`** → **`people.mobile_phone`**. **`home_phone`** and **`work_phone`** on `people` only when present in JSON.

---

## Logins

- **`platform_users`:** unchanged for now (parked).
- **`tenant_users`:** drop **`first_name`** and **`last_name`**. Display name via **`person_id`** → `people`. Keeps email, password, status.

---

## Tables dropped (end state)

| Dropped table | Contents move to |
|---------------|------------------|
| `drivers` | hire/term dates → `people`; driver identity → `person_roles.DRIVER` |
| `driver_profiles` | `person_credentials` (CDL) |
| `driver_person_extensions` | `people` |
| `driver_phones` | `people` (`mobile_phone`, `home_phone`, `work_phone`) |
| `driver_documents`, `driver_document_files` | rename → `person_documents`, `person_document_files` |

**Order:** existing checkpoint order in [`PEOPLE_SOT_MASTER_PLAN.md`](./PEOPLE_SOT_MASTER_PLAN.md). **`drivers`** stays a **thin** map until Load/Trip and re-points are done.

---

## Re-point: `driver_id` → `person_id`

Composite FK `(tenant_id, person_id)` → `people`, delete blocked.

| Table | Column today | Re-point rule |
|-------|----------------|---------------|
| `loads` | `driver_id` | → `person_id` |
| `trips` | `driver_id` | → `person_id` |
| `future_movement_plans` | `driver_id` | → `person_id` |
| `driver_equipment_defaults` | `driver_id` | → `person_id` |
| `equipment_current_attachments` | `driver_id` | → `person_id` |
| `fuel_transactions` | `driver_id` | → `person_id`; **fail-closed** if unresolved |
| `fuel_card_account_assignments` | `driver_id` | → `person_id`; **fail-closed** if unresolved |

**Not re-pointed yet (Payroll checkpoint):** `pay_profiles`, `pay_entries`, `pay_run_items` remain on **`driver_id`**.

---

## Not decided in this document

- **Work periods (engagements) table:** deferred; hire/term on **`people`** until then.
- **Role-driven requirements:** which credentials/documents each role needs — with onboarding work.
- **Payee link** and payroll tables — **Payroll checkpoint**.
- **`platform_users`** — parked.
- **`sex`, `height`** on `people` — optional; drop if not needed.
- **Three application status fields** (`status`, `setup_status`, `current_workflow_lane`) — kept for now.

---

## Migration sequencing (owner — locked)

| Step | Scope |
|------|--------|
| **Step 1** | Target DDL on `people` / new tables / role constraints — **bundled with plan update** in one commit (see master plan). |
| **Step 2** | **Code reads JSON first**, then drop **`person_applications`** denormalized columns (**no backfill** — demo data wiped). |
| **Step 2** | Rename **`driver_documents`** → **`person_documents`** (+ files FK): **one pinned FMP/x5 pair** per step, same as other tenant migrations. |
| **Re-point** | **`fuel_*` and others:** **fail-closed** — migration **stops** and **lists rows** when `person_id` cannot be resolved (no nullable escape hatch, no manual queue). |

**Invites / forms:** expand to all **10** roles during **onboarding work** (not necessarily step 1 DDL alone).
