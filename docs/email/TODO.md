# Company Email open work

[Module overview](MASTER.md) · [Project TODO](../../TODO.md) · [Configuration evidence](CONFIGURATION.md) · [Function register](FUNCTIONS.md)

Open work only. Preserve completed evidence in the relevant register. This list grants no implementation or deployment approval.

## Configuration

- [ ] Verify Microsoft Entra registration, Demo credentials, sign-in, self-test and external receipt through Graph. Follow the [setup guide](OAUTH_SENDING_SETUP.md).
- [ ] Connect a second Google department mailbox with approval. Check independent credentials, edit without reauthorization, revoke and reconnect without affecting unrelated accounts.
- [ ] Reconcile shared Google project usage with the [dedicated project instruction](../owner_instructions/2026-12-14-oauth-implementation-go.md). Verify test-mode expiry, reconnect behavior and production consent requirements before rollout.
- [ ] Check routing on Demo with an approved recipient. Cover dedicated senders, master fallback, disabled, failed, paused and missing sender states. Check changed previews, persistent failures, worker history and inbox receipt. No external tests without approval.
- [ ] Resolve the routing-test limit discrepancy. The [saved instruction](../owner_instructions/2026-12-14-test-department-routing-approved.md) and [code](../../app/services/email_send/routing_test.py) use 10/minute and 30/hour per company. The owner later agreed in chat to 10/minute and 100/hour. Reconcile before changing enforcement or tests. These caps apply only to routing tests.
- [ ] Confirm Onboarding selector intent. The [earlier correction](../owner_instructions/2026-12-13-department-ownership-corrections.md) removed it. The [final page spec](../owner_instructions/2026-12-13-company-email-settings-final-spec.md) kept it, matching the current frontend and backend lists. HR still sends hiring mail. Preserve existing assignments.
- [ ] Verify the [signup handoff](../signup/MASTER.md#company-email-handoff) before accepting setup.
- [ ] Record owner acceptance of the page separately from business integrations and legacy cleanup.

## Business functions

- [ ] Verify HR sends through an assigned account using real approved workflows. Record evidence per action in the [register](FUNCTIONS.md).
- [ ] Register required emails with HR, Payroll, Dispatch and Accounting (N-5). The documented inventory alone does not implement registration.
- [ ] Track Payroll statements, Dispatch instructions and Accounting invoices/POD delivery with their owning modules. Define Management and General triggers before implementation.

## Shared infrastructure

The [original plan](IMPLEMENTATION_PLAN_A-F.md) requires separate owner approval for outstanding consolidation work. Confirm physical-design approval for remaining changes. Prior deployment does not authorize more work.

- [ ] Check the existing Demo worker's reported failing Docker health check, actual queue processing, compose service, limits and replica count (N-8). Confirm what remains before provisioning anything.
- [ ] Copy-link action for the five link types (owner O-3); the agreement issuer returns no link today; no TD1 request flow exists yet; the invitation and document-request issuers also send the email in the same call.
- [ ] People `person_email_history` read function over `audit_events` (owner N-7: no new history table).
- [ ] Check backup retention, tenant offboarding and who can read People audit rows against the seven-year retention rule (owner N-7).
- [ ] Email Delivery — Action Required panel, Report Not Delivered action and acceptance tests E.11 / E.12 (owner O-8, N-6).

## Legacy cleanup

Blocked until explicit owner acceptance of the new page. The original 2026-12-13 inventory follows. Recheck dependencies and stored data before removal, especially shared SMTP transport and mailbox access. Preserve inbound OAuth. Obtain separate approval for destructive changes and any secret deletion.

- [ ] Tables (tenant DB; drop in a new migration after the data is checked): `tenant_company_mailboxes` (em01 `tenant_company_email_settings`, renamed by em02), `tenant_company_email_mappings`, `tenant_company_mailbox_access`.
- [ ] Routes: `app/routers/admin_company_email.py` (prefix `/api/v1/admin/company-email`: overview, mailboxes create/update/test/activate/disable, mappings, mailbox access grant/revoke, people lookup) and its `include_router` line in `app/main.py`.
- [ ] Services and model: `app/services/company_email_settings.py`, `app/services/tenant_email.py` (`send_tenant_email`), `app/utils/tenant_smtp.py`, `app/models/tenant_company_email.py` (and its entries in `app/models/__init__.py` and `app/db/table_ownership.py`).
- [ ] Old send entry point: `send_company_email` and `CompanyMailNotConfigured` in `app/utils/email.py`; their tests `tests/test_company_email.py` and `tests/test_company_email_api.py`.
- [ ] Frontend API for the old system in `apps/web/src/api.ts`: `getCompanyEmailOverview`, `createCompanyMailbox`, `updateCompanyMailbox`, `activateCompanyMailbox`, `disableCompanyMailbox`, `saveCompanyEmailMappings`, `getMailboxAccess`, `grantMailboxAccess`, `revokeMailboxAccess`, `getPersonMailboxAccess` and the people lookup, with their types.
- [ ] Migrations em01/em02 stay in history (never edit); a new revision drops the three tables above.
- [ ] Verify any retired COMPANY_SMTP_* parameters have no consumers before requesting separate cleanup authorization. Never delete active mailbox credentials.

## Future work

- [ ] Keep [inbound email](../email_intake/), RC intake and a mailbox client deferred until separately authorized. Outgoing configuration acceptance does not depend on these.
