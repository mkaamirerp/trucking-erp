from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class PeopleDocumentCreatePath(BaseModel):
    doc_type: str = Field(..., max_length=50)
    title: str | None = Field(default=None, max_length=255)
    document_date: date | None = None
    expiry_date: date | None = None
    status: str = Field(default="ACTIVE", max_length=30)
    notes: str | None = None
    is_current: bool = True


class PeopleDocumentOut(BaseModel):
    id: int
    person_id: int
    doc_type: str
    doc_subtype: str | None = None
    issuing_country_snapshot: str | None = None
    title: str | None
    document_date: date | None
    expiry_date: date | None
    status: str
    notes: str | None
    is_current: bool
    review_status: str
    reviewed_at: datetime | None
    reviewed_by_user_id: int | None
    source_application_id: int | None
    is_active: bool
    deactivated_at: datetime | None
    deactivated_reason: str | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PeopleDocumentFileOut(BaseModel):
    id: int
    people_document_id: int
    storage_key: str
    original_filename: str | None
    content_type: str | None
    file_size_bytes: int | None
    sha256: str | None
    is_active: bool
    uploaded_at: datetime

    class Config:
        from_attributes = True


class PeopleDocumentReviewBody(BaseModel):
    accepted: bool = True


class PeopleDocumentUploadSessionItem(BaseModel):
    document_id: int
    doc_type: str
    title: str | None = None
    review_status: str


class PeopleDocumentUploadSessionOut(BaseModel):
    person_id: int
    person_name: str
    items: list[PeopleDocumentUploadSessionItem] = Field(default_factory=list)


class PeopleDocumentTokenUploadOut(BaseModel):
    document_id: int
    file_id: int
    review_status: str
