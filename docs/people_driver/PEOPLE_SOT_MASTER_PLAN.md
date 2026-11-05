# People source of truth — master plan

**Status:** Owner-approved **structure for discussion**; **no broad implementation** until you explicitly approve Agent mode per checkpoint.  
**Branch context:** `people-slice-1` (People Slice 1 lifecycle **must not be reverted**).  
**Replaces:** fragmented Cursor plans `people_identity_wiring_14faec46` and `people_sot_schema_rewire_3cfcb7d2` (deleted).

---

## Executive summary

TruckERP grew by **isolated modules**: each feature added tables with duplicate name/email/phone and weak links, so one human (e.g. Mohammad Amir Khokhar) appears as many unrelated records. The fix is **not** more department tables (`HR.payee_id`, `Mechanic.payee_id`, …) and **not** treating **`drivers`** as “the employee.”

**Target model:**

- **`people`** — one row per human per tenant (profile, workforce status, hire/term, **`payee_id`**).
- **`person_roles`** — driver, dispatcher, mechanic, HR, … (roles, not separate people).
- **`person_applications`** — onboarding intake + workflow + role on invite; linked by **`person_id`**; not a live profile master after link.
- **Payroll** — **`payees` + `compensation_profiles`** (extended): pay **the person**; rates keyed by **role**; manager sets at **onboarding** approve.
- **`drivers`** — **keep a thin table for now** only as **`person_id` ↔ `driver_id`** for legacy trip/load/fuel/doc FKs. **Rosters and assignment use `people` + roles**, not `SELECT FROM drivers`.

**Execution order (owner lock):**

1. **Settle schema + writer rules** (Checkpoint 1) → **STOP** for approval.  
2. **Repair demo duplicates** where needed for constraints (Checkpoint 2) → **STOP**.  
3. **Rewire APIs/UI** to People + roles (Checkpoint 3) → **STOP** per batch.  
4. **Payroll checkpoint** — `people.payee_id`, unwind `drivers.payee_id` (separate STOP, `AGENTS.md`).  
5. **Quarantine shrink** — drop duplicate columns on `drivers`, apps, login (Checkpoint 4).  
6. **Later** — Load/Trip rewire to `person_id`; **drop `drivers` table** (Checkpoint 6, owner + MASTER.md).

```mermaid
flowchart TB
  subgraph now [Now approved to keep]
    ThinDrv[drivers thin FK map only]
  end
  subgraph phase1 [After schema approved]
    Schema[Checkpoint 1 writers plus links]
    Repair[Checkpoint 2 demo repair]
  end
  subgraph phase2 [After rewire]
    Rewire[Checkpoint 3 People plus roles]
    Pay[Checkpoint Payroll]
    Shrink[Checkpoint 4 column drops]
  end
  subgraph later [Load Trip owner approval]
    DropDrv[Checkpoint 6 drop drivers table]
  end
  Schema --> Repair --> Rewire --> Pay --> Shrink --> DropDrv
  ThinDrv -.->|quarantine then remove| DropDrv
```

---

## Decisions ledger (yes / no — from owner discussion)

| Topic | Decision |
|--------|----------|
| Revert People Slice 1 (`people.status`, lifecycle APIs) | **No** |
| One human = one `people` row per tenant | **Yes** |
| Driver, dispatcher, mechanic, HR are **roles** (`person_roles`), not separate humans | **Yes** |
| You **hire** and **terminate** the **person** (dates on `people`), not “the driver row” | **Yes** |
| You **pay** the **person** (`people.payee_id` → `payees`), not “driver #7” | **Yes** |
| Pay structure (mile, hourly, commission) lives in **Payroll tables**, set by manager at **onboarding** | **Yes** |
| Add `dispatchers.payee_id`, `hr.payee_id`, `mechanics.payee_id`, or per-department payee columns | **No** |
| Role-scoped compensation on **same payee** (multiple profiles by `role_code`) | **Yes** (Payroll checkpoint) |
| List rosters and assign trips using **`people` + `person_roles`** | **Yes** |
| Use **`drivers` table** as the workforce directory or “who is a driver” | **No** |
| Keep **`drivers` table thin for now** (`person_id` → `driver_id` for legacy FKs) | **Yes** |
| Create a **`drivers` row** for dispatcher / HR / mechanic **only** onboarding | **No** |
| Lazy-create **`drivers` row** only when persisting a write that still requires `driver_id`, after Person + DRIVER role chosen | **Yes** |
| Old pattern: everyone workforce-shaped crammed into **`drivers`** (owner = dispatcher = mechanic) | **Reject** — historical mistake |
| `person_applications` as editable profile master after `person_id` linked | **No** — read-through to `people`; JSON/columns = evidence |
| New tenant table storing workforce name/email without `person_id` | **No** (STOP per `AGENTS.md`) |
| Drop legacy **`driver_onboarding_submissions`** | **Yes** — migration in repo; applied local FMP demo line |
| Implement broad UI rewire before schema/writers approved | **No** |
| Delete **`drivers` table** before Load/Trip FK rewire | **No** |
| Commit/push/deploy without owner saying so | **No** |

