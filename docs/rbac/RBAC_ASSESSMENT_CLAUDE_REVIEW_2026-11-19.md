# TruckERP RBAC — Assessment of Claude's Critique and Proposed Direction

**Date:** 2026-11-19  
**Status:** Design review and code-inspection findings; **not** an implementation authorization  
**Branch:** `people-slice-1`  
**References:** [MASTER.md](MASTER.md), [ROUTE_CLASSIFICATION_REPORT_2026-11-19.md](ROUTE_CLASSIFICATION_REPORT_2026-11-19.md), [CASBIN_ISSUE_REGISTER.md](CASBIN_ISSUE_REGISTER.md), [TODO.md](TODO.md), [DEV_TOOLS_ACCESS_NOTE.md](DEV_TOOLS_ACCESS_NOTE.md).

## Executive position

Keep TruckERP **person-first (WHO)**, embedded in **People → selected person → Roles & access**. Keep the familiar **three-layer administrative presentation** while recognizing that there are not necessarily three independent enforcement layers:

1. **Modules:** navigation and understandable grouping; normally *derived* from usable function rights, not an extra `fuel.module.open` grant. A whole-module personal block is a shorthand to deny its functions and must not introduce contradictory enforcement.
2. **Functions:** curated business actions, such as view, add, edit, delete, process, approve, finalize, reconcile, dispatch and confirm delivery, based on the actual module behavior rather than the HTTP verb.
3. **Scope and protected data:** All / Assigned / Own where supported by actual ownership/assignment relationships, plus named sensitive data groups (customer rate, carrier pay, compensation). Scope restrictions may differ by action where the business requires it.

**Cross-cutting controls:** reusable policies, add-on policies, explicit personal denies, optional personal grants (subject to owner decision), expiry/duration, audit trail and an effective-access explanation generated from the same backend decision logic. A job role describes work; it does not independently grant application access. Preserve existing Casbin rather than migrate to AWS/Cedar. Do not reproduce generic 14-action matrices on every module. No V7 or implementation approved.

## Assessment of Claude's critiques

### 1. “Three layers are really two” — partly right

Technically, module visibility can be derived from function rights; separate module grants can cause contradictions. Visually, three layers remain a clear organization for administrators: module → function → scope/protected data. **Recommendation:** keep three layers in the People UI, not three mandatory Casbin authorization checks.

### 2. “Field restrictions should be named functions, not a layer” — partly right

Names like `loads.customer_rate.view` and `payroll.compensation.view` are sensible *internal* permissions. The People UI should still display them under the selected resource's sensitive-data area. Keep them grouped to avoid exposing every database column as a checkbox. Enforcement must cover detail/list/search/export/PDF/report/download and writes, not only the frontend.

### 3. “Casbin can't filter a list of 5,000 records” — correct

A Casbin decision about one resource does not automatically add SQL predicates to a collection query. Define and enforce record-scope predicates in the data-access path; apply corresponding detail/file permissions. Treat “Assigned” as available only after a real team/person/truck/record relationship is specified and verified. Do not simply take the widest allowed scope when an explicit narrower personal restriction applies.

### 4. “The 189 unbound routes are the real risk” — rollout priority is correct, but gate status was outdated

**Verified source:** `app/authz/route_gate.py` attaches to **every** FastAPI `APIRoute`. With `settings.casbin_enforcement` ON, a protected route lacking a binding is denied via `route_not_bound`; unresolved tenant is denied. Public and self-service routes are explicitly exempted according to their independent security rules. With enforcement OFF, this gate is a no-op and legacy checks remain. The saved Claude report counts **426** production registered method/path operations: **199 bound, 35 public, 3 self-service, 189 unbound**; it reports 107 unbound sign-in-only, 81 role/platform-checked and one with a pilot dependency. It also reports **90 bound routes sign-in-only** under current legacy protections. The flag's deployed value must be checked per environment; source default is OFF and past run reports say it was returned to OFF after tests. **Do not turn it on simply to test.**

Corrected example: Payroll pay-entry voiding is reported as a **bound but sign-in-only** operation, not an unbound operation. Both kinds need authorization review. Route counts also differ from a November 17 444/451 source inventory; reconcile from one current, frozen runtime+commit rather than assuming the older counts are current.

### 5. Deny precedence and Casbin shape — code already does part of this

`app/authz/casbin/model.conf` currently uses:
`e = some(where (p.eft == allow)) && !some(where (p.eft == deny))`.
It has direct subject/domain/resource/action equality and **no** `[role_definition]`/inheritance matcher or `keyMatch` wildcard in the inspected file. Therefore Claude's proposed `g, user, policy, tenant` relationships and `fuel.*` wildcards **do not work without new model/adapter design**. The stored-policy path generates Casbin allow/deny rows in `app/authz/access_policies/casbin_rows.py` and uses a legacy resolver to produce effective grants/limits; distinguish the existing effect configuration from the *unbuilt* final person-policy architecture. Do not accidentally introduce a second independent permission evaluator.

### 6. Administrator bypass — confirmed code weakness needing owner decision

In `app/authz/access_policies/enforcement.py`, `stored_policy_decision` returns `True` immediately for roles satisfying `membership_has_full_matrix_access`. In `resolver.py`, admin roles are given full matrix rights and personal limits are ignored. This conflicts with a universal “personal deny overrides all policy grants” rule **for the stored-policy path**. It does **not** prove admins bypass all tenant isolation or business workflow validations. Decide whether protected system administration has separate safeguards while ordinary tenant admins can be individually restricted; test effective deny precedence across all enforcement paths. Do not remove the current admin behavior without an authorized migration and recovery plan.

