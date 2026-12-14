# Owner instruction 2026-12-14 — corrected returning-owner screen (show UI first) and migration pin correction

Saved verbatim before work started (CLAUDE.md rule). Follows 2026-12-14-signup-email-validation-and-deploy.md.

---

The deployed recovery screen does not match my request.

Keep the automatic email validation that you built.

When an existing owner email is detected, display
immediately below the email field:

- Welcome back to TruckERP
- Registered company name from the database
- General account status
- Sign in button

Do not require an emailed verification link as the
normal sign-in path.

The Sign in button must take the customer directly
to the appropriate workspace authentication page.

After successful authentication, guide the owner
according to their actual account condition.

- Active: Dashboard.
- Incomplete: Resume setup.
- Suspended: Restricted recovery area.
- Closed: Reactivation process.
- Expired trial: Subscription selection when available.
- Payment issues: Billing resolution when available.

Do not expose suspension reasons, outstanding balances,
invoices or other private information before authentication.

Keep email recovery available as an optional alternative.

If multiple companies belong to the owner, support
appropriate workspace selection.

Show me the corrected UI before implementing it.

Separately, investigate and prepare the migration pin
correction from pc02_pay_charges to em03_email_foundation.
Verify the complete migration chain and new-company
provisioning before deployment. Do not alter existing
tenant databases.
