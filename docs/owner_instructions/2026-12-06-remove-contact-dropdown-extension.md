# Remove Contact dropdown; parse phone extension separately (2026-12-06)

Verbatim:

Remove the Contact dropdown from the Load screen. Keep Contact Name, Phone, Extension and Email editable and populated by the AI parser.

Also update the existing JSON contract to extract the phone extension separately.

Preserve the existing broker contact database and backend matching logic. This is a UI simplification and parser correction only.
