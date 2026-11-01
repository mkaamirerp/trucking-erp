# OME Foundation — Reference (complete findings ledger)

**Status:** CURRENT-REALITY + ACTIVE-TRACKER  
**Last reviewed:** 2026-11-01 (Phase 2 closeout — §11, §12–§14)  
**Owner area:** OME / Load–Trip–Fleet operational tracking  
**Doc kind:** Ledger / evidence index (OME-01 + Phase 2 + impact assessment)  
**Implementation state:** Phase 2 **design closed** (F-01–F-03 approved); **application code not started** for OME contracts  
**Supersedes:** none  
**Superseded by:** none  
**Master index:** [`docs/shared/product/DOCUMENTATION_MASTER_INDEX.md`](../shared/product/DOCUMENTATION_MASTER_INDEX.md)  
**Governance:** [`OME_GOVERNANCE_ALIGNMENT_LOCK.md`](./OME_GOVERNANCE_ALIGNMENT_LOCK.md)

This document **records** audit and Phase 2 findings. It does **not** replace or amend `docs/load_trip/MASTER.md`.

**Provenance:** Findings from read-only repository inspection on `main` at commits below, plus OME-01 audit, Phase 2 foundation evaluation, and Phase 2 implementation impact assessment delivered in Cursor (2026-11-01). Evidence cites file paths and line numbers as of those commits. Tests were **not re-run** for this ledger unless noted.

---

## 1. Inspection anchors

| Report | Branch | Commit |
|--------|--------|--------|
| OME-01 audit | `main` | `ac6e57c7c4d178a8127ac7cfc651759c807f134d` |
| Phase 2 impact assessment (code re-check) | `main` | `0a05bcc0237320927d119ceade74bb53303e1fe3` |
| Phase 2 closeout (governance docs) | **`Dispatch`** | `0a05bcc0237320927d119ceade74bb53303e1fe3` (same tree as `main` at closeout) |

---

## 2. OME-01 audit — executive findings

### 2.1 Four operational truths (coexist by design)

| Truth | Authoritative store | Primary writers |
|-------|---------------------|-----------------|
| Trip execution / assignment | `trips`, `trip_loads` | `app/services/trips.py`; `app/routers/trips.py` |
| Freight custody / yard | `load_custody_events` + Load snapshot columns | `app/services/load_custody_transitions.py` |
| Physical driver–truck–trailer | `equipment_current_attachments` (+ `audit_events`) | `app/services/equipment_state.py`; `app/routers/trucks.py` |
| Pre-trip follow-up | `future_movement_plans`, `future_movement_plan_loads` | `app/services/future_movement_plans.py` |

### 2.2 Document conflicts (report-only; MASTER unchanged)

| Conflict | Resolution |
|----------|------------|
| Dispatch home load-first assign: `owner-product-rules.mdc` vs MASTER §8 | Workflow: owner rules; MASTER notes implementation gap |
| Decision 10 overlap: MASTER Appendix G ⬜ vs code | Doc drift; `_validate_decision10_schedule_overlap` at `app/services/trips.py` ~1162–1206; tests `tests/test_trip_assignment_issue15_issue16.py` |
| Custody event vocabulary: MASTER Appendix E vs `app/constants/custody.py` | Design vs build; five event types in code vs larger candidate list in MASTER |
| `app/models/trip.py` header vs MASTER §6 | Transitional comment; new work uses `trips` without `legacy_dispatch_trip_id` on create |

### 2.3 Competing sources of truth

| Pair | Verdict |
|------|---------|
| `trips` vs `dispatch_trips` | Transitional dual store; new planned trips via `create_planned_trip` with `legacy_dispatch_trip_id=None`; legacy `ensure_active_trip_for_freight_load` not HTTP path |
| `TripLoad` vs Load `driver_id`/`trailer_id` | Intentional: membership + mirrors; MASTER §10 — no new Load assignment writers |
| `LoadCustodyEvent` vs Load custody columns | Intentional derived snapshot (`_apply_snapshot` in `load_custody_transitions.py`) |
| EQ01 vs Trip equipment columns | Intentional separation (MASTER §10, EQ02) |
| Terminal pool vs trailer registry | Derived from load terminal custody (`list_terminal_pool_ready_loads`); `Trailer` model inventory-only |
| FMP vs planned Trip | Intentional; convert mints one Trip |
| Planned vs confirmed vs freight | Parallel facts by design |

### 2.4 Moving parts (mechanism index)

