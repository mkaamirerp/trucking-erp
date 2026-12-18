# 2026-12-18 — Fleet: approved final design, Add as full page, Permits & Compliance (owner, verbatim)

Attached: fleet-truck-page-final.html — the APPROVED Fleet design. Build it on
top of your last commit (c5987959).

HOW TO READ IT
- It is a DESIGN: layout, placement, spacing, look.
- It is NOT the data spec. All fields, options, validation, show/hide rules,
  status logic, document upload, "Upload registration" and audit logic stay
  exactly as they are in the code today. If the design is missing something
  the code has, KEEP IT and tell me where you placed it. If the design shows
  an option or value the code doesn't have, ignore it.
- Design-only, do NOT build: the "fits/scrolls" badge, sample dates, sample
  dropdown options, sample statuses.

WHAT CHANGED SINCE YOUR LAST BUILD. This is the full list; nothing else is new.

Layout only (no new data):
1. Remove the left summary panel. In its place is a full-width header bar
   under the page title:
   unit # · status pill (StatusButton) · year make model ·
   Plate "PB54089, ON" · Ownership · expiry warnings on the right.
   Asset type is NOT in the header. Trailers: the same bar with their own values.
2. Status & Notes moves to column 1, under Powertrain & Specs.
3. Column 3 order: Permits & Compliance, then Lessor (leased/rental only,
   existing rules), then Insurance.
4. Add Truck becomes the SAME full page (route /fleet/trucks/new), not the
   side drawer:
   - same layout and sections as edit, fields empty, required fields and the
     Ownership "Select…" start state as today
   - in place of the header bar: a "New truck" bar with the existing
     "Upload registration" button (same logic)
   - no tabs; the top-right button reads "Add Truck"
   - remove the drawer completely, so there is one form, not two
   - trailers: the same approach (/fleet/trailers/new)

New data and features:
A. Permits & Compliance card. NEW per-unit list of documents:
   document type, expiry date, file (Download / Email to… / Replace, same as
   the other document files). Starting types for trucks: Plate sticker,
   Annual safety (CVIP), Emissions, NY HUT decal, IFTA decal, IRP cab card.
   "+ Add document" adds another type. Add the storage and migration. For
   trailers, include only the types that apply, and list your choice in the
   report.
B. Expiry warning rule, ONE function used everywhere:
   expired = red "expired" · within 30 days = amber "expires in N days" ·
   no date = grey "not set" · otherwise OK.
   It applies to every Permits row AND the existing Insurance expiry.
   The header shows all non-OK items, red first, then amber, then grey.
   If none: green "All documents current". Each Permits row shows its own chip.

DOCS: append the Permits card and the expiry rule to
docs/assets_fleet/README.md. No new .md files.

TESTS AND CHECK
Run the FULL frontend test suite, not only Fleet. Then check end to end in a
real browser:
- Add Truck from the list → full page → fill required → Add Truck → the new
  truck shows in the list. The same for a trailer.
- "Upload registration" on the new page still fills the fields.
- Add a Permits document with a date in the past, one within 30 days, one
  with no date → the right chips, and the header shows them in the right order.
- An Insurance expiry in the past shows in the header.
- The old Add drawer is gone.
- Measure the Details tab at 1900×700 for a company truck, an owner-operator
  truck, a leased truck and a trailer, and report how many px each scrolls.
Use test data you clean up afterwards where you can, and tell me anything
left behind on Demo.

FINISH
You are authorized to run git commit and git push. Commit everything for this
task and push to main (no other branch). Then give me ONE short report: the
commit hash, what you built, the Permits table, the trailer types you chose,
the px-scroll numbers, the end-to-end results, and anything left on Demo.

(The mockup HTML was pasted in chat; it is not saved here.)
