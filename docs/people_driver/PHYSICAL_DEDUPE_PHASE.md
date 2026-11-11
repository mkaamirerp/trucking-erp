# Physical dedupe phase — schema-first (TruckERP Directory)

**Status:** Investigation / owner alignment — **no migrations in this doc.**  
**Branch context:** After Checkpoint 3 (read overlay). Goal: **one stored fact, one place** in the tenant DB, not “looks right on screen.”  
**Out of scope for this phase:** **`platform_users`** (global account plane — investigate later; do not drop or rewire in dedupe slice 1).

**Owner alignment:** [`PEOPLE_SOT_MASTER_PLAN.md`](./PEOPLE_SOT_MASTER_PLAN.md) — **TruckERP Directory (2026-11-06)**.

**Table-level target (pending owner review):** [`DIRECTORY_TARGET_SCHEMA_2026-11-06.md`](./DIRECTORY_TARGET_SCHEMA_2026-11-06.md).

---

## Principles (owner — 2026-11-06)

1. **TruckERP Directory.** Everyone is a **person** (`people`). There is **no** driver / mechanic / HR **identity** table. A **role** is something a person has (`person_roles`). Everything attached to a person lives in the **Directory** (`people` plus **`person_roles`**, **`person_credentials`**, **`person_documents`**).

2. **`people`** holds **every single-value fact** about the person: name; **email** (unique per company when not empty); address; phones **`mobile_phone`**, **`home_phone`**, **`work_phone`** (these **replace** legacy **`people.phone`** and **`driver_phones`**); **`status`** (ACTIVE / SUSPENDED / DISABLED); **`platform_user_id`**; employment type (employee / owner-operator / contractor); **provides own truck**; **provides own trailer**; **equipment contribution**; **commercial insurance approved**; **team driver**; **team role**. **Change history** uses the **existing People audit log** (old → new, who, when). **No `person_engagements` table.**

3. **`person_roles`** — starting list of **10** codes: **`ACCOUNTING`**, **`DISPATCHER`**, **`DRIVER`**, **`HR`**, **`MANAGER`**, **`MECHANIC`**, **`OFFICE_ADMIN`**, **`OTHER`**, **`PAYROLL`**, **`SAFETY`**. **`OWNER` is not a role.** Additional codes require owner approval.

4. **`person_credentials`** — one list **per person** for licences and certificates. **One current CDL** per person; other types may have several current rows; no exact duplicate on normalized type+number+region+country. Replaces **`driver_profiles`** and driver licence columns. See target schema.

5. **`person_documents`** — rename from **`driver_documents`** / **`driver_document_files`**; link **`person_id`** (not **`driver_id`**). CDL proof docs may link **`credential_id`**; credential expiry is authoritative for proved credentials.

6. **`person_applications`** — **workflow only**; master contact data in **JSON** (`intake_payload` / snapshot). **Keep `application_type`** (form) and **`requested_role_code`** (approve role). **Dropped** denormalized name/contact columns (owner: **no backfill** — deploy code before migration; demo may wipe stale column-only values). SSN in **encrypted columns**, not JSON.

7. **End state — these tables are dropped:** **`drivers`**, **`driver_profiles`**, **`driver_person_extensions`**, **`driver_phones`**. Use the **existing checkpoint order** in [`PEOPLE_SOT_MASTER_PLAN.md`](./PEOPLE_SOT_MASTER_PLAN.md) for **when** each is dropped; **do not reorder** without owner approval.

8. **D2 (`092c296`) — superseded on one point.** That checkpoint treated **`driver_profiles`** as the **ongoing** licence store for three fields. **Credentials** is the **permanent** licence/certificate home; **`driver_profiles`** is **legacy / intermediate** until replaced and dropped.

9. **Payee link** — **settled only in the Payroll checkpoint.** This phase does **not** decide how **`people`** or legacy **`drivers.payee_id`** connect to **`payees`**.

10. **Frozen snapshots** (fuel `*_snapshot`, audit labels, pay run snapshots) stay — not directory duplicates.