| Mechanism | Model / migration | Service writes | API (representative) | Tests (representative) |
|-----------|-------------------|----------------|----------------------|-------------------------|
| Trip + membership | `trip.py`; `x1a2b3c4d5e6_*` | `trips.py` create/assign/membership/execution/complete | `app/routers/trips.py` | `test_trip_foundation.py`, `test_trip_load_membership_*`, `test_trip_assignment_issue15_issue16.py` |
| Legacy dispatch | `dispatch_trip.py`; `e7f8a9b0c1d2_*` | `dispatch_trips.py` | numbering admin | `test_load_writer_freeze_issue0a.py`, legacy seed |
| Custody | `load_custody_event.py`; `d7e8f0a1b2c3_*` | `load_custody_transitions.py`, read `load_custody.py` | custody POSTs on trips router; GET load custody | `test_custody_operational_slice2.py`, `test_custody_final_delivery.py`, `test_trip_final_delivery_*` |
| EQ physical | `equipment_attachment.py`; `eq01_*` DDL | `equipment_state.py` | `trucks.py` equipment-state | `test_equipment_state_service.py`, `test_equipment_live_hints.py` |
| FMP | `future_movement_plan.py`; `fmp01_*`, `fmp02_*` | `future_movement_plans.py` | `future_movement_plans.py` router | `test_future_movement_plan_integration.py` |
| Stops (not custody) | Load stops | stop execution paths | trips router arrival/departure | `test_load_stop_execution.py` |
| Dispatch unassigned reads | `loads.py` | `list_dispatch_unassigned_loads` | GET loads `dispatch_unassigned=true` | UI hook `useDispatchHomeDashboard.ts` (no assign API) |

**Concurrency / idempotency (existing):** Trip/Load `FOR UPDATE` locks; TripLoad partial uniques (`app/models/trip.py` ~93–121); FMP line reservation unique; custody idempotency unique (`d7e8f0a1b2c3_*`); EQ version + truck lock; FMP `concurrency_version`; Decision 10 overlap when bounds exist; in-progress assignment immutability.

### 2.5 Six OME capabilities (audit ratings)

| Capability | Rating | Summary |
|------------|--------|---------|
| Identity | PASS | Tenant-scoped PKs, trip numbers, equipment IDs |
| State | PARTIAL | Strong load/trip current state; weak trailer-centric fleet state |
| Relationships | PARTIAL | TripLoad + custody time-bounded; EQ current-only |
| Transitions | PARTIAL | Custody + membership + EQ ops; gaps on recovery/transfer |
| Constraints | PARTIAL | Per-load and physical EQ constraints; open-trip resource double-book gap |
| History | PARTIAL | Load custody events + audit snapshots; no equipment timeline API |

### 2.6 Historical query investigation (OME-01 §6)

| Question | Result |
|----------|--------|
| Trailer at arbitrary time T | GAP — no trailer-centric API; replay load custody + audit |
| Truck had trailer at T | PARTIAL — EQ audit replay by truck entity |
| Who operated truck at T | PARTIAL — trip assignment audits + EQ driver confirm audits |
| Loads aboard trailer at T | PARTIAL — custody events with `trailer_id` |
| Equipment at terminal without Trip | PARTIAL — terminal custody on loads |
| Load unassigned, dispatch responsibility | PASS — unassigned queue + terminal custody without `active_trip_id` |
| Same load, multiple trips | PASS — TripLoad history; `test_acme_flow` |
| Contradictory assignments rejected transactionally | PARTIAL — load active membership; EQ uniques; not full trip-level time-aware |
| Correct earlier custody without destroying later | GAP — no void/correct |
| Reconstruct current state from events | PARTIAL for load custody; not unified |

Labels: **confirmed** (custody API, EQ confirm), **planned** (Trip/FMP), **estimated** (schedule bounds), **unknown** (default custody), **inferred** (dispatch home availability).

### 2.7 Critical gaps (severity order)

1. Open-trip resource double assignment (driver/truck/trailer) — **F-01 design approved §12**; **not implemented**.  
2. Empty-trailer confirmed yard placement + history API — **F-02 EXTEND approved §13**; **not implemented**.  
3. Custody/EQ corrections — **F-03 policy approved §14**; **not implemented** (MASTER Appendix E alignment pending owner MASTER edit).  
4. Recovery/repower / in-progress reassignment — MASTER §13 product slice.  
5. Dispatch home load-first assign — owner workflow vs UI.  
6. Legacy mirrors (`dispatch_trips`, Load assignment fields).  
7. GPS / telematics absent.  
8. Empty/trailer-move execution product incomplete.

---

## 3. All 26 operational scenarios

Classifications from OME-01 code/test evidence (not documentation alone). **NOT VERIFIED** = tests exist but were not executed for this ledger.

