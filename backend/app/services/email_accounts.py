from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.errors import (
    InvalidCredentialsError,
    InvalidLinkError,
    InvalidResetLinkError,
    WrongCurrentPasswordError,
)
from app.auth.passwords import hash_password, verify_password
from app.auth.return_to import check_return_to
from app.models import TokenPurpose, User
from app.services.accounts import find_or_create_email_user
from app.services.email_tokens import (
    claim_token,
    create_token,
    find_pending_sign_up,
)

LINK_PURPOSES = (TokenPurpose.SIGN_IN, TokenPurpose.SIGN_UP)


async def find_user(db: AsyncSession, email: str) -> User | None:
    return await db.scalar(select(User).where(User.email == email))


async def start_email_link(db: AsyncSession, email: str, return_to: str) -> str | None:
    """The token for a sign-in link, or None if the address has no account."""
    return_to = check_return_to(return_to)
    if await find_user(db, email) is None:
        return None
    return await create_token(db, email, TokenPurpose.SIGN_IN, return_to)


async def use_link(db: AsyncSession, token: str) -> tuple[User, str]:
    """Claims a sign-in or sign-up link and returns its user and the path to return
    to. A sign-in link needs an existing user. A sign-up link creates the user with
    the password chosen at sign-up, or uses the user who has the address by then."""
    claimed = await claim_token(db, token, LINK_PURPOSES)
    if claimed is None:
        raise InvalidLinkError
    if claimed.purpose == TokenPurpose.SIGN_UP:
        user = await find_or_create_email_user(db, claimed.email, claimed.password_hash)
    else:
        found = await find_user(db, claimed.email)
        if found is None:
            raise InvalidLinkError
        user = found
    await db.commit()
    return user, claimed.return_to


async def start_sign_up(
    db: AsyncSession, email: str, password: str, return_to: str
) -> str | None:
    """The token for a new account's verification link, or None if the address
    already has an account. No user is created until the link is used."""
    return_to = check_return_to(return_to)
    password_hash = await hash_password(password)
    if await find_user(db, email):
        return None
    return await create_token(
        db, email, TokenPurpose.SIGN_UP, return_to, password_hash=password_hash
    )


async def resend_sign_up(db: AsyncSession, email: str) -> str | None:
    """A new token for the address's pending sign-up, replacing the old one, or None
    if it has an account or no pending sign-up."""
    pending = await find_pending_sign_up(db, email)
    if pending is None or await find_user(db, email):
        return None
    return await create_token(
        db,
        email,
        TokenPurpose.SIGN_UP,
        pending.return_to,
        password_hash=pending.password_hash,
    )


async def sign_in_with_password(db: AsyncSession, email: str, password: str) -> User:
    user = await find_user(db, email)
    valid = await verify_password(user.password_hash if user else None, password)
    if user is None or not valid:
        raise InvalidCredentialsError
    return user


async def start_password_reset(db: AsyncSession, email: str) -> str | None:
    """The token for a reset link, or None if the address has no account."""
    if await find_user(db, email) is None:
        return None
    return await create_token(db, email, TokenPurpose.PASSWORD_RESET)


async def confirm_password_reset(db: AsyncSession, token: str, password: str) -> None:
    claimed = await claim_token(db, token, (TokenPurpose.PASSWORD_RESET,))
    user = await find_user(db, claimed.email) if claimed else None
    if user is None:
        raise InvalidResetLinkError
    user.password_hash = await hash_password(password)
    await db.commit()


async def set_password(
    db: AsyncSession, user: User, current_password: str | None, password: str
) -> None:
    """Sets the user's password. Changing an existing one needs the current one."""
    if user.password_hash and not (
        current_password and await verify_password(user.password_hash, current_password)
    ):
        raise WrongCurrentPasswordError
    user.password_hash = await hash_password(password)
    await db.commit()
