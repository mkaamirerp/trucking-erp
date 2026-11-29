"""Request/response models for RBAC admin API."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class MatrixItemOut(BaseModel):
    id: str
    area: str
    name: str
    description: str
    type: str
    tag: str | None = None
    known_gap: bool = False


class KnownGapOut(BaseModel):
    id: str
    item_id: str
    summary: str


class PolicyOut(BaseModel):
    id: int
    name: str
    description: str | None
    kind: str
    locked: bool
    cells: dict[str, str]
    member_count: int
    updated_at: datetime


class MatrixResponse(BaseModel):
    items: list[MatrixItemOut]
    policies: list[PolicyOut]
    known_gaps: list[KnownGapOut]


class SeedResponse(BaseModel):
    created: list[str]


class CreatePolicyIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    description: str | None = None
    copy_from_policy_id: int = Field(..., ge=1)


class UpdatePolicyIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = None
    cells: dict[str, str] | None = None
    expected_updated_at: datetime


class MemberOut(BaseModel):
    member_source: str
    member_id: int
    name: str
    email: str
    role: str | None
    bypass: bool
    policy_ids: list[int]
    limits: dict[str, str]


class SetMemberPoliciesIn(BaseModel):
    policy_ids: list[int]


class SetMemberLimitsIn(BaseModel):
    limits: dict[str, str]


class EffectiveItemResponse(BaseModel):
    value: str
    capped: bool
    source_policies: list[str]


class EffectiveResponse(BaseModel):
    items: dict[str, EffectiveItemResponse]
    capability_pairs: list[list[str]]
    sources: dict[str, list[str]] | None = None


class RbacAuditEntryOut(BaseModel):
    id: int
    event_at: datetime
    actor_label: str
    action: str
    summary: str
    entity_label: str


class RbacAuditListResponse(BaseModel):
    items: list[RbacAuditEntryOut]


class BackfillPlanEntryOut(BaseModel):
    member_source: str
    member_id: int
    name: str
    email: str
    role: str | None
    policy_name: str


class BackfillResponse(BaseModel):
    dry_run: bool
    plan: list[BackfillPlanEntryOut]
    attached_count: int


class MemberPersonResponse(BaseModel):
    linked: bool
    person_id: int | None = None
    name: str | None = None
    roles: list[str] = Field(default_factory=list)
    driver_id: int | None = None
    onboarding_application_id: int | None = None
    how: str | None = None
