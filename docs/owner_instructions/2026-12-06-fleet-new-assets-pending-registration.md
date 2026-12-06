# Fleet — New Assets pending registration (owner, 2026-12-06 Toronto)

Owner, verbatim:

> yes I like the idea here there is so much real estate we can have little box on the top New assets click on it and thn we go from theere to to add

> great save this

## Approved design checkpoint

Keep the existing Fleet page, layout, colours, Yards, search, status filter, Trucks/Trailers tabs, tables and Add buttons. Add a small clickable **New Assets** box in the available top space above Yards. Show the number of individual pending equipment units, not the number of applicants. Clicking expands a pending registration list grouped by approved Owner-Operator/application, showing submitted truck and trailer descriptions and separate **Register Truck** / **Register Trailer** actions. The count and list shown in the approved conversation mockup were illustrative, not the actual Demo count.

After final hiring approval (not application submission), submitted equipment becomes available to authorized Assets staff. Each action opens the existing Add Truck or Add Trailer form, prefills the appropriate submitted fields, makes uploaded documents available without requiring re-upload, and leaves staff to verify and complete registration, including company-assigned unit number, VIN and plate. Saving successfully resolves only that registered pending unit; the counter decreases. A truck-only application creates one pending item, truck-and-trailer two. An owner with other assets is not excluded. No automatic asset creation at submission or approval; no automatic operational assignment. No separate asset inventory.

## Integration guard — design approved, implementation not yet authorized

Follow existing Golden Rules, especially GR-1, GR-2, GR-3 and GR-5. Investigate how to derive pending items from existing approved application evidence and reliably link each completed registration to its source application equipment slot, including already registered Demo equipment, retries, duplicate prevention, and separate truck/trailer resolution. Do not infer completion solely from owner ID or matching year/make/model; preserve immutable submitted evidence. Reuse existing Fleet creation, authorization, tenant isolation, document attachment and ownership/VIN validation. Report any necessary shared-contract or schema changes before implementation; no new tables, columns, migrations or isolated queue storage authorized.

Current checkpoint: commit 9579f335 reported deployed to Demo. Add Truck prefill and both document attachment endpoints exist; trailer attachment is API-only, and a trailer prefill UI has not been demonstrated. New Assets box/queue is not built. OO acceptance remains PARTIAL. Separate known Fleet audit and trailer ownership history gaps and signature/Dispatch allocation boundary remain unchanged. The attached acceptance report also identifies licence promotion and hire date discrepancies requiring separate investigation; this design does not authorize their fix.

Testing when implementation is authorized: functional and integration checks from terminal against running Demo containers, real authenticated Demo users and normal APIs, actual database verification; no mock success or direct DB insertion. Owner performs visual acceptance.
