# Dispatch v31 — Slice 2 verification report

**Date:** 2026-11-03  
**Branch:** `Dispatch` (worktree, not deployed to demo nginx)  
**Diff for review:** [`Dispatch_v31_slice2_frontend.diff`](./Dispatch_v31_slice2_frontend.diff) (7096 lines)  
**Screenshots:** [`Dispatch_v31_slice2_screenshots/`](./Dispatch_v31_slice2_screenshots/)

## Environment notes

- **Demo nginx bundle** (`index-DT4yKc-r.js`) contains **no** `dispatch-v31` strings — Slice 2 is **not** on the live demo static host without an approved nginx rebuild.
- **v31 UI browser proof** used **read-only** demo API + **local `apps/web/dist`** JS/CSS override via Playwright (no `tenant_demo` writes).
- **Vitest:** 38/38 pass under `apps/web/src/pages/trip-container/` + `TopNav.dispatchNav.test.ts`.

## Scenario results

| # | Scenario | Result | Evidence |
|---|----------|--------|----------|
| 1 | Frontend diff: legacy handlers preserved (not deleted) | **PASS** | Removed code moved to `TripContainerLegacyView.tsx` + shared modules; legacy still has `ConfirmEquipmentAction`, `TripCustodyPanel`, start/cancel confirms, `LoadStackBlock`, trip chips |
| 1b | Frontend diff: unintended loss of legacy-only surfaces | **PASS** | Trip chip picker, merged stops timeline, driver route view, comms placeholder remain in legacy |
| 2 | Each Trip action uses selected `trip_id` in v31 focus panel | **PASS** (code) | `TripContainerFocusedExecution` binds `tripId` prop to `cancelTrip`, `postTripExecutionSignal`, `SlimAssignmentPanel`, `LoadStackBlock`, etc. |
| 2b | Multi-trip **Load** — distinct triplines → distinct focus | **PARTIAL / FAIL (data + model)** | UI lists at most **`active_trip_id` + `open_planned_trip_id`** (`tripIdsOnLoad`); no demo rows with 2+ triplines; read-only DB had **no** load on multiple open `trip_loads` |
| 2c | Multi-trip Load browser click A vs B | **NOT TESTED** | No load with ≥2 triplines in current demo fetch |
| 3 | Multi-load Trip — all member loads in focus panel | **PASS** (code) | `activeMembers` = `member_loads` filtered by `isOpenTripMembership`; `LoadStackBlock` per member |
| 3b | Stops, POD, custody on expanded member | **PASS** (code) | Shared `LoadStackBlock` → `StopExecutionActions`, `LoadPodEvidencePanel`, `TripCustodyPanel` on trip |
| 3c | Multi-load Trip browser | **NOT TESTED** | Read-only DB: **zero** trips with >1 open `trip_load` |
| 4 | Assignment refresh after save | **PASS** (code) | `SlimAssignmentPanel` calls `onRefreshTripDetail` + `onRefreshList` |
| 4b | Start/cancel eligibility | **PASS** | `tripContainerOpsPolicy` + unit tests; focused execution disables start unless `assigned` |
| 4c | Equipment confirm separate from assignment | **PASS** (code + screenshot) | `ConfirmEquipmentAction` rendered in own strip; `SlimAssignmentPanel` behind Reassign toggle |
| 4d | Deep link `?dispatch_v31=1&trip_id=` | **PASS** (code + unit tests) | `parseDispatchV31FocusTripId` / `mergeDispatchV31Search`; refresh/back/forward **PASS** in browser override run |
| 5 | Legacy default without flag | **PASS** | `TripContainerPage` → legacy; demo nginx shows “Select trip” chip strip, no `dispatch-v31-shell` |
| 5b | Legacy handlers functional | **PASS** (static) | Legacy execution block unchanged structurally; shared panels extracted to `tripContainerLoadPanels.tsx` |
| 5b | Legacy browser smoke | **PASS** | Screenshot `01_legacy_default_demo_nginx.png` |
| 6 | Automated frontend unit tests | **PASS** | 38/38 |
| 6b | Playwright E2E spec in repo for v31 | **NOT TESTED** | No committed v31 E2E; one-off headless script used for verification |
| 7 | Browser refresh | **PASS** | `07_v31_after_refresh.png` — v31 shell persists |
| 7b | Browser back / forward | **PASS** | `08_v31_after_back_forward.png` |
| 8 | v31 on demo nginx without deploy | **FAIL (expected)** | `?dispatch_v31=1` on nginx-only bundle still shows **legacy** (`02_v31_query_demo_nginx_only.png`) |

## Code review findings (Slice 2)

1. **`tripIdsOnLoad`** exposes at most two trip IDs from load list fields. Loads with more than two open trip associations (or trips not mirrored on those fields) **will not** show extra triplines — execution may still be reachable via operational list or deep link if trip id is known.
2. **Focused panel placement** sits **above** load cards (not inside expanded load body). Trip id in URL is authoritative for execution; tripline highlight uses same id.
3. **No backend / RBAC / custody logic changes** in diff scope.

## Screenshots (v31 via local bundle override)

| File | Description |
|------|-------------|
| `03_v31_shell_local_bundle_override.png` | Three-column v31 shell |
| `04_v31_expanded_load.png` | Expanded load (0 trips on sample) |
| `05_v31_focused_trip_execution.png` | Focused operational trip execution strip |
| `06_v31_operational_trip_focus.png` | Operational trip card expanded |
| `07_v31_after_refresh.png` / `08_v31_after_back_forward.png` | Navigation |

## Code changes during verification

- **None** to production source (temporary Playwright script only; no commit).
- Removed draft `tests/e2e/dispatch_v31_slice2_verify.spec.ts` after run to avoid leaving unrequested test file.

## Overall Slice 2 verification

**Conditional PASS for implementation quality** on code + unit tests + overridden browser runs.  
**FAIL for production demo host** until nginx is rebuilt with Slice 2 dist (deploy explicitly out of scope).  
**NOT TESTED** for multi-trip-load and multi-load-trip **browser** paths due to demo data gaps.
