"""Tenant DB models package exports.

IMPORTANT:
- Tenant DB = business data models.
- Platform DB = control-plane models only.
"""

from app.models.tenant_audit_event import AuditEvent

__all__ = ["AuditEvent"]