11. **Brokers, company profile, mailboxes, OTP/login security** — not People; excluded from dedupe.

---

## Payee naming (deferred)

**Payee linkage is Payroll-owned** — see **§9** above. Historical references to **`person_engagements`** or a fixed Person → ? → Payee chain in older notes are **not** current Directory doctrine.

---

## `tenant_users` and `people` (same human — not two identities)

**Product rule:** A **`tenant_users`** row is **not** a second kind of person. It is the **tenant-local login/account** for someone who already belongs in the company directory as **`people`**. One human → one **`people` row**; **`tenant_users.person_id`** points at it. Name, email, address, and the **three** phone slots for that human live on **`people`** only (after dedupe).

- **`tenant_users`** holds **account** fields: **`email_norm`**, password, session, status, theme — plus optional **`person_id`**.  
- **`first_name` / `last_name` on `tenant_users`** are **legacy copies** (provision seed and **`tenant_auth_sync`** refresh them from **`platform_users`** for each synced member). They are **not** a parallel directory.  
- **`platform_tenant_user_map`** links **`platform_user_id`** ↔ **`tenant_user_id`** for dual auth; **`platform_users`** is out of scope in this phase.  
- **Dedupe end state (D5):** drop **`tenant_users.first_name` / `last_name`**; all display reads **`people`** via **`person_id`**. Fix any UI/API that still reads tenant user names without that join before drop.

---

## Directory duplicates — live copies (tenant business DB)

| Table | Directory-like columns | End state | Notes |
|-------|------------------------|-----------|-------|
| **`people`** | *(canonical Directory)* | **Keep** | Single-value SoT per §2 |
| **`drivers`** | first/last, email, phone | **Drop columns** then **drop table** | FK map only until CP6 / Directory drop order |
| **`drivers`** | licence columns (**D2**) | **Dropped** | Interim via `driver_profiles`; permanent → **`person_credentials`** |
| **`drivers`** | hire/term, payee, roster flags | **Drop / not authoritative** | Employment single-values → **`people`**; payee → **Payroll checkpoint** |
| **`tenant_users`** | first_name, last_name | **Drop columns** | Join **`people`** for display |
| **`driver_phones`** | phone via **`driver_id`** | **Drop table** | Replaced by **`people.mobile_phone`** / home / work |
| **`driver_profiles`** | partial licence copy | **Drop table** | **Superseded** by **`person_credentials`** |
| **`driver_person_extensions`** | workforce flags | **Drop table** | → **`people`** columns per target schema |
| **`driver_documents`** | via **`driver_id`** | **Rename** → **`person_documents`** | + **`credential_id`**; drop **`issuing_country_snapshot`** |
| **`person_applications`** | 11 copied contact columns | **Drop columns** | JSON + encrypted SSN only |
| **`payees`** | **`display_name`** for person-linked payees | **Person payee:** resolve name from **`people`** | **Company / O/O corp:** `display_name` / legal name stays — **Payroll checkpoint** |

## Re-point and drop order (end state)

See [`DIRECTORY_TARGET_SCHEMA_2026-11-06.md`](./DIRECTORY_TARGET_SCHEMA_2026-11-06.md). **Re-point** `loads`, `trips`, FMP, equipment, fuel from **`driver_id`** to **`person_id`** before dropping **`drivers`**. **Payroll** tables stay on **`driver_id`** until Payroll checkpoint.

---

## Not directory duplicates (explicit exclude)

- **`platform_users`** — global account (dedupe phase **excluded**).  
- **`platform_workspace_intake_requests`** — signup form snapshot.  
- **`fuel_*` snapshots**, **`audit_events`** labels, **`compensation_profiles.worker_type_snapshot`**, etc.  
- **`brokers`**, **`platform_company_profiles`**, **`load_stops`**, email tables, security/OTP tables.

---

## Schema-first work order (before code drops)

Each row is: **inventory writers → inventory readers → stop writes → migration → screen proof** on disposable tenant.

