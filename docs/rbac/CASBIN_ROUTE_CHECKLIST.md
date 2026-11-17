# TruckERP RBAC — Master Route Checklist

> **Living audit tracker.** A route is not accounted for because a module was scanned; it is accounted for only when its **HTTP method + complete registered path** appears in the route ledger, with its security checks and evidence. This file tracks investigation and does not authorize code changes.
>
> **Owner working count:** **432 routes** to reconcile. The previous read-only scan reported **430** at `8c83fd24d00eb73ad8ad3ff965c03852cab4a3a7`. **Neither count has been verified by a canonical registered-route manifest here.** Never create 432 fake/blank “verified routes” to make the totals match.
>
> **Branch:** `people-slice-1`. **Registration reference:** `app/main.py` as reviewed for this checkpoint. **Scope:** all mounted API routes, including public/token, platform, health, conditional development and unfinished modules. **Payroll is explicitly DEFERRED from security investigation** at the owner's direction; it must remain present in the full route count (if mounted), and must never be marked completed merely because deferred.
>
> **Authority and evidence:** [MASTER](MASTER.md) (RBAC decisions), [casbin.md](casbin.md) (cross-module lessons), [CASBIN_ROUTE_ENFORCEMENT_INVENTORY.md](CASBIN_ROUTE_ENFORCEMENT_INVENTORY.md) (investigative findings and open questions), [CASBIN_PROSPECTIVE_PERMISSION_INVENTORY.md](CASBIN_PROSPECTIVE_PERMISSION_INVENTORY.md) (37 *proposed*, not active, Casbin objects). These files retain findings; this file owns the **route-by-route audit progress**.

## Owner rule — two checklists, one user-permission engine

**[MASTER.md](MASTER.md) is authoritative:** every **permission-bearing user operation** must use the central Casbin engine (page/module access; view/list/read/download; create/update/delete/cancel/approve; field and own-record scope). HTTP login, session/token validity, tenant checks, entitlements and service business rules are independent requirements; they are not permission grants.

**Two separate reviews for every registered HTTP method + full path:**

1. **HTTP/security checklist:** Is the route correctly registered? Does it use the required login/session, tenant, token/signature, subscription, public/technical, and security controls? A legitimate login, health, docs or verified webhook route may have **no user-permission decision**, with an explicit reason and appropriate security checks.
2. **Casbin user-permission checklist:** Is this a permission-bearing action? If so, identify its principal, tenant/domain, object, action, field/record scope, and whether Casbin actually enforces that decision. A missing or disabled Casbin binding is **an open issue**, not an acceptable “login-only” completion. Do not use “technical” as an exemption for a protected applicant/platform/business operation.

The **People → Access** screen manages policies; it is not a separate evaluator. Application business-state/assignment checks still apply. For each route, the ledger must carry **both** classifications, the matched issue IDs from [CASBIN_ISSUE_REGISTER.md](CASBIN_ISSUE_REGISTER.md), and evidence. A route's static-review checkbox never means its permission issue is fixed. Retain all registered routes, including public and Payroll (Payroll is **DEFERRED** for current investigation).

**The target requirement is not fully enforced in code today.** Continue read-only mapping; retain current safeguards pending owner-approved migration and negative testing.

## How to use this file — required process

