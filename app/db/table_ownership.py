"""Single source of truth: which database owns which table (Platform DB vs Tenant DB).

Owner direction 2026-11-21: every managed table is classified exactly once. Used by
  * alembic_platform/env.py and alembic_tenant/env.py (include_object so autogenerate never crosses the boundary),
  * tests/test_migration_boundary.py (hand-written migrations, models, empty-database builds).

Adding a table = adding it here in the same commit. An unclassified table fails autogenerate and the tests.
Never drop a data-bearing table to "clean up" this list: orphans stay listed (PLATFORM_PROTECTED) until the owner
approves a specific retirement.
"""
from __future__ import annotations

# alembic's own bookkeeping table exists in both databases.
INFRASTRUCTURE_TABLES = frozenset({"alembic_version"})

# ---- Platform DB: model-backed, actively used ----
PLATFORM_ACTIVE = frozenset({
    "signup_attempt_revocations",
    "platform_catalogue_versions",
    "platform_catalogue_prices",
    "platform_subscription_grants",
    "platform_billing_audit_events",
    "platform_subscription_terms",
    "platform_invoices",
    "platform_payments",
    "platform_payment_allocations",
    "platform_billing_seller",
    "platform_credit_notes",
    "platform_billing_notices",
    "platform_billing_settings",
    "global_booking_broker_aliases",
    "global_booking_broker_audit_events",
    "global_booking_broker_domains",
    "global_booking_broker_duplicate_candidates",
    "global_booking_broker_known_senders",
    "global_booking_broker_merge_previews",
    "global_booking_brokers",
    "onboarding_token_lookup",
    "platform_admin_auth_events",
    "platform_admin_login_challenges",
    "platform_admin_login_fail_streaks",
    "platform_admins",
    "platform_extraction_sanitized_patterns",
    "platform_gmail_mailbox_index",
    "platform_login_failure_events",
    "platform_login_otp_challenges",
    "platform_login_password_fail_streaks",
    "platform_login_unlock_step_up_pending",
    "platform_onboarding_payloads",
    "platform_otp_tokens",
    "platform_owner_profiles",
    "platform_security_events",
    "platform_subscriptions",
    "platform_tax_form_templates",
    "platform_tenants",
    "platform_users",
    "platform_workspace_intake_requests",
    "reserved_slugs",
    "tenant_integration_secrets",
})

# ---- Platform DB: PROTECTED LEGACY / ORPHAN tables. They exist only in installations that ran the old history (the
# ---- existing database); a fresh install (alembic_platform/versions/platform_baseline_0050.py) does not create them.
# ---- No model, no code uses them. Autogenerate never alters/drops them and data is never dropped; only an
# ---- owner-approved retirement task may remove one. Value = why it is protected.
PLATFORM_PROTECTED = {
    "plans": "no model; created by 0006; 0 rows; plan catalogue",
    "plan_features": "no model; created by 0006; 0 rows; FK to plans",
    "platform_audit_log": "no model; created by 0005; 0 rows; old audit log",
    "platform_workspace_claims": "no model; NO creating migration in the repo; old signup claims",
    "signup_attempts": "no model; NO creating migration in the repo; holds data (1 row on 2026-11-21)",
    "signup_otp_tokens": "no model; NO creating migration in the repo; old signup",
    "slug_reservations": "no model; NO creating migration in the repo; old signup",
}

PLATFORM_TABLES = PLATFORM_ACTIVE | frozenset(PLATFORM_PROTECTED)  # tables that may exist in a Platform DB (49)

# ---- Platform DB: tables that historical migrations created and later dropped (not in the live database).
# ---- Listed only so applied history stays classifiable; a NEW migration must never touch them.
PLATFORM_RETIRED = frozenset({
    "platform_company_profiles",  # dropped 0048
    "platform_tenant_members",  # dropped 0049
    "platform_tenant_user_map",  # dropped 0049
    "tenant_memberships",  # dropped 0049
    "user_invites",  # dropped 0049
    "tenant_subscriptions",  # created 0007, superseded by platform_subscriptions; not in the live database
})

