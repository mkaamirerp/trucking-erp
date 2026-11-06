# People source of truth — master plan

**Status:** **Checkpoint 3** read rewire done; **Physical dedupe** (schema-first) is next — see [`PHYSICAL_DEDUPE_PHASE.md`](./PHYSICAL_DEDUPE_PHASE.md). **`platform_users`** out of scope until separate investigation.  
**Branch context:** `people-slice-1` (People Slice 1 lifecycle on **`people.status`** stays; do not revert).  
**Document type:** Architecture and delivery plan (not a code diff or migration script).

**Universal vocabulary (all docs and UI):** [`../shared/product/PEOPLE_DIRECTORY_AND_ROLES.md`](../shared/product/PEOPLE_DIRECTORY_AND_ROLES.md) — *Person = directory; DRIVER / DISPATCHER / MECHANIC / HR = roles, not separate people.*

---

## Owner decision — TruckERP Directory (2026-11-06)

This section **supersedes** earlier text in this document **where they conflict**.

### Principle

**TruckERP Directory.** Everyone is a **person**. There is **no** driver, mechanic, or HR **identity** table. A **role** is something a **person** has. Everything attached to a person lives in the **Directory** (the **`people`** row plus satellite lists: **`person_roles`**, **credentials**, documents).

### `people` — single-value facts

The **`people`** row holds **every single-value fact** about the person, including:

| Area | Facts (target) |
|------|----------------|
| Identity / contact | Name; **email** (unique per company when not empty); address |
| Phones | **`mobile_phone`**, **`home_phone`**, **`work_phone`** — these **replace** legacy **`people.phone`** and **`driver_phones`** |
| Status / login link | **`status`** (ACTIVE / SUSPENDED / DISABLED); optional **`platform_user_id`** |
| Workforce / equipment (single-value) | Employment type (employee / owner-operator / contractor); **provides own truck**; **provides own trailer**; **equipment contribution**; **commercial insurance approved**; **team driver**; **team role** |

**Change history** for these fields uses the **existing People audit log** (old → new, who, when).

**There is no `person_engagements` table** in this target model.

### `person_roles` — starting list (10 codes)

`ACCOUNTING`, `DISPATCHER`, `DRIVER`, `HR`, `MANAGER`, `MECHANIC`, `OFFICE_ADMIN`, `OTHER`, `PAYROLL`, `SAFETY`.

**`OWNER` is not a role.** More codes may be added later by product decision.

### Credentials (licences and certificates)

**One list per person** for licences and certificates for **any** role (CDL, mechanic certificate, forklift, …).

Each credential carries: **type**, **number**, **class**, **region**, **country**, **issue date**, **expiry**.  

The **six** licence-related facts that historically lived on **`drivers`** (including **class**, **issue date**, and **issuing country**) have their **permanent home** here—not on **`driver_profiles`**.

**Note on D2 (`092c296`):** that checkpoint moved three licence fields onto **`driver_profiles`** as an **intermediate** step. **Credentials supersedes `driver_profiles` as the long-term licence SoT** once the credentials model is built.

### Documents

Files that **prove** a credential (scanned CDL, medical, …) link to the **person**, not **`drivers`**. **Expiry** for compliance lives on the **credential**; the **document** is **proof** only.

### `person_applications` (onboarding)

**Workflow only.**

- **On approval:** important collected fields are written **once** into **`people`**, **`person_roles`**, and **credentials** (and document links as needed).
- **After approval:** no bidirectional sync—People edits never change the application; the application keeps a **frozen snapshot** of what was submitted.

### End state — legacy tables dropped

**Drop:** **`drivers`**, **`driver_profiles`**, **`driver_person_extensions`**, **`driver_phones`**. Use the **existing checkpoint order** in this document for **when** each drop happens; do not reorder without owner approval.

### Payee link

**Settled in the Payroll checkpoint only.** Not decided in this document.

---

## Executive summary

