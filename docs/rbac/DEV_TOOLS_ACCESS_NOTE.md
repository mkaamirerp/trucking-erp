# RBAC Note — Developer Tools: Default Deny, Admin/System Only

**Decision recorded:** 2026-11-19  
**Working branch:** `people-slice-1`  
**Scope:** Developer/diagnostic endpoints, including `/api/v1/tools/*` and `/api/v1/tools/db/*`  
**Status:** Owner access rule documented; **not an implementation or verification claim**.

## Owner access rule

1. **DENY by default to all users and roles.** Developer tools are not ordinary TruckERP business features and must not appear as grantable Fuel/People/Dispatch/etc. permissions in the People → Roles & access screen.
2. **Exceptions: explicitly authorized Admin and System only.** No ordinary employee, dispatcher, driver, contractor, read-only member, or other user gets developer-tool access through a normal business role or an inherited policy. An Admin label or System label alone is **not** an unconditional bypass: the server must verify the exact authorized principal and purpose.
3. **Environment restrictions take priority.** Developer-tool routers must remain unregistered in production and other disallowed environments. Admin/System authorization does **not** override this restriction. On an approved development/test environment, access still requires the explicit enable flag and all existing security controls.
4. **Independent backend enforcement.** Opening a page or possessing a tool-unlock cookie alone must not grant access to a person who is not an authorized Admin/System principal. Protect the API itself; default-deny every unknown tool operation. Authenticate and authorize any machine/system use explicitly.
5. **Audit and least privilege.** Record authorized diagnostic activity and reject unauthorized attempts. Treat tenant/database diagnostic reads as sensitive. Do not expand tool access or add new tool endpoints by default.
6. **Separate inventories.** Exclude developer tools from the **business RBAC capability-design list**, but **retain them in the full HTTP/security and route-coverage inventory**. Do not classify them as public or general self-service merely to make Casbin coverage tests pass.

## Current implementation — review required

- `app/main.py` conditionally registers `dev_tools_router` and `dev_tools_db_router` only when `settings.allows_tenant_resolution_shortcuts()` returns true.
- `app/core/config.py` requires an explicit allow flag **and** a safe-environment allowlist for those shortcuts.
- `app/tools/dev_tools_auth.py` currently uses a developer password plus a signed, time-limited unlock cookie and explicitly describes itself as having no RBAC. **That does not yet prove the Admin/System-only owner rule is enforced.**
- Review the fallback developer credential/secret behavior before using these routes in any shared or reachable test environment. Do not assume a tool cookie is equivalent to an authenticated Admin/System identity.

## Required verification before marking this rule implemented

- Confirm the routers are absent from demo/production deployments where developer tooling is not approved.
- In any explicitly approved development environment, verify an ordinary signed-in tenant member and an unauthenticated caller **cannot** access tool operations, even if they obtain a cookie.
- Verify only separately authenticated, explicitly authorized Admin/System principals can access permitted diagnostic functions; tenant isolation, environment restriction, and tool unlock still apply.
- Keep the Casbin/route classification default-deny for tool endpoints until approved and tested. Do not weaken the gate for convenience.

**Change boundary:** This note is documentation only. No authorization code, roles, deployments, environment settings, or existing legacy checks are changed or authorized for change by this note.
