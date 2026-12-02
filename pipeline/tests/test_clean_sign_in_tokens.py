from datetime import UTC, datetime, timedelta

from app.models import EmailSignInToken
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.clean_sign_in_tokens import delete_expired_tokens

NOW = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)


def token(name: str, expires_at: datetime, used: bool = False) -> EmailSignInToken:
    return EmailSignInToken(
        token_hash=name,
        email=f"{name}@example.com",
        return_to="/",
        expires_at=expires_at,
        used_at=NOW if used else None,
    )


async def stored_hashes(session: AsyncSession) -> set[str]:
    return set(await session.scalars(select(EmailSignInToken.token_hash)))


async def test_expired_tokens_are_deleted_and_live_ones_kept(
    db_session: AsyncSession,
) -> None:
    await db_session.execute(delete(EmailSignInToken))
    db_session.add_all(
        [
            token("expired", NOW - timedelta(seconds=1)),
            token("expired-used", NOW - timedelta(hours=3), used=True),
            token("live", NOW + timedelta(minutes=5)),
            token("live-used", NOW + timedelta(minutes=5), used=True),
        ]
    )
    await db_session.flush()

    await delete_expired_tokens(db_session, NOW)

    assert await stored_hashes(db_session) == {"live", "live-used"}


async def test_running_twice_gives_the_same_result(db_session: AsyncSession) -> None:
    await db_session.execute(delete(EmailSignInToken))
    db_session.add_all([token("expired", NOW - timedelta(hours=1))])
    await db_session.flush()

    await delete_expired_tokens(db_session, NOW)
    await delete_expired_tokens(db_session, NOW)

    assert await stored_hashes(db_session) == set()


async def test_an_empty_table_is_fine(db_session: AsyncSession) -> None:
    await db_session.execute(delete(EmailSignInToken))

    await delete_expired_tokens(db_session, NOW)

    assert await stored_hashes(db_session) == set()