1. **Enumerate from the running FastAPI registration table without calling business endpoints.** In a read-only local context, inspect `app.routes` / `APIRoute` to export each registered **method + full path**, router module, endpoint function and source reference. Also account separately for direct `@app` routes, automatically provided docs/OpenAPI endpoints, conditional mounts, and any nested/dynamic routers. Record the revision and environment used for enumeration. **Do not confuse source decorator count with registered-route count.**
2. **Reconcile the denominator first.** Report *registered method/path entries*, *excluded framework-generated paths*, *environment-conditional entries*, *duplicate method/path keys*, *routes in modules not found in the source registration list*, and *unmatched source decorators*. Explain **432 vs 430** before declaring a final total. A route with two methods is two entries; a route mounted twice is not automatically one entry. Do not silently drop public, platform, dev, or deferred routes.
3. **Populate the one-to-one route ledger** below, grouped by module, with an unchecked `- [ ]` per **actual route**. Use a stable identifier `METHOD full/path` plus source/router identity when needed. Keep alphabetical or registered order consistent. No route can vanish in later updates; mark removed/replaced with commit evidence.
4. **Investigate one route at a time**, tracing authentication, tenant, plan, route dependencies, inline/helper and service checks, record/field scoping, any Casbin/stored-policy flags, and the actual business action. Put **file/function/line evidence** with each entry or in a uniquely keyed linked evidence report. The source path alone is not sufficient to complete it.
5. **Check `[x]` only when the static authorization path has been reviewed and recorded** (or when intentional public/token/conditional behavior is reviewed and recorded). “Checked” means *investigation accounted for*, **not** “secure” or “live-tested.” If restricted-user testing is still needed, mark `TEST-PENDING` or `RISK-OPEN` in the entry even when `[x]`.
6. **Defer Payroll accurately:** label every Payroll/pay-run route `DEFERRED — module not started`; keep it **unchecked**, and count it in the separate deferred tally. Do not spend the current investigation on Payroll.
7. **Keep the proof of completeness:** `Manifest count = checked + unchecked active entries`; no unexplained or duplicate route keys; all registered routers accounted for; every exception justified. If code changes after the baseline, use a manifest diff and reconcile added/removed methods before marking overall coverage complete.
8. **Work sequentially and commit documentation checkpoints** after each module. Preserve completed evidence and unresolved questions. No code edits, deployments, policy changes, migrations or live mutating tests without owner approval.

### Status vocabulary

- `UNREVIEWED`: route enumerated, security trace still missing; checkbox `[ ]`.
- `REVIEWED / RISK-OPEN`: traced and documented, but risk requires action; checkbox `[x]`, explicit risk label.
- `REVIEWED / TEST-PENDING`: static checks documented; a safe restricted-user test still required; checkbox `[x]`, explicit test-pending label.
- `REVIEWED / EXPECTED`: documented intended public/self-service/platform behavior; checkbox `[x]`, with evidence.
- `DEFERRED`: Payroll/pay-run route excluded until module starts; checkbox remains `[ ]`, separated from “under active review.”
- `UNKNOWN / BLOCKED`: could not trace; checkbox `[ ]` and state missing evidence. **Never assume allow or deny.**
- `REMOVED`: route no longer registered; preserve record with source revision and a manifest diff, excluded from current active denominator.

## Progress and reconciliation

| Metric | Current value | Required proof |
|---|---:|---|
| Reported working target | **432 (provisional)** | Owner-provided current number; not a registry count |
| Earlier static route count | **430 (historical)** | Prior report only |
| Router registrations from `app/main.py` | **49** | All listed in registration index below |
| Distinct mounted router source files | **48** | `people_documents.py` mounted twice |
| Direct `@app` routes noted | **4** | See direct-route source index below |
| Canonical registered method/path count | **PENDING** | Extract from `app.routes` on a pinned revision |
| Routes entered individually in ledger | **0** | Do not infer from module counts |
| Fully statically reviewed routes | **0** | Checkboxes only after documented trace |
| Reviewed with risk/test outstanding | **0** | Separate from “secure” |
| Deferred Payroll routes | **PENDING** | Enumerate, preserve as unchecked |
| Unreconciled/duplicate/conditional entries | **PENDING** | Must be zero unexplained before audit sign-off |

**Completeness rule:** All routes must appear in the manifest and the ledger, including public routes and explicitly deferred Payroll. *Audit complete* requires every active non-deferred route to have a checked, evidenced result, every deferred route counted, and no unexplained count difference. A status of `RISK-OPEN` must not be mistaken for remediation.

## Router registration index (source coverage; NOT individual permission review)

These are source registration **units** seen in `app/main.py`, not 49 routes. A checkbox here is marked only when **all route entries for that registration** have been reconciled against the canonical registered-route ledger. None is reviewed yet.

