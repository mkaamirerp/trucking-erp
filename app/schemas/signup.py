from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator, constr


class SlugAvailabilityResponse(BaseModel):
    available: bool
    slug: str
    suggestions: list[str] | None = None
    error: Optional[str] = None


class SignupFieldAvailabilityResponse(BaseModel):
    """Public pre-submit signup checks. Intentionally reveals whether email/phone are already registered (UX)."""

    available: bool
    normalized: str


# ---- Single-step signup (no OTP). Creates workspace, provisions DB, logs user in. ----
# Strict input rules: names required & trimmed, email RFC-valid, phone 7–15 digits, password min 12 (NIST).


def _normalize_phone_digits(value: str) -> str:
    """Strip to digits only; used for length check (E.164-style: 7–15 digits)."""
    return re.sub(r"\D", "", value) if value else ""


class SignupAddress(BaseModel):
    """Company address collected at signup; stored on platform and reused at company-setup."""

    street: str = Field(..., min_length=1, max_length=255)
    city: str = Field(..., min_length=1, max_length=100)
    region: str = Field(..., min_length=1, max_length=100)
    postal: str = Field(..., min_length=1, max_length=20)
    country: str = Field(..., min_length=2, max_length=2)

    @field_validator("country")
    @classmethod
    def normalize_country(cls, v: str):
        value = (v or "").strip().upper()
        if value not in {"CA", "US"}:
            raise ValueError("Country must be US or CA")
        return value


class SignupOwnerAddress(BaseModel):
    """The OWNER's address (billing identity for the platform owner profile). Not the company's address."""

    street: str = Field(..., min_length=1, max_length=255)
    city: str = Field(..., min_length=1, max_length=100)
    region: str = Field(..., min_length=1, max_length=100)
    postal_code: str = Field(..., min_length=1, max_length=20)
    country: str = Field(..., min_length=2, max_length=2)

    @field_validator("street", "city", "region")
    @classmethod
    def trim_required(cls, v: str):
        s = (v or "").strip()
        if not s:
            raise ValueError("Required")
        return s

    @field_validator("country")
    @classmethod
    def normalize_country(cls, v: str):
        value = (v or "").strip().upper()
        if not re.fullmatch(r"[A-Z]{2}", value):
            raise ValueError("Country must be a 2-letter code")
        return value

    @model_validator(mode="after")
    def postal_follows_country(self):
        from app.services.owner_profile_sync import normalize_postal_for_country

        try:
            self.postal_code = normalize_postal_for_country(self.country, self.postal_code) or ""
        except ValueError as exc:
            raise ValueError(
                "Postal code must look like A1A 1A1."
                if str(exc) == "postal_code_invalid_ca"
                else "ZIP code must be 12345 or 12345-6789."
            ) from exc
        if not self.postal_code:
            raise ValueError("Postal / ZIP code is required")
        return self