### 7. Multiple policies, individual restrictions and scope — retain controlled narrowing

Favor **one primary access policy plus optional additional policy assignments** as familiar administrative language (they may share one storage mechanism). Ordinary policies predominantly grant; inherited grants combine. A personal explicit deny should override every inherited grant. A whole-module block should reuse the same deny mechanism, not create an independent authorization engine.

Disagreement with Claude: prohibiting *all* person-specific scope narrowing would force near-duplicate policies. Example: Dispatcher Standard grants View Loads = All and Edit Loads = All; Jordan needs View = All, Edit = Assigned only. Support an **explicit narrowing cap per person/action** if we can define unambiguous, testable intersection semantics even with multiple policies. Never let a cap silently widen an inherited grant. Start with only scopes backed by reliable relationships. A possible administrative alternative is reusable scope-limited policies, but do not impose that as the only option without reviewing cost.

A broad prohibition on all policy-level denies may also be premature: organizational restrictions may require a centrally enforced forbid. Distinguish system/organization guards from routine grant-only templates and personal denies; finalize precedence in one specification.

### 8. Expiry — time-bound policy assignments and personal grants

Prefer expiry on **policy assignment rows and temporary personal grant rows**, not on every checkbox inside a policy. The enforcer must treat expired grants as invalid at *decision time*, not wait for scheduled cleanup. Assess token/session/authorization caches and invalidation. In particular `app/authz/enforce.py` caches its pilot enforcer in-process after first load; prove how revocation and changed assignment reach all paths. A cleanup job, if later added, is maintenance and audit, **not** the security boundary. Define UTC/timezone, effective time, clock tolerance, expiry audit and renew/revoke semantics.

### 9. Privilege escalation — add delegated administration rules

Claude correctly identified a missing governance control, but “admins can only grant what they personally have” is overly rigid. A security administrator may legitimately assign a Payroll Viewer policy without permission to see payroll amounts. **Grant authority and use authority are separate capabilities.** Define exactly which policies/scopes an administrator may assign, whether they can modify their own access, owner approval for sensitive escalations, last-admin safeguards, system recovery and audit. Default to no self-elevation, and do not equate tenant admin with platform/system authority.

### 10. Effective Access must match enforcement

The screen should not independently recreate security decisions in React/JavaScript. Use a backend effective-access explanation for the selected person, showing effective allow/deny, granting policy or person rule, scope, expiry and reason. Make explanation and execution share the canonical decision inputs; account for privacy and who may inspect other people's access. A preview is not proof of actual enforcement.

### 11. Route classification/build guard needs strengthening

`tests/test_authz_route_coverage_guard.py` uses `DENIED_PREFIXES` (e.g. `/api/v1/admin/`, `/api/v1/email-threads`) as “accounted denied” coverage. A *new* unbound route under one of those prefixes can pass the coverage inventory guard, even though the runtime gate will deny it when enforcement is ON. Replace broad-prefix accounting with exact method+full-path entries, explicit classifications, environment-specific router registration and a CI check against the real registered-route manifest, only after approval.

Do not classify a business operation as public merely to get the gate to pass. Public/auth, applicant token, platform-session, self-service, machine webhook and dev diagnostics need separate correctly verified security controls. Developer tools should be omitted from the business permission catalog but remain in full security inventory; default deny except explicitly authorized Admin/System under approved environments (see separate note).

### 12. Shadow mode and legacy checks

Shadow comparison is good **if it can observe would-deny decisions without changing behavior, exposing PII or producing operational side effects**. Current code already has historical shadow utilities, but do not assume there is a production-ready full-route shadow mode. Keep old checks while migrating; plan a verified cutover and negative tests per route and business function. Do not generate starter policies blindly reproducing permissive legacy behavior.

### 13. Existing report conflicts and missing evidence

- November 19 source report says `DELETE /loads/{id}` hard-deletes, but the older `CASBIN_ISSUE_REGISTER.md` records the service unconditionally rejecting physical deletion. **Contradiction to verify with current handler/service and controlled tests. Do not call it a live delete exploit without proof.**
- The full **426-row scratchpad CSV** was not uploaded or committed. The saved Markdown contains a summary, not the exhaustive row ledger.
- `docs/rbac/MASTER.md` contains descriptions of gate, admin rules and rollout that can become stale as implementations change; update only after approved decisions and verified status. MASTER's target requirements take precedence over exploratory recommendations.

## Prioritized decisions and investigations

**P0 — Before any enforcement activation:** reconcile exact route manifest, classification + guards, review broad sign-in-only and sensitive/payroll routes, verify admin bypass and policy load/fallback, verify legacy checks and shadow parity; do no uncontrolled production mutations.

**P1 — Before permission UI implementation:** agree precise person identity and policy assignment model, effective denies, canonical function catalog, role-vs-job separation, module-derived visibility, per-action scope merge/narrowing and field-groups response filtering, delegated administration rules, expiry/caches, effective-access API contract.

**P2 — UX design after model agreement:** refine V6 within existing People person profile; module list + function detail + scope groups; show assignment expiry, person exceptions, effective explanations and audit; no new People directory or separate Users/RBAC app.

**Open owner decisions:** (a) whether admin personal denies apply universally and what platform/system exemptions exist; (b) scope narrowing per action and its conflict semantics; (c) whether temporary single-function personal grants are permitted; (d) policy-template deny rules vs central system forbids; (e) delegation/self-administration approvals; (f) specific sensitive field groups and classified business action names; (g) rollout sequencing.

**Boundary:** This assessment documents findings and proposals only. It authorizes no code changes, migrations, token/session changes, live tests, Casbin switch changes, deployment or V7 approval.
