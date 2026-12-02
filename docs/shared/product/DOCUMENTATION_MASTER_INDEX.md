# TruckERP — documentation master index

## Cross-module governing rules and active DB audit

- [GPTMASTER.md](../../../GPTMASTER.md) — **Six Golden Rules** (short, owner-approved constitutional rules).
- [Golden Rules detailed enforcement](../../architecture/GOLDEN_RULES.md) — one canonical definition of SSOT, domain ownership, authorization, workflow eligibility and immutable history; no module MASTER may override.
- [DB Integrity MASTER](../../reports/db-integrity/MASTER.md) — consolidated DB-01–DB-62 audit/investigation scopes and AGY P1-01–P1-12, **not implementation approval**.

---


> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../../architecture/GOLDEN_RULES.md).

**Purpose:** Single navigation map for current design/operator truth. Always open the linked document for full detail.

## Trust / precedence rule

**Load / Trip / TripLoad / Dispatch / Custody:** [`load_trip/MASTER.md`](../../load_trip/MASTER.md) is the canonical architecture **and** remediation/work-order document.

**Operator workflow (dispatch, load-first assignment, Create load → ready):** §0 of [`load_trip/MASTER.md`](../../load_trip/MASTER.md).

When any other document conflicts with the master on **non-workflow** architecture: **STOP and report**.

For other domains, prefer **current code + newer explicit locks/decisions**. Historical reports remain evidence but do not override current architecture.


---

## People directory vs occupational roles (all documents)

**Vocabulary lock:** [`../../people/MASTER.md`](../../people/MASTER.md) §1 — Person = directory; DRIVER / DISPATCHER / MECHANIC / HR = **`person_roles`**, not a second kind of person.

| **People / Directory MASTER** | [`people/MASTER.md`](../../people/MASTER.md) | People, roles, credentials, documents, approval handoff, legacy driver table removal. Draft for owner review. |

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
| **Email Intake MASTER** | [`email_intake/MASTER.md`](../../email_intake/MASTER.md) | Gmail / Microsoft / IMAP ingestion, routing, broker match, review queue, QR, outbound SES. |

---

## Payroll / Settlements

| Title | Path | Status / purpose |
|---|---|---|
| **Payroll / Settlements MASTER** | [`payroll_settlements/MASTER.md`](../../payroll_settlements/MASTER.md) | Owner money decisions, O/O fuel-charge settlement rules (design lock), pay setup, code today + stop-gate. |

---

## Other domains

See module-specific docs (Fuel, Tolls, Onboarding, etc.). They must **not** redefine Load/Trip status or dispatch authority — defer to [`load_trip/MASTER.md`](../../load_trip/MASTER.md).