TruckERP grew by **isolated modules**: duplicate name/email/phone and weak links made one human appear as many records. The **target** is the **TruckERP Directory** (see **Owner decision — 2026-11-06** above): **`people`** holds single-value facts; **`person_roles`** holds occupational hats; **credentials** holds licence/certificate rows with all six CDL-style facts; **documents** prove credentials; **`person_applications`** is intake workflow only. There are **no** parallel identity tables for driver/mechanic/HR.

**Who runs the workspace / app access** stays as today: **membership** (**Tenant Root Admin**) and **RBAC** — not `person_roles`.

**How someone is paid (payee linkage)** is **out of scope here** — **Payroll checkpoint** only.

Legacy **`drivers`** (and related) remain a **temporary** operational FK map until migration drops them (see checkpoints).

**Execution order:**

1. **Checkpoint 0** — owner sign-off on this document.  
2. **Checkpoint 1** — schema + writers (identity links; occupational roles; audit on People edits).  
3. **Checkpoint 2** — optional data repair (administrator-chosen maps only).  
4. **Checkpoint 3** — rewire reads/APIs to **People + occupational roles**.  
5. **Checkpoint Payroll** — payee / compensation chain (**decision deferred** here — see Payroll checkpoint).  
6. **Checkpoint 4** — quarantine / drop redundant columns on **`drivers`** and satellites (see [`PHYSICAL_DEDUPE_PHASE.md`](./PHYSICAL_DEDUPE_PHASE.md)).  
7. **Checkpoint 5** — repo docs / GPTMASTER pointer.  
8. **Checkpoint 6** — Load/Trip migration; drop **`drivers`** and remaining legacy directory-adjacent tables per owner order.

```mermaid
flowchart TB
  subgraph planes [Target]
    PU[platform_users]
    Root[TENANT_ROOT_ADMIN membership]
    People[people]
    Roles[person_roles]
    Cred[credentials]
    Docs[documents]
    Payee[payees - Payroll checkpoint]
    App[person_applications]
  end
  PU --> Root
  People --> Roles
  People --> Cred
  Cred --> Docs
  App -->|approve once| People
  App -->|approve once| Roles
  App -->|approve once| Cred
  People --> Payee
  subgraph legacy [Legacy delivery]
    Thin[thin drivers map]
    Rewire[People roles rewire]
    Quar[quarantine]
    LT[Load Trip]
    Drop[drop drivers and related]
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
| Permanent human (single-value facts) | **`people`** (optional **`platform_user_id`**) — see **Owner decision — 2026-11-06** |
| Occupational role | **`person_roles`** — starting list **§ Owner decision** (`ACCOUNTING` … `SAFETY`); **`OWNER` is not a role** |
| Licences / certificates | **`credentials`** (future DDL) — all six CDL-style facts; **`driver_profiles`** is **legacy / intermediate** until credentials lands |
| Credential proof files | **Documents** linked to **`person_id`** (scan PDF/image); expiry on **credential** |
| Workspace ownership / Root Admin | Platform membership (**§1**) |
| App permissions | Tenant-scoped **RBAC** |
| Workforce lifecycle | **`people.status`**: ACTIVE, SUSPENDED, DISABLED |
| Account security | **`platform_users`**, **`tenant_users`** (password, session, lockout) |

**`person_roles`** holds **occupational job hats only**. Do not store workspace **`OWNER`**, **`TENANT_*`**, or Root Admin there. (Today’s creator seed may still insert legacy occupational **`OWNER`** — listed in §7 — retire when seed aligns with the **10-role** list.)

```mermaid
flowchart LR
  People[people]
  PR[person_roles]
  Cred[credentials]
  Mem[membership Root Admin]
  RBAC[tenant RBAC]
  People --> PR
  People --> Cred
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

## 4. Payroll and payee linkage (deferred)

**Owner decision (2026-11-06):** how **`people`** (and legacy **`drivers.payee_id`**) connect to **`payees`** is decided **only** in the **Payroll checkpoint**. This document **does not** specify `person_engagements` or an alternate pay-chain table — there is **no `person_engagements` table** in the Directory target.

**Today (implementation):** many tenants still use **`drivers.payee_id`** and **`pay_profiles`**; some lines lack **`payees` / `compensation_profiles`**. Migration off **`drivers.payee_id`** remains **Payroll-owned**.

