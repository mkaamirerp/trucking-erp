# Assets / Fleet

Purpose:
Truck, trailer, VIN, ownership, asset history, and fleet configuration.

Status:
Documentation organization scaffold only.

Current files:
Existing files have not yet been moved or reconciled.

**Locked owner rule (2026-11-18) — fleet classification and responsibility:** The four Fleet types are `company`, `owner_operator`, `leased`, `rental`. Operating expenses (Fuel, Tolls and other truck costs) for **company, leased and rental** units are **company expenses**, regardless of who legally owns or supplies the asset. For `owner_operator` equipment, the named owner-operator bears eligible truck operating costs even when another hired Person drives; **tolls are governed by the explicit Company/Owner-Operator payer choice captured at hiring (owner correction 2026-11-21)**. Company-paid tolls are not O/O deductions; owner-paid actual Toll-module charges are handled by Payroll. The hired driver's approved pay is separate and any agreed cost allocation is future Payroll work. Onboarding does not calculate or post payments. Preserve registered/plate owner, provider, driver, Fleet classification and historical effective dates as separate facts.

**Lease/rental payment obligations — target, NOT BUILT:** Fleet must provide the approved provider and contract/arrangement to Payroll/payment management for **scheduled company lease/rental payments**. Track the real agreement's payee, amount, frequency, term, due dates and payment history and pay on time without duplication. These company obligations are separate from Fuel/Tolls operating costs, driver wages and O/O deductions. The optional provider-contact accordion in root `TODO.md` does not itself establish a payment schedule. No code or migration is authorized. See [Payroll MASTER](../payroll_settlements/MASTER.md) and [Finance MASTER](../finance_accounting/MASTER.md).

Future structure:
This folder will contain the module MASTER, TODO, verification evidence, fixtures, or UI docs where appropriate.

## Owner-Operator applications and odometer unit (2026-12-07)
- **Odometer standard: kilometres.** `trucks.odometer_at_purchase` / `current_odometer` are unitless integers; the Fleet forms now label them "(km)". There is no unit column (none authorised), so km is a convention enforced by labels and by the application prefill conversion; existing values are not reinterpreted.
- **Prefill from applications:** `GET /trucks/application-equipment` lists equipment submitted by approved Owner-Operator applications; the Add Truck form can fill empty fields from it (mileage converted to km). It creates nothing; ownership and VIN checks (`fleet_rules`) run on the normal save.
- **Known gap:** trailers have no ownership history (trucks have `truck_ownership_history`). Out of scope by owner decision 2026-12-07; no table added.

## APPROVED separate Fleet task (scope approved 2026-12-07, not built): Fleet audit — GR-5
**Owner-approved scope** ([record](../owner_instructions/2026-12-07-owner-decisions-onboarding-hr-credentials-agreements.md), Part B item 7): audit truck and trailer creation, asset information updates, ownership changes, document uploads, replacements, attachments and removals, unit number changes, archiving and reactivation. Reuse `audit_events` and `write_audit_event` (no new audit table); record who, when, the asset and previous/new values; each critical audit row is written in the same transaction as the business change; keep ownership history and unit-number history. This is a Fleet task, never mixed into the agreement work. Gap description (recorded 2026-12-07):
Truck and trailer creation write **no** `audit_events` row (checked on Demo: Owner-Operator truck 14 and trailer 3 created through the API left no audit entry; People approval and compensation saves do). Affected endpoints: `POST /api/v1/trucks` (`trucks_service.create_truck`) and `POST /api/v1/trailers` (`trailers_service.create_trailer`); the update/archive and the new `documents/from-application` attach routes are in the same position (`app/services/trucks.py` and `app/services/trailers.py` import no audit code). The existing audit service is `app.services.audit_events.write_audit_event` (table `audit_events`, model `tenant_audit_event`). Not implemented in the Owner-Operator slice; waiting for the owner to approve the scope (which actions, which fields in the snapshot, and whether ownership changes join the existing `truck_ownership_history`).

