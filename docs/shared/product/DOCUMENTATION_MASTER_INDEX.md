# TruckERP — documentation master index

**Purpose:** Single navigation map for current design/operator truth. Always open the linked document for full detail.

## Trust / precedence rule

**Load / Trip / TripLoad / Dispatch / Custody:** [`load_trip/MASTER.md`](../../load_trip/MASTER.md) is the canonical architecture **and** remediation/work-order document.

**Operator workflow (dispatch, load-first assignment, Create load → ready):** §0 of [`load_trip/MASTER.md`](../../load_trip/MASTER.md).

When any other document conflicts with the master on **non-workflow** architecture: **STOP and report**.

For other domains, prefer **current code + newer explicit locks/decisions**. Historical reports remain evidence but do not override current architecture.


---

## People directory vs occupational roles (all documents)

**Vocabulary lock:** [`PEOPLE_DIRECTORY_AND_ROLES.md`](./PEOPLE_DIRECTORY_AND_ROLES.md) — Person = directory; DRIVER / DISPATCHER / MECHANIC / HR = **`person_roles`**, not a second kind of person.

| **People / Directory MASTER** | [`people_driver/MASTER.md`](../../people_driver/MASTER.md) | People, roles, credentials, documents, approval handoff, legacy driver table removal. Draft for owner review. |

## Trip / Dispatch / Load–Trip architecture

| Title | Path | Status / purpose |
|---|---|---|
| **Load / Trip Master Architecture** | [`load_trip/MASTER.md`](../../load_trip/MASTER.md) | Load/Trip/Dispatch/custody architecture + work order; §0 = owner operator-workflow rules |

Former Decision 6–14, Phase3L, Trip Container 000/001, integrity tracker, trip-number rule, and related foundation/index MDs were consolidated into that master and removed.

---

## Document Parser / Load intake (parser domain — not a second Trip architecture)

| Title | Path | Description |
|---|---|---|
| **Load Parser MASTER** | [`load_parser/MASTER.md`](../../load_parser/MASTER.md) | Rate-con PDF → form: pipeline, gates, AI provider, contract, Load Lab, regression cases. |
| **Email Intake Filtering and Load Intake Safety** | [`email_intake/legacy_email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY.md`](../../email_intake/legacy_email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY.md) | Cross-provider intake filtering and safety. |
| Gmail automatic ingestion | [`email_intake/GMAIL_AUTOMATIC_INGESTION.md`](../../email_intake/GMAIL_AUTOMATIC_INGESTION.md) | Gmail Pub/Sub/watch definition of done. |

### Load Lab evidence / cleanup


---

## Payroll / Settlements

| Title | Path | Status / purpose |
|---|---|---|
| **Settlement rate (owner decision)** | [`payroll_settlements/SETTLEMENT_RATE_OWNER_DECISION_2026-10-24.md`](../../payroll_settlements/SETTLEMENT_RATE_OWNER_DECISION_2026-10-24.md) | Broker `loads.rate` vs settlement `customer_rate`; effective rate; O/O pay; finalize snapshots (Amir, 2026-10-24) |
| **Settlement rate — payroll/load chain report** | [`payroll_settlements/SETTLEMENT_RATE_PAYROLL_LOAD_CHAIN_REPORT_2026-10-24.md`](../../payroll_settlements/SETTLEMENT_RATE_PAYROLL_LOAD_CHAIN_REPORT_2026-10-24.md) | Read-only investigation: load → trip → pay run, current payroll behavior, snapshot options |
| Payroll / O/O fuel linkage | [`payroll_settlements/PAYROLL_OO_FUEL_SETTLEMENT_LINKAGE.md`](../../payroll_settlements/PAYROLL_OO_FUEL_SETTLEMENT_LINKAGE.md) | Fuel deduction timing vs settlement module |
| Module index | [`payroll_settlements/README.md`](../../payroll_settlements/README.md) | Navigation |

---

## Other domains

See module-specific docs (Fuel, Tolls, Onboarding, etc.). They must **not** redefine Load/Trip status or dispatch authority — defer to [`load_trip/MASTER.md`](../../load_trip/MASTER.md).
