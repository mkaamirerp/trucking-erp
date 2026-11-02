"""Locked trip-number rules — see docs/load_trip/MASTER.md."""

# API error code: generic Load PATCH must not create new transitions into dispatched (Slice 1+).
# Load.status = dispatched is legacy board/mint vocabulary. New trip execution must use explicit
# Trip assignment, TripLoad membership, and future package / execution endpoints.
LEGACY_LOAD_STATUS_DISPATCH_DEPRECATED = "LEGACY_LOAD_STATUS_DISPATCH_DEPRECATED"

# Issue 0A writer freeze: Load create/PATCH may only write commercial/readiness statuses.
# Legacy operational values remain readable on historical rows (LoadResponse) but are never written
# through Load APIs; operational lifecycle and equipment belong to Trip.
LOAD_WRITABLE_STATUSES = frozenset({"draft", "ready"})
LEGACY_LOAD_OPERATIONAL_STATUSES = frozenset(
    {
        "unassigned",
        "assigned",
        "dispatched",
        "arrived_pickup",
        "in_transit",
        "arrived_delivery",
        "delivered",
        "issue_hold",
    }
)
LOAD_ASSIGNMENT_FIELDS = ("driver_id", "truck_id", "trailer_id")

LEGACY_LOAD_ASSIGNMENT_DEPRECATED = "LEGACY_LOAD_ASSIGNMENT_DEPRECATED"
LOAD_CREATE_STATUS_MUST_BE_DRAFT = "LOAD_CREATE_STATUS_MUST_BE_DRAFT"
# Issue 3: draft→ready must use POST /loads/{load_id}/mark-ready (authoritative readiness + CAS).
LOAD_STATUS_READY_USE_MARK_READY_ENDPOINT = "LOAD_STATUS_READY_USE_MARK_READY_ENDPOINT"
# Issue I12: planned TripLoad membership requires Load.status = ready.
LOAD_NOT_READY_FOR_TRIP = "LOAD_NOT_READY_FOR_TRIP"
# Issue I5: cancelled commercial loads cannot activate on a Trip.
LOAD_COMMERCIALLY_CANCELLED = "LOAD_COMMERCIALLY_CANCELLED"

# Issue I15 — assignment immutability while executing.
TRIP_ASSIGNMENT_LOCKED_IN_PROGRESS = "TRIP_ASSIGNMENT_LOCKED_IN_PROGRESS"

# Issue I16 — Decision 10 schedule overlap on assignment.
TRIP_ASSIGNMENT_SCHEDULE_OVERLAP = "TRIP_ASSIGNMENT_SCHEDULE_OVERLAP"
# OME F-01 — committed assigned trips with overlapping bounded schedules on same resource.
TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP = "TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP"
# OME F-01 — second in_progress trip cannot claim the same driver/truck/trailer.
TRIP_EXECUTION_RESOURCE_CONFLICT = "TRIP_EXECUTION_RESOURCE_CONFLICT"
# Dispatcher authority — trip plan vs another assigned/in_progress trip on same trailer (schedule may be incomplete).
TRIP_TRAILER_PEER_ASSIGNMENT = "TRIP_TRAILER_PEER_ASSIGNMENT"
# Dispatcher authority — trip assignment truck differs from confirmed physical trailer hook (plan only; not EQ02).
TRAILER_PHYSICAL_PLANNING_MISMATCH = "TRAILER_PHYSICAL_PLANNING_MISMATCH"
# Revalidation failed between conflict preview and override submit.
OPERATIONAL_OVERRIDE_STALE = "OPERATIONAL_OVERRIDE_STALE"

# F-01-D5: T2 and in-progress assignment lock are never override-eligible.
TRIP_ASSIGNMENT_OPERATIONAL_OVERRIDE_ELIGIBLE_CODES = frozenset(
    {
        TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP,
        TRIP_ASSIGNMENT_SCHEDULE_OVERLAP,
        TRIP_TRAILER_PEER_ASSIGNMENT,
        TRAILER_PHYSICAL_PLANNING_MISMATCH,
    }
)
TRIP_ASSIGNMENT_OVERRIDE_AUDIT_ACTION = "trip_assignment_operational_override"
# Explicit Load PATCH status outside LOAD_WRITABLE_STATUSES (e.g. null); loads.status is NOT NULL.
LOAD_STATUS_NOT_WRITABLE = "LOAD_STATUS_NOT_WRITABLE"
# Rows still holding a legacy operational status cannot change status via Load PATCH (Issue 0B migrates them).
LEGACY_LOAD_STATUS_TRANSITION_BLOCKED = "LEGACY_LOAD_STATUS_TRANSITION_BLOCKED"

