# Company Email Settings — owner-approved UI reference

The owner approved the example in chat on December 12, 2026: “excelant save this in as is example in docs remeber you created from html file so claude can use it along with instruction”.

**Visual reference:** [company_email_settings_approved_mockup.html](company_email_settings_approved_mockup.html). Open it directly in a browser. It reproduces the approved screen's wording, hierarchy and three instructional examples as standalone HTML; the controls are illustrative, not live.

## Implementation instructions

- Use the reference as the design for the existing Company Email Settings page. Preserve its wording and hierarchy, with Master Company Email prominently at the top.
- Start with no connected accounts. One master email serves all departments without dedicated overrides. The master form accepts email address and password, automatically discovers provider settings, and offers Test Connection. For OAuth providers use their appropriate authorization flow. Keep manual technical settings under Advanced.
- Show clear actual test results; after successful authentication and test sending, offer Save & Activate. Failed tests do not replace a working configuration.
- Keep Departmental Emails optional. Display exactly the three illustrative examples in the HTML (Human Resources, Payroll, Dispatch), including their descriptions. These are examples, not actual mailbox records or seeded addresses.
- Add Departmental Email opens a form for an existing provider account: email, password or OAuth, department selection, Test Connection, result, Save & Activate. Allow one account to serve multiple departments, and additional accounts as supported by the existing department routing. Each department has one effective outgoing mailbox. Confirm replacement of an existing assignment.
- Once saved, show actual connected accounts and assigned departments with Edit, Retest, Change Department, Disable and Remove. Make the master clearly identifiable. Show effective routing without duplicating data entry.
- Retest changed credentials before replacing verified settings. Removal archives history; do not silently fall back when an explicitly assigned mailbox is disabled or fails. Confirm reassignment when removing an override.
- Connect existing email accounts; do not imply TruckERP creates provider mailboxes.
- Reuse the existing backend, registry and routing. No additional tables, no new email client, no incoming email changes, no production deployment or AWS changes under this UI instruction.
- The owner personally enters the real email credentials and clicks Test in Demo. Claude verifies backend/API/container health in the terminal. Do not proceed to HR, Payroll or Dispatch integrations until the owner confirms browser acceptance. Existing deployment approval boundaries remain unchanged.

The HTML is a documentation mockup, not production code; do not copy its illustrative alerts or disabled fields into the real UI. Use existing application components and accessibility conventions.
