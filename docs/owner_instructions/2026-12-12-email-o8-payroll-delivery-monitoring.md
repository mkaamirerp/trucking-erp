# Owner instruction 2026-12-12 — O-8 Mandatory Payroll Email Delivery Monitoring and Recovery

Saved verbatim before work started (CLAUDE.md rule). Documentation and planning only.

---

O-8 — Mandatory Payroll Email Delivery Monitoring and Recovery

Add this owner requirement to the Payroll MASTER, Email Architecture Complete document and Implementation Plan A–F.

The Payroll dashboard must display an actionable list of failed, uncertain and unsent required email communications.

Every unresolved item must remain visible across sessions and payroll periods until resolved by an authorized employee.

The employee must be able to open the original business document, review the delivery failure reason, retrieve the current recipient email from People and manually resend the original document without recalculating or reopening payroll.

Successful resend removes the item from the actionable list but preserves all historical sending records and attempts.

Uncertain outcomes must not trigger automatic resend.

Use the unified Email Service as the source of delivery status. Do not create a separate Payroll email tracking database or duplicate document storage.

Apply existing RBAC permissions.

This is a mandatory acceptance criterion, not an optional future enhancement.

Documentation and planning only. Include this in the currently authorized documentation commit.
