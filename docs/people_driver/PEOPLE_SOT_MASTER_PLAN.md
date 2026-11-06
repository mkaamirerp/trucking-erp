# People source of truth — master plan

**Status:** **Checkpoint 3** read rewire done; **Physical dedupe** (schema-first) is next — see [`PHYSICAL_DEDUPE_PHASE.md`](./PHYSICAL_DEDUPE_PHASE.md). **`platform_users`** out of scope until separate investigation.  
**Branch context:** `people-slice-1` (People Slice 1 lifecycle on **`people.status`** stays; do not revert).  
**Document type:** Architecture and delivery plan (not a code diff or migration script).

**Universal vocabulary (all docs and UI):** [`../shared/product/PEOPLE_DIRECTORY_AND_ROLES.md`](../shared/product/PEOPLE_DIRECTORY_AND_ROLES.md) — *Person = directory; DRIVER / DISPATCHER / MECHANIC / HR = roles, not separate people.*

---

## Executive summary

TruckERP grew by **isolated modules**: duplicate name/email/phone and weak links made one human appear as many records. The target separates **who someone is** (`people`), **what job they do** (`person_roles`), **who runs the workspace** (membership / **Tenant Root Admin**), **who can use the app** (RBAC), and **how they are paid** (**person_engagements** → **payees**). Legacy **`drivers`** stays only as a thin FK map until Load/Trip migration.

**Execution order:**

1. **Checkpoint 0** — owner sign-off on this document.  
2. **Checkpoint 1** — schema + writers (identity links; occupational roles; audit on People edits).  
3. **Checkpoint 2** — optional data repair (administrator-chosen maps only).  
4. **Checkpoint 3** — rewire reads/APIs to **People + occupational roles**.  
5. **Checkpoint Engagements + Payroll** — **`person_engagements`**, pay chain, unwind **`drivers.payee_id`**.  
6. **Checkpoint 4** — quarantine / drop redundant columns on **`drivers`** and satellites.  
7. **Checkpoint 5** — repo docs / GPTMASTER pointer.  
8. **Checkpoint 6** — Load/Trip migration; drop **`drivers`** table.

```mermaid
flowchart TB
  subgraph planes [Target]
    PU[platform_users]
    Root[TENANT_ROOT_ADMIN membership]
    People[people]
    Roles[person_roles]
    Eng[person_engagements]
    Payee[payees]
    App[person_applications]
  end
  PU --> Root
  People --> Roles
  People --> Eng
  Eng --> Payee
  App --> People
  subgraph driversPath [Drivers delivery]
    Thin[thin drivers map]
    Rewire[People roles rewire]
    Quar[quarantine]
    LT[Load Trip]
    Drop[drop drivers]
  end
  Thin --> Rewire --> Quar --> LT --> Drop
```

---

## 1. Workspace creator and Tenant Root Admin

**Global login.** The workspace creator is one **`platform_users`** row (unique email). The same account can be Root Admin on **multiple workspaces**.

**Tenant Root Admin.** On workspace creation the creator receives **`TENANT_ROOT_ADMIN`** authority for **that workspace only** — not platform-wide super-admin. Authority is stored in **platform-to-tenant membership**, not in **`person_roles`**. There is no second password and no extra **`people`** row created only because someone is Root Admin.

**Workforce status.** Root Admin authority does **not** depend on **`people.status`**. Suspending a Person does not silently remove workspace root access; that requires explicit RBAC / ownership transfer.

**Last Root Admin.** The product must never leave a workspace without at least one Root Admin-capable principal. Ownership transfer is an explicit workflow (implemented in RBAC / tenant-admin modules).

**One person, many hats.** The same human may be creator, Root Admin, and driver (`person_roles.DRIVER`) with **one** **`people`** row per tenant when linked.

### Membership tables (existing — no new tables)

Target meaning is **`TENANT_ROOT_ADMIN`**. Today’s role strings are transitional until an RBAC checkpoint aligns JWT claims and writers.

| Table | Database | Purpose today | Target |
|-------|----------|---------------|--------|
| `platform_tenant_members` | Platform | Workspace `role` (e.g. TENANT_ADMIN, TENANT_OWNER) | Root Admin authority |
| `tenant_memberships` | Platform | Access gate: `status`, `is_break_glass_owner` | Gate + creator / break-glass alignment |
| `tenant_workspace_members` | Tenant | Role/status with `tenant_users` when auth is tenant-local | Same access semantics as platform path |
| `tenant_auth_mode` | Platform | `platform` vs tenant JWT | Both paths share Root Admin semantics |
| `platform_tenant_user_map` | Platform | `platform_user_id` ↔ `tenant_user_id` | Cross-DB identity bridge |
| `tenant_users` | Tenant | Login; optional `person_id` | Account security; link to `people` for workforce |

