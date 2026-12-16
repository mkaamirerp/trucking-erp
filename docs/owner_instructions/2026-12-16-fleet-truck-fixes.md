# Owner instruction 2026-12-16: fleet (trucks, yards, documents, status) (saved verbatim)

> first thing that i added a truck thru upload registration and it worked fine then I used add truck with same registration and it did not gove me error message that this VIN already exist or any comman way of knowing that this truck already exist I think only way is VIN number and cross refrence is truck name like kenworth or volco or... and plate this is the enforcer plate is THE enforcer pop box show breief info plate truck number and who it belongs to registered name on the registration do you still want to continue or cancel second add a yard it worked but I can see the yard or details or edit yard or delete yard one more thing in the truck list what is type and what is it used for one thta i added it has nothing we can use this for Slleper day cab box truck Van Pickup Truck flat Bed tanker if you check the docks we have discuused this what type of equipment out there we need a check mark for odometer Miles or Kilometer if you are doing in manual on this part Registration owners & purchaseoptional we need a upload optional button to upload a registration it different for adding a truck throug parser same goes for Insurrence too and once added we can still go to edit and do an upload when edit there is this part Registration & Ownership
> Registration
> View / download right here this area on the right side there is a big gap i mean enough real estate to show a small registration picture and click on it oen it and somehere nice download button and email to on an asset page where it shows a truck 001 there is a green status Active what we can do is click on it and change the status: Active  Incative retired In Shop beside Active we need a reason for status change so we can see it and audit it any question

## Items
1. Duplicate truck warning (VIN, checked against make and plate): pop-up with plate, truck number, registered name; continue or cancel.
2. Yards: see the yard and its details, edit, delete.
3. Truck "Type": explain; use it for sleeper, day cab, box truck, van, pickup, flatbed, tanker (check docs).
4. Manual entry: odometer unit choice, miles or kilometres.
5. "Registration, owners & purchase (optional)": optional registration upload (not the parser).
6. Same for insurance; upload also possible later from Edit.
7. Registration view: small picture of the registration, click to open, download button, email.
8. Asset page: click the status to change it (Active, Inactive, Retired, In Shop) with a reason; visible and audited.

## Status (2026-12-16): built, tested and deployed; owner check pending
1. DONE. Pop-up shows plate, unit number, registered name, vehicle, VIN; Cancel / Continue. The server still refuses the same VIN twice.
2. DONE. Details, Edit, Delete. Delete keeps history and is refused while trailers are parked there.
3. DONE. The list shows the truck's asset type; suggestions Sleeper, Day Cab, Box Truck, Straight Truck, Van, Pickup Truck, Flatbed, Tanker. Still free text, a label only. No equipment-type list was found in docs.
4. DONE. Kilometres or miles; stored in kilometres.
5. DONE. 6. DONE. 7. DONE (email needs the company mailbox set up; not sent for real).
8. DONE. Reason required, history shown, written to the audit log. The edit form no longer changes status. "Out of Service" is now labelled "Inactive".

Checks: fleet server tests (throwaway database) pass; 3 failures and the unit-history migration tests fail the same way without this change. Web: 760 passed, 4 failures in Dispatch nav, Fuel and load promote tests. Screens checked with mock data only.

## Follow-up (2026-12-16), saved verbatim
> ok here is the problem it is a new compnay slug zayan and when i setup the company I did use master email and i did get email connected and this si telling me email is not configurd No company mailbox is assigned to General communication. Assign one in Settings, Company email, Module Mapping. there is no module mapping when you setup a master single email i did info@zayanlogistics.com

Cause: "Email to…" used the old company-mailbox sender. Fix: it now queues through the unified email service (master email) with the file attached. NOT DEPLOYED: the email worker needs read-only access to stored files (compose change, awaiting owner approval).