class SignupRequest(BaseModel):
    """Signup step 3 (request OTP): web address (slug) + owner name/phone + the OWNER's address (required, billing
    identity). The company name comes from the intake cookie; the company's own address and the rest of the company
    profile are optional and collected in company setup inside the workspace.
    No password here: it is chosen at the OTP step, which is the only commit point."""

    workspace_slug: str = Field(..., min_length=3, max_length=63, description="URL-safe workspace identifier")
    email: EmailStr
    first_name: str = Field(..., min_length=1, max_length=100, description="Required, non-empty, trimmed")
    last_name: str = Field(..., min_length=1, max_length=100, description="Required, non-empty, trimmed")
    mobile_phone: Optional[str] = Field(None, max_length=30, description="Optional; at least one of mobile/work")
    work_phone: Optional[str] = Field(None, max_length=30, description="Optional; at least one of mobile/work")
    address: SignupOwnerAddress

    @field_validator("workspace_slug")
    @classmethod
    def slug_format(cls, v: str):
        from app.utils.slug import normalize_slug

        normalized = normalize_slug(v)
        if not re.match(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$", normalized):
            raise ValueError("Slug must contain only lowercase letters, numbers, and hyphens")
        return normalized

    @field_validator("first_name", "last_name")
    @classmethod
    def trim_non_empty(cls, v: str):
        s = (v or "").strip()
        if not s:
            raise ValueError("Required; cannot be empty or whitespace")
        return s

    @field_validator("mobile_phone", "work_phone")
    @classmethod
    def phone_digits_7_15(cls, v: Optional[str]):
        s = (v or "").strip()
        if not s:
            return None
        digits = _normalize_phone_digits(s)
        if len(digits) < 7 or len(digits) > 15:
            raise ValueError("Phone must have 7–15 digits (E.164)")
        return s

    @model_validator(mode="after")
    def phones_follow_country(self):
        if not self.mobile_phone and not self.work_phone:
            raise ValueError("Enter a mobile phone or a work phone")
        if self.address.country in {"CA", "US"}:
            for label, value in (("Mobile phone", self.mobile_phone), ("Work phone", self.work_phone)):
                if value and not value.startswith("+"):
                    digits = _normalize_phone_digits(value)
                    if not (len(digits) == 10 or (len(digits) == 11 and digits.startswith("1"))):
                        raise ValueError(f"{label} must be a 10-digit number (or start with + and the country code)")
        return self


class SignupResponse(BaseModel):
    """Returned after signup. When requires_otp=True, no tenant/redirect yet; after verify-otp backend sets auth cookie."""

    success: bool = True
    requires_otp: bool = False
    tenant_slug: str | None = None
    redirect_url: str | None = None
    # When email already has a platform account: client should route to sign-in, then authenticated create-workspace.
    code: str | None = None
    next_step: str | None = None


class CreateWorkspaceRequest(BaseModel):
    """Authenticated workspace creation (same person as platform_users; no new platform user row)."""

    workspace_slug: str = Field(..., min_length=3, max_length=63)
    company_legal_name: str = Field(..., min_length=1, max_length=255)
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    phone: str = Field(..., min_length=1, max_length=30)
    address: SignupAddress

    @field_validator("workspace_slug")
    @classmethod
    def slug_format(cls, v: str):
        from app.utils.slug import normalize_slug

        normalized = normalize_slug(v)
        if not re.match(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$", normalized):
            raise ValueError("Slug must contain only lowercase letters, numbers, and hyphens")
        return normalized

    @field_validator("first_name", "last_name", "company_legal_name")
    @classmethod
    def trim_non_empty(cls, v: str):
        s = (v or "").strip()
        if not s:
            raise ValueError("Required; cannot be empty or whitespace")
        return s

    @field_validator("phone")
    @classmethod
    def phone_digits_7_15(cls, v: str):
        s = (v or "").strip()
        if not s:
            raise ValueError("Phone is required")
        digits = _normalize_phone_digits(s)
        if len(digits) < 7 or len(digits) > 15:
            raise ValueError("Phone must have 7–15 digits (E.164)")
        return s


class VerifyOTPRequest(BaseModel):
    email: EmailStr
    otp: constr(min_length=4, max_length=10)
    password: str = Field(..., min_length=12, max_length=256, description="Min 12 characters (NIST recommendation)")
    confirm_password: str = Field(..., min_length=1, max_length=256)


class ResendOTPRequest(BaseModel):
    email: EmailStr


class VerifyOTPResponse(BaseModel):
    message: str
    verified: bool
    requires_company_setup: bool
    workspace_url: str
    company_setup_url: str | None = None  # Explicit URL for frontend redirect when setup required
    dashboard_url: str | None = None  # URL when setup already complete
    tenant_id: int | None = None
    slug: str | None = None


class CompanyAddress(BaseModel):
    """The company's OWN address. Every field is optional; blank means "not provided"."""

    street: Optional[str] = Field(None, max_length=255)
    city: Optional[str] = Field(None, max_length=100)
    region: Optional[str] = Field(None, max_length=100)
    postal: Optional[str] = Field(None, max_length=20)
    country: Optional[str] = Field(None, max_length=2)

    @field_validator("street", "city", "region", "postal")
    @classmethod
    def trim_blank(cls, v: Optional[str]):
        return (v or "").strip()

    @field_validator("country")
    @classmethod
    def normalize_country(cls, v: Optional[str]):
        value = (v or "").strip().upper()
        if value and value not in {"CA", "US"}:
            raise ValueError("Unsupported country for company address")
        return value

    @model_validator(mode="after")
    def postal_follows_country(self):
        from app.services.owner_profile_sync import normalize_postal_for_country

        if self.postal and self.country:
            try:
                self.postal = normalize_postal_for_country(self.country, self.postal) or ""
            except ValueError as exc:
                raise ValueError(
                    "Postal code must look like A1A 1A1."
                    if str(exc) == "postal_code_invalid_ca"
                    else "ZIP code must be 12345 or 12345-6789."
                ) from exc
        return self


class CompanySetupRequest(BaseModel):
    """Company setup is optional: every field may be omitted and the call may be repeated."""

    legal_name: Optional[str] = Field(None, max_length=255)
    address: CompanyAddress = Field(default_factory=CompanyAddress)
    company_phone: Optional[str] = None
    company_email: Optional[str] = None
    usdot_number: Optional[str] = None
    mc_number: Optional[str] = None
    cvor_number: Optional[str] = None
    operator_license: Optional[str] = None
    hst_number: Optional[str] = None
    w9_storage_key: Optional[str] = None
    w9_original_filename: Optional[str] = None
    save_for_later: bool = False

    @field_validator("usdot_number")
    @classmethod
    def usdot_format(cls, v: Optional[str]):
        if not v or not (s := v.strip()):
            return None
        if not re.match(r"^\d{1,8}$", s):
            raise ValueError("USDOT must be 1–8 digits")
        return s

    @field_validator("mc_number")
    @classmethod
    def mc_format(cls, v: Optional[str]):
        if not v or not (s := v.strip()):
            return None
        if not re.match(r"^\d{6,7}$", s):
            raise ValueError("MC must be 6–7 digits")
        return s

    @field_validator("cvor_number")
    @classmethod
    def cvor_format(cls, v: Optional[str]):
        if not v or not (s := v.strip()):
            return None
        if not re.match(r"^\d{9}$", s):
            raise ValueError("CVOR must be exactly 9 digits")
        return s

    @field_validator("hst_number")
    @classmethod
    def blank_hst(cls, v: Optional[str]):
        return (v or "").strip() or None


class CompanySetupResponse(BaseModel):
    tenant_status: str
    db_status: str | None = None
    dashboard_url: str


# ---- Setup prefill (from onboarding payload); read-only at step 3 ----


class SetupPrefillResponse(BaseModel):
    """Prefill from signup payload (read-only). required_remaining_fields = country-driven editable inputs."""

    prefill: dict = Field(..., description="Read-only: company_legal_name, country, owner email, address from step 1")
    required_remaining_fields: list[str] = Field(..., description="Country-driven: address, usdot_number, mc_number, cvor_number, etc.")
    country: Optional[str] = None
