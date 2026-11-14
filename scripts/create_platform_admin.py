#!/usr/bin/env python3
"""Create the first platform admin (platform_users + platform_admins rows). Interactive; password is never printed or logged.

Run from the host (loads the API's secrets file, then runs as a module so `app` is importable):

  docker exec -it truckerp-api sh -lc 'set -a && . /run/secrets/truckerp.env && set +a && cd /app && python -m scripts.create_platform_admin'
"""

from __future__ import annotations

import asyncio
import getpass
import sys
import uuid

from sqlalchemy import func, select

from app.core.database import AsyncSessionLocal
from app.models.platform import PlatformUser
from app.models.platform_admin import PlatformAdmin
from app.utils.password import hash_password

MIN_PASSWORD_LENGTH = 12


async def _create(email: str, password: str) -> None:
    async with AsyncSessionLocal() as db:
        if await db.scalar(select(PlatformAdmin.id).where(func.lower(PlatformAdmin.email) == email)):
            sys.exit("A platform admin with this email already exists. Nothing changed.")
        if await db.scalar(select(PlatformUser.id).where(func.lower(PlatformUser.email) == email)):
            sys.exit("A platform_users row with this email already exists. Nothing changed.")
        user_id = str(uuid.uuid4())
        db.add(PlatformUser(id=user_id, email=email, is_email_verified=True, status="ACTIVE"))
        await db.flush()
        db.add(
            PlatformAdmin(
                platform_user_id=user_id,
                email=email,
                password_hash=hash_password(password),
                is_active=True,
                is_super_admin=True,
            )
        )
        await db.commit()


def main() -> None:
    email = input("Admin email: ").strip().lower()
    if "@" not in email or len(email) > 254:
        sys.exit("Invalid email.")
    password = getpass.getpass("Password (hidden): ")
    if len(password) < MIN_PASSWORD_LENGTH:
        sys.exit(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if getpass.getpass("Repeat password: ") != password:
        sys.exit("Passwords do not match.")
    asyncio.run(_create(email, password))
    print(f"Platform admin created for {email}.")


if __name__ == "__main__":
    main()