Root Admin and **`TENANT_*`** strings belong here and in RBAC — **not** in **`person_roles`**.

---

## 2. Identity, ownership, permissions, and occupation

| Concern | Authoritative place |
|---------|---------------------|
| Permanent human | **`people`** (optional **`platform_user_id`**) |
| Occupational role | **`person_roles`** — DRIVER, DISPATCHER, MECHANIC, HR, … |
| Workspace ownership / Root Admin | Platform membership (**§1**) |
| App permissions | Tenant-scoped **RBAC** |
| Workforce lifecycle | **`people.status`**: ACTIVE, SUSPENDED, DISABLED |
| Account security | **`platform_users`**, **`tenant_users`** (password, session, lockout) |

**`person_roles`** holds **job roles only**. Do not store workspace **`OWNER`**, **`TENANT_*`**, or Root Admin there. (Today’s creator seed still inserts occupational **`OWNER`** — listed in §7.)

```mermaid
flowchart LR
  People[people]
  PR[person_roles]
  Mem[membership Root Admin]
  RBAC[tenant RBAC]
  People --> PR
  Mem --> RBAC
```

---

## 3. Email identity

| Field | Unique? | Role |
|-------|---------|------|
| `platform_users.email` | Yes (global) | Login |
| `tenant_users.email_norm` | Yes (per tenant) | Tenant-local login |
| `people.email` | **Yes (per tenant, when non-empty)** | Contact information; normalized duplicate check (`lower(btrim(email))`) |
| `person_applications.email` | No | Intake / evidence |

Two different **`people`** rows in one tenant **must not** share the same non-empty email. Duplicate empty / unset email is allowed. People are **never merged automatically by email**. Linking login to Person uses **`platform_user_id`**, **`tenant_users.person_id`**, **`platform_tenant_user_map`**, and **administrator confirmation** — not email alone.

Tenant DB enforces **`uq_people_tenant_email_norm`** (partial unique index on `tenant_id` + `lower(btrim(email))` where email is non-empty). Checkpoint 2 repair, if used, relies on **administrator-approved** survivor maps — not algorithmic merge.

**Migration graph:** after D1 (`drop_drivers_contact_columns_{fmp,x5}`), the next sibling pair is **`people_email_unique_fmp` / `people_email_unique_x5`**. Preflight, CI (`alembic_guard`), and `scripts/tenant_revision_plan.py` treat this pair as an approved two-head graph (pin the branch revision; do not run blind `upgrade head`).

**Pre-migration duplicate cleanup (tenant_demo / any tenant):** before applying `people_email_unique_*`, resolve duplicate normalized emails manually. Example pattern (run in the **tenant** DB, adjust `tenant_id` and survivor `id`; **review** before delete):

```sql
-- Inspect duplicates (same tenant, same lower(btrim(email)))
SELECT tenant_id, lower(btrim(email)) AS en, array_agg(id ORDER BY id) AS person_ids, count(*)
FROM people
WHERE coalesce(btrim(email), '') <> ''
GROUP BY tenant_id, lower(btrim(email))
HAVING count(*) > 1;
```

Keep **one** row per `(tenant_id, normalized email)` (e.g. the person linked to the workspace owner / `platform_user_id` when applicable), **clear or merge** the others, then run the pinned Alembic revision.

---

## 4. Person engagements and payroll (target)

**Employment history.** Add **`person_engagements`**: one row per employment or contract **period** per **`person_id`**. Termination and rehire add **new rows**. Full history does **not** live on a single **`people.hire_date` / `termination_date`** pair (and not on **`drivers`** hire fields long term).

**Pay chain (target):**

```
people → person_engagements → payees → compensation_profiles
```

- **`payees`**: separate financial identity.  
- Payee link on **`person_engagements`** (engagement → payee).  
- **Role-specific pay** on **`compensation_profiles`** with **effective_from / effective_to** history.

**Open for owner confirmation before build:** engagement ↔ payee cardinality (e.g. one payee per engagement vs one payee reused across engagements).

**Today:** many tenants still use **`drivers.payee_id`** and **`pay_profiles`**; some lines lack **`payees` / `compensation_profiles`**. The engagement chain replaces that in **Checkpoint Engagements + Payroll**.

