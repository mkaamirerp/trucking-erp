# Owner-Operator integration plan: accepted in principle, with conditions (2026-12-07)

Verbatim:

The integration report is reviewed. The proposed approach is accepted in principle, subject to the following:

1. Mileage: investigate how existing odometer values are stored, displayed and consumed across Fleet, Maintenance, ELD and other modules. Determine whether the existing values represent KM, Miles or an undefined unit. Recommend a consistent storage standard without reinterpreting existing data. Do not make changes yet.
2. Corporation information — approved: extend the existing corporation information transfer to Owner-Operator using the existing Payee fields. No duplicate fields or tables.
3. Trailer ownership — approved: reuse the existing `own_trailer` and `provides_own_trailer` workflow. Prefill the hiring terms from the application. Do not ask for the same information twice.
4. Application-to-Assets integration — approved: use the existing Assets creation screen with an option to retrieve and prefill equipment information from an approved Owner-Operator application. Not restricted to Owner-Operators with no existing assets (one may own multiple trucks and trailers). Reuse existing ownership validation, VIN validation and asset creation services. No automatic asset creation.
5. Equipment documents — approved: controlled document types in the existing document infrastructure: Registration, Annual safety inspection, Emissions certificate, Bill of sale. Keep applicant documents with the application until the corresponding asset is registered. Preserve original application evidence.
6. Asset AI — approved: reuse the existing registration parser through a securely scoped applicant-token endpoint. Preserve tenant isolation, upload validation and rate limits. Do not expose administrative Fleet APIs to applicants.
7. Golden Rules: all six apply. No isolated implementation, duplicate authoritative fields, new tables or unauthorized schema changes.

For now, return only the mileage investigation and recommendation, plus any remaining integration blockers. Do not start implementation until we resolve those. No additional full investigation report is required.
