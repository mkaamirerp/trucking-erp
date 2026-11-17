# Rename 2 of 7 — DriverPersonExtensionAdminPanel → PersonWorkDetailsPanel (sheet #3)

- Branch `people-slice-1`; code commit `698dc6c76bd7b85bc023057a349abd08cda44aec` (report is a second commit).
- Changed: `apps/web/src/components/DriverPersonExtensionAdminPanel.tsx` → `PersonWorkDetailsPanel.tsx` (git mv; component and props type renamed) and its 2 importers: `pages/DriverOnboardingAdminDetailPage.tsx`, `pages/people-directory/PersonDetailView.tsx`. No logic change. The legacy table/model/router/API URL `driver-person-extensions` are untouched (retire is a separate project).
- Verified: zero remaining `DriverPersonExtensionAdminPanel` hits in repo code; `tsc --noEmit` error list identical to before (180 pre-existing errors, none new); vitest `DriverOnboardingAdminDetailPage.approve.test.tsx` 2/2 passed. No test covers PersonDetailView directly.
- Not run: web build/deploy (nothing deployed). No docs referenced the component name.
- Decision for owner: 1. OK to start rename 3 (`AdminRolesPage` → `AccessPoliciesPage`, visible text "Roles & Permissions" → "Access Policies", URL `/admin/roles` unchanged)?
