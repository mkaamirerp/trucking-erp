# 2026-12-12 — Onboarding lock and post-hire compensation management (owner, verbatim)

# Owner Decision — Onboarding Lock and Post-Hire Compensation Management

Implement the following business rules when correcting finding #6.

## 1. New hire — Onboarding

- Compensation remains editable until the offer is sent.
- Once the offer is sent or accepted, contractual terms become read-only.
- If HR needs to change contractual terms before final approval, the existing offer must be withdrawn or revised, and a new offer must be sent for acceptance.
- Preserve all previous agreement versions and signatures.
- Final approval must apply the exact accepted contractual terms to the employment and compensation profiles.
- After final approval, the onboarding application and signed agreement become permanent historical records.

## 2. After hiring — People profile

Once the person is hired, all ongoing changes must take place through the existing People profile, not through the original onboarding application.

For example, if a driver receives a raise after three months, authorized HR personnel must be able to change the compensation through the driver's profile.

Do not permanently lock the person's compensation simply because the original hiring agreement is locked.

## 3. RBAC

All post-hire changes must be controlled by RBAC.

- Do not hardcode authority based on job titles.
- Enforce permissions in the backend, not only the frontend.
- Use the existing Casbin authorization architecture.
- Preserve per-person permission overrides.

## 4. Compensation history

When compensation changes after hiring:

- Preserve the previous compensation record.
- Create a new effective-dated compensation version.
- Record who changed it, when, why and the previous and new values.
- Obtain contractual acknowledgment or signature where required.
- Payroll must use the applicable compensation version for the work period.
- Never overwrite the original signed agreement or historical payroll records.

## 5. Domain ownership

- Onboarding creates the employment relationship.
- People owns the person's identity and provides the profile interface.
- HR owns employment and compensation terms.
- RBAC controls who can perform each action.
- Payroll executes approved compensation terms.

## 6. Implementation instructions

First investigate the existing People profile, compensation versioning, agreement models, Payroll rate resolution and RBAC capabilities.

Reuse existing functions, tables and services wherever possible. Do not create parallel systems or duplicate sources of truth.

Correct all alternative API routes that bypass the onboarding compensation lock.

Complete finding #6 without breaking existing approval modes or worker types.

If the post-hire compensation amendment workflow is not fully implemented, report the missing functionality separately before introducing a new architecture.

Update the existing domain MASTER documents with these owner-approved rules.

Test on Demo. No production deployment.