- [ ] **R01** — `app/routers/health.py` · `router` · include prefix `/api/v1` · `app/main.py:166`
- [ ] **R02** — `app/routers/public_signup.py` · `router` · `app/main.py:167`
- [ ] **R03** — `app/routers/workspace_intake.py` · `router` · include prefix `/api/v1/public` · `app/main.py:168`
- [ ] **R04** — `app/routers/platform_tenants.py` · `router` · `app/main.py:169`
- [ ] **R05** — `app/routers/platform_admin_auth.py` · `router` · `app/main.py:170`
- [ ] **R06** — `app/routers/platform_extraction_learning.py` · `router` · `app/main.py:171`
- [ ] **R07** — `app/routers/platform_global_booking_brokers.py` · `router` · `app/main.py:172`
- [ ] **R08** — `app/routers/platform_diagnostics.py` · `router` · `app/main.py:173`
- [ ] **R09** — `app/routers/platform_testing.py` · `router` · `app/main.py:174`
- [ ] **R10** — `app/routers/drivers.py` · `router` · include prefix `/api/v1` · `app/main.py:175`
- [ ] **R11** — `app/routers/driver_person_extension.py` · `router` · include prefix `/api/v1` · `app/main.py:176`
- [ ] **R12** — `app/routers/people_account.py` · `router` · `app/main.py:177`
- [ ] **R13** — `app/routers/people_workspace.py` · `router` · `app/main.py:178`
- [ ] **R14** — `app/routers/fleet.py` · `router` · include prefix `/api/v1` · `app/main.py:179`
- [ ] **R15** — `app/routers/driver_phones.py` · `router` · include prefix `/api/v1` · `app/main.py:180`
- [ ] **R16** — `app/routers/people_documents.py` · `router` · include prefix `/api/v1` · `app/main.py:181`
- [ ] **R17** — `app/routers/people_documents.py` · `upload_public_router` · `app/main.py:182`
- [ ] **R18** — `app/routers/admin_onboarding.py` · `router` · `app/main.py:183`
- [ ] **R19** — `app/routers/driver_onboarding.py` · `router` · `app/main.py:184`
- [ ] **R20** — `app/routers/onboarding.py` · `router` · `app/main.py:185`
- [ ] **R21** — `app/routers/meta.py` · `router` · `app/main.py:186`
- [ ] **R22** — `app/routers/payroll.py` · `router` · `app/main.py:187`
- [ ] **R23** — `app/routers/pay_runs.py` · `router` · `app/main.py:188`
- [ ] **R24** — `app/routers/me.py` · `router` · `app/main.py:189`
- [ ] **R25** — `app/routers/auth.py` · `router` · `app/main.py:190`
- [ ] **R26** — `app/routers/brokers.py` · `router` · include prefix `/api/v1` · `app/main.py:191`
- [ ] **R27** — `app/routers/customs_brokers.py` · `router` · include prefix `/api/v1` · `app/main.py:192`
- [ ] **R28** — `app/routers/loads.py` · `router` · include prefix `/api/v1` · `app/main.py:193`
- [ ] **R29** — `app/routers/load_workspace_drafts.py` · `router` · include prefix `/api/v1` · `app/main.py:194`
- [ ] **R30** — `app/routers/terminals.py` · `router` · include prefix `/api/v1` · `app/main.py:195`
- [ ] **R31** — `app/routers/trips.py` · `router` · include prefix `/api/v1` · `app/main.py:196`
- [ ] **R32** — `app/routers/future_movement_plans.py` · `router` · include prefix `/api/v1` · `app/main.py:197`
- [ ] **R33** — `app/routers/load_lab.py` · `router` · include prefix `/api/v1` · `app/main.py:198`
- [ ] **R34** — `app/routers/audit_events.py` · `router` · include prefix `/api/v1` · `app/main.py:199`
- [ ] **R35** — `app/routers/dispatch.py` · `router` · include prefix `/api/v1` · `app/main.py:200`
- [ ] **R36** — `app/routers/trucks.py` · `router` · include prefix `/api/v1` · `app/main.py:201`
- [ ] **R37** — `app/routers/trailers.py` · `router` · include prefix `/api/v1` · `app/main.py:202`
- [ ] **R38** — `app/routers/dashboard.py` · `router` · include prefix `/api/v1` · `app/main.py:203`
- [ ] **R39** — `app/routers/dev_tools.py` · `router` · `app/main.py:206` · **Dev/CI conditional registration**
- [ ] **R40** — `app/routers/dev_tools_db.py` · `router` · `app/main.py:207` · **Dev/CI conditional registration**
- [ ] **R41** — `app/routers/tenant_admin.py` · `router` · `app/main.py:208`
- [ ] **R42** — `app/routers/rbac_admin.py` · `router` · `app/main.py:209`
- [ ] **R43** — `app/routers/dispatch_numbering_admin.py` · `router` · `app/main.py:210`
- [ ] **R44** — `app/routers/admin_email_config.py` · `router` · `app/main.py:211`
- [ ] **R45** — `app/routers/fuel.py` · `router` · include prefix `/api/v1` · `app/main.py:212`
- [ ] **R46** — `app/routers/tolls.py` · `router` · include prefix `/api/v1` · `app/main.py:213`
- [ ] **R47** — `app/routers/email_threads.py` · `router` · include prefix `/api/v1` · `app/main.py:214`
- [ ] **R48** — `app/routers/gmail_pubsub.py` · `router` · include prefix `/api/v1` · `app/main.py:215`
- [ ] **R49** — `app/routers/microsoft_graph_webhook.py` · `router` · include prefix `/api/v1` · `app/main.py:216`

