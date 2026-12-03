import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.return_to import check_return_to
from app.auth.tokens import hash_token, new_token
from app.models import EmailToken, TokenPurpose

LINK_LIFETIME = timedelta(minutes=15)


SINGLE_ADDRESS = re.compile(
    r"[^@\s,;<>\"()\[\]\:]+@[^@\s,;<>\"()\[\]\:]+\.[^@\s,;<>\"()\[\]\:]+"
)


def normalise_email(email: str) -> str:
    return email.strip().lower()


def is_single_address(email: str) -> bool:
    """True for one plain address: no list, display name or quoting."""
    return SINGLE_ADDRESS.fullmatch(email) is not None


async def create_token(
    db: AsyncSession,
    email: str,
    purpose: TokenPurpose,
    return_to: str = "/",
    password_hash: str | None = None,
) -> str:
    """Stores a new single-use token for this normalised address and returns it.

    Deletes expired tokens and this address's unused tokens of the same purpose."""
    token = new_token()
    await db.execute(
        delete(EmailToken).where(EmailToken.expires_at < datetime.now(UTC))
    )
    await db.execute(
        delete(EmailToken).where(
            EmailToken.email == email,
            EmailToken.purpose == purpose,
            EmailToken.used_at.is_(None),
        )
    )
    db.add(
        EmailToken(
            token_hash=hash_token(token),
            email=email,
            purpose=purpose,
            return_to=check_return_to(return_to),
            password_hash=password_hash,
            expires_at=datetime.now(UTC) + LINK_LIFETIME,
        )
    )
    await db.commit()
    return token


async def delete_tokens_for_email(db: AsyncSession, email: str) -> None:
    """Deletes every token stored for this address. Does not commit."""
    await db.execute(
        delete(EmailToken).where(EmailToken.email == normalise_email(email))
    )


async def find_pending_sign_up(db: AsyncSession, email: str) -> EmailToken | None:
    """This address's unused, unexpired sign-up token, if it has one."""
    return await db.scalar(
        select(EmailToken).where(
            EmailToken.email == email,
            EmailToken.purpose == TokenPurpose.SIGN_UP,
            EmailToken.used_at.is_(None),
            EmailToken.expires_at > datetime.now(UTC),
        )
    )


async def claim_token(
    db: AsyncSession, token: str, purposes: tuple[TokenPurpose, ...]
) -> EmailToken | None:
    """Marks an unused, unexpired token of one of these purposes as used and returns
    it, or returns None. Does not commit."""
    now = datetime.now(UTC)
    claimed = await db.scalars(
        update(EmailToken)
        .where(
            EmailToken.token_hash == hash_token(token),
            EmailToken.purpose.in_(purposes),
            EmailToken.used_at.is_(None),
            EmailToken.expires_at > now,
        )
        .values(used_at=now)
        .returning(EmailToken)
    )
    return claimed.first()