| # | Scenario | Result | Existing implementation / evidence | Tests | Missing capability |
|---|----------|--------|-----------------------------------|-------|-------------------|
| 1 | Toronto pickup → Hamilton yard → Boston delivery | PARTIAL | Accept → yard handoff → planned B → take custody; `test_acme_flow` `tests/test_custody_operational_slice2.py` ~677–717 | slice2 | Geography-specific; final delivery separate API |
| 2 | Two drivers, sequential future movements | PARTIAL | Active A + planned B; FMP convert assigns driver `future_movement_plans.py` | FMP integration | No single driver queue entity |
| 3 | Planned yard drop never happens | PARTIAL | `load_dispatch_instructions` / yard_drop_instructed only | FMP router | Instruction ≠ custody |
| 4 | Yard drop entered hours late | PARTIAL | `occurred_at` on custody bodies | slice2 | Backdating policy thin |
| 5 | Two dispatchers, same trailer | PARTIAL | EQ01 trailer unique on **current** attachment only | equipment_state | Trip-level concurrent assign; **F-01 design approved §12** |
| 6 | Driver replacement before pickup | PASS | `update_trip_assignment`; I15/I16 tests | `test_trip_assignment_issue15_issue16.py` | — |
| 7 | Driver replacement after pickup | GAP | `TRIP_ASSIGNMENT_LOCKED_IN_PROGRESS` ~1228–1238 `trips.py` | I15 | Recovery/new Trip per MASTER §13 |
| 8 | Truck breakdown + replacement | GAP | Same lock | — | Repower workflow |
| 9 | Trailer swap in transit | GAP | In-progress assignment lock | — | No `trailer_transfer` custody type |
| 10 | Freight cross-dock to another trailer | GAP | MASTER forbids silent trailer overwrite | — | Transfer workflow |
| 11 | Three loads on one LTL trip | PARTIAL | Multi-load trip + custody tests; FMP LTL test | slice2, FMP integration | Full LTL terminal product (MASTER §13C) |
| 12 | One load partially delivered | GAP | Whole-load custody V1 (MASTER) | — | Partial quantity |
| 13 | Truck empty to shipper | GAP | `trailer_move` schema only | — | Empty-move product |
| 14 | Empty trailer repositioning | GAP | Same | — | Same |
| 15 | Driver yard work without freight | GAP | No shunt job execution | — | Yard job model |
| 16 | Team drivers sharing a truck | PARTIAL | `is_team_driver` people config | people tests | Single `trips.driver_id` |
| 17 | Driver changes truck mid-shift | PARTIAL | EQ02 release/confirm | `test_equipment_state_service.py` | Not tied to trip execution |
| 18 | Trailer at terminal several days | PARTIAL | Terminal custody snapshot | slice2 | Dwell reporting |
| 19 | GPS lost while moving | GAP | No GPS in `app/` | — | Telematics layer |
| 20 | Incorrect trailer identity corrected afterward | PARTIAL | Fleet master edit | — | Audited correction chain F-03 |
| 21 | Offline event after newer | GAP | `occurred_at` vs `recorded_at` on events | — | Ordering / correction policy |
| 22 | Repeated API / concurrent updates | PARTIAL | Custody/FMP/EQ idempotency | slice2, idem tests | Uniform across all surfaces |
| 23 | Trip mileage after payroll finalize | GAP / NOT VERIFIED | Truck odometer fields; no trip-mileage immutibility | — | Payroll contract |
| 24 | O/O and company driver same load | PARTIAL | People employment fields | people docs | Single trip driver_id |
| 25 | Load cancelled after physical pickup | PARTIAL | I5 cancel; custody guards | `test_load_cancel_issue5.py` | Post-pickup disposition policy |
| 26 | Two tenants, identical equipment numbers | PASS | `uq_trailers_tenant_unit_number` | schema | — |

**26-scenario coverage status:** **COMPLETE in this document** (all 26 rows). Source: OME-01 audit deliverable (Cursor, 2026-11-01); not invented post hoc.

**Reading the scenario table:** **Result** columns describe **shipped code / tests at inspection commits** only. Phase 2 **does not** reclassify rows to PASS for unbuilt OME work. Future capability is mapped in **§14.3** (foundation extension vs product workflow).

---

## 4. Phase 2 — foundation evaluation

### 4.1 Alternatives

| Alt | Summary | Verdict |
|-----|---------|---------|
| **A** | Consolidate Trip, TripLoad, custody, EQ, FMP | **APPROVED** as foundation |
| **B (limited)** | Shared read + transactional orchestration calling existing writers only | **APPROVED** as foundation |
| **C** | New physical-relationship model | **REJECTED** for foundation (disproportionate vs gaps) |

**Recommendation recorded:** A + limited B; not C.

### 4.2 A + B validation against MASTER

- Does not supersede MASTER on architecture.  
- Composes existing authorities; does not revive `dispatch_trips` for new freight.  
- F-01–F-03 extend in place; STOP/report for cross-module contract changes per `AGENTS.md`.

