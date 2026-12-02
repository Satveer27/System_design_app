import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.errors import InvalidLinkError
from app.auth.return_to import check_return_to
from app.auth.tokens import hash_token, new_token
from app.models import EmailSignInToken, User
from app.services.accounts import find_or_create_email_user

LINK_LIFETIME = timedelta(minutes=15)


SINGLE_ADDRESS = re.compile(
    r"[^@\s,;<>\"()\[\]\\:]+@[^@\s,;<>\"()\[\]\\:]+\.[^@\s,;<>\"()\[\]\\:]+"
)


def normalise_email(email: str) -> str:
    return email.strip().lower()


def is_single_address(email: str) -> bool:
    """True for one plain address: no list, display name or quoting."""
    return SINGLE_ADDRESS.fullmatch(email) is not None


async def create_sign_in_token(db: AsyncSession, email: str, return_to: str) -> str:
    """Stores a new single-use token for this normalised address and returns it."""
    token = new_token()
    await db.execute(
        delete(EmailSignInToken).where(EmailSignInToken.expires_at < datetime.now(UTC))
    )
    db.add(
        EmailSignInToken(
            token_hash=hash_token(token),
            email=email,
            return_to=check_return_to(return_to),
            expires_at=datetime.now(UTC) + LINK_LIFETIME,
        )
    )
    await db.commit()
    return token


async def delete_sign_in_tokens(db: AsyncSession, email: str) -> None:
    """Deletes every token stored for this address. Does not commit."""
    await db.execute(
        delete(EmailSignInToken).where(EmailSignInToken.email == normalise_email(email))
    )


async def use_sign_in_token(db: AsyncSession, token: str) -> tuple[User, str]:
    """Marks the token used and returns its user, created if needed, and return_to."""
    now = datetime.now(UTC)
    claimed = await db.execute(
        update(EmailSignInToken)
        .where(
            EmailSignInToken.token_hash == hash_token(token),
            EmailSignInToken.used_at.is_(None),
            EmailSignInToken.expires_at > now,
        )
        .values(used_at=now)
        .returning(EmailSignInToken.email, EmailSignInToken.return_to)
    )
    row = claimed.first()
    if row is None:
        raise InvalidLinkError
    user = await find_or_create_email_user(db, row.email)
    await db.commit()
    return user, row.return_to