### Direct application routes (source-only index)

- [ ] **GET** `/dashboard` — `app/main.py:225`
- [ ] **GET** `/` — `app/main.py:240`
- [ ] **GET** `/healthz` — `app/main.py:245`
- [ ] **GET** `/api/v1/healthz` — `app/main.py:250`

Also determine whether `/openapi.json`, `/docs`, `/redoc`, `/docs/oauth2-redirect` and other framework-provided paths are counted in the authoritative denominator. Do not silently equate a direct `@app` declaration with the framework's generated routes.

## Route-by-route ledger (canonical section — to be populated by Claude)

> **Not yet populated.** The code scan did **not** provide the full method/path list. Claude must generate the authoritative registered-route manifest, then replace this note with **one `- [ ]` entry per real registered method/path**, grouped by module. Do not mark source registration index checkboxes as completed to substitute for this.

Entry template (**illustration only; not an actual reviewed route**):

```markdown
- [ ] GET /api/v1/<resource>/{id} — UNREVIEWED
  - Source: app/routers/<module>.py:<line> / <endpoint function>
  - Access: authentication=?, workspace role=?, entitlement=?, active Casbin=?, stored policy=?, platform/token=?
  - Scope: tenant=?, record/owner=?, sensitive fields=?, read/list/download parity=?
  - Other gates: service/helper=?, business-state=?
  - Policy mapping: proposed object=?, action=?, actual enforcement=?
  - Outcome: UNKNOWN; evidence: <source lines or linked keyed audit finding>; follow-up: <question>
```

When adding hundreds of routes, use **compact one-line entries** with a stable ID and a linked evidence section if that keeps the file maintainable. Never omit evidence or use a module-level checkbox instead of per-route entries.

## Linked issue register — independent of route review

**[CASBIN_ISSUE_REGISTER.md](CASBIN_ISSUE_REGISTER.md)** is the categorized open-issues tracker (SECURITY, PERMISSION, WIRING, AUDIT, BEHAVIOR, DESIGN, DEFERRED). As each canonical method/path is reviewed, **attach all applicable issue IDs** to that route. A reviewed `[x]` route does **not** close any issue: only evidence of resolution and required tests do. The register also retains cross-module risks from earlier scans without calling them verified exploits.

## Service-level findings checkpoint — source-reviewed, not full-route sign-off

**New linked evidence:** [CASBIN_PEOPLE_LOADS_TRIPS_FINDINGS.md](CASBIN_PEOPLE_LOADS_TRIPS_FINDINGS.md) records **P1–P8, L1–L5 and T1–T3**. It distinguishes code-supported findings from tests still needed. *A finding ID is not itself one checked-off route.* The complete route ledger must still be generated and each method/path linked to the relevant finding.

| Finding group | Established from source | Outstanding status |
|---|---|---|
| P1–P3 | People account, sign-in panel and login-to-person ID reads lack admin/self restrictions in inspected handlers | `TEST-PENDING`, inspect sign-in panel fields |
| **P5** | People-document **read/list/download handlers omit `get_current_user`**, while middleware still requires a token; file-list schema includes `storage_key` | **`RISK-OPEN`, priority review of suspended/cross-tenant token behavior** |
| P4 / P6 / P7 | People account changes, document writes and People profile handlers use active legacy admin checks | Static gates established; deeper field/record checks where necessary |
| P8 | Driver/driver-phone reads lack a self-only/admin restriction in examined handlers | `RISK-OPEN`, restricted-role response needed |
| L1 / L2 / L4 / L5 | Load/Rate Confirmation read and modification paths lack enforced fine-grained business-role control under default-off pilots | `RISK-OPEN`; confirm actual environment flags and data scope |
| **L3** | Physical Load delete currently throws `LOAD_PHYSICAL_DELETE_TEMPORARILY_DISABLED` in service | **Present behavior answered**; check authorization before enabling deletion |
| T1 / T2 / T3 | Trip cancel/complete/custody paths check authentication/tenant/state but lack assigned-person/business-role enforcement in reviewed code | `RISK-OPEN`; trip cancellation audit and restricted-user tests pending |

