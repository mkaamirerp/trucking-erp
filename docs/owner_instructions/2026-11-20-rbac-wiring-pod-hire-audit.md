# Owner instruction: RBAC wiring fixes — POD, hire packets, audit history (verbatim)

Status: DONE 2026-11-20 (see INDEX for the two deviations)

TASK: RBAC wiring fixes — POD, hire packets, audit history (3 items)

Branch: people-slice-1. First: git pull (latest is 247ca3f, ROLES.md Payroll Admin).
Scope: only the edits below. No other bindings, no role changes, no UI changes.

1. POD + rate con PDF → own permissions
 a) app/authz/modules/loads.py — add to CATALOG.capabilities (after loads.documents/confirm):
      _spec("loads.documents", "view", "read", "Open/download the rate confirmation PDF."),
      _spec("loads.pod", "view", "read", "List and download POD files."),
      _spec("loads.pod", "add", "operational", "Upload POD."),
 b) app/authz/routes.py — in the loads block (next to the loads.notes binds) add:
      _bind("GET",  f"{_API}/loads/{{load_id}}/pod", "loads", "loads.pod", "view", "read", None),
      _bind("GET",  f"{_API}/loads/{{load_id}}/pod/{{pod_id}}/file", "loads", "loads.pod", "view", "read", None),
      _bind("POST", f"{_API}/loads/{{load_id}}/pod", "loads", "loads.pod", "add", "write", None),
      _bind("GET",  f"{_API}/loads/{{load_id}}/rate-confirmation-pdf", "loads", "loads.documents", "view", "read", None),
 c) app/authz/access_policies/matrix_items.py — no new matrix row:
      _load_commercial_view(): add _pair("loads.pod","view") and _pair("loads.documents","view")
      _load_commercial_edit_extra(): add _pair("loads.pod","add")

2. Hire packets → own permission
 a) app/authz/modules/people.py — add after people.audit:
      _spec("people.hire_packets", "view", "admin", "admin",
            "Frozen hire packet and its files (licence, drug test, other hire documents).",
            enforcement_approval="owner_required"),
 b) app/authz/routes.py lines 306-307 — change "people.directory", "view" to "people.hire_packets", "view"
    on both hire-packets routes (keep "read", "admin_sensitive").
 c) matrix_items.py — item "p_docs": view_pairs add _pair("people.hire_packets","view").

3. Audit history → load only
 app/routers/audit_events.py — replace _require_entity_audit_access body with:
      if (entity_type or "").strip().lower() != "load":
          raise HTTPException(status_code=400, detail="Only entity_type=load is supported.")
      return await _require_load_records_view(user=user, tenant_id=tenant_id)
 (import HTTPException from fastapi.) Update the binding note in routes.py to
 "Load history only; other entity types are refused (400)."

4. Prospective policy — app/authz/casbin/policy_prospective.csv
 Add rows with the same subjects as an existing pair:
   loads.documents/view and loads.pod/view  → same subjects as loads.notes/view
   loads.pod/add                            → same subjects as loads.notes/create
   people.hire_packets/view                 → same subjects as people.audit/view

5. Check
 - tools/run_tests.sh on the authz/rbac tests (test_rbac_matrix_catalog, test_authz_*). Fix only
   count/list assertions these new capabilities break. Report anything else, don't change it.
 - Rebuild + restart, then docker image prune -f.
 - On demo, end to end: open a load → History panel shows events; POD list opens; rate con PDF
   opens inline. Open a person in People → hire packet opens.
   GET /api/v1/audit-events/by-entity?entity_type=person&entity_id=1 → 400.

6. You are authorized to git commit and git push to people-slice-1 (not main).
   End with one short report: commit hash, test result, the demo checks, anything not done.