---

## What went wrong (root cause)

Each capability was built as a **greenfield module** with a **full profile copy** instead of linking to **`people`**.

| Surface | Table(s) | Problem |
|---------|----------|---------|
| People page | `people`, `person_roles`, `driver_profiles` | Canonical but not wired to invite/login |
| Admin Users | `platform_users`, `tenant_users` | Profile copy; invite often **no `person_id`** |
| Onboarding | `person_applications` | Invite **no Person** until approve; duplicate profile columns |
| Dispatch / pay (legacy) | `drivers` | Second person + **`payee_id`**; roster queries hit **`drivers`** |
| Payroll (partial) | `payees`, `compensation_profiles` | Reachable only via **`drivers.payee_id`** today |

**Payroll drift:** If payee exists only on **`drivers`**, you either fake non-drivers as drivers or invent **`*.payee_id`** per department. Owner fix: **`people.payee_id`** + role on compensation.

---

## Target architecture

```mermaid
flowchart LR
  Invite[Admin invite plus role]
  Invite --> App[person_applications]
  App --> Person[people]
  Approve[Approve] --> Roles[person_roles]
  Person --> Roles
  Person --> Payee[people.payee_id to payees]
  Payee --> Comp[compensation_profiles by role]
  Assign[Assign load or trip] --> Pick[people where DRIVER role]
  Pick --> Person
  Pick -->|legacy write only| Map[drivers person_id to driver_id]
```

### Layer table

| Layer | Tables | Responsibility |
|-------|--------|------------------|
| Identity + roster | **`people`**, **`person_roles`** | Who exists; who has which role; assignment pick lists |
| Intake | **`person_applications`** | Link, role on invite, workflow, frozen JSON evidence |
| Person-scoped driver facts | **`driver_profiles`**, **`driver_person_extensions`** | License, classification — on **`person_id`**, not driver-as-person |
| Pay | **`payees`**, **`compensation_profiles`** (+ future Payroll) | **`people.payee_id`**; rates by **role** |
| Login | **`tenant_users`**, **`platform_users`** | Auth; **`tenant_users.person_id`** for workforce |
| Legacy FK map (temporary) | **`drivers`** | **`driver_id`** only where trips/loads/fuel/docs still require it |

### `people` — live master (target columns)

| Column group | Notes |
|--------------|--------|
| `id`, `tenant_id` | Identity |
| `platform_user_id` | Optional login link |
| **`payee_id`** (target) | → `payees.id`, one payee per person |
| **`status`** | Workforce ACTIVE / SUSPENDED / DISABLED (Slice 1; not login LOCKED) |
| `first_name`, `last_name`, `phone`, `email`, address*, `notes` | **Canonical profile** |
| **`hire_date`, `termination_date`** (target migration) | Employment on **person**, not on `drivers` |

### On approve (target writers)

1. **Find-or-create** one **`people`** row (dedupe by normalized email).  
2. Add **`person_roles`** for **`requested_role_code`** (and any admin-added roles).  
3. Write **Payroll** for that role (Payroll checkpoint — not gated on `drivers`).  
4. **Only if** a legacy API write needs **`driver_id`**: ensure **`drivers`** row as map for **`person_id`** with DRIVER role — **not** the source of “who is a driver.”

---

## `drivers` table lifecycle (owner sequence)

| Phase | `drivers` meaning |
|-------|-------------------|
| **Now (approved)** | Thin table stays. Rows = **`person_id` ↔ `driver_id`**. No roster semantics. |
| **After Checkpoint 1–3** | Quarantine: profile, hire/term, **`payee_id`**, **`is_active`** no longer authoritative — reads/writes go through **`people`** + **`person_roles`**. |
| **After Checkpoint 4** | Drop quarantined **columns** on `drivers` where safe (keep `id`, `tenant_id`, `person_id` until FK rewire). |
| **Checkpoint 6 (later)** | Load/Trip keys **`person_id`** (or approved ops model); **drop table or replace with view**. |

