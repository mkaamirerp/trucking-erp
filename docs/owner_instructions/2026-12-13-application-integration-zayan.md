# Owner instruction 2026-12-13 — Application integration (email), first real tenant Zayan Logistics

Saved verbatim before work started (CLAUDE.md rule).

---

The backend validation results and corrections are accepted. Proceed with the application integration.

1. Mount the unified email router in app/main.py.
2. Implement the approved tenant-scoped AWS SSM SecureString credential store. Do not revert to the old platform credential mechanism.
3. Prepare the separate email worker container using the existing backend image and PostgreSQL database. Include resource limits, health monitoring, lease recovery and payload expiry cleanup.
4. Implement the simple Company Email settings interface and the shared Email Action Required component.
5. Resolve the em03 migration boundary validation issue without bypassing the existing guards.
6. Present the exact Demo migration, backup, rollback, IAM and container changes for approval before applying them.

Our first real tenant will be Zayan Logistics. Its existing IONOS mailboxes are:

- info@zayanlogistics.com
- dispatch@zayanlogistics.com
- hr@zayanlogistics.com
- payroll@zayanlogistics.com

These must be configured through the normal tenant interface. No hardcoding or special treatment.

Use IONOS for the first real provider test. AWS SES remains the platform email service. Do not mix platform and tenant credentials.

Do not change MX records, migrate mail hosting, fix Gmail Load Email Intake or build an email client during this implementation.

No production changes.

Continue implementation without expanding the architecture.
