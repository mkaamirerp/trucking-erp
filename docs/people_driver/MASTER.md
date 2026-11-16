# People / Directory — MASTER

**Status:** DRAFT for owner review (2026-11-16). Merged from `PEOPLE_SOT_MASTER_PLAN.md`, `DIRECTORY_TARGET_SCHEMA_2026-11-06.md`, `PHYSICAL_DEDUPE_PHASE.md`, `PEOPLE_ONBOARDING_CURRENT_BEHAVIOR.md`, `PEOPLE_SLICE_NEXT.md` (all in git history). No new rules were added in the merge; "Code today" lines were checked against `people-slice-1`.

**Vocabulary lock:** [`../shared/product/PEOPLE_DIRECTORY_AND_ROLES.md`](../shared/product/PEOPLE_DIRECTORY_AND_ROLES.md).
**Login / identity:** [`../auth/TENANT_IDENTITY_MODEL.md`](../auth/TENANT_IDENTITY_MODEL.md) — this file does not define logins.
**Open work:** root [`TODO.md`](../../TODO.md) only.

---

## 1. The rule

Everyone in the company is a **Person** (`people`). Driver, dispatcher, mechanic, HR, etc. are **roles** (`person_roles`), never a separate table or directory. **No table besides `people` stores a person's name, phone or address.**

---

## 2. Tables (target and current state)

| Table | Holds | Code today |
|---|---|---|
| `people` | Every single-value fact about a person | Exists |
| `person_roles` | What job(s) the person does | Exists |
| `person_credentials` | Licences and certificates (any role) | Exists (built 2026-11-10) |
| `people_documents`, `people_document_files` | Files linked to `person_id` (renamed from `driver_documents`) | Exists |
| `people_hire_packets` | Immutable copy of the application at approval | Exists |
| `person_applications` | Onboarding workflow only (JSON) | Exists |
| `drivers`, `driver_profiles`, `driver_person_extensions`, `driver_phones` | **Legacy — to be dropped** | Still exist (see §8) |

### `people`

- One row per human per company. **Never hard-deleted.** `status` = `ACTIVE` / `SUSPENDED` / `DISABLED` only (no `APPLICANT`).
- Name (incl. middle), date of birth, optional sex/height, nationality, email, address, emergency contact.
- **Email** unique per company when not empty (`uq_people_tenant_email_norm`, on `lower(btrim(email))`). People are **never merged automatically by email**.
- **Phones:** `mobile_phone`, `home_phone`, `work_phone`, stored E.164 (phone rule in `TODO.md`). Replace legacy `people.phone` and `driver_phones`.
- **Postal:** `postal_code` absorbs `zip_code`.
- **Tax ID:** `tax_id_encrypted` (SSN or SIN, one column, dedicated key, never returned in full), `tax_id_last4`, `tax_id_type` (`SSN`/`SIN`), `tax_id_country`.
- **Work single-values:** `employment_relationship_type`, `driver_operating_subtype`, `provides_own_truck`, `provides_own_trailer`, `equipment_contribution_type`, `insurance_commercial_approved`, `is_team_driver`, `team_role_type`, experience fields.
- **Hire / termination:** current period only; overwritten on rehire; past periods live in the audit log (no engagements table).
- From approval: `employment_history`, `personal_references` (JSON), `agree_*` consents.
- **Every edit** writes `tenant_audit_logs` in the same transaction (old → new, who, when).
- **Not on `people`:** roles, credentials, logins, workspace admin authority.

### `person_roles`

- Allowed codes (10): `ACCOUNTING`, `DISPATCHER`, `DRIVER`, `HR`, `MANAGER`, `MECHANIC`, `OFFICE_ADMIN`, `OTHER`, `PAYROLL`, `SAFETY`. New codes need owner approval.
- Unique per person + role. **Rehire reactivates the same row**; never a second row.
- `OWNER` is **not** a role. `OWNER_OPERATOR` is not a role — it is `employment_relationship_type` on `people`. Workspace admin strings (`TENANT_*`, `ADMIN`) are never roles; code rejects them (`FORBIDDEN_OCCUPATIONAL_ROLE_CODES`).
- App permissions are RBAC, not `person_roles`.

### `person_credentials`

- `credential_type`: `CDL`, `DOT_MEDICAL_CARD`, `MECHANIC_CERT`, `FORKLIFT`, `TDG`, `OTHER`; number, class, region, country, endorsements, restrictions, conditions, issue/expiry, `is_current`.
- No duplicate on (type, number, region, country) trimmed + uppercased.
- **One current CDL per person.** Other types may have several current rows.
- Renewal = new row, old row `is_current = false`.
- Replaces `driver_profiles` and the licence columns once on `drivers` and `people`.

### `people_documents`

- Linked to `person_id`; optional `credential_id` when the file proves a credential.
- For a credential proof, the **credential's** expiry is authoritative; document `expiry_date` is for non-credential docs (insurance, contracts).

### `person_applications`

