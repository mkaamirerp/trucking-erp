import re

def normalize_name(v: str):
    if v is None:
        return v
    v = v.strip()
    v = re.sub(r"\s+", " ", v)
    return v

from datetime import date
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator, ConfigDict

from app.core.validators import normalize_phone_number as normalize_phone


class DriverOperationalFields(BaseModel):
    """Stored on ``drivers`` (D1: not name/email/phone — those live on ``people``).

    D2: licence facts live on ``driver_profiles`` only; ``drivers`` keeps roster state (hire/term/active, payee).
    """

    hire_date: Optional[date] = None
    is_active: bool = True
    termination_date: Optional[date] = None

    @model_validator(mode="after")
    def v_dates(self):
        if self.hire_date and self.termination_date:
            if self.termination_date < self.hire_date:
                raise ValueError("termination_date cannot be before hire_date")
        if self.termination_date is not None and self.is_active:
            raise ValueError("Driver with termination_date cannot be active")
        today = date.today()
        if self.hire_date and self.hire_date > today:
            raise ValueError("hire_date cannot be in the future")
        if self.termination_date and self.termination_date > today:
            raise ValueError("termination_date cannot be in the future")
        return self


class DriverBase(DriverOperationalFields):
    """API read shape including contact (from ``people`` overlay when linked)."""

    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, max_length=50)

    @field_validator("first_name", "last_name")
    @classmethod
    def v_names(cls, v: str) -> str:
        return normalize_name(v)

    @field_validator("phone")
    @classmethod
    def v_phone(cls, v: Optional[str]) -> Optional[str]:
        return normalize_phone(v)


class DriverCreate(DriverOperationalFields):
    person_id: int = Field(..., gt=0)


class DriverUpdate(BaseModel):
    first_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, max_length=50)
    hire_date: Optional[date] = None
    is_active: Optional[bool] = None
    termination_date: Optional[date] = None

    model_config = ConfigDict(extra="forbid")

    @field_validator("first_name", "last_name")
    @classmethod
    def v_names(cls, v: Optional[str]) -> Optional[str]:
        return None if v is None else normalize_name(v)


def _driver_attrs_to_dict(obj: object) -> dict:
    """Build a dict from an ORM-like object for output coercion. No SQLAlchemy import."""
    today = date.today()
    keys = (
        "id",
        "first_name",
        "last_name",
        "email",
        "phone",
        "hire_date",
        "is_active",
        "termination_date",
        "issuing_country",
        "issuing_region",
        "license_number",
        "license_class",
        "license_issue_date",
        "license_expiry_date",
    )
    out = {}
    for key in keys:
        if hasattr(obj, key):
            v = getattr(obj, key, None)
            if key in ("first_name", "last_name") and (v is None or (isinstance(v, str) and not v.strip())):
                v = " "  # satisfy min_length=1 for names
            if key in ("email", "phone") and v is not None and isinstance(v, str) and not v.strip():
                v = None  # optional fields: empty string -> None
            # Coerce email that would fail EmailStr (e.g. @demo.local) so driver still serializes
            if key == "email" and v is not None and isinstance(v, str):
                if ".local" in v.lower() or "@" not in v or len(v) < 5:
                    v = None
            # Coerce phone that would fail normalize_phone (7–15 digits) so driver still serializes
            if key == "phone" and v is not None and isinstance(v, str):
                digits = re.sub(r"\D", "", v)
                if len(digits) < 7 or len(digits) > 15:
                    v = None
            # Coerce future dates so DriverBase.v_dates doesn't fail on output
            if key in ("hire_date", "termination_date", "license_issue_date", "license_expiry_date") and v is not None:
                if hasattr(v, "year") and v > today:
                    v = today
            out[key] = v
    # DriverBase requires first_name, last_name
    out.setdefault("first_name", " ")
    out.setdefault("last_name", " ")
    out.setdefault("is_active", True)
    return out


class DriverOut(DriverBase):
    id: int
    model_config = ConfigDict(from_attributes=True)

    # Coerce before base validators run so bad DB state (termination_date + is_active) does not 500 the API
    @model_validator(mode="before")
    @classmethod
    def coerce_terminated_for_output(cls, data: object) -> object:
        if isinstance(data, dict):
            if data.get("termination_date") is not None:
                return {**data, "is_active": False}
            return data
        # ORM/object: normalize to dict so DriverBase validators see consistent state
        d = _driver_attrs_to_dict(data)
        if d.get("termination_date") is not None:
            d["is_active"] = False
        return d


class DriverListOut(BaseModel):
    """Permissive list/summary output: no EmailStr/phone/date validators so list never skips rows."""
    id: int
    first_name: str = ""
    last_name: str = ""
    email: Optional[str] = None
    phone: Optional[str] = None
    hire_date: Optional[date] = None
    is_active: bool = True
    termination_date: Optional[date] = None
    issuing_country: Optional[str] = None
    issuing_region: Optional[str] = None
    license_number: Optional[str] = None
    license_class: Optional[str] = None
    license_issue_date: Optional[date] = None
    license_expiry_date: Optional[date] = None
    model_config = ConfigDict(from_attributes=True)


