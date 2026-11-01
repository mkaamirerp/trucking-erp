# OME Governance & Alignment Lock

**Status:** ACTIVE-DESIGN — governance lock (does not change Load/Trip architecture)  
**Last reviewed:** 2026-11-01 (Phase 2 closeout)  
**Owner area:** Operational Movement Engine (OME) / shared operational tracking  
**Doc kind:** Decision record + agent governance  
**Implementation state:** Phase 2 design **closed**; OME contract code **not started**  
**Supersedes:** none  
**Superseded by:** none  
**Master index:** [`docs/shared/product/DOCUMENTATION_MASTER_INDEX.md`](../shared/product/DOCUMENTATION_MASTER_INDEX.md)

---

## Authority stack (do not invert)

1. **`AGENTS.md`** — charter, STOP/REPORT/WAIT, module boundaries, test/release gates.  
2. **`docs/load_trip/MASTER.md`** — canonical Load / Trip / TripLoad / Dispatch / custody **architecture** and remediation work order. **OME governance does not supersede MASTER.**  
3. **`.cursor/rules/owner-product-rules.mdc`** — operator **workflow** only; wins over MASTER on workflow conflicts (not on schema, custody contracts, tenant isolation, or financial immutability).  
4. **This lock + [`OME_FOUNDATION_REFERENCE.md`](./OME_FOUNDATION_REFERENCE.md)** — approved OME **foundation choice**, phase gates, and findings from OME-01 / Phase 2. **Alignment and process only** — not a second architecture authority.

If OME instructions conflict with MASTER on **non-workflow** architecture: **STOP and report** (same as `load-trip-master-architecture.mdc`). Do not implement OME by silently changing Trip, custody, or EQ contracts.

---

## Mandatory STOP — documents and contradictions

**If a required document is missing, inaccessible, or contradictory, STOP and report. Never silently recreate, summarize, substitute, or bypass it.**

Required for OME work:

- `AGENTS.md`
- `docs/load_trip/MASTER.md`
- `docs/load_trip/OME_GOVERNANCE_ALIGNMENT_LOCK.md` (this file)
- `docs/load_trip/OME_FOUNDATION_REFERENCE.md` (complete findings ledger, **including all 26 scenarios in §3**)

An instruction to install or extend governance **does not** override this STOP. If `OME_FOUNDATION_REFERENCE.md` is incomplete or points to chat-only material without in-repo content, **STOP** and list exactly what is missing — do not invent findings.

---

## What OME is (approved scope)

**Operational Movement Engine (OME)** = shared **operational tracking foundation** for TruckERP:

- **Alternative A:** Reuse existing **Trip**, **TripLoad**, **Load custody**, **EQ01/EQ02 equipment attachments**, and **Future Movement Plans** as authoritative stores.  
- **Limited B:** A thin **operational tracking interface** — shared exclusivity checks, historical **read** queries, and orchestration **calling existing writers only**. **No competing sources of truth.** No parallel physical movement ledger.

OME is **not** permission to replace MASTER semantics, mint new execution via `dispatch_trips`, or add Load-level assignment writers.

---

## Approved foundation contracts (Phase 2 closeout)

Implement only after owner approval **per contract checkpoint**. Order is fixed: **F-01 → F-02 → F-03**.

| Contract | Approved design | Primary touch surfaces (when implemented) |
|----------|-----------------|-------------------------------------------|
| **F-01** | **Physical / tentative / committed / active** distinctions; **half-open** schedule intervals; **Decision 10** vs `in_progress`; **identity-row `FOR UPDATE`** locks in one transaction; **execution-start** T2 exclusivity; **no** blanket uniqueness across future/open planned Trips | `trips.py`, `future_movement_plans.py`, promotion paths |
| **F-02** | **Option 2 EXTEND:** minimal **confirmed-placement fields on `trailers`**; **`equipment_state.py`** + structured **`audit_events`** (trailer-scoped); **no** separate current-placement table; **conditional** dedicated placement-event table only if F-03 implementation proves audit-only correction/idempotency insufficient | `equipment_state.py`, `trailer.py`, `audit_events`; read facade (extend in place or STOP for new module) |
| **F-03** | Append-only **linked** corrections; preserve originals; **`review_required`** when contradicting later confirmed facts; **no cascade void**; **no silent financial** changes; schema extension **allowed** when required for guarantees | `load_custody_events`, custody transitions; trailer placement + EQ audits |

Details, evidence, 26-scenario ledger, and decision register: [`OME_FOUNDATION_REFERENCE.md`](./OME_FOUNDATION_REFERENCE.md) §6–§7, §11–§15.

**Rejected:** Alternative C parallel physical model; blanket open-trip partial uniques on `trips`; parallel **`equipment_events`** movement ledger; **`equipment_trailer_placements`** snapshot table (use extended **`trailers`**).

---

## Phase model and handoffs

| Phase | Name | Outcome | Code? |
|-------|------|---------|-------|
| OME-01 | Architecture & moving-parts audit | Findings documented | No |
| OME-02 | Foundation evaluation | Approve A + limited B | No |
| OME-02b | Implementation impact assessment | F-01–F-03 impact matrix | No |
| **OME Phase 2** | Foundation contract closeout | F-01–F-03 designs **approved** | No |
| **Phase 3 (next)** | F-01 implementation checkpoint(s) | Owner-approved slices on **`Dispatch`** | Yes, gated |
| Later | F-02, F-03 implementation | Same branch policy unless owner changes | Yes, gated |

**Phase-end handoff (mandatory before the next phase or contract):**

1. Commit SHA (if any), changed files, behavior delta.  
2. Tests run / not run; disposable DB proof if applicable.  
3. Dispatcher step count before/after when operator-facing (per owner product rules).  
4. Known gaps and risks.  
5. Explicit **STOP — await owner approval** before the next OME phase or contract.

Passing tests alone is not approval. Chat summaries are not GitHub review.

**Branch policy:** Owner selected **`Dispatch`** for OME implementation and review. Repository policy in `.cursor/rules/gpt-review-gates.mdc` also references **`gpt-review`** — reconcile with owner before push/PR (workflow alignment, not an architecture conflict).

---

## Agent restrictions (OME work)

- Do **not** modify **`MASTER.md`** to “align” OME — owner updates MASTER separately when architecture changes are approved (see reference §14.2).  
- Do **not** introduce a **replacement** movement schema unless owner approves after a **STOP report** proving A+B cannot satisfy a requirement.  
- Do **not** weaken Issue **0A** / legacy writer freeze, tenant migration wrappers, or AGENTS STOP gates.  
- New production module files (e.g. `operational_tracking.py`) require **STOP report** per `.cursor/rules/existing-module-no-new-file-without-report.mdc` unless owner approves in writing.  
- **Commit / push / deploy** only when owner explicitly authorizes; **STOP** after each implementation checkpoint for review.

---

## Cursor rule

Enforcement bridge: [`.cursor/rules/ome-governance-alignment.mdc`](../../.cursor/rules/ome-governance-alignment.mdc).
