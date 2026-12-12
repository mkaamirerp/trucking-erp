# Owner instruction 2026-12-12 — Dispatcher application: no legacy may stay behind after the role config

Saved verbatim before work started (CLAUDE.md rule). Follows 2026-12-12-dispatcher-application-role-config.md.

---

back to dispatch application here is

No legacy may stay behind after the role config. After switching everything to APPLICATION_ROLE_FIELDS:
1. Inventory (read-only first) and report every leftover of the old role logic:
   - DRIVING_APPLICATION_TYPES and any other hard-coded role lists or "if driver / minimal form" checks
     (backend routers, services, approve_check, schemas, frontend pages);
   - the frontend fallback in OnboardingApplicantPage.tsx (isOO || application_type === "DRIVER");
   - any "minimal form" code path, schema, field, endpoint or route that only the old behaviour used;
   - tests that assert the old behaviour;
   - doc text (Onboarding MASTER, TODO) that still describes the old "minimal form".
2. Remove them, or point them at APPLICATION_ROLE_FIELDS where a check is still needed. No unused
   endpoint, route, schema, constant or doc line may remain.
3. Report: each item, file, removed or switched. DRIVER and OWNER_OPERATOR must behave exactly as before,
   checked in the browser on Demo.