def _apply_driver_profile_license_to_driver_dict(
    attrs: dict,
    profile: object | None,
) -> dict:
    """Licence fields from ``driver_profiles`` when no Person overlay is applied."""
    if profile is None:
        return attrs
    attrs["issuing_country"] = None
    attrs["issuing_region"] = getattr(profile, "license_region", None)
    attrs["license_number"] = getattr(profile, "license_number", None)
    attrs["license_class"] = None
    attrs["license_issue_date"] = None
    attrs["license_expiry_date"] = getattr(profile, "license_expiry", None)
    return attrs


def _optional_person_text(person: object, attr: str) -> str | None:
    raw = getattr(person, attr, None)
    if raw is None:
        return None
    if isinstance(raw, str):
        text = raw.strip()
        return text or None
    return str(raw)


def _apply_person_canonical_license_to_driver_dict(
    attrs: dict,
    person: object | None,
    profile: object | None,
    cdl: object | None = None,
) -> dict:
    """When linked, current CDL credential is primary; ``driver_profiles`` fills gaps for dispatch list API."""
    prof = profile
    if cdl is not None and bool(getattr(cdl, "is_current", False)):
        attrs["issuing_country"] = getattr(cdl, "country", None)
        region = getattr(cdl, "region", None)
        attrs["issuing_region"] = region or (getattr(prof, "license_region", None) if prof else None)
        number = getattr(cdl, "number", None)
        attrs["license_number"] = number or (getattr(prof, "license_number", None) if prof else None)
        attrs["license_class"] = getattr(cdl, "class_", None)
        attrs["license_issue_date"] = getattr(cdl, "issue_date", None)
        expiry = getattr(cdl, "expiry_date", None)
        attrs["license_expiry_date"] = expiry or (getattr(prof, "license_expiry", None) if prof else None)
        return attrs
    if person is not None:
        attrs["issuing_country"] = _optional_person_text(person, "license_issuing_country")
        region = _optional_person_text(person, "license_region")
        attrs["issuing_region"] = region or (getattr(prof, "license_region", None) if prof else None)
        number = _optional_person_text(person, "driver_license_number")
        attrs["license_number"] = number or (getattr(prof, "license_number", None) if prof else None)
        attrs["license_class"] = _optional_person_text(person, "cdl_class")
        attrs["license_issue_date"] = getattr(person, "license_issue_date", None)
        expiry = getattr(person, "license_expiry", None)
        attrs["license_expiry_date"] = expiry or (getattr(prof, "license_expiry", None) if prof else None)
        return attrs
    return _apply_driver_profile_license_to_driver_dict(attrs, prof)


def _person_primary_phone_for_overlay(person: object) -> str | None:
    """Dispatch roster contact: canonical `mobile_phone`, then home/work, legacy `phone` last."""
    for attr in ("mobile_phone", "home_phone", "work_phone", "phone"):
        raw = getattr(person, attr, None)
        if raw is not None and isinstance(raw, str) and raw.strip():
            return raw.strip()
    return None


def _apply_person_canonical_contact_to_driver_dict(
    attrs: dict,
    person: object | None,
) -> dict:
    """When linked, People is the sole source for name/contact in API output (including empty/null)."""
    if person is None:
        return attrs
    fn = getattr(person, "first_name", None)
    ln = getattr(person, "last_name", None)
    attrs["first_name"] = str(fn or "").strip() or " "
    attrs["last_name"] = str(ln or "").strip() or " "
    attrs["email"] = getattr(person, "email", None)
    attrs["phone"] = _person_primary_phone_for_overlay(person)
    email = attrs["email"]
    if email is not None and isinstance(email, str) and not str(email).strip():
        attrs["email"] = None
    return attrs


def driver_row_to_list_out(
    d: object,
    person: object | None = None,
    profile: object | None = None,
    cdl: object | None = None,
) -> DriverListOut:
    """Build DriverListOut from ORM row; never raises (uses safe coercion).

    When ``person`` is provided and the driver row is People-linked, name/contact come from ``people``.
    """
    d = _driver_attrs_to_dict(d)
    d = _apply_person_canonical_contact_to_driver_dict(d, person)
    if person is not None or cdl is not None:
        d = _apply_person_canonical_license_to_driver_dict(d, person, profile, cdl=cdl)
    if d.get("termination_date") is not None:
        d["is_active"] = False
    return DriverListOut.model_validate(d)


def driver_row_to_out(
    d: object,
    person: object | None = None,
    profile: object | None = None,
    cdl: object | None = None,
) -> DriverOut:
    """Build DriverOut with People canonical contact when linked."""
    attrs = _driver_attrs_to_dict(d)
    attrs = _apply_person_canonical_contact_to_driver_dict(attrs, person)
    if person is not None or cdl is not None:
        attrs = _apply_person_canonical_license_to_driver_dict(attrs, person, profile, cdl=cdl)
    if attrs.get("termination_date") is not None:
        attrs["is_active"] = False
    return DriverOut.model_validate(attrs)
