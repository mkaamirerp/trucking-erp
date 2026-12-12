# 2026-12-12 — Company email configuration (owner, verbatim)

**Owner instruction — Company email configuration**

We need two independent email configurations in TruckERP.

**1. System email — existing**

- Keep the existing AWS SES and SMTP configuration unchanged.
- Continue using the noreply sender for OTP, password resets and system security notifications.

**2. Company email — new**

Company business communications must originate from the company's email address, not the TruckERP system noreply address.

This includes compensation notifications, employment offers, application invitations and future payroll communications.

**3. Temporary Demo configuration**

- Check AWS SSM Parameter Store. I believe our IONOS API credentials are already stored there.
- Investigate whether the existing IONOS API credentials allow mailbox creation and management.
- If supported, create hr@truckerp.me for testing.
- If mailbox creation is not supported, report back and I will create it manually through IONOS.
- Store the mailbox credentials securely in SSM.
- Create a separate company SMTP configuration for Demo.
- Reuse the existing email delivery infrastructure where possible.
- Do not replace or modify the existing AWS SES configuration.
- Do not hardcode the company email address or credentials into the compensation service.
- Do not fall back to the OTP noreply sender if company email is not configured.

**4. Future tenant configuration**

Eventually, we will have Company Settings → Email Configuration, where each tenant can configure its own company email.

The future configuration should support:

- Sender name
- Sender email address
- SMTP server
- SMTP port
- SMTP username
- SMTP password
- Encryption method
- Send test email

Do not build this settings screen or introduce database tables right now. Document the requirement in the appropriate existing MASTER.

**5. Testing and deployment**

Once the Demo company email is configured, ask me to confirm the recipient address for the actual delivery test.

Verify the sender, recipient, email content and delivery.

After successful verification, rebuild and restart Demo and check container health.

Save this owner instruction in the repository and update the INDEX so it is not lost again.

No RBAC changes, no database migrations and no production deployment.


---

## Follow-up (owner, verbatim, same day)

Use info@zayanlogistics.com with the display name "Zayan Logistics".

Before proceeding:

1. Verify that COMPANY_SMTP_* settings under /truckerp/prod/shared/ cannot cause other tenants or production to send emails from Zayan Logistics.
2. Isolate this configuration to Demo.
3. Keep the existing AWS SES system email configuration unchanged.
4. Do not switch application invitations, driver-licence capture links or document requests yet. We will review those separately.
5. Never expose the mailbox password in logs, Git or documentation.

For now, complete compensation notifications and employment offer emails only.

We will configure the mailbox password securely and confirm the test recipient before sending any actual email.
