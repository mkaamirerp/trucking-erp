# Extend existing application: company and OO equipment information (owner, 2026-12-06)

Owner, verbatim, in discussion order:

> ok Truck number No not at all on application because we assing a truck number not an OO choice

> Plate we get original Registration and register the truck Plate part and owner part if you check the trucking registration rules this must be changed when switching comoany Bill of sale Anual safety Inspection Emission certificate in Ontario In surence we provide it will be working on our Authorities

> Year make and model these we need but what is mandatory is year make model on both truck and trailer but on Truck we need milage these are mandatory rest we can skip not required we can have a Registration Upload which our asset AI can be used to parse registration if he choose to do so else only four I think four fieldsa re just fine we add a asset later from asset page

> optional inspection emission you forgot

> No application we do not change at all we are only adding more fields to a current application

> hello Person name is there DL parser picks it new section we add is company info Comanay name required BN numer HST number and then rest of the of we discussed

> yes lets go

## Approved interpretation of the final preview

- Preserve the existing applicant page, layout, steps, sequence, personal fields, DL parser, driving information, documents and shared application lifecycle. No replacement OO wizard or separate engine.
- New Driver invitations cover Company Driver and Driver Inc.; company information appears for Driver Inc. and OO, not Company Driver. Reuse existing corporation_legal_name, business_number and hst_number fields; legal company name required, BN and HST optional. Preserve original historic DRIVER/OO applications.
- OO only: truck year, make, model, current mileage (explicit KM/Miles) required. Ask whether supplying a trailer; if yes, trailer year, make, model required. No trailer data required for truck only. No applicant unit numbers, mandatory VIN/plate, or other mandatory equipment fields.
- Optional truck registration, annual safety inspection and emissions certificate; optional trailer registration and annual safety inspection. Registration upload may reuse existing Asset AI parser; manual entry always available, verify extracted values, no guessed values. Missing optional uploads do not prevent submission. Uploads must be attached securely to application, not live asset records.
- Full registration, bill of sale, applicable inspection/emissions, plate and owner details, company operating insurance/authority and company-assigned unit numbers handled later in Assets/Safety; no automatic asset creation or operational assignment during application.
- Controlled Demo invite and intake testing only until safe release is approved. No live invites to incomplete form. Review exact DRIVER-only gates and preserve applicable driver checks; no blanket bypass. Non-driving OO role handling, cross-track corrections, multi-unit UI, offer/signature, portal and full asset promotion remain outside this slice. No change to occupational roles, compensation rules, Fleet, Payroll, Dispatch or database schema without separate approval.