**Eligibility (target):** `people.status` + active **`person_roles`** — **not** `drivers.is_active` as master.

---

## Quarantine summary

**Quarantine** = column may exist temporarily; **product must not treat it as master**.

| Table | Quarantined (master → `people` or `driver_profiles`) | Stays |
|-------|------------------------------------------------------|--------|
| **`drivers`** | name, contact, hire/term, license copies, **`payee_id`**, **`is_active`** as roster | `id`, `tenant_id`, `person_id` until table dropped |
| **`tenant_users`** | `first_name`, `last_name` for workforce | auth fields, **`person_id`** |
| **`person_applications`** | live profile columns after link | workflow, JSON evidence |
| **`platform_users`** | workforce display | login plane; map via `people.platform_user_id` |

**Allowed duplication:** FKs, workflow fields, **`intake_submitted_snapshot`**, audit JSON — not three editable copies of the same live name.

**Not in scope:** brokers, load stops, fuel vendor fields — same column names, different domain.

---

## Evidence base (local `tenant_demo`, tenant_id 53 — read-only audit)

Snapshot from Phase A (discussion DB on owner laptop; not EC2 unless re-run):

| Metric | Count |
|--------|------:|
| `people` | 16 |
| `person_applications` | 218 |
| Duplicate `people` same email `mkaamir@gmail.com` | **5** ids (1, 2, 3, 35, 36) |
| `tenant_users` same email, **`person_id` null** | 1 |
| APPROVED app with **`person_id` null** | 1 (app id 6) |
| Unlinked legacy `drivers` | 8 |
| `driver_onboarding_submissions` | **0 rows** — table removed via migration |

**Duplicate cause:** Person created **per approve** without email dedupe; invite does not create Person; login never linked.

**Field duplication:** 11 profile-style columns on `person_applications` mirrored on `people`; 4 again on `drivers`; 2 + email on `tenant_users`.

Re-run audit: owner says **“report”** — SQL on approved DB only.

---

## Already done (pending commit if not on branch)

- Tenant migrations to **drop `driver_onboarding_submissions`**:  
  `alembic_tenant/drop_driver_onboarding_submissions_ddl.py`,  
  `alembic_tenant/versions/drop_driver_onboarding_submissions_fmp.py`,  
  `drop_driver_onboarding_submissions_x5.py`  
- Guard updates: `scripts/tenant_revision_plan.py`, `scripts/tenant_migrate_preflight.sh`, `.github/workflows/alembic_guard.yml`  
- Local demo FMP line upgraded through **`drop_driver_onboarding_submissions_fmp`** (verify API image bake + x5 siblings when owner approves migrate).

---

## Checkpoints (one at a time — STOP after each)

### Checkpoint 0 — Structure lock

**This document.** Owner approves ledger + order before Checkpoint 1 Agent work.

---

### Checkpoint 1 — Schema + writers (no broad UI)

**Goal:** One Person policy; early `person_id` on apps; no new duplicate People.

| Slice | Work |
|-------|------|
| **1A** | Unique partial index on `(tenant_id, lower(trim(email)))` where email present — **fail closed** if dupes (repair first). |
| **1B** | Invite: find-or-create `people`, set `person_applications.person_id`. Approve: dedupe by email; **`person_roles`** for all roles; **`drivers` map only at legacy write boundary**. |
| **1C** | Admin invite: set `tenant_users.person_id` (+ `platform_user_id` when applicable). |
| **1D** | Stop refreshing canonical fields onto `drivers` after link; APIs return names from **`people`**. |

**Tests:** disposable DB — same email → one `people.id`; PATCH driver name when linked → 409.

**Files (extend in place):** `app/routers/admin_onboarding.py`, `driver_onboarding.py`, `tenant_admin.py`, `app/services/people_workspace.py`.

**STOP** for owner review.

---

### Checkpoint 2 — Data repair (owner-approved DB)

- Survivor map for duplicate emails (owner picks canonical ids).  
- Repoint `person_applications`, `drivers`, `tenant_users` **`person_id`**.  
- Fix app **#6** null `person_id`.  
- Clone first; paste before/after counts. **STOP** before shared hosts.

---

### Checkpoint 3 — Rewire reads (People + roles)