### 4.3 Incremental integration sequence (approved direction)

1. F-01 exclusivity (owner decisions recorded §11 — **design approved**; implementation gated separately).  
2. F-02 read-only history interface.  
3. F-03 void/correct custody (+ audit pattern for EQ).  
Each: owner-selected branch **`Dispatch`**, tests, push when authorized, STOP for review per `gpt-review-gates.mdc` / owner workflow.

---

## 5. Contract F-01 — resource exclusivity (requirements)

### 5.1 Requirement

Guarantee that two **concurrent** operations cannot establish **conflicting** assignments or physical relationships in the same transaction window. **Pre-assignment availability check alone is insufficient.**

### 5.2 RETAIN (existing)

| Control | Location |
|---------|----------|
| Trip/Load row locks | `_lock_trip_for_mutation`, `_lock_load_for_membership` `trips.py` ~508–529 |
| TripLoad open membership uniques | `app/models/trip.py` ~93–121 |
| Load reservation (FMP vs planned TripLoad) | `assert_load_reservation_clear` ~84–128 |
| FMP plan lock + version | `future_movement_plans.py` |
| Decision 10 overlap (when both bounds exist) | `_validate_decision10_schedule_overlap` ~1162–1206 |
| In-progress assignment lock | ~1228–1238 |
| EQ01 driver/trailer **current** partial uniques | `alembic_tenant/equipment_attachments_ddl.py` ~122–135 |
| EQ version + truck `FOR UPDATE` | `equipment_state.py` |
| Custody idempotency | `d7e8f0a1b2c3_*` |
| One active TripLoad per load | DB + custody guards |

### 5.3 GAP (audit + impact)

- Same driver/truck/trailer on two **open** trips without serialization.  
- `create_planned_trip` may assign at create without Decision 10 overlap check (~682–724).  
- FMP stores equipment without trip-level exclusivity until convert.  
- Multiple API entry points without one shared transactional gate.

### 5.4 PROPOSED implementation direction (not fully specified)

- **CONSOLIDATE** shared exclusivity assert in **same transaction** as persist, invoked from: `update_trip_assignment`, `create_planned_trip` (when resources set), `convert_future_movement_plan`, `update_future_movement_plan` (if policy includes FMP reservations), `load_workspace_draft_promotion._create_planned_trip_for_promoted_load`.  
- Use **row locking** (`FOR UPDATE`) on resource identity rows in deterministic order, then peer scans — **normative rules in §12**.

### 5.5 REJECTED (owner correction — NOT APPROVED)

**Blanket partial unique indexes** on `trips` that prevent a driver, truck, or trailer from appearing on **multiple planned Trips** (including on **different dates**) are **REJECTED**. Future trips on different dates must remain possible.

### 5.6 Time-aware exclusivity — **APPROVED (2026-11-01 owner decisions)**

Owner-approved F-01 design (see **§11** and **§12**). Implementation remains a separate gated checkpoint (code/migrations/tests). **No** blanket open-trip uniques.

**Transaction contract (preserved):** primary row lock → deterministic `drivers`/`trucks`/`trailers` `FOR UPDATE` → peer validation → mutate; includes **`start_trip_execution_from_signal`** (T2 at `in_progress`).

---

## 6. Contract F-02 — independent equipment history (**APPROVED: Option 2 EXTEND**)

### 6.1 Approved storage decision (Phase 2 closeout)

| Choice | Verdict |
|--------|---------|
| **Option 1 — Reuse** `equipment_current_attachments` + `audit_events` as shipped | **REJECTED** — cannot store empty-trailer confirmed yard location (truck-keyed attachments; drop clears trailer with no terminal). |
| **Option 2 — EXTEND** | **APPROVED** — minimal **confirmed-placement fields on `trailers`**; writes via **`equipment_state.py`**; history + corrections via **structured `audit_events`** (`entity_type=trailer`, `ix_audit_events_tenant_entity_time`). |
| **Separate current-placement table** (`equipment_trailer_placements`) | **REJECTED** — redundant with extended `trailers` snapshot. |
| **Dedicated placement-event table** | **CONDITIONAL** — only if F-03 implementation demonstrates **custody-grade** idempotency / correction FK / `review_required` cannot be enforced on `audit_events` alone (see §14). **Not approved to build preemptively.** |
| Parallel **`equipment_events`** movement ledger | **REJECTED** |

### 6.2 Normative contract (design — not implemented)

