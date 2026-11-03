# RBAC known gaps (Step 1 foundation)

This document records **current resolver behaviour** that is intentional for Step 1 but insufficient for fine-grained product rules. These are not bugs to hide in tests; they are tracked gaps until catalog/enforcement work is approved.

## Gap A — Rates vs load commercial edit

**Symptom:** Matrix row **Rates & revenue** (`l_rates`) can be set to **View**, but effective access can still include `loads.records/update`.

**Cause:** `l_rates` and **Stops & appointments** (`l_stops`) both map to the same capability pairs (view: `loads.records/view`, `loads.custody/view`; edit extra: `loads.records/update`). There is **no separate rates capability** in the Phase 1 catalog.

**Direction:** Add a dedicated rates capability (or field-level enforcement at load update) and bind `l_rates` to it; enforce where rate fields change.

**Test:** `test_known_gap_rates_not_enforceable`

## Gap B — Equipment confirm vs fleet edit

**Symptom:** Switch **Confirm equipment** (`d_equip`) and **Trucks & trailers** Edit (`d_fleet`) both grant `assets.trucks/manage`.

**Cause:** Equipment confirm routes are bound to `assets.trucks/manage` in the route inventory; there is no separate confirm capability.

**Direction:** Split confirm/hook/drop into its own capability when approved, or accept shared manage with UI gating only.

**Test:** `test_known_gap_equipment_overlap`

## Gap C — Mileage & hours → payroll entries

**Symptom:** **Mileage & hours** (`y_mile`) maps to `payroll.entries/view` and `payroll.entries/manage`.

**Cause:** Payroll module catalog uses `payroll.entries` for entry lines; no distinct mileage/hours capability exists today.

**Direction:** Confirm with payroll module owners whether mileage/hours should stay on `payroll.entries` or gain a dedicated pair later.

## `include_admin_only` safety

`MemberPolicySnapshot.include_admin_only` grants the three admin-only catalog pairs (`tenant.admin/access`, `tenant.full_access/access`, `payroll.periods/open_close`). It must **only** be set when loading the system **Admin** policy (see `app/authz/rbac_load.py`) or when resolving an admin membership role — **never from request/client input**.
