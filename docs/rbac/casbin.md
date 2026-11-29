# Casbin — RBAC Investigation Checkpoint

> **Status: findings and guardrails, not an implementation plan or live policy.**  
> **Authority:** [MASTER.md](MASTER.md) remains the RBAC design authority. The detailed prospective object list is in [CASBIN_PROSPECTIVE_PERMISSION_INVENTORY.md](CASBIN_PROSPECTIVE_PERMISSION_INVENTORY.md).
>
> This checkpoint preserves the owner's concern that, as modules were built over time, authorization fragmented: each module acquired its own checks, while the system-wide RBAC design was not consistently consulted. **Do not repeat that drift.** It does not authorize code changes, configuration changes, enforcement activation, or a replacement engine.

## Owner-approved split: Casbin permissions vs HTTP security (2026-11-17, clarified)

**Every user-permission decision must go through the central Casbin engine**, including protected page/module access, reads and downloads, create/update/delete/cancel/approval actions, sensitive fields and own/assigned records. **Do not require an artificial Casbin permission evaluation for purely technical HTTP routes** such as credential verification, session issuance, health or correctly authenticated webhooks when they perform no user-permission decision.

**Every registered route still belongs in the complete HTTP/security inventory.** Each one must be classified as permission-bearing (with Casbin principal/domain/object/action, effective gate and record/field scope) or non-permission (with a documented reason and required credential/session, tenant, token/signature or public controls). No protected business operation is exempted merely because it uses an applicant token, machine caller, entitlement or existing legacy guard.

The **People → Access/Roles page** manages policies consumed by Casbin, not another authorization engine. Authentication/tenant security, entitlements, business-state/assignment/concurrency validations and appropriate SQL filtering remain mandatory separately. Track both route coverage and unresolved issues in [CASBIN_ROUTE_CHECKLIST.md](CASBIN_ROUTE_CHECKLIST.md) and [CASBIN_ISSUE_REGISTER.md](CASBIN_ISSUE_REGISTER.md). This is the **target**, not current enforcement or permission to flip pilot flags. The final authority is [MASTER.md](MASTER.md).

## Nov 17 correction checkpoint — keep these resolved distinctions

- **Transitive dependency matters:** `require_entitlement("driver_documents")` invokes `get_current_user` via `_make_entitlement_dep` (`app/deps/entitlements.py:47–49`), so three People Documents read endpoints **do** receive active-user, session-version and tenant-token checks. The previous claim of bypassing them was wrong. **SEC-02/SEC-03 are CLOSED-REFUTED.** The outstanding **SEC-01** is per-person/role document-read permission, not login authentication.
- **Wrongly registered route:** `POST /api/v1/people/{person_id}/request-documents` is decorated on helper `_public_request_base_url`, leaving the actual admin-guarded handler unregistered (`people_workspace.py:560–572`). **WIRE-06** is an independent functionality/wiring issue. **No code fix authorized.**
- **Canonical-route baseline:** Claude's FastAPI introspection at `a229ab4` reports **444 production-like registered method/path entries** and **451 including 7 conditional development routes**. Earlier 428/430/432 were inconsistent static counts; **430 remains unreproduced**. An independently reconstructed **451-entry source-derived ledger** is now populated in [the route checklist](CASBIN_ROUTE_CHECKLIST.md); the original scratch runtime rows still need an exact comparison, and all individual route-review checkboxes remain unchecked.
- **Pilot counts:** **21 registered route entries** carry **22 pilot dependency instances** (17 Loads and 5 Dispatch), plus one conditional Loads-pilot use in audit-events. The earlier 28 was a mistaken text tally.
- **Historical vs newer code:** platform key at the earlier pinned revision versus platform session at newer HEAD, as well as changed Trucks/Trailers/People Account counts, are **code drift**, not necessarily contradictory claims at one commit.
- **Remaining security investigation:** role/own-record permissions for People/Loads/Trips; controlled restricted-user tests (not yet authorized); service-level checks on other modules; and the correct Casbin mapping. Payroll remains deferred.

