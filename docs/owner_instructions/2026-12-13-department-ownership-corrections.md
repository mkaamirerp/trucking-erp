# Owner instruction 2026-12-13 — Department ownership corrections; deployment to Demo approved after checks

Saved verbatim before work started (CLAUDE.md rule).

---

There are two separate decisions here: department ownership of emails and deployment approval. Claude is generally following our architecture, but I would correct a few things before deployment.
1. Department ownership
Onboarding is a business process within HR. It does not necessarily need its own email identity.
Function    Sending department
Employment application link    HR
Driver licence upload link    HR
Onboarding invitation    HR
Employment agreement    HR
Compensation rate notice    HR
Employee document request    HR
Driver settlement statement    Payroll
Payroll document request    Payroll
Trip instructions    Dispatch
Load assignment    Dispatch
Broker correspondence    Dispatch
Customer invoices    Accounting
General correspondence    Master
OTP, password reset and platform signup    TruckERP platform

I agree with removing Onboarding as a separate email routing department, provided we do not remove or modify the Onboarding module itself or destroy historical assignments.
2. Sender selection — strict rules
Claude's explanation of the fallback order is slightly contradictory. We need to make the distinction explicit.
Email requested by business function
Determine the department that owns the work

Does the department have an assigned mailbox?

Yes ↓Is that mailbox usable?
Yes → Send from departmental email

No → Block sending
Never silently fall back


No ↓Is the master email usable?
Yes → Send from master email

No → Block sending
Notify the user




The logged-in user's role must never determine the sender.
3. Tenant configuration
We must also ensure Claude does not hardcode info@ as the master email.

For example, these are three equally valid tenant configurations:
Department    Tenant A    Tenant B    Tenant C
Master    info@    dispatch@    office@
HR    Uses master    hr@    Uses master
Payroll    Uses master    payroll@    accounts@
Dispatch    Uses master    Uses master    Uses master
Accounting    Uses master    Uses master    accounts@

The email address is just an address. Its assignment determines its purpose.
4. Instructions to Claude
The department-based routing concept is approved, subject to the following corrections and verification.
1. HR owns all employment applications, onboarding invitations, licence upload links, employment documents and compensation correspondence.
2. Remove Onboarding as a separately selectable email routing department. Do not remove or modify the Onboarding business module. Inspect existing assignments before making this change. Preserve historical records and do not silently discard existing configurations.
3. Retain HR, Payroll, Dispatch, Accounting, Management and General as applicable business functions. Master Company Email is the default sender, not a department and not necessarily an info@ address.
4. Sender selection must be based exclusively on the business function, never the logged-in user's role or the naming of the email address.
5. An assigned departmental mailbox that is disabled, invalid or unavailable must block sending. Only a department without an explicit mailbox assignment may fall back to the master.
6. Run the complete disposable-database and application-level email checks again after the HR remapping. Syntax checks alone are insufficient.
7. Test tenant isolation, master-only configuration, multiple departmental accounts, shared departmental accounts, disabled accounts and missing email configuration.
8. Keep platform authentication and security emails completely separate from tenant business correspondence.
9. Record all existing email-producing functions and their department ownership in the email architecture documentation.
10. Do not build new Payroll or Dispatch email features yet. Those will be implemented when we work on their respective business modules.
11. Once all checks pass, deployment of the reviewed changes to Demo only is approved, with existing rollback safeguards. No production changes, database migrations or AWS configuration changes are authorized.
12. Report the deployed commit and verification results. I will personally test the complete workflow in the Demo browser.
