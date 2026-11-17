# RBAC / Access — MASTER

**Status:** Foundation rules (owner decision 2026-11-16). Detailed policies are added as modules are built; this file is the only RBAC authority. Merged from the Casbin decisions (2026-10-15) and the owner's RBAC design discussions (2026-11-02 … 11-09). Older RBAC docs are deleted (git history only).

---

## 1. Fundamental rule

**Casbin is the only authorization engine.** Every permission check goes through Casbin (`app/authz/`). No second permission system, no hand-written role checks for new work.

The stored-policy RBAC built without Casbin (`app/authz/rbac_*`, `rbac_policy_enforcement`) is **legacy** — see `TODO.md` (RBAC). Its ideas are kept below; its code is not the foundation.

### Owner decision — universal route authorization (2026-11-17)

**Every registered TruckERP route must pass through the central Casbin authorization decision. No business module may bypass Casbin or run an independent RBAC engine.** The audit must map **every HTTP method + full registered path**, including normal tenant endpoints, person/self-service, platform administration, token-based applicants, public/signup, webhooks, health/docs and conditional development endpoints. A route is not covered merely because its router uses middleware or a company entitlement.

**Casbin decides whether an identified principal may perform the declared action on a declared resource.** The principal may be an authenticated tenant person, an authenticated platform operator, a validated token-based actor, or a deliberately public/anonymous actor depending on the endpoint. Intentionally public or health endpoints require **explicit, narrowly scoped public policy**, not an accidental bypass; this rule does **not** require a human login for public endpoints. Token verification, signatures, middleware authentication, active-user/session validation, host-derived tenant isolation, subscription entitlements, and rate limits remain independent mandatory checks where applicable. Casbin must **never** substitute for or weaken them.

**People > Access / Roles & Permissions is the management interface**, not a second policy evaluator. The page's named base policy, add-on policies, individual denials, field/record restrictions and audit trail must feed the **same effective Casbin decisions** made by backend routes. A saved permission with no enforcing route is a wiring gap. Job roles in People remain distinct from security policies.

**Application business logic remains on top of authorization:** record state, assignment, custody, concurrency, document handling and service rules still run after the appropriate authentication/tenant/entitlement/Casbin checks. Authorization does not replace business validation; business validation does not replace authorization. Default deny applies when a required policy/actor/resource mapping is missing.

**Scope and rollout:** this is the **target architecture**, **not a claim it is implemented today**. First produce and reconcile the full registered-route manifest and issue map; then design and approve migration with shadow comparisons, safe module-by-module activation and negative tests. Existing checks must not be removed before verified parity; no pilot flags or backend code are changed by this decision. Payroll remains **deferred from the current audit**, but is not exempt from the eventual universal-route rule when built.

---

## 2. Words

- **Access** (this module) = what a person may see and do in the app.
- **Job role** = `person_roles` (DRIVER, DISPATCHER, …) — what the person does at work. A job role **does not** grant access by itself. See `docs/people/MASTER.md`.
- **Policy** = a named set of permissions (e.g. "Dispatcher – standard").

---

## 3. Basic policy rules (standard)

1. **Access is managed on the person, in People.** There is no separate Users page. Everyone in People can have a login.
2. **Named policies.** Built-in (system) policies are locked; a company copies one to make its own.
3. **Each person = one base policy + optional add-on policies** (e.g. Dispatcher + "Fuel – View").
4. **Per-person "taken away" list always wins** (e.g. remove rate editing). Deny beats allow.
5. **Levels:** each data area is **None / View / Edit**; actions are on/off switches. Some actions are locked (e.g. delete load).
6. **Field-level** control is a separate area (e.g. a dispatcher may edit a load but not the customer rate).
7. **Own records:**
   - **Basic (self) policy:** see own profile; edit own phone, email and address only.
   - **Driver:** sees only his own trips; status actions only (accept, reject, arrived, loaded). Cannot pick up unassigned loads or assign himself.
   - Only admin / dispatcher policies assign, schedule and override trips.
8. **Default deny.** No matching allow = no access. Unknown role/person, missing or broken policy = deny. Never fall back to allow.
9. **Company isolation comes first.** The tenant is fixed by the host and login before Casbin runs; a permission in one company never applies in another.
10. **Every permission change is audited** (who, when, old → new).
11. **Rollout is module by module:** shadow comparison first, then an on/off switch per module.

---

## 4. Casbin shape

Request: **who** (`sub`), **company** (`dom` = tenant id), **what** (`obj` = data area / field), **action** (`act`) → allow / deny.

| | Today (V1, built) | Target (to design with the owner) |
|---|---|---|
| Who | Workspace role (`OWNER`, `ADMIN`, `TENANT_ADMIN`, `TENANT_OWNER`, `TENANT_MEMBER`) | The person, grouped into policies (base + add-ons) |
| Effect | Allow only | Allow + deny; deny wins |
| Storage | Files: `app/authz/casbin/model.conf`, `policy.csv`, `policy_prospective.csv` | Company-editable policies (stored per tenant) |
| Per person | None | Add-ons and taken-away list |

Check order on a request: 1) tenant from host, 2) login (user, session, tenant), 3) existing entitlement, 4) **Casbin**, 5) module business rules (load state, custody, payroll status). Casbin never replaces step 5.

---

## 5. What is built (Casbin)

- `casbin==1.41.0`; model + policy files; capability catalog; shadow comparison; simulated decision matrix.
- **`app/authz/DECISION_REPORT.md` is a test output, not rules.** It is written by `app/authz/matrix.py` and checked word-for-word by `tests/test_authz_matrix.py` (V1 role-only simulation). Do not read it as policy and do not hand-edit it. **This MASTER wins.**
- Admin roles keep the access they have today.
- **Loads pilot** — `CASBIN_LOAD_PILOT_ENFORCEMENT` (default **off**): `GET /api/v1/loads`, `GET /api/v1/loads/{id}` (view), `POST /api/v1/loads` (create), `PATCH /api/v1/loads/{id}` (update).
- **Dispatch pilot** — `CASBIN_DISPATCH_PILOT_ENFORCEMENT` (default **off**): create trip, convert movement plan, trip assignment, trip schedule / movement plan.
- When a pilot is on it uses `policy_prospective.csv`; a missing or invalid policy returns 403 `AUTHZ_UNAVAILABLE` (fail closed).
- **Rollback:** set the switch to false and restart the API. Nothing in the database to roll back.

---

## 6. Not decided yet (discuss when merging the two designs)

- **Field-level hiding per person (future, owner 2026-11-16):** when a role is given, choose which fields that person cannot see (e.g. a temporary dispatcher sees less than a company dispatcher). Until then, temporary-access invites use only Read and write / Read only (People MASTER §3A).

- The full list of data areas, fields and actions, and the built-in policies.
- How policies are stored and edited per company.
- "Own records only" conditions beyond drivers.
- The People access screen (account, access, their record tabs) on Casbin.
- External access-only users (contractor, programmer, auditor).