The full active problem list, including historical refutations, is [CASBIN_ISSUE_REGISTER.md](CASBIN_ISSUE_REGISTER.md). **Do not repeat or resurrect closed-refuted allegations without new evidence.**

## 1. Central finding: security drift between modules

The earlier static inventory on `people-slice-1` reported approximately **428 API routes** with heterogeneous access-check patterns. It identified old admin checks, a Fuel-specific wrapper, feature-plan checks, login-only checks, and disabled Casbin pilots. The Fuel wrapper was subsequently clarified to be an admin-or-not check, **not a genuinely separate granular permission engine**.

These route numbers came from code-pattern scanning, not an end-to-end authorization test; router dependencies, middleware, and service checks must be considered before claiming an endpoint is accessible to a given user. The critical finding is the **absence of a consistently applied, central authorization contract**, not the precise count.

The Roles & Permissions UI also stores policies that do not currently control most application authorization while its stored-policy enforcement flag is off. A visually editable permission is not an enforced permission.

**Owner's lesson:** before adding or changing a permission-sensitive function, examine the existing cross-module authorization design and relevant mature reference code, instead of inventing another module-local rule.

## 2. Prospective Casbin policy — what is actually documented

Source: `app/authz/casbin/policy_prospective.csv` on `people-slice-1`; detailed, verified snapshot: [prospective inventory](CASBIN_PROSPECTIVE_PERMISSION_INVENTORY.md).

- **37 distinct objects**, **63 object/action pairs**, **301 policy rows**, **6 workspace-role subjects**.
- All rows are **allow**; there are **no per-person denials**, add-on assignments, or record-ownership conditions in this CSV.
- All rows use `dom=*`; the presence of a domain column or wildcard is **not proof of tenant isolation**.
- The file is **prospective**, not the active shipped policy. The Loads/Dispatch pilots use it only when their disabled-by-default enforcement is enabled. **Do not confuse this object inventory with an API-route coverage inventory.**

## 3. Findings that must not be lost

1. **One authorization entry point is needed across modules.** Modules should not each invent admin checks, Fuel checks, or their own RBAC evaluator. Casbin remains the direction stated in MASTER; the question is how the application consistently invokes it. A shared entry point alone is insufficient unless every protected path actually uses it.
2. **Business record types and actions, not just whole modules.** The owner wants explicit control such as Loads: Read/Create/Edit, Rate Confirmation: Read but not Edit, Fuel: No access. Coarse `manage` permissions do not express this reliably.
3. **Roles provide defaults, people may have multiple access policies, individual restrictions win.** Example: Dispatcher plus an additional role must not restore Fuel or Rate Confirmation editing expressly removed for that person. Job titles and security grants are different concepts. The current prospective CSV does **not** implement this.
4. **Permission decisions must be backend-enforced.** Hiding a menu is not security. API operations, sensitive field changes, record detail, lists, exports, file downloads, reports, and background paths require consistent treatment wherever applicable.
5. **Record and field boundaries matter.** An authenticated account, its tenant membership, and a People record are not automatically the same thing. “Own pay slip” means the record is *about* that person, not merely that they created it. Payroll, compensation, documents, rates, and account/security information require explicit review of read and write boundaries.
6. **Potentially broad prospective grants require review.** `TENANT_MEMBER` has `tenant.users:list` and `tenant.signin_security:view` in the proposed CSV. Ops is granted `payroll.profiles:manage` and `payroll.entries:manage`. Investigate exactly what those actions expose; **these rows alone do not establish a live data leak**.
7. **The catalog has omissions and dated names.** The prospective CSV does not list accounting/invoicing, safety, maintenance, general documents, compliance, reporting, or driver-mobile resources. Some People objects remain driver-centric despite the unified People design. Absence from this CSV is **not evidence that the corresponding running endpoint has no protection**.
8. **Important action distinctions must remain intact.** `loads.notes:view` is granted to Member, whereas `loads.notes:create` is Ops; `payroll.periods:update` is Ops, whereas `open_close` is Admin. Never flatten these into “module access” or infer permissions from a broad label.
9. **Tenant isolation is separate and mandatory.** The request's authenticated tenant context and the policy's company scope must agree; a wildcard policy must not become cross-tenant authority. Authentication, subscription entitlements, authorization, and business-state rules solve different problems.
10. **Never let documentation outrun enforcement.** For each permission exposed in the UI, record which backend operations consume it, which restrictions apply, and whether enforcement is active, pilot-only, or absent. Tests must include denied cases, not just successful admin requests.