**Important:** The P5 issue is *not* proof of an unauthenticated public file download; middleware still checks a valid token. The unresolved concern is missing full user/session/role validation and self/record authorization.

**Next action:** reconcile the canonical method/path manifest, link evidence findings to the relevant exact routes, and increment counters **only after** each reviewed route is represented individually. **Current reviewed-route count remains 0** because the canonical ledger is not populated.

## Preserved key findings (already answered — do not repeatedly rescan)

- [x] Legacy `is_tenant_admin` and `has_full_access` recognize the same four admin roles. Multiple helpers/inline checks ultimately implement this rule.
- [x] Fuel capability labels resolve to admin checks, **not** independent granular permissions.
- [x] Company subscription entitlements are not employee authorizations.
- [x] RBAC matrix-admin endpoints are admin-guarded, but saving a matrix is **not** evidence its permissions are enforced throughout the app.
- [x] Casbin Loads/Dispatch pilot checks and the separate stored-policy enforcement are disabled **by default** in source. Their actual environment flags remain unverified.
- [x] People job roles and workspace authorization are separate; assigning a Dispatcher/Driver job does not grant workspace access automatically.
- [x] Pinned-file checks identified disagreements between the two scan reports (including `driver_phones`, `onboarding`, `drivers`, `people_workspace`, `trucks`, `trailers`, `people_account`, platform gating). See the enforcement inventory for exact discrepancies.

## Outstanding questions — keep open until evidence closes them

*Do not repeat the broad People/Loads/Trips service scan already saved in [the findings report](CASBIN_PEOPLE_LOADS_TRIPS_FINDINGS.md). What remains is verification of the precise issues below.*

- [ ] **People follow-up:** Confirm P5 suspended/cross-tenant token behavior and token TTL; inspect the sign-in security panel fields; safely validate P1/P2/P8 restricted-role reads and whether intended self-only access exists. The relevant code-level gate findings are already captured.
- [ ] **Loads/Trips follow-up:** Confirm deployed pilot flags, draft-PDF tenant scoping, T1 cancellation audit and intended driver/dispatcher authority. The code-level lack of role checks versus business-state rules is already recorded; do not rescan it from scratch.
- [ ] **Other active operations:** Brokers, Fuel, Tolls, equipment, email, uploads, downloads, reports and background paths where appropriate.
- [ ] **Tenant/own record:** Confirm actual tenant boundary and person/record filtering (including `R?` caller-ID uses).
- [ ] **Configuration:** Confirm live pilot and stored-policy flags in permitted environments; do not infer from source defaults.
- [ ] **Inventory fidelity:** Reconcile 432/430 and method/path/registration differences, conditional development routes, platform authentication discrepancies, `tenant_api` and nested routes.
- [ ] **Casbin design fit:** Experiment with multiple roles, tenant-scoped subjects, person-specific deny and record-owned conditions, then map existing 33 stored matrix items and proposed 37 Casbin objects to real operations. Preserve SQL-list versus one-record decision parity.
- [ ] **Negative tests:** Only when authorized, safely confirm restricted-user outcomes. Do not turn a static suspicion into a claimed exploit.

**Payroll is intentionally absent from these active questions** but its route entries are **still required in the canonical ledger as DEFERRED**.

## Change and sign-off log

| Checkpoint | Scope reviewed | Manifest revision | Count reconciled? | Routes checked | Risks/test pending | Reviewer |
|---|---|---|---|---:|---|---|
| Initialization | 49 router registrations and 4 direct app routes identified; individual ledger pending | `people-slice-1` (registration file read) | **No** | 0 | Not assessed | GPT-6 |
| People/Loads/Trips service checkpoint | Linked P1–P8, L1–L5, T1–T3 with code-supported findings and unresolved tests; canonical ledger still not generated | `people-slice-1` source review | **No** | **0** | **RISK-OPEN / TEST-PENDING**, see linked report | GPT-6 |

> **Boundary:** No backend code, RBAC policy, config, database, UI, or enforcement toggle was changed by creating this tracker.