- Workflow only. Form data lives in `intake_payload` / `intake_submitted_snapshot` (JSON); admin corrections in `intake_review_audit`. Tax ID only in the encrypted columns, never JSON.
- Keeps `application_type` (which form) and `requested_role_code` (role granted on approve).
- `status`: `DRAFT → SUBMITTED → APPROVED | REJECTED`. `setup_status`: `pending → pending_downstream` on approve → `complete` only when an admin marks it. **Approval never completes onboarding.** `current_workflow_lane` is a queue hint only.

---

## 3. Approval (onboarding → People)

One transaction, all or nothing:

1. Find or create the Person (identity links or admin action — **not** by email alone).
2. Add / reactivate the `person_roles` row for `requested_role_code`.
3. Copy every uploaded file to People storage (`people_documents`); any failure aborts.
4. Write the `people` fields (field map below).
5. Insert `people_hire_packets` (full intake + docs; tax ID last4/type/country only).
6. Set the application `APPROVED` (idempotent).

After approval:

- The application is **locked** (`409 application_locked` on every write).
- **No sync either way.** People edits never change the application; the application keeps its frozen snapshot.
- HR requests new documents from People (`POST /api/v1/people/{id}/request-documents`); the old accepted file stays current until HR accepts the new one.
- Onboarding owns `person_applications` until approval; People owns everything after. No cross-reads after handoff.

**Field map:** names, DOB, sex, height, nationality, email → `people`; JSON `phone` → `mobile_phone` (`home_phone`/`work_phone` only if present); address → `people` (`postal_code` absorbs zip); emergency contact → `people`; tax ID columns → `people`; work single-values and hire/term → `people`; `requested_role_code` → `person_roles`; licence / medical → `person_credentials`; uploaded files → `people_documents`; `jobs[]` → `employment_history`; `refs[]` → `personal_references`; consents → `agree_*`.

**Setup mode** (`person_setup_ui_mode`, platform DB):
- `combined` (default): driver classification and compensation are saved on the application page; approval is blocked until both are saved.
- `segmented`: approval has no in-page prerequisites; classification and compensation happen later on the People page.

**Access:** every admin onboarding route needs tenant admin (`require_tenant_admin`).

**Role coverage:** only **DRIVER** is built end to end. Other application types are shown disabled; backend refuses them.

---

## 4. Dispatch eligibility (current code)

New trip / plan assignment needs: `drivers.is_active`, no `termination_date` on or before today, linked Person active, and an `APPROVED` driver application **or no driver application at all** (grandfathered). Pay readiness is **not** part of eligibility. Existing assignments are kept.

> This reads the legacy `drivers` row. Target: eligibility from `people` + `person_roles` (DRIVER) + `people.status`.

---

## 5. Removing the legacy driver tables

End state: `drivers`, `driver_profiles`, `driver_person_extensions`, `driver_phones` are dropped.

| Dropped | Moves to |
|---|---|
| `drivers` | hire/term → `people`; "is a driver" → `person_roles.DRIVER` |
| `driver_profiles` | `person_credentials` |
| `driver_person_extensions` | `people` columns |
| `driver_phones` | `people` phone columns |

Before `drivers` can go, these re-point from `driver_id` to `person_id` (composite FK, delete blocked; **fail-closed** — migration stops and lists rows it cannot resolve): `loads`, `trips`, `future_movement_plans`, `driver_equipment_defaults`, `equipment_current_attachments`, `fuel_transactions`, `fuel_card_account_assignments`.

Payroll tables (`pay_profiles`, `pay_entries`, `pay_run_items`) stay on `driver_id` until the **Payroll checkpoint**. How `people` links to `payees` is decided **only** there.

Order: one table per change, inventory writers → readers → stop writes → migration → screen proof. Do not reorder without owner approval.

---

## 6. Done so far

- Read rewire (Checkpoints 1–3): People, onboarding admin, dispatch picker read from `people` + roles.
- `drivers` contact columns dropped; `drivers` licence columns dropped.
- `people` directory columns added; licence columns removed from `people` again after `person_credentials` was built.
- `person_applications` contact columns dropped (JSON is the source).
- `driver_documents` → `people_documents`.
- `people` email unique index.
- `tenant_users` first/last name dropped; login reads the name from `people` (Identity step 3).

---

## 7. Not decided

- Engagements (work periods) table — deferred; hire/term on `people` until then.
- Which credentials / documents each role requires — with onboarding work.
- Payee link — Payroll checkpoint.
- `sex`, `height` — optional; may be dropped.
- The three application status fields — kept for now.

---

## 8. Conflicts found during the merge (owner to decide)

1. **10 roles vs code:** `APPLICATION_TYPES` in `app/models/person_application.py` has 8 codes — no `ACCOUNTING`, no `MANAGER`.
2. **Work facts on `people` vs onboarding rules:** [`Onboarding_Rules.md`](../application_onboarding/Onboarding_Rules.md) §1 says role-, equipment- and business-specific facts must not be collapsed into generic Person fields. This MASTER (and the code) puts O/O truck/trailer, insurance and team flags on `people`.
3. **Dispatch eligibility (§4)** still reads `drivers`; no target spec beyond "people + DRIVER role + status".

Legacy code found in this review is listed in `TODO.md` (Identity item 8a).
