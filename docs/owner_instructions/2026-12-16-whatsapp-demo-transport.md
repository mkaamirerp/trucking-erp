# Owner instruction 2026-12-16: WhatsApp Demo test integration (saved verbatim)

> Read docs/messaging/MASTER.md, particularly the new Demo WhatsApp transport work order.
>
> The Meta developer app is created, the test number is configured, and I successfully received a WhatsApp test message.
>
> Prepare the TruckERP integration for:
>
> - Secure Meta credential configuration.
> - Sending a WhatsApp test message from TruckERP.
> - Receiving replies through a verified webhook.
> - Message history and delivery status.
> - Tenant isolation and duplicate prevention.
>
> Use Demo for testing. Business registration and verification are pending. Do not publish the app or modify Dispatch, Payroll or other business workflows.
>
> Tell me what credentials and configuration you need, then proceed with the test integration under our existing approval rules.


## Follow-up 2026-12-16: deployment approval (saved verbatim)

> Approved to deploy to Demo only.
>
> Before deployment:
> 1. Confirm AWS credential storage is explicitly under /truckerp/demo/ and test its permissions before asking me to enter credentials.
> 2. Verify the public SSL certificate and certificate chain.
> 3. Back up the Demo database before applying the migration.
> 4. Confirm that access tokens, app secrets and webhook verification tokens cannot appear in application or nginx logs.
> 5. Check for a potential delivery-status race condition. The current code sends to Meta before committing the outgoing message record. An early webhook could arrive before that record exists and be discarded.
> Deploy, verify existing functionality and give me the exact page URL.
>
> Do not publish the Meta app, enable billing, modify other tenants or integrate any business workflows.
>
> Update MASTER, TODO and INDEX after the real send-and-receive test.
>
> The new page is defined at:
>
> https://demo.truckerp.me/admin/settings/whatsapp
>
> Let's get the communication working in both directions first. Then we can build the actual WhatsApp functions for Dispatch, drivers, document collection and other departments.
>
> I reviewed the committed code, but haven't independently run the tests or changed anything.


## Follow-up 2026-12-16: certificate chain approval (saved verbatim)

> Approved to correct the SSL certificate chain.
> - Check the existing fullchain.pem before reissuing.
> - Preserve automatic certificate renewal.
> - Back up the current configuration.
> - Validate the nginx configuration before performing a graceful reload.
> - Verify SSL externally for truckerp.me, Demo and Zayan.
> - Do not freeze, stop or restart the application for testing without permission.
> - Document the correction and rollback procedure.