---

## 5. Applicants and People

| Topic | Rule |
|-------|------|
| **`people.status`** | ACTIVE, SUSPENDED, DISABLED only — **no APPLICANT** |
| Applicant pipeline | **`person_applications.status`** (DRAFT, SUBMITTED, APPROVED, REJECTED, …) |
| Employment / contract | **`person_engagements`** when hired — not inferred from application alone |
| Frozen evidence | **`intake_submitted_snapshot`**, **`intake_review_audit`**, application columns after submit |
| People edit history | **`tenant_audit_logs`** |

**Writer policy:** every canonical create/update to workforce fields on **`people`** must write **`tenant_audit_logs`** in the **same transaction**.

Applicants are identified by **application rows** (often **`person_id` null** until linked). Active workforce is **`people.status`**, engagements, and occupational roles.

**Application invite-link (`POST …/admin/onboarding/invite-link`).** Sends a token so the applicant can **fill `person_applications`** — not workspace user invite, not pay/access for one-off temp workers (those are separate product decisions later). **`person_id`** is usually assigned on **materialize/approve**, not at invite send.

---

## 6. Drivers (sequence locked)

| Step | Deliverable |
|------|-------------|
| Now | Thin **`drivers`**: **`person_id` ↔ `driver_id`** for legacy FKs only — not roster, not pay master |
| Rewire | Rosters and assignment from **`people` + `person_roles` (DRIVER)**; map to **`driver_id`** only when persistence requires it |
| Quarantine | Profile, hire/term, **`payee_id`**, roster **`is_active`** on **`drivers`** are not authoritative |
| Load/Trip | Execution migration per Load/Trip MASTER |
| End | Drop **`drivers`** table (or archive view) |

No new driver identity tables.

---

## 7. Known gaps (current implementation vs target)

Facts from code and database review. **Target** columns describe this plan.

| Gap | Current implementation | Target / checkpoint |
|-----|------------------------|---------------------|
| Creator seed SQL | References removed **`people.is_active`** | **`people.status`** — Checkpoint 1C |
| Creator **`person_roles`** | Seeds occupational **`OWNER`** | Job roles only; Root Admin on membership — §1–§2, Checkpoint 1B |
| Membership roles | TENANT_ADMIN, TENANT_OWNER, break-glass mix | **`TENANT_ROOT_ADMIN`** semantics — RBAC checkpoint |
| Login ↔ Person | Often missing **`tenant_users.person_id`** | Checkpoint 1A / 1C |
| Dual auth | **`platform_users`** + **`tenant_users`** via **`tenant_auth_mode`** | Shared Root Admin semantics — §1 |
| **`person_roles` constraints** | Unique active-role constraint missing on some DBs | Verify in schema STOP |
| Pay wiring | **`drivers.payee_id`**, **`pay_profiles`** on some tenants | §4, Engagements + Payroll checkpoint |
| Duplicate **`people`** without links | Approve without stable identity keys | Checkpoint 1B; optional admin repair — Checkpoint 2 |
| ORM vs DB | e.g. **`identity_link_type`** on map | Schema STOP |

On **`tenant_demo`**, multiple **`people`** rows share a contact email — **allowed** under §3.

---

## Decisions ledger (summary)

| Topic | Decision |
|--------|----------|
| Revert People Slice 1 **`people.status`** | No |
| One **`people`** row per human per tenant when correctly linked | Yes |
| Occupational roles on **`person_roles`** only | Yes |
| **`person_roles.OWNER`** for workspace creator | No |
| **`TENANT_ROOT_ADMIN`** on membership | Yes |
| Root Admin tied to **`people.status`** | No |
| **`people.email` unique** | No |
| Auto-merge People by email | No |
| **`person_engagements`** for employment periods | Yes (target) |
| **`people.hire_date` / `termination_date`** as full history | No |
| Pay: **Person → Engagement → Payee** | Yes (cardinality pending) |
| Pay master on **`people.payee_id`** or **`payees.person_id`** bypassing engagements | No |
| **`people.status` APPLICANT** | No |
| **`tenant_audit_logs`** on every canonical People edit | Yes (same transaction) |
| Per-department **`*.payee_id`** tables | No |
| Rosters from **`people` + `person_roles`**, not **`drivers`** | Yes |
| Thin **`drivers`** → rewire → quarantine → Load/Trip → drop | Yes |
| Start Checkpoint 1 before sign-off | No |

---

## What went wrong (root cause)