- **Empty trailer at terminal without Load:** explicit EQ02 drop (or yard-drop API) with structured **`terminal_id`** → update **`trailers`** placement snapshot + trailer-scoped audit in **same transaction** as hook/drop audit. **Do not** infer placement from Load custody alone.  
- **Hook/drop history:** retain truck-scoped EQ audits (`equipment_hook_trailer`, `equipment_drop_trailer`) plus trailer-scoped placement audits when terminal recorded.  
- **Last confirmed vs planned:** confirmed = EQ01/EQ02 + trailer placement fields; planned = Trip/FMP reads labeled **`planned`** only.  
- **Unknown location:** explicit `placement_confidence=unknown` — no invented yard from unrelated Loads.  
- **Historical state at T:** replay trailer-scoped audits (+ EQ truck audits for hook interval); optional conditional event table if F-03 requires typed chain.  
- **Read interface (limited B):** query existing writers’ stores only; label **confirmed / planned / unknown**; no parallel ledger.

### 6.3 Questions vs records (today vs after EXTEND)

| Question | Today | After approved EXTEND (not shipped until Phase 3+) |
|----------|-------|-----------------------------------------------------|
| Truck had trailer at T | PARTIAL — EQ audit by truck | Same + clearer trailer audits |
| Empty trailer confirmed yard | **GAP** | **Designed** — trailer fields + placement audit |
| Hook/drop sequence | PARTIAL — truck audits | **Designed** — truck + trailer audits |
| Freight on trailer at T | PARTIAL — custody events | Unchanged (load-scoped) |

Optional: index `load_custody_events (tenant_id, trailer_id, occurred_at)` for freight-on-trailer queries only.

---

## 7. Contract F-03 — historical corrections (**APPROVED safety policy**)

### 7.1 Approved policy (Phase 2 closeout)

| Rule | Status |
|------|--------|
| Original operational events **preserved** (append-only) | **APPROVED** |
| Corrections **appended** and **linked** to originals | **APPROVED** |
| Correction with **no** conflicting downstream confirmed events → may **reconcile** current snapshot | **APPROVED** |
| Correction **contradicting later confirmed movements** → **`review_required`** (manual resolution); snapshot not silently rewritten | **APPROVED** |
| **No automatic cascade void** of subsequent confirmed events | **APPROVED** |
| Full **audit trail** preserved; explicit resolution only | **APPROVED** |
| **No silent** changes to payroll, settlements, invoices, or finalized financial records | **APPROVED** |
| Necessary **schema extension** for correction guarantees (custody columns and/or conditional placement-event table) | **APPROVED** — do not weaken F-03 to avoid migration |

Compatible with MASTER §12 / Appendix E **intent** (append-only void/correct); **code and MASTER allowlist still diverge today** — owner MASTER edit required before claiming full Appendix E parity (see §14.2).

### 7.2 Today (shipped)

- Custody: append-only; snapshot on Load; **no** void/correct in services (`app/constants/custody.py` five event types).  
- Audit: append-only `audit_events`.  
- Trip in-progress assignment: locked; recovery per MASTER §13 — **product workflow**, not F-03 alone.

### 7.3 Implementation mechanism (design — not started)

- **`load_custody_events`:** additive columns (`corrects_event_id`, `reconciliation_status`, optional void marker) + new event types in allowlist.  
- **Load snapshot:** recompute from **active** (non-voided, non–review-only) chain — same pattern as `_apply_snapshot`.  
- **Trailer placement corrections:** append trailer-scoped audits; update `trailers` placement fields only when reconciliation **applied**; **`SELECT trailers … FOR UPDATE`** + `placement_version`.  
- **EQ hook state:** compensating EQ02 operations + new audit rows — **never** mutate historical audit payloads.  
- **Idempotency:** per-domain keys (custody pattern today); DB unique on dedicated placement-event table **if** F-03 requires it.  
- **Ordering:** physical `event_at` for replay; out-of-order ingest → `review_required`.  
- **Financial consumers:** operational correction visibility only; posted pay/settlement rows immutable (MASTER Appendix F `review_required` spirit).

---

## 8. File-by-file implementation impact matrix

Actions: **KEEP / EXTEND / CONSOLIDATE / NEW REQUIRED / NO CHANGE**. Foundation = mandatory for OME contracts; Optional = improvement.