1. People workspace — links to app, login, legacy `driver_id` map if present.  
2. Driver APIs — join **`people`**; deprecate duplicate fields in responses.  
3. Onboarding admin — show `person_id`, filter by person.  
4. Admin Users — `person_id`, “Open in People.”  
5. **Dispatch assignment** — picker = **`people` + DRIVER `person_roles` + `people.status`**; map to **`driver_id`** only if persistence requires it.

**Forbidden:** assignment UX listing **`drivers`** as roster; profile PATCH on `drivers` / `tenant_users` bypassing People.

**STOP** after each batch.

---

### Checkpoint Payroll — Person-scoped pay (STOP `AGENTS.md`)

- Add **`people.payee_id`** → **`payees`**; prefer **`payees.person_id`**.  
- **`compensation_profiles`** (or successor) keyed by **payee + `role_code`**.  
- Onboarding compensation card writes Payroll for **`requested_role_code`** without requiring **`drivers`**.  
- Deprecate **`drivers.payee_id`** in writers and pay-run resolution.

**Forbidden:** department **`*.payee_id`** tables.

---

### Checkpoint 4 — Schema shrink (optional)

Drop redundant columns when grep proves zero readers:

- `drivers`: profile, hire/term, license copies, **`payee_id`**.  
- `person_applications`: optional collapse of live profile columns to JSON-only (owner choice).  
- `tenant_users`: display first/last if always from People.

Separate migrations per drop.

---

### Checkpoint 5 — Repo docs

- Keep **`docs/people_driver/PEOPLE_SOT_MASTER_PLAN.md`** current.  
- Add audit artifact e.g. `IDENTITY_FIELD_DUPLICATION_AUDIT_tenant_demo.md` when re-run.  
- Short pointer in **`GPTMASTER.md`** Step 1 (does not replace `people-first-operational-projections.mdc`).

---

### Checkpoint 6 — Drop `drivers` table (Load/Trip — out of scope until approved)

- Rewire `loads` / `trips` / fuel / docs to **`person_id`** (or approved ops model per `docs/load_trip/MASTER.md`).  
- Migrate historical **`driver_id`** or retain map in archive.  
- Drop **`drivers`** or replace with view.

**STOP** — cross-module; owner + MASTER.md.

---

## Process rules

- **Discussion** in chat; **report** = rerun SQL/code evidence when owner asks.  
- One checkpoint = one review commit; **push/deploy/migrate** only when owner authorizes.  
- Local demo **`tenant_demo`** for audits unless owner approves EC2.  
- No `git commit --no-verify`; no `TRUCKERP_PROTECTED_APPROVED` by agent.  
- Cross-module changes (pay runs, trips FKs): **STOP report** per **`AGENTS.md`**.  
- Extend existing module files; no new production files without STOP (`existing-module-no-new-file-without-report.mdc`).

---

## Suggested first execution slice (when owner says go)

**Checkpoint 1B only:** find-or-create Person on onboarding invite + approve dedupe + `tenant_users.person_id` on admin invite — **no** column drops, **no** demo merge until 1B tests pass on disposable DB.

---

## Key code references

| Area | Path |
|------|------|
| Person model | `app/models/person.py` |
| Applications | `app/models/person_application.py`, `app/routers/admin_onboarding.py`, `app/routers/driver_onboarding.py` |
| Person creation on approve | `driver_onboarding.py` — `_ensure_person_entities_for_application` |
| People-first PATCH guard | `app/policies/people_first_operational_projection.py` |
| Driver / pay legacy | `app/models/driver.py`, `app/models/payee.py` |
| Onboarding compensation (rewire) | `app/services/driver_compensation_setup.py` |
| People workspace pay read (rewire) | `app/routers/people_workspace.py` |
| Behavior doc | `docs/people_driver/PEOPLE_ONBOARDING_CURRENT_BEHAVIOR.md` |

---

## Implementation checklist (track in PRs)

- [ ] Checkpoint 0 — owner signs this plan  
- [ ] Checkpoint 1A — email unique migration  
- [ ] Checkpoint 1B — invite + approve writers  
- [ ] Checkpoint 1C — login `person_id`  
- [ ] Checkpoint 1D — driver quarantine writers  
- [ ] Checkpoint 2 — demo repair  
- [ ] Checkpoint 3 — API/UI rewire  
- [ ] Checkpoint Payroll — `people.payee_id` + role compensation  
- [ ] Checkpoint 4 — column drops  
- [ ] Checkpoint 5 — GPTMASTER pointer + audit doc  
- [ ] Checkpoint 6 — drop `drivers` (Load/Trip)  
- [ ] Commit drop `driver_onboarding_submissions` migration (if not on branch)
