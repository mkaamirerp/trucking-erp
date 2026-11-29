# RBAC — Roles

> **Status:** owner-approved role definitions (design). Nothing here is wired or enforced yet.
> **Authority:** [MASTER.md](MASTER.md) stays the RBAC rule book; this file lists the roles built on it.
> Roles are created and edited on the existing Roles & Policies page. A change to a role applies to everyone who holds it.
> A person can hold several roles; per person, a role can be trimmed (never widened).

Legend: ✅ allowed · ❌ not allowed · 🔒 locked for everyone · ⚠️ known limitation

---

## Dispatch Ops (approved 2026-11-19)

| Group | Capability | Access |
|---|---|---|
| **Dispatch & Trips** | Trips: view, create, cancel, complete (`trips.records`) | ✅ |
| | Trip loads, assignment, execution, custody (`trips.membership`, `trips.assignment`, `trips.execution`, `trips.custody`) | ✅ |
| | Schedule + movement plan (`trips.schedule/manage`) | ✅ |
| | Field actions: stop arrival, departure, unloading started, unloading completed, final delivery (`trips.field_actions`, 5 routes) | ✅ |
| | Dispatch board (`dispatch.board/view`) | ✅ |
| **Loads** | View, create, update, mark ready, cancel (`loads.records`) | ✅ ⚠️ update includes rate until a rate permission exists |
| | Rate con: parse, confirm, open PDF (`loads.documents`) | ✅ |
| | Notes, custody view, POD view/add, drafts | ✅ |
| | Delete load | 🔒 |
| **Brokers** | Brokers, customs brokers, terminals | View only — no add, edit, archive or delete |
| **People** | Driver roster + truck/trailer hints (`people.driver_roster/view`) | ✅ |
| | Driver compensation (`people.compensation/view`) | View, one driver at a time, DRIVER-role people only |
| | Directory browsing (`people.directory/view`), any People edit | ❌ |
| **Assets** | Trucks, trailers: view, add, edit — includes status out of service / in shop | ✅ |
| | Equipment state view (bind to `assets.trucks/view`) | ✅ |
| **Email intake** | View, review, claim, resolve, create/link load, sync | ✅ no delete |
| **Fuel** | Assign fuel card to truck (new switch) | ✅ |
| | Imports, review, process, providers, reports | ❌ |
| **Tolls, Payroll, Onboarding, Settings, Roles & access** | — | ❌ |

### Owner decisions behind this role
- Dispatch may **not** add brokers. A rate con from a new broker still creates the load (parsed loads never block); someone with broker rights links the broker later.
- Compensation: view one driver at a time, no browsing the People directory.
- Email intake: full control, no delete.
- Fuel: dispatch attaches a fuel card to a truck when a driver arrives without one (the truck belongs to the driver).

### Holes to fix when wiring this role
1. **Movement plan** (`PUT /trips/{id}/movement-plan`) is unbound; bind to `trips.schedule/manage` (not a field action).
2. **Field actions** (5 routes) are unbound; need the new `trips.field_actions` binding.
3. **Compensation scope:** nothing today limits *which* person's pay can be read by id. Needs the rule "compensation view only for people with the DRIVER role" — the first record-scope rule.
4. **Rate:** no field-level rate permission yet, so `loads.records/update` can change the broker rate.
5. **Fuel card assignment:** table `fuel_card_account_assignments` exists, but no route or screen uses it yet; the permission is new.
6. **Equipment state view** (`GET /trucks/{id}/equipment-state`) is unbound.
7. Load drafts, POD and RC PDF routes are unbound; bind under Loads (drafts fold into loads create/update).

### Open
- Fuel card: may dispatch also **remove or move** a card between trucks, or only attach?

---

## Company Admin (GM) (approved 2026-11-19)

**Rule:** wide open — everything in the company **except editing the company profile**.