---

## 5. Applicants and People

| Topic | Rule |
|-------|------|
| **`people.status`** | ACTIVE, SUSPENDED, DISABLED only — **no APPLICANT** |
| Applicant pipeline | **`person_applications.status`** (DRAFT, SUBMITTED, APPROVED, REJECTED, …) |
| On approve | Write important collected fields **once** into **`people`**, **`person_roles`**, and **`credentials`** (and document links as needed) — see **Owner decision — 2026-11-06** |
| After approve | **No bidirectional sync** — People edits do not change the application; application keeps **frozen submitted snapshot** |
| Workforce / employment single-values | **On `people`** (employment type, O/O flags, team fields, …) — see **Owner decision — 2026-11-06** |
| Frozen evidence | **`intake_submitted_snapshot`**, **`intake_review_audit`**, application columns after submit |
| People edit history | **`tenant_audit_logs`** |

**Writer policy:** every canonical create/update to workforce fields on **`people`** must write **`tenant_audit_logs`** in the **same transaction**.

Applicants are identified by **application rows** (often **`person_id` null** until linked). Active workforce is **`people.status`**, occupational **`person_roles`**, and **credentials** as applicable.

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
| Creator **`person_roles`** | Seeds occupational **`OWNER`** | **10-role** occupational list only; Root Admin on membership — §1–§2, Checkpoint 1B |
| Membership roles | TENANT_ADMIN, TENANT_OWNER, break-glass mix | **`TENANT_ROOT_ADMIN`** semantics — RBAC checkpoint |
| Login ↔ Person | Often missing **`tenant_users.person_id`** | Checkpoint 1A / 1C |
| Dual auth | **`platform_users`** + **`tenant_users`** via **`tenant_auth_mode`** | Shared Root Admin semantics — §1 |
| **`person_roles` constraints** | Unique active-role constraint missing on some DBs | Verify in schema STOP |
| Pay wiring | **`drivers.payee_id`**, **`pay_profiles`** on some tenants | **Payroll checkpoint** (§4) — not specified here |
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
| **`people.email` unique (per tenant when non-empty)** | Yes |
| Auto-merge People by email | No |
| **`person_engagements` table** | No (superseded — 2026-11-06) |
| Payee / compensation chain details | Deferred — **Payroll checkpoint only** |
| Pay master on **`people.payee_id`** or **`payees.person_id`** without Payroll-approved linkage | No |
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
| People page | `people`, `person_roles`, `driver_profiles` (intermediate) | Target: **`credentials`** + documents; legacy profile tables duplicate until dropped |
| Admin Users | `platform_users`, `tenant_users` | Profile copy; invite often **no `person_id`** |
| Onboarding | `person_applications` | Late **`person_id`**; duplicate profile columns |
| Dispatch / pay (legacy) | `drivers` | Roster and **`payee_id`** on wrong layer |
| Payroll (partial) | `payees`, `compensation_profiles` | Often reached only via **`drivers.payee_id`** |

If payee lives only on **`drivers`**, payroll forces fake driver rows or **`*.payee_id`** per department. Target: **§4 Payroll checkpoint** (owner decision).

---

## Target architecture

```mermaid
flowchart LR
  Invite[Admin invite plus role]
  Invite --> App[person_applications]
  App --> Person[people]
  Approve[Approve] --> Roles[person_roles]
  Approve --> Cred[credentials]
  Cred --> Docs[documents proof]
  Person --> Roles
  Person --> Cred
  Person --> Payee[payees - Payroll checkpoint]
  Payee --> Comp[compensation_profiles]
  Assign[Assign load or trip] --> Pick[people DRIVER role]
  Pick --> Person
  Pick -->|legacy write| Map[drivers map]
```

### Layer table