| Order | Target | Risk / notes |
|------|--------|--------------|
| **D1** | **`drivers`** contact columns | High read/write surface; approve sync still writes |
| **D2** | **`drivers.license_*`** | **Shipped (`092c296`):** interim read via **`driver_profiles`**; drop driver licence columns. **Superseded:** permanent home → **`person_credentials`**. |
| **D-new** | **`person_credentials` DDL** | **Built 2026-11-10:** `person_credentials_{fmp,x5}` + copy; licence/medical scalars dropped from `people` via `drop_people_licence_columns_{fmp,x5}` |
| **D-new** | **`person_applications` column drop** | **Code pushed (`880ff43b+`):** JSON SoT; pin migrations `drop_person_applications_contact_columns_{fmp,x5}` after API; no column backfill |
| **D-new** | **`people_documents` rename** | **Done:** table is **`people_documents`** / **`people_document_files`** (person-scoped) |
| **D3** | **`drivers.payee_id`** | **Payroll checkpoint** — design STOP until owner decides link |
| **D4** | **`payees.display_name`** for person payees | Payroll/settlement read audit |
| **D5** | **`tenant_users`** name columns | Auth sync + admin UI reads |
| **D6** | **`driver_phones`** | **Drop table** — replaced by **`people`** phone slots |
| **D7** | **`driver_documents`** vs **credential/document** model | Proof files link to **person**; metadata vs operational expiry — align with **credentials** |

**Later (Directory end state):** drop **`drivers`**, **`driver_profiles`**, **`driver_person_extensions`**, **`driver_phones`** per **checkpoint order** in the master plan.

---

## Open owner decisions (block migrations until chosen)

1. **`person_credentials` + `person_documents` DDL** — per [`DIRECTORY_TARGET_SCHEMA_2026-11-06.md`](./DIRECTORY_TARGET_SCHEMA_2026-11-06.md); file storage links.
2. **CDL file row:** operational fields vs proof-only metadata once **`credentials`** is authoritative.
3. **Payee link** — **`drivers.payee_id`** retirement — **Payroll checkpoint only**.

---

## Relation to prior checkpoints

| Checkpoint | What it did | What dedupe does |
|------------|-------------|------------------|
| **CP1–1C** | Writers, links, auth **`person_id`** | Does not remove columns |
| **CP3** | Read overlay from **`people`** | Does not remove columns |
| **CP4 (plan)** | Drop quarantined columns | **This phase executes CP4 early** on disposable data |
| **Payroll** | Pay chain / **`drivers.payee_id`** | Overlaps **D3** — owner design first |

---

## Next step when coding resumes

1. Owner signs this inventory + open decisions.  
2. Per **D1**: `rg`/audit **writers** and **readers** of **`drivers.first_name`** (etc.) — SQL + app.  
3. Single migration + stop-write PR for **D1** only; rebuild demo tenant; browser proof.  
4. Repeat — **no multi-table drop PRs.**

### D1 progress (code)

| Step | Status |
|------|--------|
| Stop-write: `sync_operational_drivers_core_from_person` | Done — returns linked driver ids only |
| Stop-write: approve materialize insert uses placeholders | Done — not People copy |
| Readers: list/detail/summary API overlay | Done (CP3 + summary fix) |
| Readers: load version-conflict snapshots | Done — `_load_conflict_server_snapshot_json` |
| Legacy unlinked `drivers` + admin POST create | Still writes contact (until link or drop) |
| Migration: drop `drivers.first_name/last_name/email/phone` | **Done** — `drop_drivers_contact_columns_{fmp,x5}` (**run pinned tenant revision before API deploy**) |

**Deploy order (D1):** On each branch pin in order: `drop_driver_onboarding_submissions_*` then `drop_drivers_contact_columns_*` (FMP: `…_fmp`; x5: `…_x5`). Apply migrations before API deploy at `4f91d2d+`.

Pointer: [`PEOPLE_SOT_MASTER_PLAN.md`](./PEOPLE_SOT_MASTER_PLAN.md)