| Group | Access |
|---|---|
| Fuel, Tolls, Loads, Dispatch & Trips, Assets, Payroll, People, Onboarding, Brokers, Email intake | ✅ All |
| Delete load | 🔒 locked for everyone |
| Roles & access | ✅ manage roles and assign them — **cannot change the Owner's access or give anyone Owner power** |
| Company settings (mailbox, broker intake, dispatch numbering, doc-request link expiry, hiring mode combined/segmented) | ✅ All |
| Company profile (name, address, IDs, W9) | View ✅ · Edit ❌ — Owner only |
| Platform console | ❌ not a company capability (own platform login) |
| Add another company (`POST /auth/workspaces`) | ❌ Owner only |

### Holes to fix when wiring this role
1. **Admin bypass:** today the code gives every admin-role account automatic full access and ignores personal limits (`enforcement.py`, `resolver.py`). Company Admin must be a **normal role** that can be trimmed per person; only the Owner is unrestricted.
2. **Owner protection:** nothing stops a Company Admin from editing the Owner's access or granting Owner-level power. Guard must be built on the Roles & access routes.
3. **Admin power by name:** the code treats any policy named "Admin" as full access instead of checking the locked system flag.
4. **Company profile edit** is now Owner-only: the four `/api/v1/public/company-setup*` routes require the signed-in Owner of that company (fixed 2026-11-20, commits cc02c5b9, 4e7eaac9). They are still listed under PUBLIC_ROUTES with an owner-check label; the protection lives in the handler.
5. `tenant.company/manage` only covers two settings (doc-request link expiry, hiring mode), not the profile; rename to `tenant.settings/manage`.

---

## Payroll Admin (approved 2026-11-20)

Starter role; customize later on the Roles & Policies page.

| Group | Capability | Access |
|---|---|---|
| **Payroll** | Pay entries (`payroll.entries`: view, manage) | ✅ |
| | Pay periods (`payroll.periods`: view, update, open_close) | ✅ |
| | Pay profiles (`payroll.profiles`: view, manage) | ✅ |
| | Pay runs (`payroll.runs`: view, manage — includes generate, finalize) | ✅ |
| | Pay documents, load settlement (`payroll.documents/view`, `payroll.settlement/view`) | ✅ |
| **People** | Directory (`people.directory/view`) | View only — "who is paid" |
| | Compensation (`people.compensation`: view, manage) | ✅ |
| **Fuel** | `fuel.review/view` (25 GET routes) | View only — verify fuel numbers |
| **Tolls** | `tolls.records/view` (7 GET routes) | View only — verify toll numbers |
| **Loads** | `loads.records/view`, POD view (`loads.pod/view`) | View only — verify load revenue |
| **Dispatch & Trips** | `trips.records/view` (5 GET routes) | View only — trace trip → load → settlement |
| **Assets** | `assets.trucks/view`, `assets.trailers/view` | View only — truck/trailer owner decides who bears costs (fuel rule) and trailer rental shows in Payroll |
| Fuel/tolls imports, review, process; load edits; People lifecycle; brokers; onboarding; settings; Roles & access | — | ❌ |

### Holes to fix when wiring this role
1. **POD view** (`GET /loads/{id}/pod`, `GET /loads/{id}/pod/{pod_id}/file`) is unbound; bind to `loads.pod/view`.
2. **Hire packets** (`GET /people/{id}/hire-packets`, `…/hire-packets/file`) are bound to `people.directory/view` (`app/authz/routes.py:306-307`), so anyone who can see the directory sees licence, drug-test and other hire files. Needs its own capability so a role can have the directory without hire files.
3. **Audit events** (`GET /audit-events/by-entity`) is bound to `loads.records/view`; the handler only adds a check when `entity_type=load`, so other entity types pass on load-view alone. Needs its own binding/scope.
4. **Pay entries and pay-period update** are sign-in only today: any member can create, edit or void pay entries until enforcement is on.
