# Fleet permit: AI read test on the sample (no code change) — branch people-slice-1
Commit: report only. You authorised giving the sample to the AI model; it was read once by this Claude session (no API key, no config, no third-party service); the temporary image was deleted afterwards. Values were shown to you in the terminal only, not stored here.
- Document type: Ontario IRP prorate permit, two halves (vehicle portion + plate portion) over a change-of-address notice, "COPY" watermark, scanned sideways.
- AI read (found): VIN, year, make, model, colour, fuel, axles, plate number, expiry date, registered gross weight, vehicle weight, permit number, vehicle owner, plate owner, addresses, validation-tag number. Only the VIN is verifiable here: it matches your true VIN and passes the check digit.
- Local OCR on the same scan: VIN found (after tuning), colour found, everything else not found.
- Not verified by me: correctness of every field except the VIN (you compare); the date format of expiry looked like YYMMDD and needs your confirmation.
- Findings for design: the two halves can name DIFFERENT owners (vehicle owner vs plate owner), make is an abbreviation (KW), fuel is a code (D), weights are kg, year is 2 digits: a mapping layer is needed either way.
Decisions: 1) Build the AI reader (Anthropic API key in SSM, provider data terms, cost ~cents per document) with VIN verified by check digit + NHTSA and a person confirming the rest? 2) Which owner goes on the truck: vehicle owner or plate owner?