| Layer | Tables | Responsibility |
|-------|--------|----------------|
| Identity + roster | **`people`**, **`person_roles`** | Who exists; assignment pick lists |
| Intake | **`person_applications`** | Workflow only; frozen snapshot of submitted data after approve |
| Licences / certificates | **`credentials`** (target DDL) | All credential facts including **six** CDL-style fields; supersedes **`driver_profiles`** long term |
| Credential proof | **Documents** (files linked to **`person_id`**) | Proof scans; expiry stays on **credential** |
| Pay (deferred) | **`payees`**, **`compensation_profiles`** | Financial identity — **Payroll checkpoint** |
| Login | **`platform_users`**, **`tenant_users`**, membership tables | Auth + Root Admin — **§1** |
| Legacy FK map | **`drivers`**, **`driver_profiles`**, **`driver_person_extensions`**, **`driver_phones`** | Temporary until dropped per checkpoints |

### `people` — target columns

| Column group | Notes |
|--------------|--------|
| `id`, `tenant_id` | Identity |
| `platform_user_id` | Optional login link (partial unique per tenant when set) |
| **`status`** | ACTIVE / SUSPENDED / DISABLED — not login LOCKED |
| Profile | Name; **email** (unique per tenant when not empty); address |
| Phones | **`mobile_phone`**, **`home_phone`**, **`work_phone`** — replace legacy **`people.phone`** |
| Workforce single-values | Employment type; O/O truck/trailer flags; equipment contribution; commercial insurance approved; team driver; team role — see **Owner decision — 2026-11-06** |
| **Not on `people`** | Root Admin, occupational **role codes** (those live on **`person_roles`**) |

### On approve (target writers)

1. Resolve **`people`** via **identity links** or **administrator action** (§3).  
2. Add **`person_roles`** for **`requested_role_code`** (must be one of the **10** occupational codes — no **`OWNER`**).  
3. Upsert **credentials** from approved intake (licences/certificates — **six** facts per credential where applicable).  
4. Link **proof documents** to **`person_id`** / credential as designed in Payroll/credentials slice.  
5. Ensure thin **`drivers`** row only if a write still needs **`driver_id`**.  
6. Write **`tenant_audit_logs`** for canonical People changes.  
7. Creator path: membership Root Admin — **no** occupational **`OWNER`** seed.

---

## Quarantine summary

**Quarantine** = legacy column/table may remain temporarily; **Directory** treats **`people`** + **`credentials`** as master for identity and licence facts once implemented. Until then, **`driver_profiles`** may hold **partial** licence data (**D2** / `092c296`) as an intermediate step.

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
- [x] §2 identity / roles / credentials (Directory)  
- [x] §3 email policy  
- [x] §4 Payroll + payee link (**deferred** to Payroll checkpoint — no `person_engagements`)  
- [x] §5 applicants + audit  
- [x] §6 drivers sequence  
- [x] §7 known gaps acknowledged  
- [x] **Owner decision — TruckERP Directory (2026-11-06)** — `people` single-values; **10** `person_roles`; **`credentials` + documents**; applications workflow-only; end-state drops (`drivers`, `driver_profiles`, `driver_person_extensions`, `driver_phones`)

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

### Checkpoint Payroll (pay chain)

- **Payee link** and compensation wiring (**§4**); retire **`drivers.payee_id`**.  
- Owner decision required; **not specified in this document** beyond “Payroll checkpoint only.”  
- **STOP** per **`AGENTS.md`**.

---

### Checkpoint 4 — Schema shrink

Drop quarantined columns on **`drivers`** and satellites when nothing reads them.

---

### Checkpoint 5 — Repo documentation

This plan, audit artifacts, **`GPTMASTER.md`** pointer.

---

### Checkpoint 6 — Drop legacy operational / profile tables (Load/Trip + Directory)

Rewire execution FKs so **`drivers`** is no longer required; then drop **`drivers`**, **`driver_profiles`**, **`driver_person_extensions`**, **`driver_phones`** per **existing dependency order** (do not reorder without owner approval). **STOP** with Load/Trip + Directory owner approval.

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
- [ ] Checkpoint Payroll *(payee link; overlaps dedupe D3 — owner design)*  
- [ ] Checkpoint 4 — column drops *(fold into physical dedupe on disposable tenants)*  
- [ ] Checkpoint 5 — docs  
- [ ] Checkpoint 6 — drop **`drivers`**, **`driver_profiles`**, **`driver_person_extensions`**, **`driver_phones`** (order per checkpoints)
