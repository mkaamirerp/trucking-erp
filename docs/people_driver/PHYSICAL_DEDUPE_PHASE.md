# Physical dedupe phase — schema-first (People company directory)

**Status:** Investigation / owner alignment — **no migrations in this doc.**  
**Branch context:** After Checkpoint 3 (read overlay). Goal: **one stored fact, one place** in the tenant DB, not “looks right on screen.”  
**Out of scope for this phase:** **`platform_users`** (global account plane — investigate later; do not drop or rewire in dedupe slice 1).

---

## Principles (owner-aligned)

1. **`people`** = **company directory** for a tenant: name, contact, address, notes, **`status`**, optional **`platform_user_id`** link.  
2. **`person_roles`** = job hats (DRIVER, DISPATCHER, …) — not contact fields.  
3. **`driver_profiles`** = **driver-role facts** (licence number/region/expiry) keyed by **`person_id`** — **not** a second copy of name/phone/email/address.  
4. **`drivers`** = **temporary operational FK map** (`id`, `tenant_id`, `person_id`) until Load/Trip migration — **not** a directory table (drop contact, licence, payee FK later).  
5. **`person_applications`** = **intake / workflow evidence** until linked; after **`person_id`** is set, application columns are history (writers must not overwrite **`people`**).  
6. **Frozen snapshots** (fuel `*_snapshot`, audit labels, pay run snapshots) stay — not directory duplicates.  
7. **Brokers, company profile, mailboxes, OTP/login security** — not People; excluded from dedupe.

---

## Payee naming — clarify `people.payee_id`

**There is no `people.payee_id` in the current schema** (and the master plan **forbids** pay master on **`people`**).

| Today | Target (plan §4) |
|-------|------------------|
| **`drivers.payee_id`** → **`payees`** | **`person_engagements`** (or equivalent) → **`payees`**, keyed by **`person_id`** + employment period |
| **`payees.display_name`** copied at create | **Person payee:** name from **`people`** at read time (or cached only for company/legal payees) |
| | **Company / O/O corp payee:** **`display_name`** / **`incorporation_name`** stays (not a People directory copy) |

So we **do not** agree on **`people.payee_id`** as the end state. We agree: **person-linked payees resolve identity from `people`; payee row stays financial identity; link belongs on engagement (or approved join table), not on the directory row.**

---

## `tenant_users` and `people` (same human — not two identities)

**Product rule:** A **`tenant_users`** row is **not** a second kind of person. It is the **tenant-local login/account** for someone who already belongs in the company directory as **`people`**. One human → one **`people`** row; **`tenant_users.person_id`** points at it. Name, phone, email, and address for that human live on **`people`** only (after dedupe).

- **`tenant_users`** holds **account** fields: **`email_norm`**, password, session, status, theme — plus optional **`person_id`**.  
- **`first_name` / `last_name` on `tenant_users`** are **legacy copies** (provision seed and **`tenant_auth_sync`** refresh them from **`platform_users`** for each synced member). They are **not** a parallel directory.  
- **`platform_tenant_user_map`** links **`platform_user_id`** ↔ **`tenant_user_id`** for dual auth; **`platform_users`** is out of scope in this phase.  
- **Dedupe end state (D5):** drop **`tenant_users.first_name` / `last_name`**; all display reads **`people`** via **`person_id`**. Fix any UI/API that still reads tenant user names without that join before drop.

---

## Directory duplicates — live copies (tenant business DB)

| Table | Directory-like columns | End state | Notes |
|-------|------------------------|-----------|--------|
| **`people`** | *(canonical)* | **Keep** | Company directory SoT |
| **`drivers`** | first/last, email, phone | **Drop columns** then table | FK map only until CP6 |
| **`drivers`** | license_* , hire/term | **Drop columns** | Licence → **`driver_profiles`**; employment → future **`person_engagements`** |
| **`drivers`** | **`payee_id`** | **Drop column** | Move link to engagement → payee |
| **`tenant_users`** | first_name, last_name | **Drop columns** | Join **`people`** for display |
| **`driver_phones`** | phone (via **driver_id**) | **Re-key to `person_id`** | Decide vs **`people.phone`** (primary vs list — pick one model) |
| **`payees`** | **`display_name`** | **Person payee:** stop storing person name; **company payee:** keep | Reads must join **`people`** for DRIVER-type payees |
| **`person_applications`** | name, email, phone, address columns | **Keep columns** as **intake evidence** | Not live directory after link; stop writers overwriting **`people`** |
| **`driver_profiles`** | license_* only | **Keep** | Not directory duplicate |
| **`driver_documents`** | expiry on CDL row | **Remove operational expiry** | Optional **scan metadata** only; operational expiry → **`driver_profiles.license_expiry`** |

---

## Not directory duplicates (explicit exclude)

- **`platform_users`** — global account (dedupe phase **excluded**).  
- **`platform_workspace_intake_requests`** — signup form snapshot.  
- **`fuel_*` snapshots**, **`audit_events`** labels, **`compensation_profiles.worker_type_snapshot`**, etc.  
- **`brokers`**, **`platform_company_profiles`**, **`load_stops`**, email tables, security/OTP tables.

---

## Schema-first work order (before code drops)

Each row is: **inventory writers → inventory readers → stop writes → migration → screen proof** on disposable tenant.

| Order | Target | Risk |
|------|--------|------|
| **D1** | **`drivers`** contact columns | High read/write surface; approve sync still writes |
| **D2** | **`drivers.license_*`** | **In progress (code + migration):** stop write/copy; API reads from **`driver_profiles`**; drop columns via **`drop_drivers_license_columns_{fmp,x5}`** (pin branch revision) |
| **D3** | **`drivers.payee_id`** | Blocked on **engagement/payee link** design (short design STOP if needed) |
| **D4** | **`payees.display_name`** for person payees | Payroll/settlement read audit |
| **D5** | **`tenant_users`** name columns | Auth sync + admin UI reads |
| **D6** | **`driver_phones`** → **`person_id`** | Schema change + **`people.phone`** policy |
| **D7** | **`driver_documents`** CDL expiry | Doc vs profile semantics (owner: metadata OK) |

**Later (separate arc):** drop **`drivers`** table (Checkpoint 6), **`person_engagements` DDL** (was “Engagements checkpoint” — may merge into D3).

---

## Open owner decisions (block migrations until chosen)

1. **Phones:** **`people.phone`** single primary **vs** **`person_phones`** list (with or without primary flag) — not both as competing SoT.  
2. **CDL document row:** allow **non-operational** “expiry read from scan at upload” JSON/metadata vs strip **`expiry_date`** entirely.  
3. **Person payee link:** confirm **`person_engagements.payee_id`** cardinality before dropping **`drivers.payee_id`**.

---

## Relation to prior checkpoints

| Checkpoint | What it did | What dedupe does |
|------------|-------------|------------------|
| **CP1–1C** | Writers, links, auth **`person_id`** | Does not remove columns |
| **CP3** | Read overlay from **`people`** | Does not remove columns |
| **CP4 (plan)** | Drop quarantined columns | **This phase executes CP4 early** on disposable data |
| **Engagements (plan)** | Pay chain DDL | Overlaps **D3/D4** — schema design first |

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
