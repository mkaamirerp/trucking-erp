"""Unified company email sending (Implementation Plan A-F, physical design docs/email/physical_design_v3.sql).

Modules: ``requests`` (create / resend), ``worker`` (claim, fenced attempt, reaper, payload sweep), ``transport`` (SMTP with
per-recipient results), ``payload_crypto`` (temporary AES-GCM payload), ``dashboard`` (Action Required queries).
All functions take an ``AsyncSession`` on one tenant database and use SQL text so the guard triggers of the design are the
authority; none of them disables or bypasses a trigger.
"""