| File / object | Existing responsibility | Proposed change | Action | Why | Risk | Tests |
|---------------|-------------------------|-----------------|--------|-----|------|-------|
| `app/services/trips.py` | Trip/membership/assign | Shared exclusivity hook; Decision 10 on create when assigned | **EXTEND** | F-01 | Assign regression | I15/I16 + new concurrent |
| `app/services/future_movement_plans.py` | FMP | Exclusivity on convert/update per policy | **EXTEND** | F-01 | Convert failures | FMP integration |
| `app/services/load_workspace_draft_promotion.py` | Promote + trip | Call exclusivity | **EXTEND** | F-01 | Promote races | F1 concurrent patterns |
| `app/services/equipment_state.py` | EQ writes | Trailer placement snapshot + trailer-scoped audits on drop/hook | **EXTEND** | F-02 | Concurrency on trailer row | `test_equipment_state_service.py` |
| `app/models/trailer.py` | Inventory | Placement snapshot columns + `placement_version` | **EXTEND** | F-02 | Migration | model tests |
| `app/services/load_custody_transitions.py` | Custody writes | Void/correct transitions | **EXTEND** | F-03 | Snapshot chain | custody slice tests |
| `app/constants/custody.py` | Event allowlist | New void/correct types | **EXTEND** | F-03 | — | unit |
| `app/services/load_custody.py` | Reads/bootstrap | Active-chain reads | **EXTEND** | F-03 | — | read tests |
| `app/services/audit_events.py` | Audit append | Document query contract | **KEEP** | F-02 | — | — |
| `app/routers/trips.py` | HTTP | NO CHANGE foundation | **NO CHANGE** | — | — | slice tests |
| `app/routers/trucks.py` | EQ HTTP | NO CHANGE foundation | **NO CHANGE** | — | — | live hints |
| `app/routers/loads.py` | Load/custody read | Optional history params | Optional **EXTEND** | F-02 | Low | GET events |
| `app/services/operational_tracking.py` (or extend trips) | — | B facade: exclusivity + history reads | **NEW REQUIRED** or **CONSOLIDATE** in trips | F-01/F-02 | STOP report if new file | new module tests |
| `app/routers/operational_tracking.py` | — | Read-only B APIs | Optional **NEW REQUIRED** | F-02 | Authz | integration |
| `app/schemas/custody.py` | DTOs | Void/correct bodies | **EXTEND** | F-03 | API | schema |
| `app/models/load_custody_event.py` | Events | Void/supersedes columns | **EXTEND** | F-03 | migration | — |
| `app/models/trip.py` | Trip/TripLoad | NO CHANGE logic | **NO CHANGE** | — | — | foundation |
| `trips` partial unique on driver/truck/trailer (open) | — | Blanket uniqueness | **REJECTED** | Owner: multi planned trips on different dates | Would block legal planning | — |
| `alembic_tenant/versions/*` | — | F-03 columns; optional custody index | **NEW REQUIRED** (F-03) | F-03 / optional F-02 | preflight | migration tests |
| `dispatch_trips.py` | Legacy | KEEP frozen | **KEEP** | 0A | — | issue0a |
| `docs/load_trip/MASTER.md` | Architecture | **NO CHANGE** by OME | **NO CHANGE** | Authority | — | — |

---

## 9. Database and migration assessment (impact)

| Topic | Assessment |
|-------|------------|
| Reuse | TripLoad uniques; EQ01 partial uniques; custody idempotency; FMP open line unique; audit indexes |
| Strengthen | **Only per owner-approved F-01 design** — **not** blanket open-trip uniques (rejected) |
| New columns | F-02 **`trailers`** placement fields; F-03 **`load_custody_events`** correction linkage — **approved design**, not migrated |
| New tables | **No** parallel movement ledger; **`equipment_trailer_placement_events`** **conditional** on F-03 proof only |
| Backfill | F-03 void columns default null; no backfill required |
| Tenant isolation | All constraints include `tenant_id`; composite FK patterns unchanged |
| API compatibility | Stricter F-01 → new 409 codes acceptable; F-02 additive GETs |
| Rollback | App rollback; avoid destructive EQ01 downgrade with live data |

---

## 10. Test design (deterministic — specified, not executed here)

| Test | Intent |
|------|--------|
| Concurrent two PUT assignments, same trailer | One success, one 409 — after F-01 **time-aware** rules implemented |
| Driver/truck conflict | Same pattern |
| Duplicate EQ hook | Version / unique claim failure |
| Planned vs confirmed read API | Labels match Trip vs EQ audit |
| Empty trailer last location | EQ drop + terminal custody |
| Audit replay at T | Equipment history read |
| Trailer transfer with retained history | F-03 void/correct chain |
| FMP + trip same resource | Per exclusivity policy |
| create_planned_trip Decision 10 | Overlap at create |
| Custody correction with later confirmed event | **`review_required`** — no cascade void (approved F-03) |

---

## 11. Decision register

**Phase 2 closeout:** 2026-11-01. **MASTER.md not modified** by this register.

