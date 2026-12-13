# Locked Company Email Routing Rules

Owner decision, 2026-12-13. Current implementation scope; do not expand without explicit owner approval.

## Rules

1. One verified, active Master Company Email is sufficient for all tenant business correspondence. Master is a default sender, not a department; no address naming convention is special.
2. Departmental accounts are optional. A single mailbox may serve multiple departments, including Payroll and Accounting.
3. Each department has at most one explicit mailbox assignment and one effective sender in the current scope. Do not implement multiple sending accounts per department or function-specific overrides now.
4. Determine department from the business function, never the logged-in user's role or mailbox name.
5. A department account that is **disabled**: that department sends from the master email while it is disabled. A department account that **failed** (its last test failed): that department's mail is **on hold** and never switches to the master; a successful Test clears the hold. A department with no account uses the master. If the master is disabled or failed, or none is connected, nothing is sent: the action (offer, invite, record) still completes and the user sees a notice that company email is not set up for that department. (Owner rule 2026-12-13, company_email_settings.html.)
6. Tenant accounts and credentials are isolated; platform authentication, signup, password reset and security messages remain separate from tenant business mail.
7. Onboarding remains a business module but HR owns its outgoing correspondence. Preserve historical Onboarding routing records; do not silently discard legacy assignments.

## Department ownership

| Department | Responsibility |
|---|---|
| HR | Applications, onboarding invitations, licence upload links, employment agreements, compensation notices and employee document requests |
| Payroll | Driver settlements, pay statements, deductions and payroll correspondence |
| Dispatch | Load assignments, trip instructions and operational broker correspondence |
| Accounting | Customer invoices, POD submissions for billing, invoice/POD packages, factoring, payment correspondence and reminders |
| Management | Management correspondence |
| General | General business correspondence |

Dispatch may collect PODs; Accounting owns POD submission for billing. Small companies may assign the same mailbox to Accounting and Payroll; large companies may use separate mailboxes for these departments.

## Deferred to 2027 research

Multiple accounts within one department, function-specific sender overrides and advanced routing require further research and explicit approval. No new tables, routing expansion or implementation of these deferred features is authorized. Implement future Accounting, Payroll and Dispatch email-producing functions when their respective modules are addressed, using the existing queue and routing rules.

## Reported implementation checkpoint

Claude reported commit `04d12c9b` deployed to Demo only on 2026-12-13. Reported results: department checks 27/27, send-cycle checks 79/79, schema harness 251/251, frontend tests 9/9. Fresh disposable database, real worker and local SMTP sink reported. No migration, AWS or production changes reported. Demo historical data reportedly unchanged. These claims are agent-reported, not independently verified by this document.

Outstanding acceptance work: four edited test files not executed; real HR browser workflows (offer, application link) not exercised; module-level Email needing action panels not yet implemented. Accounting invoice/POD, Payroll settlement and Dispatch sending functions are future module work, not completed features. Do not treat deployment as owner acceptance. Owner personally verifies Demo.
