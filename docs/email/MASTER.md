# Company Email

Outgoing mail from a company's own mailboxes. Review baseline [e6e0039c](https://github.com/mkaamirerp/trucking-erp/commit/e6e0039c), 2026-12-14. Demo results below are recorded observations. This documentation review did not run a new live test.

| Question | Start here |
|---|---|
| Can a company connect, manage and test its mailboxes? | [Configuration and acceptance](CONFIGURATION.md) |
| Which business action sends which message? | [Business function register](FUNCTIONS.md) |
| Which sender should be used, including holds and fallback? | [Locked routing rules](LOCKED_EMAIL_ROUTING_RULES.md) |
| How are provider credentials and callbacks configured? | [OAuth setup](OAUTH_SENDING_SETUP.md) |
| What remains open? | [Module checklist](TODO.md) · [Project index](../../TODO.md) |

## Responsibilities

A company can accept mailbox configuration independently of future Payroll, Dispatch or Accounting features. The business module owns its trigger, authorization, recipients and content. The central service resolves the sender, queues the message, records outcomes and handles delivery. A mailbox test proves connectivity. A routing test exercises sender selection and the worker. Only the business workflow proves the business integration.

Apply the [Golden Rules](../architecture/GOLDEN_RULES.md). Enforce tenant boundaries and permissions on the server. Keep credentials out of business records and documentation. Preserve historical sends when assignments change. HR owns hiring correspondence for people across roles.

[Signup](../signup/MASTER.md) owns account identity, verification and workspace recovery. Platform messages use the platform sender. The optional company setup step reuses outgoing mailbox configuration. Authorizing a sender grants no TruckERP login or inbox access. [Incoming mail](../email_intake/) is separate.

## Evidence and earlier designs

Use the [instruction index](../owner_instructions/INDEX.md) for dated decisions and reported deployments. A deployment alone does not establish owner acceptance. Update the relevant register when evidence changes and remove completed tasks from the module checklist. Keep the root list as links.

- [Design record and decision history](TruckERP_Email_Architecture_Complete.md) and [approved visual reference](company_email_settings.html)
- [Original phased plan](IMPLEMENTATION_PLAN_A-F.md), [physical design](physical_design_v3.sql), [technical responses](TECHNICAL_RESPONSE_TR01-TR10.md) and [reference comparison](REFERENCE_PROJECT_ARCHITECTURE_COMPARISON.md)
- [Validation results](validation/RESULTS_2026-12-13.md) and [review concerns](validation/REVIEW_CONCERNS_2026-12-13.md)

These preserve earlier proposals, tests and approval boundaries. Read dated statements about pending work in their original context. No cleanup, migration, deployment or change to provider access is authorized by this index.