## Living route checklist

**The authoritative audit-progress tracker is [CASBIN_ROUTE_CHECKLIST.md](CASBIN_ROUTE_CHECKLIST.md).** It starts with 49 registered router mounts (48 source files) and four direct app routes from `app/main.py`. Claude must expand it into **one checkbox per registered HTTP method + full path**, reconcile the owner's provisional **432** against the older static count **430**, and record source/authorization evidence before marking any route reviewed. Do **not** mistake module-level checks for route coverage. Payroll routes remain **listed as deferred**, not checked off or investigated until development starts.

## People, Loads and Trips service checkpoint

The completed static review is preserved in [CASBIN_PEOPLE_LOADS_TRIPS_FINDINGS.md](CASBIN_PEOPLE_LOADS_TRIPS_FINDINGS.md), with **P1–P8, L1–L5 and T1–T3**. It confirms the code-level differences between middleware token checks and full `get_current_user` validation, missing self/role checks on several sensitive reads and operational mutations, active admin guards on other People operations, and the fact that physical Load deletion is currently disabled. **Outstanding:** safe suspended/cross-tenant token tests, sign-in panel fields, restricted-user outcomes, trip cancellation audit, actual deployed pilot flags and complete route-level mapping. Treat the report as code evidence, not proof of exploitability.

## Categorized unresolved issue register

Use **[CASBIN_ISSUE_REGISTER.md](CASBIN_ISSUE_REGISTER.md)** as the persistent list of security, authorization, incorrect wiring, auditing and behavior issues identified in the investigations. It preserves original P/L/T references, follow-up tests, resolved protections and earlier router-scan risks. **The separate [CASBIN_ROUTE_CHECKLIST.md](CASBIN_ROUTE_CHECKLIST.md) records review coverage; checking a route never means its issue is fixed.**

## 4. References and evidence still needed

Maintain **two separate inventories**:

- **Prospective permission catalog:** object, action, proposed subjects; already recorded in `CASBIN_PROSPECTIVE_PERMISSION_INVENTORY.md`.
- **Live route/enforcement map:** method/path, module, actual permission function and enforcement flag, who really passes, business resource/action, tenant/record scoping, and relevant service/middleware checks. This cannot be inferred from the CSV.

Use pinned, read-only mature-code references (Frappe/ERPNext, Odoo, Samba) to understand *how comparable functions and tests are implemented* when needed. They are engineering references, **not architectures to copy wholesale**.

The route inventory and a limited Casbin model verification (multiple roles, tenant boundaries, owned records, stored-policy integration) should inform later design review. Any future single-record policy decision and SQL list-filter behavior must have **parity tests**, because a Casbin allow/deny result does not itself produce a database query filter.

## 5. Change boundary

**No implementation approved by this checkpoint.** Do not modify `MASTER.md`, Casbin policies, flags, schema, API checks, or the People/Roles screens as a consequence of this file. Do not activate either competing authorization path. Investigate first, reconcile actual code with the documented rules, obtain the owner's approval for specific changes, and preserve working business behavior while addressing verified security gaps.

*This is a concise findings record intended to be revisited when the next investigation report arrives.*
