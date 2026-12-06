# Owner-Operator application extension: investigation and integration plan before implementation (2026-12-07)

Verbatim:

STOP — Investigation and integration plan before implementation.

Read the latest Golden Rules, People MASTER, Onboarding MASTER and all relevant Fleet/Assets, Safety, Payroll and Dispatch documentation.

Do not implement the Owner-Operator application extension in isolation.

Before writing any code, provide the following:

**1. Existing database inventory**

Identify every existing table, column, JSON field, model, schema and service relevant to:

- Corporation legal name, BN and HST.
- Truck year, make, model, VIN and mileage.
- Trailer year, make, model and VIN.
- Equipment ownership.
- Registration, annual inspection and emissions documents.
- Asset AI registration parsing.
- Person, payee and equipment relationships.

**2. Field mapping**

For every proposed application field, show:

- Existing application field or intake JSON key.
- Existing authoritative destination table and column.
- Existing service responsible for saving it.
- When it is transferred to that destination.
- How it is subsequently retrieved.

Identify any missing fields separately. Do not create them.

**3. Application-to-Assets integration**

Explain how authorized staff will retrieve the approved Owner-Operator's submitted equipment information when registering the truck or trailer from the existing Assets page.

The information must be available without unnecessary retyping.

Do not automatically create an asset during application submission or hiring approval.

Reuse the existing Fleet creation workflow, validation, ownership relationships and duplicate-VIN checks.

**4. Document integration**

Investigate how the existing registration parser and document storage can be reused for applicant uploads without creating duplicate document systems or exposing tenant-admin APIs to public applicants.

**5. Existing functionality**

Explain how the proposed changes affect People, Payees, Fleet, Safety, Dispatch, Payroll, Fuel and Tolls.

Do not change these modules independently.

**6. Prohibited changes**

- No new tables.
- No new database columns.
- No duplicate VIN, plate, corporation or equipment master fields.
- No separate application engine.
- No migration.
- No parallel equipment ownership system.
- No code changes until the integration plan is reviewed and approved.

Follow GR-1 Single Source of Truth and GR-2 Domain Ownership.

Report actual repository evidence, exact file paths, existing field names, missing functionality and the proposed integration approach.

INVESTIGATION ONLY. Wait for owner approval before implementation.
