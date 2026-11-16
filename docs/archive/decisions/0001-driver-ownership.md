# Decision 0001: Driver Ownership / Category

> [!NOTE]
> **HISTORICAL ARCHIVE — CONTEXT FOR PEOPLE DIRECTORY ROLES**
> Everyone in the company directory is a `Person`. Driver is an occupational role (`person_roles`) and an owner-operator is a driver associated with an asset ownership record.
> Living Authority: [`docs/shared/product/PEOPLE_DIRECTORY_AND_ROLES.md`](../../shared/product/PEOPLE_DIRECTORY_AND_ROLES.md) and [`docs/assets_fleet/MASTER.md`](../../assets_fleet/MASTER.md).

**Status:** ARCHIVED / HISTORICAL (Dec 2025)  
**Context:** Fleets need to distinguish company drivers vs owner-operators for payroll/settlements and reporting.

## Decision
Use a string category field (not boolean):
- `driver_category`: `company` | `owner_operator`

## Rationale
- Boolean cannot scale (leased-on, contractor, etc.)
- Clear input to payroll module

## Implications
- Payroll/settlements will branch logic based on `driver_category`
- UI may hide it but backend must store it

