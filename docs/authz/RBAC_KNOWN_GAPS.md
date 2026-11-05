# RBAC known enforcement gaps (Step 4)

Stored policy enforcement (`RBAC_POLICY_ENFORCEMENT=1`) only gates the existing **Loads** and **Dispatch S0 pilot** capabilities. The matrix catalog may list additional pairs that are **not** separately enforceable on routes yet.

Documented gaps (no dedicated route gate in Step 4):

| Topic | Notes |
|-------|--------|
| **Rates view-only vs edit** | Matrix cell `l_rates` exists; loads pilot uses coarse `loads.records` view/create/update — not a separate “rates-only” capability. |
| **Confirm equipment** | No distinct capability pair wired to a dedicated confirm-equipment mutator in Step 4. |
| **Mileage & hours** | Matrix item `y_mile` / payroll-related cells are not backed by separate HTTP gates in Step 4. |

Do not add new capability names or routes in Step 4 without an owner-approved contract change.
