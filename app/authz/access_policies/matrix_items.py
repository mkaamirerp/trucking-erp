"""Roles matrix item → capability mapping (Step 1). Not enforced on routes yet."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.authz.catalog import CAPABILITIES

ItemType = Literal["L", "S", "X"]
LevelValue = Literal["None", "View", "Edit"]
SwitchValue = Literal["Off", "On"]
CellValue = LevelValue | SwitchValue

# FLAG A: no separate field-level rate capability; l_stops and l_rates share load record/custody mapping.
# FLAG B: equipment confirm routes use assets.trucks/manage (POST …/equipment-state, …/confirm-current).
# FLAG C: mileage/hours maps to payroll.entries (view/manage).

LOCKED_ITEM_IDS: frozenset[str] = frozenset({"l_delete"})


@dataclass(frozen=True)
class MatrixItem:
    id: str
    area: str
    name: str
    description: str
    item_type: ItemType
    view_pairs: tuple[tuple[str, str], ...] = ()
    edit_extra_pairs: tuple[tuple[str, str], ...] = ()
    switch_on_pairs: tuple[tuple[str, str], ...] = ()

    def pairs_for_value(self, value: CellValue) -> frozenset[tuple[str, str]]:
        if self.item_type == "X":
            return frozenset()
        if self.item_type == "S":
            return frozenset(self.switch_on_pairs if value == "On" else ())
        if value == "None":
            return frozenset()
        if value == "View":
            return frozenset(self.view_pairs)
        if value == "Edit":
            return frozenset(self.view_pairs + self.edit_extra_pairs)
        raise ValueError(f"invalid level {value!r} for {self.id}")


def _pair(resource: str, action: str) -> tuple[str, str]:
    key = (resource, action)
    if key not in CAPABILITIES:
        raise ValueError(f"capability not in catalog: {resource}/{action}")
    return key


def _load_commercial_view() -> tuple[tuple[str, str], ...]:
    return (
        _pair("loads.records", "view"),
        _pair("loads.custody", "view"),
        _pair("loads.pod", "view"),
        _pair("loads.documents", "view"),
    )


def _load_commercial_edit_extra() -> tuple[tuple[str, str], ...]:
    return (_pair("loads.records", "update"), _pair("loads.pod", "add"))


CATALOG = (
    MatrixItem(
        "l_stops",
        "Loads",
        "Stops & appointments",
        "Pickup and delivery details, appointment times",
        "L",
        view_pairs=_load_commercial_view(),
        edit_extra_pairs=_load_commercial_edit_extra(),
    ),
    MatrixItem(
        "l_rates",
        "Loads",
        "Rates & revenue",
        "Carrier rate and customer rate",
        "L",
        view_pairs=_load_commercial_view(),
        edit_extra_pairs=_load_commercial_edit_extra(),
    ),
    MatrixItem(
        "l_broker",
        "Loads",
        "Broker & contacts",
        "Broker, reference numbers, contact details",
        "L",
        view_pairs=_load_commercial_view(),
        edit_extra_pairs=_load_commercial_edit_extra(),
    ),
    MatrixItem(
        "l_notes",
        "Loads",
        "Internal notes",
        "Notes visible to your team only",
        "L",
        view_pairs=(_pair("loads.notes", "view"),),
        edit_extra_pairs=(_pair("loads.notes", "create"),),
    ),
    MatrixItem(
        "l_create",
        "Loads",
        "Create loads",
        "Start a new draft load",
        "S",
        switch_on_pairs=(_pair("loads.records", "create"),),
    ),
    MatrixItem(
        "l_ready",
        "Loads",
        "Mark ready",
        "Move a complete draft to ready",
        "S",
        switch_on_pairs=(_pair("loads.records", "mark_ready"),),
    ),
    MatrixItem(
        "l_parse",
        "Loads",
        "Parse rate confirmations",
        "Upload a PDF to fill in a load automatically",
        "S",
        switch_on_pairs=(_pair("loads.documents", "parse"),),
    ),
    MatrixItem(
        "l_customs",
        "Loads",
        "Confirm customs snapshot",
        "Freezes the customs broker details on a load",
        "S",
        switch_on_pairs=(_pair("loads.documents", "confirm"),),
    ),
    MatrixItem(
        "l_cancel",
        "Loads",
        "Cancel load",
        "Cancels the load and keeps its history",
        "S",
        switch_on_pairs=(_pair("loads.records", "cancel"),),
    ),
    MatrixItem(
        "l_delete",
        "Loads",
        "Delete load",
        "Not available. Loads are cancelled, never deleted.",
        "X",
    ),
    MatrixItem(
        "d_board",
        "Dispatch",
        "Dispatch board",
        "See and plan loads and trips on the board",
        "L",
        view_pairs=(_pair("dispatch.board", "view"),),
    ),
    MatrixItem(
        "d_fleet",
        "Dispatch",
        "Trucks & trailers",
        "Fleet list, equipment status and yard placement",
        "L",
        view_pairs=(
            _pair("assets.fleet", "view"),
            _pair("assets.trucks", "view"),
            _pair("assets.trailers", "view"),
        ),
        edit_extra_pairs=(
            _pair("assets.trucks", "manage"),
            _pair("assets.trailers", "manage"),
        ),
    ),
    MatrixItem(
        "d_equip",
        "Dispatch",
        "Confirm equipment",
        "Confirm driver on truck, hook and drop trailers",
        "S",
        switch_on_pairs=(_pair("assets.trucks", "manage"),),
    ),
    MatrixItem(
        "t_plan",
        "Trips",
        "Trips",
        "See trips, create and edit operational trips",
        "L",
        view_pairs=(_pair("trips.records", "view"),),
        edit_extra_pairs=(
            _pair("trips.records", "create"),
            _pair("trips.membership", "manage"),
        ),
    ),
    MatrixItem(
        "t_assign",
        "Trips",
        "Assign driver & equipment",
        "Includes proceeding on warnings. A reason is recorded.",
        "S",
        switch_on_pairs=(_pair("trips.assignment", "manage"),),
    ),
    MatrixItem(
        "t_sched",
        "Trips",
        "Change schedule & movement plan",
        "Planned start, expected completion, origin and destination",
        "S",
        switch_on_pairs=(_pair("trips.schedule", "manage"),),
    ),
    MatrixItem(
        "t_exec",
        "Trips",
        "Start & complete trips",
        "Execution signals and trip completion",
        "S",
        switch_on_pairs=(
            _pair("trips.execution", "signal"),
            _pair("trips.records", "complete"),
        ),
    ),
    MatrixItem(
        "t_cust",
        "Trips",
        "Custody changes",
        "Take, accept and hand off load custody",
        "S",
        switch_on_pairs=(_pair("trips.custody", "transition"),),
    ),
    MatrixItem(
        "t_cancel",
        "Trips",
        "Cancel trip",
        "Cancels the trip and keeps its history",
        "S",
        switch_on_pairs=(_pair("trips.records", "cancel"),),
    ),
    MatrixItem(
        "y_runs",
        "Payroll",
        "Payroll & settlements",
        "Pay runs, periods and settlement documents",
        "L",
        view_pairs=(
            _pair("payroll.runs", "view"),
            _pair("payroll.periods", "view"),
            _pair("payroll.settlement", "view"),
            _pair("payroll.documents", "view"),
        ),
        edit_extra_pairs=(
            _pair("payroll.runs", "manage"),
            _pair("payroll.periods", "update"),
        ),
    ),
    MatrixItem(
        "y_comp",
        "Payroll",
        "Driver pay & compensation",
        "Rates, pay setup and deductions",
        "L",
        view_pairs=(
            _pair("people.compensation", "view"),
            _pair("payroll.profiles", "view"),
        ),
        edit_extra_pairs=(
            _pair("people.compensation", "manage"),
            _pair("payroll.profiles", "manage"),
        ),
    ),
    MatrixItem(
        "y_mile",
        "Payroll",
        "Mileage & hours",
        "Driver miles and hours worked",
        "L",
        view_pairs=(_pair("payroll.entries", "view"),),
        edit_extra_pairs=(_pair("payroll.entries", "manage"),),
    ),
    MatrixItem(
        "f_fuel",
        "Fuel",
        "Fuel transactions",
        "Fuel card activity and adjustments",
        "L",
        view_pairs=(
            _pair("fuel.review", "view"),
            _pair("fuel.reconciliation", "view"),
        ),
        edit_extra_pairs=(
            _pair("fuel.review", "manage"),
            _pair("fuel.reconciliation", "run"),
        ),
    ),
    MatrixItem(
        "f_setup",
        "Fuel",
        "Fuel providers & setup",
        "Provider connections and card rules",
        "L",
        view_pairs=(_pair("fuel.providers", "view"),),
        edit_extra_pairs=(
            _pair("fuel.providers", "manage"),
            _pair("fuel.providers", "sync"),
            _pair("fuel.providers", "test_connection"),
        ),
    ),
    MatrixItem(
        "f_tolls",
        "Fuel",
        "Toll records",
        "Toll activity and review",
        "L",
        view_pairs=(_pair("tolls.records", "view"),),
        edit_extra_pairs=(_pair("tolls.manual", "manage"),),
    ),
    MatrixItem(
        "f_tollimp",
        "Fuel",
        "Import & review tolls",
        "Upload statements and match tolls to trips",
        "S",
        switch_on_pairs=(
            _pair("tolls.imports", "manage"),
            _pair("tolls.review", "manage"),
        ),
    ),
    MatrixItem(
        "p_names",
        "People",
        "Driver names & contact",
        "Enough to pick a driver for a trip",
        "L",
        view_pairs=(
            _pair("people.driver_roster", "view"),
            _pair("people.directory", "view"),
        ),
        edit_extra_pairs=(
            _pair("people.driver_roster", "manage"),
            _pair("people.directory", "manage"),
        ),
    ),
    MatrixItem(
        "p_docs",
        "People",
        "Driver documents",
        "Licences, medicals and uploads",
        "L",
        view_pairs=(_pair("people.documents", "view"), _pair("people.hire_packets", "view")),
        edit_extra_pairs=(_pair("people.documents", "manage"),),
    ),
    MatrixItem(
        "p_prof",
        "People",
        "Driver profile & onboarding",
        "Applications, approvals and profile edits",
        "L",
        view_pairs=(_pair("people.driver_roster", "view"),),
        edit_extra_pairs=(_pair("people.credentials", "manage"),),
    ),
    MatrixItem(
        "a_users",
        "Admin",
        "Users & invitations",
        "Invite people and assign policies",
        "L",
        view_pairs=(_pair("people.account", "list"),),
        edit_extra_pairs=(
            _pair("people.account", "invite"),
            _pair("people.account", "remove"),
            _pair("people.account", "suspend"),
            _pair("people.account", "reactivate"),
            _pair("people.account", "resend_invite"),
            _pair("people.signin_security", "unlock_sign_in"),
        ),
    ),
    MatrixItem(
        "a_roles",
        "Admin",
        "Roles & permissions",
        "This screen",
        "L",
        view_pairs=(_pair("people.role_configuration", "view"),),
        edit_extra_pairs=(_pair("people.role_configuration", "manage"),),
    ),
    MatrixItem(
        "a_set",
        "Admin",
        "Workspace settings",
        "Company details and integrations",
        "L",
        view_pairs=(
            _pair("tenant.company", "view"),
            _pair("people.signin_security", "view"),
            _pair("tenant.broker_intake", "view"),
        ),
        edit_extra_pairs=(
            _pair("tenant.company", "manage"),
            _pair("tenant.broker_intake", "manage"),
        ),
    ),
    MatrixItem(
        "a_audit",
        "Admin",
        "Audit history",
        "View the workspace audit log",
        "L",
        view_pairs=(_pair("people.audit", "view"),),
    ),
)

MATRIX_ITEMS: dict[str, MatrixItem] = {item.id: item for item in CATALOG}
assert len(MATRIX_ITEMS) == 33


def default_cell_value(item: MatrixItem) -> CellValue:
    return "None" if item.item_type == "L" else "Off"


def pairs_reachable_from_matrix_items() -> frozenset[tuple[str, str]]:
    out: set[tuple[str, str]] = set()
    for item in CATALOG:
        if item.item_type == "X":
            continue
        if item.item_type == "L":
            out.update(item.view_pairs)
            out.update(item.view_pairs + item.edit_extra_pairs)
        else:
            out.update(item.switch_on_pairs)
    return frozenset(out)


ADMIN_ONLY_CAPABILITY_PAIRS: frozenset[tuple[str, str]] = frozenset(CAPABILITIES) - pairs_reachable_from_matrix_items()

SYSTEM_ADMIN_POLICY_NAME = "Admin"
