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

    D2: licence facts live on ``person_credentials`` only; ``drivers`` keeps roster state (hire/term/active, payee).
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
        # No "not in the future" rule here: this model is also the OUTPUT shape, and stored dates (an approved future
        # hire date, a future termination) must be returned exactly as stored. Input-only rules live on DriverCreate.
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

    @model_validator(mode="after")
    def v_no_future_dates(self):
        """Input rule (kept from the old shared validator): new roster dates are not in the future."""
        today = date.today()
        if self.hire_date and self.hire_date > today:
            raise ValueError("hire_date cannot be in the future")
        if self.termination_date and self.termination_date > today:
            raise ValueError("termination_date cannot be in the future")
        return self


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
    keys = (
        "id",
        "person_id",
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
            out[key] = v  # dates are returned exactly as stored (no clamping)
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
    #: The Person this roster row belongs to; trip/load/plan assignment uses this id.
    person_id: Optional[int] = None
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
    cdl: object | None = None,
) -> dict:
    """When linked, the current CDL credential (``person_credentials``) is the licence source."""
    if cdl is not None and bool(getattr(cdl, "is_current", False)):
        attrs["issuing_country"] = getattr(cdl, "country", None)
        attrs["issuing_region"] = getattr(cdl, "region", None)
        attrs["license_number"] = getattr(cdl, "number", None)
        attrs["license_class"] = getattr(cdl, "class_", None)
        attrs["license_issue_date"] = getattr(cdl, "issue_date", None)
        attrs["license_expiry_date"] = getattr(cdl, "expiry_date", None)
    return attrs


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
    cdl: object | None = None,
) -> DriverListOut:
    """Build DriverListOut from ORM row; never raises (uses safe coercion).

    When ``person`` is provided and the driver row is People-linked, name/contact come from ``people``.
    """
    d = _driver_attrs_to_dict(d)
    d = _apply_person_canonical_contact_to_driver_dict(d, person)
    if person is not None or cdl is not None:
        d = _apply_person_canonical_license_to_driver_dict(d, person, cdl=cdl)
    if d.get("termination_date") is not None:
        d["is_active"] = False
    return DriverListOut.model_validate(d)


def driver_row_to_out(
    d: object,
    person: object | None = None,
    cdl: object | None = None,
) -> DriverOut:
    """Build DriverOut with People canonical contact when linked."""
    attrs = _driver_attrs_to_dict(d)
    attrs = _apply_person_canonical_contact_to_driver_dict(attrs, person)
    if person is not None or cdl is not None:
        attrs = _apply_person_canonical_license_to_driver_dict(attrs, person, cdl=cdl)
    if attrs.get("termination_date") is not None:
        attrs["is_active"] = False
    return DriverOut.model_validate(attrs)