| Decision | Status |
|----------|--------|
| Foundation Alternative A + limited B | **APPROVED** |
| Alternative C (new physical model) | **REJECTED** |
| **Phase 2 foundation design** (F-01–F-03 contracts) | **CLOSED — APPROVED** |
| **Phase 3** application implementation | **NOT STARTED** — await owner approval |
| Blanket `trips` unique indexes on driver/truck/trailer for all open planned trips | **REJECTED** |
| F-01: physical / tentative / committed / active distinctions | **APPROVED** (§12.1) |
| F-01: half-open intervals; Decision 10 vs `in_progress`; no blanket future-trip uniques | **APPROVED** (§12) |
| F-01: identity-row `FOR UPDATE` + execution-start T2 | **APPROVED** (design) |
| F-01 implementation (code, migrations, tests) | **NOT STARTED** |
| **F-02: Option 2 EXTEND** (`trailers` + `equipment_state` + `audit_events`) | **APPROVED** (§13) |
| F-02 separate current-placement table | **REJECTED** |
| F-02 dedicated placement-event table | **CONDITIONAL** (F-03-driven — §13) |
| F-02 read layer (limited B) | **APPROVED** direction; **NOT IMPLEMENTED** |
| New equipment movement event table (parallel ledger) | **REJECTED** |
| **F-03 safety policy** (append-only, link, review_required, no cascade, no silent financial) | **APPROVED** (§14) |
| F-03 implementation | **NOT STARTED** |
| Optional index `load_custody_events (tenant_id, trailer_id, occurred_at)` | **PROPOSED** optional |
| Optional DB partial unique on `trips` **`in_progress` only** | **PROPOSED** safeguard (§12 #7) |
| Implementation order F-01 → F-02 → F-03 | **APPROVED** |
| OME development branch **`Dispatch`** (owner-selected) | **APPROVED** |
| Revive `dispatch_trips` for new freight | **REJECTED** (MASTER / Issue 0A) |
| Modify MASTER for OME without owner-approved Master edit | **REJECTED** |
| Planning conflict supervisor override | **REJECTED** unless separate owner policy |
| GPS / empty-move / repower product | **DEFERRED** (26-scenario **W/B** — not OME Phase 3 alone) |
| Payroll mileage immutibility vs OME | **DEFERRED** |
| Dispatch home drag-assign API | **DEFERRED** (workflow) |
| MASTER Appendix G implementation-status drift | **PENDING** owner MASTER update (§12 #9) |
| 26-scenario ledger §3 | **PRESERVED** — shipped evidence unchanged |

---

## 12. F-01 owner-approved decisions (2026-11-01)

Record of owner recommendations for Phase 2 foundation. **Does not modify `MASTER.md`.**

| # | Decision | Status |
|---|----------|--------|
| **F-01-D1** | **Missing committed schedule bounds:** warn and mark availability **unverified**; do **not** invent dates; do **not** hard-block solely because dates are missing (MASTER-aligned). | **APPROVED** |
| **F-01-D2** | **Assigned** future commitments vs **in_progress** active trips: compare using applicable scheduling bounds and **Master Decision 10** when bounds exist; half-open `[start, end)` elsewhere for committed interval overlap. | **APPROVED** |
| **F-01-D3** | **FMP convert:** validate **atomically** in convert transaction; **tentative** open FMP equipment is **not** an exclusive reservation; fresh committed validation on convert. | **APPROVED** |
| **F-01-D4** | **Turnaround buffer** between commitment intervals: default **zero** (adjacent half-open windows do not overlap). | **APPROVED** |
| **F-01-D5** | **Never override** confirmed **physical** (EQ T1) or **simultaneous active execution** (T2 / two `in_progress` same resource) conflicts; planning-only overrides require **separate owner-approved policy** (not part of F-01 v1). | **APPROVED** |
| **F-01-D6** | **Do not** require complete schedule dates solely to **convert** an FMP. | **APPROVED** |
| **F-01-D7** | **Partial unique indexes on `trips` for `in_progress` only** (per driver/truck/trailer): **proposed additional safeguard**, subject to tenant preflight duplicate check + implementation review; not a substitute for F-01-TX locks. | **APPROVED** as optional safeguard |
| **F-01-D8** | **Equipment IDs on `planned` Trips** represent **tentative intent** (warn-only for overlap, not exclusive reservation); **subject to Master clarification** — see proposed clarification text below (not applied to MASTER until owner approves edit). | **APPROVED** pending MASTER clarification |
| **F-01-D9** | **Appendix G implementation-status drift** (`overlap guard ⬜` vs shipped code): correct **only after** code/test verification and **owner-approved MASTER update**. | **APPROVED** process |

### 12.1 F-01 normative contract (design — approved basis for implementation)

- **Tentative:** Trip `planned` (equipment IDs = intent), open FMP `draft`/`unassigned` → warnings only, no exclusive reservation.  
- **Committed:** Trip `assigned` → exclusive committed rules (T3 when intervals provable; D10 vs `in_progress`; warn if schedule incomplete per D1).  
- **Active:** Trip `in_progress` → T2 hard exclusivity per resource; enforced at **assignment**, **schedule change**, and **`start_trip_execution_from_signal`**.  
- **F-01-TX:** Lock trip/FMP row → sort-lock `drivers`/`trucks`/`trailers` `FOR UPDATE` → peers → mutate.  
- **Writers:** `create_planned_trip`, `update_trip_assignment`, `update_trip_schedule`, FMP create/update/convert, load promotion trip create, **`start_trip_execution_from_signal`**.

### 12.2 Proposed MASTER clarification text (owner approval required — **not applied**)

For **`docs/load_trip/MASTER.md`** §3 Trip status table / §10 (owner edit when ready):

> **Clarification (OME F-01, pending owner insert):** A Trip in status **`planned`** may carry optional `driver_id` / `truck_id` / `trailer_id` values as **non-committing dispatch intent** (suggestions / pre-fill). Those IDs do **not** constitute an exclusive operational reservation until the Trip reaches **`assigned`**. Exclusive equipment and schedule conflict rules apply to **`assigned`** and **`in_progress`** Trips and to **Future Movement Plan** rows only as **tentative** intent until convert creates a committed Trip. Physical hook state remains **`equipment_current_attachments`** only (EQ01/EQ02).

Appendix G status line (after verification):

> **Implementation state:** Decision 10 overlap guard on trip assignment and FMP convert — **shipped in code** (verify via `tests/test_trip_assignment_issue15_issue16.py` and FMP integration tests); MASTER checkbox to be updated when owner approves.

---

## 13. F-02 approved contract summary (Option 2 EXTEND)

See **§6** for full text. **Minimum storage:** extend **`trailers`** with confirmed-placement snapshot fields; extend **`equipment_state.py`** to update trailer + write **trailer-scoped structured `audit_events`** atomically with EQ02 hook/drop; **no** `equipment_trailer_placements` table; **optional** `equipment_trailer_placement_events` only after F-03 implementation proves audit-only linkage insufficient.

---

## 14. F-03 approved contract summary + MASTER compatibility

### 14.1 Policy summary

See **§7**. Corrections append-only, linked, reconcile when safe, **`review_required`** when later confirmed facts conflict, **no cascade void**, **no silent financial mutation**, schema extensions allowed when required for guarantees.

### 14.2 MASTER clarifications required (owner edit — **not applied by OME docs**)

| Topic | Proposed owner insert / action |
|-------|--------------------------------|
| **F-01 `planned` tentative equipment** | §12.2 clarification text (non-committing intent until `assigned`) |
| **Appendix G Decision 10 overlap** | Update checkbox after code/test verification (§12 #9) |
| **Appendix E void/correct + event types** | Align allowlist with F-03 custody correction types; state **empty trailer terminal placement** is **EQ02/trailer placement**, not inferred from Load custody alone |
| **§10 / EQ02** | Note trailer **yard drop without Load** uses extended trailer placement + audit (not custody writer) |

**Architectural conflict:** **None** that blocks Phase 3 F-01 — OME extends in place per MASTER Appendix E intent. **Doc drift** (Appendix G, Appendix E vocabulary, §12.2 planned semantics) requires **owner MASTER approval**; **STOP** before claiming Appendix E **fully implemented**.

### 14.3 Phase 2 scenario mapping (foundation vs shipped — §3 unchanged)

| Foundation contract | Scenarios aided when **implemented** (not PASS today) |
|--------------------|--------------------------------------------------------|
| **F-01** | 5, 22 (+ partial 2, 4 scheduling) |
| **F-02 EXTEND** | 14, 18, 17 (history); recording only until empty-move **workflow** |
| **F-03** | 4, 20, 21 |
| **Product / MASTER §13 only** | 7–10, 12–13, 15, 19, 23–25 |

---

## 15. Phase 2 closeout and Phase 3 entry

| Item | Status |
|------|--------|
| **Phase 2** (OME-02 / 02b foundation + F-01–F-03 design) | **PASS — CLOSED** |
| **Phase 3 first checkpoint (proposed)** | **F-01 implementation slice 1** on branch **`Dispatch`**: shared exclusivity transaction (identity row locks + peer validation) on **`update_trip_assignment`** and **`start_trip_execution_from_signal`** T2 enforcement; tests on disposable DB; **no** F-02/F-03 migrations in same slice unless owner expands scope |
| Governance commit + push | **Owner action** — not performed in this closeout |
| GitHub review | **STOP** until owner approves Phase 3 start |

---

## 16. Related documents

- [`MASTER.md`](./MASTER.md) — architecture authority (unchanged by OME governance)  
- [`OME_GOVERNANCE_ALIGNMENT_LOCK.md`](./OME_GOVERNANCE_ALIGNMENT_LOCK.md)  
- [`EQ01_MIGRATION_TARGETS.md`](./EQ01_MIGRATION_TARGETS.md)  
- [`AGENTS.md`](../../AGENTS.md)
