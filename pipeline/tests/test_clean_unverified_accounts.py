from datetime import UTC, datetime, timedelta

from app.models import EmailToken, TokenPurpose, User
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.clean_unverified_accounts import delete_stale_unverified_accounts

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
WEEK = timedelta(weeks=1)


def user(name: str, created_at: datetime, verified: bool) -> User:
    return User(
        email=f"{name}@example.com",
        username=name,
        email_verified=verified,
        created_at=created_at,
    )


def verification_token(name: str) -> EmailToken:
    return EmailToken(
        token_hash=name,
        email=f"{name}@example.com",
        purpose=TokenPurpose.VERIFY_EMAIL,
        return_to="/",
        expires_at=NOW + timedelta(minutes=15),
    )


async def stored_usernames(session: AsyncSession) -> set[str | None]:
    return set(await session.scalars(select(User.username)))


async def empty_tables(session: AsyncSession) -> None:
    await session.execute(delete(EmailToken))
    await session.execute(delete(User))


async def test_unverified_accounts_older_than_a_week_are_deleted(
    db_session: AsyncSession,
) -> None:
    await empty_tables(db_session)
    db_session.add_all(
        [
            user("stale", NOW - WEEK - timedelta(seconds=1), verified=False),
            user("new", NOW - WEEK + timedelta(seconds=1), verified=False),
            user("exactly_a_week", NOW - WEEK, verified=False),
            user("old_verified", NOW - 4 * WEEK, verified=True),
        ]
    )
    await db_session.flush()

    await delete_stale_unverified_accounts(db_session, NOW)

    assert await stored_usernames(db_session) == {
        "new",
        "exactly_a_week",
        "old_verified",
    }


async def test_a_deleted_accounts_email_tokens_go_with_it(
    db_session: AsyncSession,
) -> None:
    await empty_tables(db_session)
    db_session.add_all(
        [
            user("stale", NOW - 2 * WEEK, verified=False),
            user("new", NOW, verified=False),
            verification_token("stale"),
            verification_token("new"),
        ]
    )
    await db_session.flush()

    await delete_stale_unverified_accounts(db_session, NOW)

    tokens = set(await db_session.scalars(select(EmailToken.token_hash)))
    assert tokens == {"new"}


async def test_a_deleted_accounts_username_is_free_again(
    db_session: AsyncSession,
) -> None:
    await empty_tables(db_session)
    db_session.add(user("squatted", NOW - 2 * WEEK, verified=False))
    await db_session.flush()

    await delete_stale_unverified_accounts(db_session, NOW)
    db_session.add(user("squatted", NOW, verified=False))
    await db_session.flush()

    assert await stored_usernames(db_session) == {"squatted"}


async def test_running_twice_gives_the_same_result(db_session: AsyncSession) -> None:
    await empty_tables(db_session)
    db_session.add_all(
        [
            user("stale", NOW - 2 * WEEK, verified=False),
            user("new", NOW, verified=False),
        ]
    )
    await db_session.flush()

    await delete_stale_unverified_accounts(db_session, NOW)
    await delete_stale_unverified_accounts(db_session, NOW)

    assert await stored_usernames(db_session) == {"new"}


async def test_an_empty_table_is_fine(db_session: AsyncSession) -> None:
    await empty_tables(db_session)

    await delete_stale_unverified_accounts(db_session, NOW)

    assert await stored_usernames(db_session) == set()
