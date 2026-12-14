from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.constants.workspace_intake import WORKSPACE_INTAKE_PACKAGE_CODES


class WorkspaceIntakeCreateRequest(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    company_name: str = Field(..., min_length=1, max_length=200)
    email: EmailStr
    confirm_email: EmailStr
    phone_number: str = Field(..., min_length=1, max_length=30)
    selected_package_code: str = Field(..., min_length=1, max_length=32)

    @field_validator("first_name", "last_name", "company_name")
    @classmethod
    def strip_names(cls, v: str) -> str:
        s = (v or "").strip()
        if not s:
            raise ValueError("Required")
        return s

    @field_validator("selected_package_code")
    @classmethod
    def package_must_be_locked(cls, v: str) -> str:
        code = (v or "").strip()
        if code not in WORKSPACE_INTAKE_PACKAGE_CODES:
            raise ValueError("Invalid selected_package_code")
        return code

    @field_validator("phone_number")
    @classmethod
    def phone_non_empty(cls, v: str) -> str:
        s = (v or "").strip()
        if not s:
            raise ValueError("Phone is required")
        return s

    @model_validator(mode="after")
    def emails_match(self):
        e = str(self.email).lower().strip()
        c = str(self.confirm_email).lower().strip()
        if e != c:
            raise ValueError("Email and confirm_email must match")
        return self


class WorkspaceIntakeCreateResponse(BaseModel):
    ok: bool = True
    message: str = "If this email can receive mail, you will get a link to continue shortly."


class WorkspaceIntakeConsumeRequest(BaseModel):
    intake_token: str = Field(..., min_length=10, max_length=2048)


class WorkspaceIntakeConsumeResponse(BaseModel):
    ok: bool = True
    selected_package_code: str
    first_name: str
    last_name: str
    email: str
    phone_number: str
    company_name: str


class WorkspaceIntakeSessionResponse(BaseModel):
    selected_package_code: str
    first_name: str
    last_name: str
    email: str
    phone_number: str
    company_name: str


class WorkspaceIntakeCompanyHint(BaseModel):
    """What the first page shows a returning owner for one company (owner approval 2026-12-14): name, general status, a sign-in link.
    Nothing financial, no suspension reason, no subscription detail, no owner information."""

    company: str
    general_status: str
    sign_in_url: str | None = None
    note: str | None = None


class WorkspaceIntakeEmailCheckResponse(BaseModel):
    """Owner intake gate for an anonymous visitor: none or returning. Status is shown only after the emailed link is opened."""

    outcome: str = Field(..., description="none | returning (existence only; never status, company or billing before the email is verified)")
    normalized_email: str
    support_email: str | None = None
    support_phone: str | None = None
    companies: list[WorkspaceIntakeCompanyHint] = Field(default_factory=list)


class WorkspaceRecoverRequest(BaseModel):
    email: str = Field(..., max_length=255)


class WorkspaceRecoverResponse(BaseModel):
    """Identical for every email (known or not): nothing is revealed to the requester."""
    ok: bool = True
    message: str = "If this email is linked to a TruckERP company, we sent a verification link to it."


class WorkspaceRecoverCompaniesRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=4000)


class WorkspaceRecoverCompany(BaseModel):
    tenant_id: int
    company: str
    workspace: str
    plan: str | None = None
    account_status: str          # Active | Setup incomplete | Suspended | Closed (the company account)
    subscription_status: str     # kept separate from account status (owner 2026-12-14)
    action: str                  # sign_in | resume_setup | contact_support | request_reactivation
    action_label: str
    message: str
    login_url: str | None = None


class WorkspaceRecoverCompaniesResponse(BaseModel):
    first_name: str
    email: str
    companies: list[WorkspaceRecoverCompany]
    support_email: str | None = None
    support_phone: str | None = None


class WorkspaceReactivationRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=4000)
    tenant_id: int