# V1 legacy: mint path historically keyed off load entering this status (generic PATCH). Load PATCH no
# longer mints or cancels (Issue 0A); constant kept for legacy readers and dispatch_trips helpers.
TRIP_ALLOCATED_AT_LOAD_STATUS = "dispatched"

# Active trip is cancelled + load read-model cleared ONLY when leaving `dispatched` for a pre-dispatch
# pool status. Forward/lateral ops (in_transit, delivered, issue_hold, assigned, etc.) MUST NOT cancel.
# Keep in sync with docs/load_trip/MASTER.md §6–§7 / Appendix A.
PRE_DISPATCH_TRIP_CANCEL_STATUSES = frozenset({"draft", "ready", "unassigned"})

DISPATCH_TRIP_STATUS_ACTIVE = "active"
DISPATCH_TRIP_STATUS_CANCELLED = "cancelled"

# Trip container (trips.status) — operational lifecycle; not the same as dispatch_trips.status strings.
TRIP_CONTAINER_STATUS_PLANNED = "planned"
TRIP_CONTAINER_STATUS_ASSIGNED = "assigned"
TRIP_CONTAINER_STATUS_IN_PROGRESS = "in_progress"
TRIP_CONTAINER_STATUS_COMPLETED = "completed"
TRIP_CONTAINER_STATUS_CANCELLED = "cancelled"

JOB_TYPE_FREIGHT_LOAD = "freight_load"
# Dispatch CP3: operational trips without commercial Load membership.
JOB_TYPE_EMPTY_TRAILER = "empty_trailer"
JOB_TYPE_YARD_MOVE = "yard_move"
JOB_TYPE_TRUCK_REPOSITION = "truck_reposition"

OPERATIONAL_MOVEMENT_JOB_TYPES = frozenset(
    {
        JOB_TYPE_EMPTY_TRAILER,
        JOB_TYPE_YARD_MOVE,
        JOB_TYPE_TRUCK_REPOSITION,
    }
)
ALLOWED_TRIP_JOB_TYPES = frozenset({JOB_TYPE_FREIGHT_LOAD, *OPERATIONAL_MOVEMENT_JOB_TYPES})

INVALID_TRIP_JOB_TYPE = "INVALID_TRIP_JOB_TYPE"
LOADS_NOT_ALLOWED_FOR_MOVEMENT_TRIP = "LOADS_NOT_ALLOWED_FOR_MOVEMENT_TRIP"
MOVEMENT_ORIGIN_DESTINATION_REQUIRED = "MOVEMENT_ORIGIN_DESTINATION_REQUIRED"
TRIP_MOVEMENT_PLAN_AUDIT_ACTION = "trip_movement_plan"

# trip_loads.status_within_trip
TRIP_LOAD_STATUS_WITHIN_PLANNED = "planned"
TRIP_LOAD_STATUS_WITHIN_ACTIVE = "active"
TRIP_LOAD_STATUS_WITHIN_COMPLETED = "completed"
TRIP_LOAD_STATUS_WITHIN_REMOVED = "removed"

# OPEN membership: planned|active AND completed_at IS NULL AND removed_at IS NULL
TRIP_LOAD_OPEN_STATUSES = (
    TRIP_LOAD_STATUS_WITHIN_PLANNED,
    TRIP_LOAD_STATUS_WITHIN_ACTIVE,
)

TRIP_NUMBER_PREFIX_MIN_LEN = 2
TRIP_NUMBER_PREFIX_MAX_LEN = 16
TRIP_NUMERIC_WIDTH = 5
DEFAULT_NEXT_TRIP_NUMERIC = 10_001

TRIP_NUMBER_PREFIX_NOT_CONFIGURED = "TRIP_NUMBER_PREFIX_NOT_CONFIGURED"
DISPATCH_RESOURCES_REQUIRED = "DISPATCH_RESOURCES_REQUIRED"
