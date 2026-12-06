# Remove Contact dropdown; parse phone extension separately (2026-12-06)

Verbatim:

Remove the Contact dropdown from the Load screen. Keep Contact Name, Phone, Extension and Email editable and populated by the AI parser.

Also update the existing JSON contract to extract the phone extension separately.

Preserve the existing broker contact database and backend matching logic. This is a UI simplification and parser correction only.

## Follow-up, same day (verbatim)

Remove the Contact dropdown.

Update the existing AI JSON contract so that when a phone extension is identified, it populates the separate Extension field.

Example:
- Source: 800-580-3101 x51879
- Phone: 800-580-3101
- Extension: 51879

If the extension cannot be separated confidently, preserve the complete phone number as it does today. Never lose information or block Load creation.

Keep all contact fields editable and preserve the existing broker database and matching logic.
