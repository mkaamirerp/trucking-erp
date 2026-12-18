# 2026-12-18 — Fleet: full-page Truck edit (plan first, no code) (owner, verbatim)

Attached: fleet-truck-page.html — an approved mockup of the Fleet screens.
Open it in a browser. It has two views: the Fleet list (as it is today) and a
new full-page Truck edit screen (click Edit or the unit # to open it).

DO NOT change any code yet. I want your plan first.

What the mockup changes:
1. Fleet list stays as it is today. Only change: Edit and the unit # open the
   truck as its own full page instead of expanding under the row.
2. Truck page: "← Fleet" back link, title, tabs (Details | Assignment history),
   Cancel/Save at the top right.
3. Left panel: unit #, status pill, year/make/model, plate + region,
   asset type, ownership, insurance expiry.
4. The status pill on the page changes the status. It must reuse the SAME
   status control/logic the list already uses (one logic, not two).
   The status line in Status & Notes is reworded to match.
5. Form sections in 3 columns that fit a laptop screen without scrolling
   (2 columns, then 1, on narrower screens):
   col 1 Basic Info (with Asset type moved in) + Powertrain & Specs
   col 2 Registration & Ownership + Odometer
   col 3 Insurance + Status & Notes
6. Field sizes and rows as in the mockup. VIN has a small copy icon.
7. Odometer: still manual. Future: Current Odometer + Last Updated will
   come from the ELD. Do NOT build the ELD link. Only record this rule.

Mockup-only, do NOT build: the "fits / scrolls" corner badge, the sample
dropdown options (fuel, transmission, statuses), the sample Assignment history
columns. Use the real options and data the app already has.

Your plan must answer:
a) Which files you will change.
b) What you changed in Fleet recently, and whether any of it conflicts
   with this mockup. List each conflict. Don't resolve it yourself.
c) How the full page gets its route/URL, and how Save/Cancel/back work.
d) How the page status pill reuses the list's status control.
e) Where the odometer/ELD rule and the status rule go in the existing
   Fleet MASTER doc. Do not create any new .md files.
f) Anything in the mockup that doesn't match the real data or fields.

Open questions. Give me your view, don't decide:
- The ▸ arrow on list rows used to open the inline edit. What should it do now?
- The list's Type column shows "—" for a truck whose asset type is Day Cab. Why?

Work however you like, but end with ONE short report answering a) to f)
and the two questions. No code changes, no commits in this step.

(The mockup HTML itself was pasted in chat; it is not saved here.)
