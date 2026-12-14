# Business email functions

[Module overview](MASTER.md) · [Configuration](CONFIGURATION.md) · [Open function work](TODO.md#business-functions)

Each row describes a business action and its sending department. Use the [routing rules](LOCKED_EMAIL_ROUTING_RULES.md) to resolve a mailbox at runtime. The module supplies the intended recipient, template data and authorized attachments to [the shared queue](../../app/services/email_send/department.py). A configured department does not establish that its business action exists.

## Connected actions

| Trigger | Department | Recipient and content | Source |
|---|---|---|---|
| Application invitation | HR | Applicant, onboarding link | [application_onboarding_admin.py](../../app/routers/application_onboarding_admin.py) |
| Licence capture request | HR | Applicant, licence upload link | [application_onboarding.py](../../app/routers/application_onboarding.py) |
| Application document request | HR | Applicant, requested documents | [application_onboarding.py](../../app/routers/application_onboarding.py) |
| People document request | HR | Selected person, requested documents | [people_directory.py](../../app/routers/people_directory.py) |
| Employment offer | HR | Candidate, agreement link | [offer.py](../../app/services/offer.py) |
| Compensation rate notice | HR | Affected person, rate notice | [person_compensation_setup.py](../../app/services/person_compensation_setup.py) |

The invitation has recorded external delivery through the master. This does not verify every HR action or prove delivery from a dedicated HR mailbox.

## Future module integrations

| Department | Candidate business actions | Evidence needed |
|---|---|---|
| Payroll | Settlement statements and payroll document requests | Approved settlement, correct payee and statement |
| Dispatch | Assignments, trip instructions and broker correspondence | Correct trip, authorized recipient and sender |
| Accounting | Invoices, POD packages, factoring and payment reminders | Correct billing documents and customer or factor |
| Management and General | Correspondence to be defined by the owning module | Approved triggers and recipients |

These entries describe scope for later work. A Dispatch mailto link opens a local mail client. The routing diagnostic is a system test. Neither proves a business send. Platform OTP, signup, returning-owner verification, password reset and platform invitations remain separate.

For each new action record its owner, trigger, permissions, recipient rule, template, attachments, duplicate prevention, delivery evidence and failure handling here. Keep the implementation checklist in the owning module and link to it from this register.
