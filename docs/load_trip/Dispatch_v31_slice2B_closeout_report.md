# Dispatch v31 — Slice 2B closeout report

**Date:** 2026-11-03  
**Branch:** `Dispatch` (verified on this branch; not `gpt-review`)  
**Scope:** Frontend Trip Container v31 — Slices 1 + 2 + 2A + 2B (`apps/web/src/pages/trip-container/` only)  
**Diff:** [`Dispatch_v31_slice2_frontend.diff`](./Dispatch_v31_slice2_frontend.diff) (**7666** lines vs `main`)  
**Screenshots:** [`Dispatch_v31_slice2_screenshots/`](./Dispatch_v31_slice2_screenshots/)

No `tenant_demo` writes, no backend/API/schema changes, no commits, pushes, or deploys in this closeout.

---

## Automated regression

| Command | Result |
|---------|--------|
| `npm test -- --run src/pages/trip-container/ src/components/TopNav.dispatchNav.test.ts` | **49/49 pass** (12 files) |
| `npm run build` (`apps/web`) | **PASS** (bundle e.g. `index-CU7PLXh7.js`) |

---

## Route / flag verification

| Check | Result | Evidence |
|-------|--------|----------|
| `/trips/container` → **legacy** (demo nginx, no local JS override) | **PASS** | `09_closeout_legacy_demo_nginx.png` — “Select trip” strip, no `dispatch-v31-shell` |
| `/trips/container?dispatch_v31=1` → **v31** (local `dist` + demo API, read-only) | **PASS** | `10_closeout_v31_shell_live_api.png` |
| v31 survives **refresh** | **PASS** | `17_closeout_after_refresh.png` |
| v31 survives **back / forward** | **PASS** | `18_closeout_after_back_forward.png` |
| `?dispatch_v31=1` on **demo nginx only** (no deploy) | **Expected legacy** | `02_v31_query_demo_nginx_only.png` — v31 not in shipped static bundle |

**Note:** Legacy with **local `dist` override** hits a runtime error (`routeSummaryFromDetail is not defined` in `TripContainerLegacyView.tsx` ~879–880). Demo nginx legacy remains fine. This is a **legacy + new bundle gap** to fix before flipping default or shipping dist.

---

## Disposable-data browser scenarios (mock API + local bundle)

Playwright one-off harness: in-memory fixtures only (no DB writes). Auth via `tests/e2e/.auth/demo-user.json`; scoped mocks for `/loads`, `/trips`, `/drivers`, `/future-movement-plans`, `/terminals`.

| Scenario | Result | Evidence / notes |
|----------|--------|------------------|
| One load → **three** trips (2 open + 1 historical) | **PASS** (visual) | `11_closeout_load_three_trips.png` — V31-L701, T-801/T-802 open, T-803 historical |
| One trip → **two** loads | **PARTIAL** | Mock ops-card “Work trip” automation flaky; **unit tests** + `showMemberLoads` on focus panel cover membership |
| Operational trip **without** load | **PASS** (list) | T-950 on mock board in `11_*`; closeout panel click not fully automated |
| Assignment / Start / Cancel / Complete | **PARTIAL** | Policy + `TripContainerFocusedExecution` tests; mock focus clicks timed out in headless run (`12_closeout_focus_partial.png`) |
| Custody / stops / POD | **PARTIAL** | Shared `LoadStackBlock` / `TripCustodyPanel` / `LoadPodEvidencePanel`; full stack not captured in one mock screenshot |
| **Incomplete discovery** warning | **PASS** | `16_closeout_incomplete_discovery_warning.png` — `data-testid="dispatch-v31-trip-discovery-limit"` with page-2 search failure copy |

---

## Incomplete discovery (product behavior)

Warnings appear when:

- Paginated `listTrips` search stops early (failed page, safety cap, partial total).
- `getTrip` fails for a candidate id during membership validation.

Copy combines `LOAD_TRIP_DISCOVERY_LIMITATION` with specific reasons (`dispatchV31LoadTripRelations.ts`). UI: amber text on expanded load (`TripContainerV31Shell`).

**Residual gap:** Trips never matching search and not on load row pointers can still be missing even after full pagination (documented in limitation string).

---

## Remaining UI / verification gaps

1. **Legacy crash with new frontend bundle** — `routeSummaryLine` / `routeSummaryFromDetail` referenced in `TripContainerLegacyView.tsx` but not defined/imported after Slice 2 extraction (see `09_closeout_legacy_default.png` with local override).
2. **Deep link** `?dispatch_v31=1&trip_id=` on cold navigation — unreliable in automation; **Work trip** / in-session focus works when shell already mounted.
3. **Focused execution blank flash** — `TripContainerFocusedExecution` renders `null` until `detail ?? listItem` exists (Start requires `detail`).
4. **Demo host** — v31 requires rebuilt nginx `dist` or local asset override; not on live demo bundle.
5. **Placeholders (unchanged)** — Trailers at yards, comms preview, Driver Route merged timeline.
6. **Live demo data** — multi-trip / multi-load **browser** paths on real `tenant_demo` still data-limited; mock screenshots prove v31 layout + 2A/2B discovery UX.

---

## Dispatcher step count (happy path)

**Unchanged** vs pre–Slice 2B: expand load on v31 container (1 click) to discover memberships; **Work trip** to focus execution. Additional operator-visible step only when **incomplete discovery** warning is shown (informational).

---

## STOP

Slice 2B closeout complete for owner review: updated diff, tests/build green, browser evidence + gaps documented. No commit/push/deploy performed.
