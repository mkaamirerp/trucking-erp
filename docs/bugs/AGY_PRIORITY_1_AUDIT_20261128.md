# AGY Priority 1 audit — Original source preserved verbatim

Source: user-uploaded `Pasted text(20261128-064428).txt`, supplied 2026-11-28. This is the original AGY report, **not independently reproduced or corrected**. Exact formatting and wording follow below.

---

````text
 ### Audit Findings (Priority 1)

   ID    │ Sever… │ Confirmed issue                │ File:line                      │ Required correction
  ───────┼────────┼────────────────────────────────┼────────────────────────────────┼────────────────────────────────
   P1-01 │ CRITIC │ CONFIRMED — Approval order     │ app/routers/application_onboar │ Stop duplicating work fields
         │ AL     │ overwrites approver-picked     │ ding.py:2939-2955,             │ onto people during intake
         │        │ employment/work fields on      │ app/services/people_directory/ │ promotion, or run setup
         │        │ people: apply_setup_to_person  │ approval.py:458-514            │ application after directory
         │        │ writes people first, then      │                                │ promotion against a single
         │        │ promote_person_directory_from_ │                                │ employment SoT.
         │        │ application overwrites people  │                                │
         │        │ from intake_submitted_snapshot │                                │
         │        │ / intake.                      │                                │
   P1-02 │ CRITIC │ CONFIRMED — Split-brain writes │ app/routers/people_directory.p │ Unify employment/work fields
         │ AL     │ between people and             │ y:206-234,                     │ into one HR/Onboarding
         │        │ person_work_details: PATCH     │ app/routers/people_directory.p │ employment table; remove dual-
         │        │ /people/{id} writes people     │ y:334-388,                     │ writes and retire PUT /person-
         │        │ only; PATCH                    │ app/routers/people_directory.p │ work-details/{id} bypass (no
         │        │ /people/{id}/driver-role-      │ y:747-843,                     │ DRIVER role check, no audit).
         │        │ configuration and PUT /person- │ app/routers/person_work_detail │
         │        │ work-details/{id} write        │ s.py:52-89,                    │
         │        │ person_work_details only;      │ app/services/person_compensati │
         │        │ readers                        │ on_setup.py:77-83              │
         │        │ (_employment_type_for_person,  │                                │
         │        │ OO fuel pricing) read people   │                                │
         │        │ first and diverge.             │                                │
   P1-03 │ HIGH   │ CONFIRMED — Unified Employment │ app/models/person.py:65-121,   │ Move employment lifecycle +
         │        │ scope: 10 columns on people    │ app/models/person_work_details │ classification + driver work
         │        │ (employment_relationship_type, │ .py:42-51,                     │ configuration under one
         │        │ driver_operating_subtype,      │ app/services/person_applicatio │ HR/Onboarding Employment
         │        │ is_team_driver,                │ n_setup.py:22-32,              │ domain; keep people strictly
         │        │ team_role_type,                │ app/services/people_directory/ │ for
         │        │ provides_own_truck,            │ read_models.py:53-68           │ identity/contact/directory.
         │        │ provides_own_trailer,          │                                │
         │        │ equipment_contribution_type,   │                                │
         │        │ insurance_commercial_approved, │                                │
         │        │ hire_date, termination_date) + │                                │
         │        │ all 8 work columns on          │                                │
         │        │ person_work_details +          │                                │
         │        │ people.employee_number linkage │                                │
         │        │ +                              │                                │
         │        │ setup_employment/setup_work_de │                                │
         │        │ tails in                       │                                │
         │        │ person_applications.intake_pay │                                │
         │        │ load + people_hire_packets     │                                │
         │        │ snapshots +                    │                                │
         │        │ dispatch_roster_stmt           │                                │
         │        │ (termination_date) +           │                                │
         │        │ person_compensation_setup      │                                │
         │        │ (employment_relationship_type, │                                │
         │        │ termination_date) +            │                                │
         │        │ people_directory OO fuel &     │                                │
         │        │ core patch depend on them.     │                                │
   P1-04 │ CRITIC │ CONFIRMED — Approved           │ app/routers/application_onboar │ Reject PUT
         │ AL     │ application compensation       │ ding.py:3242-3270              │ /applications/{id}/compensatio
         │        │ mutation: PUT                  │                                │ n-setup when status !=
         │        │ /applications/{id}/compensatio │                                │ SUBMITTED; post-approval edits
         │        │ n-setup allows edits when      │                                │ belong solely in People/HR.
         │        │ status == APPROVED and         │                                │
         │        │ person_id is set, bypassing    │                                │
         │        │ approved-application           │                                │
         │        │ immutability.                  │                                │
   P1-05 │ CRITIC │ CONFIRMED — Historical/same-   │ app/services/person_compensati │ Enforce append-only/locked
         │ AL     │ day compensation overwritten   │ on_setup.py:47-53,             │ compensation versions (lock
         │        │ in place & non-driver payee    │ app/services/person_compensati │ Payee FOR UPDATE, disallow in-
         │        │ misclassification:             │ on_setup.py:112-131,           │ place rate overwrite once
         │        │ _apply_person_compensation_wri │ app/services/person_compensati │ approved/used, support non-
         │        │ te mutates covering in place   │ on_setup.py:225-264            │ driver WorkerType/PayeeType,
         │        │ when effective_from == today,  │                                │ add PostgreSQL EXCLUDE USING
         │        │ overwrites Payee.worker_type   │                                │ gist on [effective_from,
         │        │ in place, hardcodes            │                                │ effective_to] range).
         │        │ PayeeType.DRIVER, rejects non- │                                │
         │        │ driver employment types        │                                │
         │        │ (driver_classification_unknown │                                │
         │        │ ), and has no versions == []   │                                │
         │        │ lock against concurrent first  │                                │
         │        │ inserts                        │                                │
         │        │ (uq_compensation_profiles_paye │                                │
         │        │ e_effective_from 500).         │                                │
   P1-06 │ HIGH   │ CONFIRMED — Hidden BIWEEKLY    │ app/schemas/person_compensatio │ Require explicit
         │        │ default silently applied at    │ n_setup.py:65,                 │ settlement_frequency on input
         │        │ schema, ORM, and DB layers if  │ app/models/payee.py:107-108,   │ schema (or inherit tenant
         │        │ caller omits                   │ alembic_tenant/versions/tenant │ payroll policy), removing
         │        │ settlement_frequency.          │ _baseline.py:447               │ silent BIWEEKLY fallback on
         │        │                                │                                │ writes.
   P1-07 │ HIGH   │ CONFIRMED — Hiring edge cases: │ app/services/people_directory/ │ Add phone/identity duplicate
         │        │ (a) null/phone-only invites    │ approval.py:119-132,           │ guard for phone-only invites;
         │        │ skip email deduplication,      │ app/services/people_directory/ │ mint employee_number and copy
         │        │ allowing duplicate Person      │ approval.py:236-288,           │ durable docs only after all DB
         │        │ creation; (b)                  │ app/routers/application_onboar │ validations succeed (with
         │        │ assign_employee_number_on_firs │ ding.py:2956-3017              │ compensating blob cleanup on
         │        │ t_approve burns                │                                │ rollback); clean redundant
         │        │ people_employee_number_seq and │                                │ lane assignment.
         │        │ promote_people_documents_from_ │                                │
         │        │ application writes people_docs │                                │
         │        │ blobs before db.commit()       │                                │
         │        │ (irreversible on rollback);    │                                │
         │        │ (c) setup_status /             │                                │
         │        │ current_workflow_lane assigned │                                │
         │        │ twice in                       │                                │
         │        │ _approve_person_application_im │                                │
         │        │ pl.                            │                                │
   P1-08 │ NOT A  │ NOT A BUG for                  │ app/routers/application_onboar │ Keep screening/final boundary;
         │ BUG    │ Segmented/Combined screening   │ ding.py:2888-2927,             │ confirm whether complete-
         │ (with  │ boundary:                      │ app/routers/application_onboar │ onboarding should be retired
         │ caveat │ _approve_person_application_im │ ding.py:3280-3326,             │ once Combined/HR approve sets
         │ )      │ pl keeps final_stage=False on  │ app/services/equipment_state.p │ SETUP_STATUS_COMPLETE.
         │        │ Segmented approve (no Person   │ y:522-575                      │
         │        │ created) and requires hr-      │                                │
         │        │ approve for final              │                                │
         │        │ materialization. CAVEAT        │                                │
         │        │ (SUSPECTED): complete-         │                                │
         │        │ onboarding endpoint remains    │                                │
         │        │ reachable separately, and      │                                │
         │        │ DriverEquipmentDefault is not  │                                │
         │        │ written at hire (manual post-  │                                │
         │        │ hire only).                    │                                │
   P1-09 │ CRITIC │ CONFIRMED — Audit transaction  │ app/services/audit_events.py:1 │ Wrap best-effort audit_events
         │ AL     │ poisoning & rollback           │ 54-161,                        │ writes in async with
         │        │ corruption:                    │ app/utils/audit.py:84-91       │ db.begin_nested():; remove
         │        │ write_audit_event(...,         │                                │ db.rollback() from
         │        │ best_effort=True) flushes on   │                                │ emit_audit_event or retire
         │        │ the caller's session without a │                                │ emit_audit_event (0 active
         │        │ savepoint (begin_nested()),    │                                │ callers).
         │        │ poisoning the transaction on   │                                │
         │        │ error; emit_audit_event calls  │                                │
         │        │ db.rollback() on failure,      │                                │
         │        │ wiping caller business writes. │                                │
   P1-10 │ HIGH   │ CONFIRMED — Audit              │ alembic_tenant/versions/tenant │ Drop audit_log; consolidate
         │        │ fragmentation, duplicate       │ _baseline.py:117-180,          │ onto audit_events with append-
         │        │ timeline entries, and missing  │ app/services/people_directory/ │ only DB trigger; deduplicate
         │        │ immutability: 3 tables         │ audit.py:105-169,              │ or stop dual-writing
         │        │ (audit_events,                 │ app/services/people_directory/ │ tenant_audit_logs; require
         │        │ tenant_audit_logs, unused      │ audit.py:217-252               │ audit_events on
         │        │ audit_log with nullable        │                                │ hiring/compensation/work-
         │        │ tenant_id);                    │                                │ details mutations.
         │        │ list_people_maintenance_audit_ │                                │
         │        │ entries merges audit_events +  │                                │
         │        │ tenant_audit_logs without      │                                │
         │        │ deduplicating dual-writes; no  │                                │
         │        │ DB BEFORE UPDATE OR DELETE     │                                │
         │        │ immutability triggers; PUT     │                                │
         │        │ /person-work-details/{id} and  │                                │
         │        │ onboarding approval/comp/setup │                                │
         │        │ writes omit audit_events.      │                                │
   P1-11 │ HIGH   │ CONFIRMED — Tenant/FK          │ alembic_tenant/versions/tenant │ Replace with composite
         │        │ integrity gaps:                │ _baseline.py:5061,             │ (tenant_id, ...) FKs and
         │        │ tenant_users.person_id FK      │ alembic_tenant/versions/tenant │ unique constraints; add UNIQUE
         │        │ (people(id)),                  │ _baseline.py:7043,             │ (tenant_id, person_id,
         │        │ uq_tenant_users_person_id      │ alembic_tenant/versions/tenant │ role_code) on person_roles.
         │        │ ((person_id)),                 │ _baseline.py:7091,             │
         │        │ tenant_user_invites.tenant_use │ alembic_tenant/versions/tenant │
         │        │ r_id FK (tenant_users(id)),    │ _baseline.py:7301,             │
         │        │ and                            │ app/services/tenant_provisioni │
         │        │ people_documents.source_applic │ ng.py:266                      │
         │        │ ation_id FK                    │                                │
         │        │ (person_applications(id)) are  │                                │
         │        │ non-composite (missing         │                                │
         │        │ tenant_id); person_roles lacks │                                │
         │        │ UNIQUE (tenant_id, person_id,  │                                │
         │        │ role_code) (allowing duplicate │                                │
         │        │ roles despite ON CONFLICT DO   │                                │
         │        │ NOTHING in provisioning).      │                                │
   P1-12 │ HIGH   │ CONFIRMED — SQLAlchemy vs      │ app/models/person.py:175,      │ Align SQLAlchemy models 1:1
         │        │ Alembic schema drift: (a)      │ alembic_tenant/versions/tenant │ with tenant_baseline.py
         │        │ PersonRole.is_active has       │ _baseline.py:2807,             │ (especially
         │        │ server_default="true" vs       │ app/models/payee.py:35-121,    │ PersonRole.is_active,
         │        │ baseline DEFAULT false; (b)    │ alembic_tenant/versions/tenant │ CompensationProfile composite
         │        │ CompensationProfile.payee_id   │ _baseline.py:430-457,          │ RESTRICT FK, CHECK/UNIQUE
         │        │ ORM has                        │ app/models/people_document.py: │ constraints, and timezone-
         │        │ ForeignKey("payees.id",        │ 14-41,                         │ aware timestamps).
         │        │ ondelete="CASCADE") vs         │ app/models/tenant_audit.py:19  │
         │        │ baseline composite RESTRICT,   │                                │
         │        │ and omits                      │                                │
         │        │ uq_compensation_profiles_payee │                                │
         │        │ _effective_from + 5 CHECK      │                                │
         │        │ constraints; (c) Payee omits   │                                │
         │        │ uq_payees_tenant_id_id and     │                                │
         │        │ uses naive datetime.utcnow;    │                                │
         │        │ (d) AuditEvent, Person,        │                                │
         │        │ PeopleDocument omit DB         │                                │
         │        │ constraints/FKs/indexes in     │                                │
         │        │ __table_args__; (e)            │                                │
         │        │ TenantAuditLog.id is 32-bit    │                                │
         │        │ integer.                       │                                │
  ──────
  ### 1. Top 5 Critical Defects (Priority Order)

  1. Approval overwrites approver-picked employment/work fields (P1-01) — Approver's setup_employment /
  setup_work_details are written to people and then overwritten by applicant intake snapshot in the same transaction.
  2. Dual-source employment split-brain (P1-02) — people and person_work_details diverge across 4 write endpoints,
  causing person_compensation_setup and OO fuel pricing to misclassify workers.
  3. Audit session poisoning & non-atomic rollback (P1-09) — Best-effort write_audit_event has no savepoint (poisons
  caller session on failure), while emit_audit_event rolls back caller transactions.
  4. In-place mutation of compensation & approved applications (P1-04, P1-05) — Approved applications remain editable
  via /applications/{id}/compensation-setup; same-day CompensationProfile and Payee.worker_type are overwritten in
  place; first profile insert is unlocked; non-driver compensation is blocked.
  5. Composite tenant-FK / uniqueness & ORM-Alembic drift (P1-11, P1-12) — Missing UNIQUE (tenant_id, person_id,
  role_code), non-composite FKs on tenant_users/tenant_user_invites/people_documents, PersonRole.is_active default
  mismatch, and CompensationProfile CASCADE vs RESTRICT FK mismatch.

  ### 2. Required Owner Decisions Before Fixing

  1. Unified Employment ownership: Confirm moving all 10 employment/work/hire-date fields off people and
  person_work_details into a single HR/Onboarding Employment model (with person_work_details retired/migrated into
  it), and confirm whether driver-specific equipment flags remain optional role attributes inside it.
  2. Non-driver compensation: Define PayeeType and WorkerType enum values for non-drivers (e.g., STAFF/EMPLOYEE,
  W2_STAFF, CONTRACTOR_1099) and whether settlement_frequency should be required on input or default from a tenant-
  level payroll setting instead of BIWEEKLY.
  3. Compensation immutability rule: Confirm whether same-day edits on an unfinalized onboarding/initial profile may
  update in place vs requiring a strict append-only version (or timestamped effective_at) once approved.
  4. Phone-only invites & duplicate Person prevention: Decide whether phone-only invites must enforce phone
  uniqueness on people or require email/secondary identifier before approval.
  5. Audit canonicalization: Confirm retiring audit_log and tenant_audit_logs in favor of audit_events only, plus
  adding DB BEFORE UPDATE OR DELETE immutability triggers.

  ### 3. Safe Correction Sequence

  1. Database / Baseline & ORM Alignment (fresh tenant DB rebuild):
      • Align app/models/ (PersonRole, Payee, CompensationProfile, Person, TenantUser, TenantUserInvite,
      PeopleDocument, AuditEvent) with tenant_baseline.py.
      • Fix composite FKs (tenant_users, tenant_user_invites, people_documents), add UNIQUE (tenant_id, person_id,
      role_code) on person_roles, add PostgreSQL EXCLUDE USING gist on compensation_profiles ((tenant_id, payee_id)
      with =, daterange(effective_from, COALESCE(effective_to, 'infinity'), '[]') with &&), drop audit_log, add
      append-only DB trigger on audit_events (and people_hire_packets / approved person_applications if desired).
  2. Audit Reliability Layer (app/services/audit_events.py, app/services/people_directory/audit.py, app/utils/audit.
  py):
      • Wrap best_effort=True in begin_nested() savepoint; remove db.rollback() from emit_audit_event; stop
      tenant_audit_logs dual-write duplication and make audit_events required on lifecycle/compensation/employment
      mutations.
  3. Unified Employment & People Cleanup (app/models/person.py, person_work_details.py, app/routers/people_directory.
  py, app/routers/person_work_details.py):
      • Consolidate employment/work state under one Employment SoT; retire PUT /person-work-details/{id} bypass;
      point people_directory, person_compensation_setup, and person_oo_fuel_pricing to the single SoT.
  4. Hiring & Approval Transaction Hardening (app/routers/application_onboarding.py,
  app/services/people_directory/approval.py, app/services/person_application_setup.py):
      • Lock PUT /applications/{id}/compensation-setup for APPROVED applications; fix setup-vs-promotion ordering;
      move employee_number minting and document file copying to the end of pre-commit with compensating blob cleanup
      on failure; enforce phone/email duplicate checks.
  5. Compensation Service Hardening (app/services/person_compensation_setup.py,
  app/schemas/person_compensation_setup.py):
      • Lock Payee FOR UPDATE before reading/inserting CompensationProfile; remove hardcoded PayeeType.DRIVER and
      BIWEEKLY schema/DB default; enforce historical immutability.


  ### 4. Unverified Areas (Require Second Investigation)

  1. Tenant login provisioning & invite flows (TenantUser / TenantUserInvite routers/services beyond
  tenant_provisioning.py) — verify all writers for tenant_users.email_norm vs people.email sync and workspace_status
  transitions.
  2. Applicant-side DL/document endpoints & people_documents readers — verify every remaining endpoint in
  application_onboarding.py lines 1600–2039 (dl-confirm, dl-upload, token expiry/revocation) checks APPROVED/REJECTED
  locks.
  3. fuel_oo_pricing_rules & FuelOwnerOperatorPricingRule — verify whether effective-dated overlap checks
  (assert_proposed_oo_pricing_rule_no_overlap) have DB exclusion constraints or same-timestamp race risks.
  4. Other tenant_baseline.py tables outside People/Comp/Audit (e.g., loads, trips, fuel_transactions) — not audited
  in this token-limited scope.
````
