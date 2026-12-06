# Implement Load currency (2026-12-06)

Verbatim:

Implement the approved Load currency rule already documented in the MASTER files.

- Update the AI parser instructions and JSON contract to extract currency as CAD, USD or null.
- AI must read the currency from the RC, not assume it from the address or a dollar sign.
- Hydrate the currency dropdown next to the broker rate along with the other parsed fields.
- Admin can correct the currency before clicking Create Load.
- Customer rate remains manually editable but inherits the same currency.
- One currency field per Load, not separate currencies for the two rates.
- If AI cannot identify the currency, leave the dropdown empty. Do not block Load creation.
- Save the currency through draft, creation, editing and database persistence.
- No currency conversion in Loads. Conversion belongs to Payroll.

Work on main and verify through the actual Load Parser screen on Demo using real RCs.