## Approved design checkpoint — New Assets (2026-12-06 Toronto; not built)
See [owner instruction](../owner_instructions/2026-12-06-fleet-new-assets-pending-registration.md). Small clickable New Assets count above Yards on existing Fleet page; expand to show approved OO equipment pending registration, grouped by application with individual Register Truck/Trailer actions opening existing prefilled forms with submitted documents. Resolve only the successfully registered unit. Derive queue and completion from authoritative source evidence; investigate reliable application equipment slot-to-asset linkage before implementation. Do not exclude owners with other assets or infer completion from owner alone. No duplicate inventory, automatic assets/assignment, new schema or implementation authorized. Terminal-based functional Demo integration tests; owner visual acceptance.

## Truck and trailer page, status control, odometer/ELD rule (owner 2026-12-18)
- **Edit/view is a full page, not an inline row editor.** `/fleet/trucks/:id` and `/fleet/trailers/:id` (`FleetUnitPage`). The Fleet list's unit #, Edit and ▸ all open that page; no row expands. Tabs: Details | Assignment history | Change history (the audit trail of that unit). Save returns to `/fleet` with the tab, search and filter kept; unsaved changes are warned about on Cancel, "← Fleet", tab close, any other link and the browser Back button. The left panel shows SAVED values only. The old `fleet.openId` open-row state is removed.
- **Status changes only through `StatusButton`** (one control, used by the list and by the page pill; real statuses Active, Inactive, In Shop, Retired, Sold; a reason is required; every change is audited). The edit form never changes status.
- **Odometer: manual for now.** Future (NOT built, do not build the ELD link until asked): Current Odometer and Odometer Last Updated will come from the ELD feed once a truck is linked to an ELD. Odometer at Purchase always stays manual. Odometers are stored in kilometres.
- **Sold status and Fleet change history (2026-12-18):** `sold` is a fifth status for trucks and trailers. Truck and trailer add, edit and status change write `audit_events` rows (module `fleet`, entity `truck`/`trailer`); anyone signed in can read them for now, RBAC later. This does not change the GR-5 Fleet audit scope above (documents, attachments, archiving are still open).

## Final Fleet design, Add as a full page, Permits & Compliance (owner 2026-12-18)

- **Header bar** (edit pages) replaces the left summary panel: unit # · status pill (the list's `StatusButton`) · year make model · Plate · Ownership · expiry warnings on the right. It shows SAVED values, never live typing. Asset type is not in it.
- **Add** is the same page: `/fleet/trucks/new` and `/fleet/trailers/new` (the side drawer is gone). A "New truck/trailer" bar with "Upload registration" replaces the header bar, there are no tabs, and the button reads "Add Truck/Trailer". Required fields, duplicate check, registration read and application prefill are unchanged.
- **Columns** (truck): 1 = Basic Info, Powertrain & Specs, Status & Notes · 2 = Registration & Ownership, Odometer · 3 = Permits & Compliance, Lessor (leased/rental only), Insurance.
- **Permits & Compliance**: one row per document type with expiry date, a status chip and a clip. Starting truck types: Plate sticker, Annual safety (CVIP), Emissions, NY HUT decal, IFTA decal, IRP cab card. Trailers: Plate sticker and Annual safety (CVIP) only (the others belong to the power unit). All starting rows always show, even empty. "+ Add document" adds a custom type (picked or typed). Empty clip uploads; filled clip opens View/Download, Email to…, Replace. Dates are saved with the page's Save.
- **Storage**: table `fleet_permits` (tenant migration `fp01_fleet_permits`: type + expiry date per unit); files are `fleet_documents` rows with `doc_type = permit_<id>`, so the file routes are the same as Registration/Insurance. API: `GET/PUT /trucks|trailers/{id}/permits`. Changes are audited (`permit_updated`).
- **One expiry rule** (`lib/fleetExpiry.ts`): expired = red; within 30 days = amber ("expires in N days"); no date = grey "not set"; otherwise OK. Used by every Permits row, the Insurance expiry and the header (red, then amber, then grey; none = green "All documents current").
- Not built: deleting a custom permit document.
