"""Deletes email verification and password reset tokens that have expired."""

import asyncio
from datetime import datetime

from app.db import engine
from app.models import EmailToken
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.raw_store import utc_now


async def delete_expired_tokens(session: AsyncSession, now: datetime) -> None:
    await session.execute(delete(EmailToken).where(EmailToken.expires_at < now))
    await session.commit()


def clean_email_tokens_task() -> None:
    async def run() -> None:
        try:
            async with AsyncSession(engine) as session:
                await delete_expired_tokens(session, utc_now())
        finally:
            await engine.dispose()

    asyncio.run(run())