Each capability was built as a **greenfield module** with a **full profile copy** instead of linking to **`people`**.

| Surface | Table(s) | Problem |
|---------|----------|---------|
| People page | `people`, `person_roles`, `driver_profiles` | Canonical but not wired to invite/login |
| Admin Users | `platform_users`, `tenant_users` | Profile copy; invite often **no `person_id`** |
| Onboarding | `person_applications` | Late **`person_id`**; duplicate profile columns |
| Dispatch / pay (legacy) | `drivers` | Roster and **`payee_id`** on wrong layer |
| Payroll (partial) | `payees`, `compensation_profiles` | Often reached only via **`drivers.payee_id`** |

If payee lives only on **`drivers`**, payroll forces fake driver rows or **`*.payee_id`** per department. Target: **§4** engagement chain.

---

## Target architecture

```mermaid
flowchart LR
  Invite[Admin invite plus role]
  Invite --> App[person_applications]
  App --> Person[people]
  Approve[Approve] --> Roles[person_roles]
  Person --> Roles
  Person --> Eng[person_engagements]
  Eng --> Payee[payees]
  Payee --> Comp[compensation_profiles]
  Assign[Assign load or trip] --> Pick[people DRIVER role]
  Pick --> Person
  Pick -->|legacy write| Map[drivers map]
```

### Layer table

| Layer | Tables | Responsibility |
|-------|--------|----------------|
| Identity + roster | **`people`**, **`person_roles`** | Who exists; assignment pick lists |
| Intake | **`person_applications`** | Workflow, role on invite, frozen evidence |
| Driver facts | **`driver_profiles`**, **`driver_person_extensions`** | License / classification on **`person_id`** |
| Employment + pay (target) | **`person_engagements`**, **`payees`**, **`compensation_profiles`** | Periods; financial identity; role rates |
| Login | **`platform_users`**, **`tenant_users`**, membership tables | Auth + Root Admin — **§1** |
| Legacy FK map | **`drivers`** | **`driver_id`** where trips/loads/fuel/docs still require it |

### `people` — target columns

| Column group | Notes |
|--------------|--------|
| `id`, `tenant_id` | Identity |
| `platform_user_id` | Optional login link (partial unique per tenant when set) |
| **`status`** | ACTIVE / SUSPENDED / DISABLED — not login LOCKED |
| Profile | Name, phone, **email (contact, not unique)**, address, notes |
| **Not on `people`** | Root Admin, occupational roles, payee master FK, employment history as one date pair |

### On approve (target writers)

1. Resolve **`people`** via **identity links** or **administrator action** (§3).  
2. Add **`person_roles`** for **`requested_role_code`**.  
3. Create **`person_engagements`** and payee/compensation when employment starts (Engagements + Payroll checkpoint).  
4. Ensure thin **`drivers`** row only if a write still needs **`driver_id`**.  
5. Write **`tenant_audit_logs`** for canonical People changes.  
6. Creator path: membership Root Admin — **no** occupational **`OWNER`** seed.

---

## Quarantine summary

**Quarantine** = column may remain temporarily; product treats **`people`** (and **`driver_profiles`** for license) as master.

| Table | Quarantined fields | Stays for now |
|-------|-------------------|---------------|
| **`drivers`** | name, contact, hire/term, license copies, **`payee_id`**, roster **`is_active`** | `id`, `tenant_id`, `person_id` until table dropped |
| **`tenant_users`** | display first/last for workforce | auth, **`person_id`** |
| **`person_applications`** | live profile after link | workflow, JSON evidence |

---

## Evidence base (`tenant_demo`, tenant_id 53 — read-only)

| Metric | Count |
|--------|------:|
| `people` | 16 |
| `person_applications` | 218 |
| Same contact email `mkaamir@gmail.com` on multiple **`people`** | **5** ids |
| `tenant_users` with **`person_id` null** (same email) | 1 |
| APPROVED app with **`person_id` null** | 1 (app id 6) |
| Unlinked legacy **`drivers`** | 8 |

Re-run when owner requests **“report”** on an approved database only.

---

## Already done (repo / local)

- Drop **`driver_onboarding_submissions`** migrations and guard scripts (confirm commit on branch).  
- Local FMP demo line may be upgraded through **`drop_driver_onboarding_submissions_fmp`**.

---

## Checkpoints (STOP after each)

### Checkpoint 0 — Owner sign-off

- [x] §1 Root Admin and membership model  
- [x] §2 four planes  
- [x] §3 email policy  
- [x] §4 engagements + pay chain (including cardinality decision)  
- [x] §5 applicants + audit  
- [x] §6 drivers sequence  
- [x] §7 known gaps acknowledged  

