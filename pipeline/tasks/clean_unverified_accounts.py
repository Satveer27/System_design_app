"""Deletes accounts whose email address was not verified within a week of sign-up."""

import asyncio
from datetime import datetime, timedelta

from app.db import engine
from app.models import EmailToken, User
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.raw_store import utc_now

VERIFY_WITHIN = timedelta(weeks=1)


async def delete_stale_unverified_accounts(
    session: AsyncSession, now: datetime
) -> None:
    """Deletes unverified users created more than a week before `now`, with their
    email tokens."""
    stale = select(User.email).where(
        User.email_verified.is_(False), User.created_at < now - VERIFY_WITHIN
    )
    await session.execute(delete(EmailToken).where(EmailToken.email.in_(stale)))
    await session.execute(delete(User).where(User.email.in_(stale)))
    await session.commit()


def clean_unverified_accounts_task() -> None:
    async def run() -> None:
        try:
            async with AsyncSession(engine) as session:
                await delete_stale_unverified_accounts(session, utc_now())
        finally:
            await engine.dispose()

    asyncio.run(run())
