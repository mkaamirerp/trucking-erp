# TruckERP documentation map

**Full archived bug investigations:** [docs/bugs/README.md](./bugs/README.md) — preserved original AGY upload and expanded ChatGPT/DeepSeek findings; compact tracker in [DB integrity MASTER](./reports/db-integrity/MASTER.md).


**TruckERP constitutional documents:** [Six Golden Rules — detailed standard](./architecture/GOLDEN_RULES.md) (short binding rules in [GPTMASTER.md](../GPTMASTER.md)); [DB Integrity investigation and AGY register](./reports/db-integrity/MASTER.md). Every module MASTER must comply. Findings do not authorize fixes.



Module layout after classification move. Prefer each module folder; do not reintroduce competing Load/Trip authority files.

| Module | Path | Notes |
|---|---|---|
| Load / Trip | [`load_trip/`](./load_trip/) | Canonical: [`load_trip/MASTER.md`](./load_trip/MASTER.md) |
| Load Parser | [`load_parser/`](./load_parser/) | — |
| Driver licence / scanner (detection, barcode, OCR, benchmarks) | [`dl/`](./dl/) | Canonical: [`dl/MASTER.md`](./dl/MASTER.md); owner instructions: [`dl/OWNER_INSTRUCTIONS.md`](./dl/OWNER_INSTRUCTIONS.md); results page: `dl/lab/` |
| Fuel | [`fuel/`](./fuel/) | |
| Tolls | [`tolls/`](./tolls/) | Canonical: [`tolls/MASTER.md`](./tolls/MASTER.md) |
| People | [`people/MASTER.md`](./people/MASTER.md) | — |
| Application / Onboarding | [`application_onboarding/MASTER.md`](./application_onboarding/MASTER.md) | DL Parser is a component: [`dl/MASTER.md`](./dl/MASTER.md) |
| Assets / Fleet | [`assets_fleet/`](./assets_fleet/) | scaffold |
| Signup / Workspace Intake | [`signup/`](./signup/) | Canonical: [`signup/MASTER.md`](./signup/MASTER.md); owner identity reference |
| Login / Auth | [`auth/`](./auth/) | operations/ |
| Company Email (outgoing) | [Module overview](./email/MASTER.md) | [Configuration](./email/CONFIGURATION.md) · [Functions](./email/FUNCTIONS.md) · [TODO](./email/TODO.md) |
| Email Intake | [`email_intake/`](./email_intake/) | — |
| Payroll / Settlements | [`payroll_settlements/`](./payroll_settlements/) | settlements/ |
| Finance / Accounting | [`finance_accounting/MASTER.md`](./finance_accounting/MASTER.md) | |
| CA Certificate | [`ca_certificate/`](./ca_certificate/) | scaffold |
| Integrations | [`integrations/`](./integrations/) | vendors/ |
| Messaging | [`messaging/`](./messaging/) | — |
| Platform | [`platform/`](./platform/) | [Subscription and billing plan](./platform/MASTER.md#c1-subscription-and-billing-product-plan) · [Proposed pricing](./platform/MASTER.md#c2-launch-catalogue) |
| Shared Engineering | [`shared/engineering/`](./shared/engineering/) | [TLS certificate](./shared/engineering/TLS_CERTIFICATE.md) |
| Shared Product | [`shared/product/`](./shared/product/) | includes [`DOCUMENTATION_MASTER_INDEX.md`](./shared/product/DOCUMENTATION_MASTER_INDEX.md) |

**Fixtures still at:** [`fixtures/fuel/`](./fixtures/fuel/), [`fixtures/load_lab/`](./fixtures/load_lab/) (module-owned later).