**Signed off** — Checkpoint 1 execution started (slice **1B** first).

---

### Checkpoint 1 — Schema + writers

**Goal:** Identity links; early **`person_applications.person_id`** where policy allows; occupational **`person_roles`**; People audit.

| Slice | Work |
|-------|------|
| **1A** | Identity-link invariants: **`platform_user_id`**, **`tenant_users.person_id`**, map rows |
| **1B** | Approve/materialize writers; occupational roles; no email merge; **application invite-link = fill intake only** |
| **1C** | Login ↔ Person; provisioning uses **`people.status`** (not **`is_active`**) |
| **1D** | Driver quarantine; API names from **`people`** |
| **1E** | Canonical People edits + **`tenant_audit_logs`** in one transaction |

**Tests:** disposable DB — identity-link scenarios (not “same email forces one Person”).

**STOP** for owner review.

---

### Checkpoint 2 — Data repair (optional)

Administrator-approved link and survivor maps on a **clone** first. **STOP** before shared hosts.

---

### Checkpoint 3 — Rewire reads

People workspace, onboarding admin, Admin Users, dispatch picker from **`people` + DRIVER `person_roles` + `people.status`**; legacy **`driver_id`** only at persistence boundary.

**STOP** per batch.

---

### Checkpoint Engagements + Payroll

- DDL for **`person_engagements`** with payee FK (§4).  
- Owner confirms engagement ↔ payee cardinality.  
- Role-scoped **`compensation_profiles`**; retire **`drivers.payee_id`**.  
- **STOP** per **`AGENTS.md`**.

---

### Checkpoint 4 — Schema shrink

Drop quarantined columns on **`drivers`** and satellites when nothing reads them.

---

### Checkpoint 5 — Repo documentation

This plan, audit artifacts, **`GPTMASTER.md`** pointer.

---

### Checkpoint 6 — Drop `drivers` (Load/Trip)

Rewire execution FKs; drop **`drivers`**. **STOP** with Load/Trip owner approval.

---

## Process rules

- **Discussion** in chat; **report** = SQL/code evidence when owner asks.  
- One checkpoint per review commit; **push / deploy / migrate** only when owner authorizes.  
- Cross-module STOP per **`AGENTS.md`**.  
- Extend existing module files; new production files only after STOP report.

---

## Suggested first execution slice (after sign-off)

**Checkpoint 1B** — invite/approve identity linking and occupational roles on disposable DB, then **STOP**.

---

## Key code references

| Area | Path |
|------|------|
| Workspace bootstrap | `app/services/workspace_bootstrap.py` |
| Creator seed | `app/services/tenant_provisioning.py` |
| Platform / tenant auth | `app/models/platform.py`, `app/models/tenant_auth.py` |
| Person / applications | `app/models/person.py`, `app/models/person_application.py` |
| Onboarding | `app/routers/driver_onboarding.py` |
| People-first guard | `app/policies/people_first_operational_projection.py` |

---

## Implementation checklist

- [x] Checkpoint 0 — owner sign-off  
- [x] Checkpoint 1A — identity-link invariants  
- [x] Checkpoint 1B — invite/approve writers  
- [x] Checkpoint 1C — login ↔ Person + provisioning *(creator `people.status` in 1B; login/invite accept fills **null** `tenant_users.person_id` from existing `people.platform_user_id` only — **no** unaudited People writes)*  
- [x] Checkpoint 1D — driver quarantine *(linked GET `/drivers`, approve sync, load/trip/pay/board read overlay; column quarantine → CP4)*  
- [x] Checkpoint 1E — People workspace maintenance audit required *(onboarding create + all People workspace PATCH/lifecycle commits)*  
- [ ] Checkpoint 2 — optional admin repair  
- [x] Checkpoint 3 — API/UI rewire *(slices 1–6)*  
- [ ] **Physical dedupe (accelerated CP4)** — [`PHYSICAL_DEDUPE_PHASE.md`](./PHYSICAL_DEDUPE_PHASE.md)  
- [ ] Checkpoint 2 — optional admin repair  
- [ ] Checkpoint Engagements + Payroll *(overlaps dedupe D3/D4 — design first)*  
- [ ] Checkpoint 4 — column drops *(fold into physical dedupe on disposable tenants)*  
- [ ] Checkpoint 5 — docs  
- [ ] Checkpoint 6 — drop **`drivers`**
