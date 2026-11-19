# Owner instruction: FIX BEFORE OLD-CHECK REMOVAL — RBAC ROWS 19/20 (verbatim)

Status: **NOT DONE** as of 2026-11-19 (baseline commit 2cdd9bde still fails open; the owner re-sent this text on 2026-11-19 because it had never been saved).
Per-item status is kept in `docs/owner_instructions/INDEX.md`. Update it in the same commit as the work.

---

BASELINE: Commit 2cdd9bde

The current route_capability_gate fails OPEN in several cases. The legacy is_tenant_admin and fuel_rbac checks still provide protection, but removing them before these defects are fixed would create authorization vulnerabilities.

Complete the following fixes BEFORE removing any legacy checks. If removal has already been committed, do not push or deploy it until the fixes are verified.

## 1. FAIL-CLOSED CASBIN GATE — EVERY ROUTE

In attach_route_gate, attach the authorization gate to EVERY APIRoute, not only routes currently registered in ROUTE_BINDINGS.

When casbin_enforcement is enabled, every request must either:
- Match an explicitly defined public route, or
- Match a registered method/path with a valid capability binding.

Otherwise DENY.

Use this behavior:

    async def route_capability_gate(request: Request, db: AsyncSession = Depends(get_db)) -> None:
        if not settings.casbin_enforcement:
            return
        route = request.scope.get("route")
        path = getattr(route, "path", None)
        key = (request.method.upper(), path)
        if key in PUBLIC_ROUTES:
            return
        binding = ROUTE_BINDINGS.get(key) if path else None
        if binding is None or binding.pair is None:
            _closed("AUTHZ_FORBIDDEN", "route_not_bound")
        tenant_id = getattr(request.state, "tenant_id", None)
        if tenant_id is None:
            _closed("AUTHZ_FORBIDDEN", "tenant_unresolved")
        user = await get_current_user(request, db)
        await authorize_capability(user, int(tenant_id), binding.pair[0], binding.pair[1])

PUBLIC_ROUTES:
- Define in app/authz/routes.py.
- Use exact (METHOD, path) pairs.
- Document why each route is public.
- Include only routes that are genuinely public today.
- Do not invent additional public exceptions.
- Preserve required authentication and tenant isolation.

Investigate what binding.pair = None currently means:
- If deliberately public, classify it explicitly.
- If not yet classified, DENY.
- Report the findings.

## 2. UNBOUND HTTP METHODS

If GET /example has a capability binding but DELETE /example does not, DELETE must be denied.
Authorization must use exact HTTP method + route path.
Add a regression test proving this behavior.

## 3. UNRESOLVED TENANT

If the tenant cannot be resolved, deny the protected request.
No tenant fallback, inferred tenant, or bypass.
Add a regression test.

## 4. ROUTE COVERAGE GUARD

Create a test that walks every APIRoute in app.routes.
Every HTTP method/path must be either:
- Explicitly public, or
- Registered with a valid capability binding.

Fail the test and print every uncovered route.
Account for framework-generated methods and any existing intentional exceptions explicitly; do not silently skip routes.

## 5. OWNER_REQUIRED CAPABILITIES — REPORT ONLY

Investigate enforced_subjects_for.
It currently appears to grant owner_required capabilities to TENANT_MEMBER_ROLE.
For every affected capability, report:
- Capability name
- Current assigned subject/role
- Whether a plain member can perform it under today's live checks
- Whether the new enforcement would change that behavior

DO NOT modify these grants during this task.

## 6. DEMO VERIFICATION — ENFORCEMENT ON

After applying fixes, enable Casbin enforcement on demo using the existing approved configuration process.
Run real authenticated API tests.

READ-ONLY MEMBER:
- Bound write route -> 403
- Unbound protected route -> 403
- Unbound method on bound path -> 403
- Public login/health route -> expected successful response

ADMIN:
- Existing authorized Load actions work
- Existing authorized Fuel actions work

Also verify:
- Existing admin-only People/Payroll actions remain protected.
- Backend authorization is enforced, not merely hidden in UI.
- Tenant boundaries remain intact.
- All relevant RBAC/authz tests pass.
- Demo test-leak safeguard remains clean.
- No unauthorized tenant data changes occur.

Do not report success from unit tests alone.

## 7. LEGACY-CHECK REMOVAL

Only AFTER the fail-closed gate and end-to-end verification pass, proceed with the planned removal of:
- is_tenant_admin legacy checks
- fuel_rbac legacy checks

Remove them in the planned three bounded commits.
Before each removal:
- Identify the protected endpoints.
- Confirm their Casbin capability bindings.
- Confirm equivalent or stricter authorization.
- Add or update regression tests.

Do not weaken existing admin-only contracts.

## 8. GIT AND DEPLOYMENT

Authorized for this assigned task: git commit, git push, rebuild/restart demo after required fixes.
Use the SAME branch as commit 2cdd9bde (people-slice-1). Do not create another branch. Do not force-push. Do not merge into main. Do not touch unrelated modules.

## 9. FINAL REPORT — SHORT

Provide: branch and commit hashes; confirmation that the gate is fail-closed; meaning of binding.pair = None; complete owner_required capability findings; route coverage guard result; actual demo 403/allow test results; RBAC/authz regression results; confirmation that demo test-leak checks remained clean; whether legacy-check removal was completed or stopped, and why.

If any required check fails, STOP. Leave the legacy authorization protections in place.
Do not mark RBAC rows 19/20 DONE until verification proves the completed behavior.
