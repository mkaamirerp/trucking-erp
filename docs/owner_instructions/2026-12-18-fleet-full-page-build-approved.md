# 2026-12-18 — Fleet: full-page Truck/Trailer edit, plan approved, build it (owner, verbatim)

Your plan is approved, with these decisions and corrections. Build it.
The mockup is the layout spec. Where it differs from the real app's
data, fields or controls, the REAL APP WINS.

DECISIONS
1. Tabs on the truck page: Details | Assignment history | Change history.
   Change history = the audit history panel you built today.
2. Save writes the changes and returns to /fleet, with tab, search and
   filter remembered.
3. Unsaved-changes warning: if the form has unsaved changes, warn on Cancel,
   on "← Fleet", and on leaving the page any other way.
4. The ▸ arrow on list rows opens the same full page as Edit. No row expands.
5. Rules go in docs/assets_fleet/README.md (append). No new .md files.
6. Trailers: same full-page design at /fleet/trailers/:id, the same layout
   approach, with the trailer's existing fields. List Edit, unit # and ▸
   open it. Where something doesn't fit the truck layout, make a sensible
   choice and list it in your report.

CORRECTIONS TO THE MOCKUP
a) Status: the page pill IS the existing StatusButton (real statuses, reason
   box, history, changeFleetStatus). After a change, refresh the left panel.
   Status line text in Status & Notes:
   "Change the status from the status pill at the top left."
b) Ownership: the real 4 types. The owner picker and the Lessor section keep
   their existing show/hide rules. Place the owner picker in Basic Info
   directly under the Ownership type row. Place the Lessor section at the top
   of column 3, above Insurance.
c) Asset type: editable, with suggestions and its placeholder as today.
d) Plate Region: keep the real control.
e) Left panel shows SAVED values, not live typing. Insurance expiry comes
   from the saved Expiry; show "Not set" when empty.
f) Replace fleet.openId with the route. Remove the old open-row logic
   completely so there are no two logics.

FROM THE MOCKUP, BUILD AS SHOWN
3-column layout (2, then 1, on narrow screens), section placement, field
sizes per row, left summary panel, "← Fleet" + Cancel/Save at the top right,
VIN copy icon (shows a tick after copying), the ELD hint line under Odometer.
Do NOT build: the "fits/scrolls" badge or the sample dropdown options.

DOCS: append to docs/assets_fleet/README.md
- Truck and trailer edit/view is a full page (/fleet/trucks/:id,
  /fleet/trailers/:id), not an inline row editor.
- Status changes only through StatusButton (one control, list and page).
- Odometer: manual for now. Future: Current Odometer + Last Updated will come
  from the ELD. Odometer at Purchase stays manual. Don't build the ELD link
  until asked.
Leave GR-5 audit scope alone. Not part of this task.

TESTS AND CHECK
Update the four FleetPage tests and add the page tests. Passing tests are not
enough. Run the real app and check end to end:
- list → Edit → change a field → Save → back on the list, change shows,
  tab/search/filter kept
- ▸ and unit # open the same page; unknown id shows "Truck not found"
- status change with reason from the page → left panel and list both update
- unsaved-changes warning on Cancel / ← Fleet
- owner-operator shows the owner picker; leased/rental shows Lessor
- the same flow for a trailer
- at a browser window about 1900×700 the truck Details tab fits without
  scrolling; tell me if it doesn't

FINISH
You are authorized to run git commit and git push. Commit everything for this
task and push to main (no other branch). Then give me ONE short report:
the commit hash, what you built, the trailer choices you made, anything that
didn't fit, and the end-to-end results.
