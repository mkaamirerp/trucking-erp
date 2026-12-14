# Company Email configuration

[Module overview](MASTER.md) · [Open configuration work](TODO.md#configuration) · [Business functions](FUNCTIONS.md)

## What the administrator controls

The optional master mailbox supplies the default sender. An administrator can assign one mailbox to several departments. Use the [locked rules](LOCKED_EMAIL_ROUTING_RULES.md) for the difference between a disabled account and a failed account. Keep provider credentials separate per tenant and mailbox. Test a replacement before switching away from a working account.

Enter the address first. Detect the hosting service, including custom domains. Offer Google or Microsoft authorization when configured. Keep automatic SMTP discovery, supported password alternatives and manual server settings for other compatible services. No provider allowlist is required for SMTP.

## Evidence as of 2026-12-14

| Capability | Evidence and limits |
|---|---|
| Automatic discovery | Owner used a custom-domain mailbox and Gmail on Demo. Coverage of every provider is unverified. |
| SMTP | Password mailboxes for HR/Payroll and Dispatch were reported healthy alongside the Google master. |
| Google authorization | Owner connected the master on Demo. A self-test succeeded. |
| External Gmail delivery | Owner confirmed receipt of a real onboarding invitation at a different mailbox, recorded in [5413ba2e](https://github.com/mkaamirerp/trucking-erp/commit/5413ba2e). |
| Department accounts | Separate SMTP assignments worked. A second independent Google authorization and editing it still need live checks. |
| Department routing test | [b61c07de](https://github.com/mkaamirerp/trucking-erp/commit/b61c07de) reported deployed. Browser acceptance and real routing-test receipt remain open. |
| Microsoft | Graph sending implemented with simulated provider tests. Demo credentials and live verification outstanding. |
| Company setup | [Setup](../../apps/web/src/pages/CompanySetupPage.tsx) embeds the [same panel](../../apps/web/src/pages/CompanyEmailSettingsPage.tsx). The [callback](../../app/services/email_send/oauth.py) returns to admin settings. End-to-end setup is unverified. |
| Legacy removal | On hold pending explicit acceptance and the [cleanup gates](TODO.md#legacy-cleanup). |

## What to verify before acceptance

Use Test on a mailbox to check that account. Use Test department routing to preview the sender, send a clearly marked test to an approved recipient and compare delivery history with the received From address. A changed preview requires confirmation. A provider accepting mail does not prove inbox receipt. Keep test limits separate from business mail.

Check Test, Edit, Disable and Delete with disposable fixtures. Confirm another mailbox keeps its own authorization and assignment. Verify success, cancellation and failure from both setup and settings. Record the observed environment, revision, action and outcome without secrets or recipient personal data.

See [provider setup](OAUTH_SENDING_SETUP.md) and [dated deployment evidence](../owner_instructions/INDEX.md). These checkpoints cover mailbox configuration only.
