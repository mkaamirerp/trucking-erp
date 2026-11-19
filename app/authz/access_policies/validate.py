"""Matrix cell validation for RBAC admin API."""

from __future__ import annotations

from fastapi import HTTPException, status

from app.authz.access_policies.matrix_items import LOCKED_ITEM_IDS, MATRIX_ITEMS, CellValue


def validate_cell_value(item_id: str, value: str) -> CellValue:
    if item_id in LOCKED_ITEM_IDS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"detail": "Delete load cannot be granted", "code": "INVALID_MATRIX_ITEM"},
        )
    item = MATRIX_ITEMS.get(item_id)
    if item is None or item.item_type == "X":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"detail": f"Unknown matrix item {item_id!r}", "code": "INVALID_MATRIX_ITEM"},
        )
    if item.item_type == "L":
        if value not in ("None", "View", "Edit"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"detail": f"Invalid level {value!r} for {item_id}", "code": "INVALID_CELL_VALUE"},
            )
        return value  # type: ignore[return-value]
    if value not in ("Off", "On"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"detail": f"Invalid switch {value!r} for {item_id}", "code": "INVALID_CELL_VALUE"},
        )
    return value  # type: ignore[return-value]


def validate_limit_cap(item_id: str, cap: str) -> CellValue:
    item = MATRIX_ITEMS.get(item_id)
    if item is None or item.item_type == "X":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"detail": f"Unknown matrix item {item_id!r}", "code": "INVALID_MATRIX_ITEM"},
        )
    if item.item_type == "L":
        if cap not in ("None", "View", "Edit"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"detail": f"Invalid limit {cap!r} for {item_id}", "code": "INVALID_LIMIT"},
            )
        return cap  # type: ignore[return-value]
    if cap != "Off":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"detail": f"Switch limits must use Off for {item_id}", "code": "INVALID_LIMIT"},
        )
    return "Off"