# ---- Tenant DB: tables the tenant migration line creates ----
TENANT_CREATED = frozenset({
    "agreement_signatures",
    "application_access_tokens",
    "audit_events",
    "broker_aliases",
    "broker_contacts",
    "broker_domains",
    "broker_known_senders",
    "brokers",
    "company_profile",
    "compensation_agreements",
    "compensation_profiles",
    "customs_broker_contacts",
    "customs_brokers",
    "dispatch_trips",
    "domain_event_outbox",
    "driver_equipment_defaults",
    "email_intake_qr_extractions",
    "email_intake_review_events",
    "email_intake_reviews",
    "email_message_attachments",
    "email_messages",
    "email_threads",
    "equipment_current_attachments",
    "extraction_field_learning_events",
    "fleet_documents",
    "fuel_bvd",
    "fuel_bvd_field_correction",
    "fuel_bvd_import_stage",
    "fuel_bvd_stage_field_correction",
    "fuel_bvd_stage_row",
    "fuel_card_account_assignments",
    "fuel_charge_category",
    "fuel_extraction_corrections",
    "fuel_manual_entry_stage",
    "fuel_nationwide",
    "fuel_nationwide_field_correction",
    "fuel_nationwide_import_stage",
    "fuel_nationwide_stage_field_correction",
    "fuel_nationwide_stage_row",
    "fuel_oo_pricing_rules",
    "fuel_provider_category_mapping",
    "fuel_provider_connections",
    "fuel_source_batches",
    "fuel_source_controls",
    "fuel_transaction_classification_event",
    "fuel_transaction_financial_event",
    "fuel_transactions",
    "future_movement_plan_loads",
    "future_movement_plans",
    "load_commercial_evidence",
    "load_custody_events",
    "load_customs_snapshots",
    "load_dispatch_instructions",
    "load_notes",
    "load_pod_evidence",
    "load_stop_actions",
    "load_stops",
    "load_workspace_drafts",
    "loads",
    "payee_bank_accounts",
    "payees",
    "people",
    "people_document_files",
    "people_document_upload_tokens",
    "people_documents",
    "people_hire_packets",
    "person_applications",
    "person_credentials",
    "person_phones",
    "person_tax_claims",
    "person_roles",
    "person_work_details",
    "rbac_member_limits",
    "rbac_member_policies",
    "rbac_policies",
    "rbac_policy_cells",
    "email_delivery_reports",
    "email_send_attempts",
    "email_send_payloads",
    "email_send_recipients",
    "email_send_requests",
    "email_template_versions",
    "email_templates",
    "mailbox_connection_configs",
    "mailbox_connections",
    "mailbox_credential_generations",
    "mailbox_intake_authorizations",
    "mailbox_module_routes",
    "tenant_company_email_mappings",
    "tenant_company_mailbox_access",
    "tenant_company_mailboxes",
    "tenant_dispatch_numbering",
    "tenant_email_accounts",
    "tenant_email_event_settings",
    "tenant_email_mailboxes",
    "tenant_email_settings",
    "whatsapp_accounts",
    "whatsapp_messages",
    "tenant_load_number_periods",
    "tenant_user_invites",
    "tenant_users",
    "terminals",
    "toll_file_source_rows",
    "toll_manual_entry_stages",
    "toll_pdf_review_field_corrections",
    "toll_pdf_review_rows",
    "toll_pdf_statement_review",
    "toll_source_batches",
    "toll_transactions",
    "trailer_unit_number_history",
    "trailers",
    "trip_loads",
    "trips",
    "truck_ownership_history",
    "truck_unit_number_history",
    "trucks",
})

# ---- Tenant DB: MODELS AWAITING APPROVAL. These tables have an ORM model but NO approved migration (Compensation /
# ---- Payroll / Settlements are still being designed; owner rule 2026-11-21). A model existing in code does NOT make a
# ---- table approved. They are Tenant-owned, are not required to exist in any database, and must not be created just to
# ---- make a schema comparison pass. (2026-11-21: nine unreferenced models of this group were deleted from code.) When the design is approved the table moves to TENANT_CREATED in the same commit
# ---- as its Tenant migration; if the design drops it, it moves to TENANT_RETIRED (or is deleted from here with its
# ---- model). Nothing else in the migration architecture changes.
TENANT_AWAITING_APPROVAL: frozenset[str] = frozenset()  # empty on 2026-11-21: the 5 payroll models were removed with pay_runs.py

TENANT_TABLES = TENANT_CREATED | TENANT_AWAITING_APPROVAL

# ---- Tenant DB: tables that EXIST (created by migrations) whose model has been changed ahead of the database for the
# ---- Compensation/Payroll redesign. Autogenerate does not compare them until the design is approved and its migration
# ---- written (then remove the table from this set in the same commit).
TENANT_MODEL_AHEAD_PENDING_DESIGN: frozenset[str] = frozenset()  # empty on 2026-11-21

# ---- Tenant DB: tables historical tenant migrations created and later dropped (People / Driver-is-a-role cleanup,
# ---- legacy lanes, Load Lab). Not in a freshly built or live tenant database. A NEW migration must never touch them.
TENANT_RETIRED = frozenset({
    "driver_document_files", "driver_documents", "driver_onboarding_submissions", "driver_person_extensions",
    "driver_phones", "driver_phones_old", "driver_profiles", "drivers", "employee_roles", "employees",
    "load_lab_extraction_runs", "load_lab_field_learning_events", "load_lab_promote_audits",
    "tenant_workspace_members", "tenants", "user_roles", "users",
    "tenant_company_email_settings",  # renamed tenant_company_mailboxes by em02 (2026-12-12)
    "permissions", "role_permissions", "roles",  # old seed tables (tenant_id=1), not in tenant_baseline
    "pay_runs", "pay_run_items", "pay_periods", "pay_profiles", "pay_entries",  # removed 2026-11-21 with the payroll routers; payroll is being redesigned
})

# Runtime-named history tables: migration b8f9cfe34f1b renames `employees` to employees_legacy_<UTC date> at run time and
# g2b3c4d5e6f7 drops every employees_legacy_* table. They exist only between those two revisions.
TENANT_RETIRED_PREFIXES = ("employees_legacy_",)

PLATFORM_HISTORY = PLATFORM_TABLES | PLATFORM_RETIRED  # what a Platform revision may mention
TENANT_HISTORY = TENANT_TABLES | TENANT_RETIRED  # what a Tenant revision may mention

ALL_CLASSIFIED = PLATFORM_HISTORY | TENANT_HISTORY | INFRASTRUCTURE_TABLES


def owner_of(table: str) -> str | None:
    """'platform', 'tenant', 'infrastructure', or None when the table is unclassified."""
    if table in INFRASTRUCTURE_TABLES:
        return "infrastructure"
    if table.startswith(TENANT_RETIRED_PREFIXES):
        return "tenant"
    if table in PLATFORM_HISTORY:
        return "platform"
    if table in TENANT_HISTORY:
        return "tenant"
    return None


assert not (PLATFORM_HISTORY & TENANT_HISTORY), "a table cannot be both Platform and Tenant"
