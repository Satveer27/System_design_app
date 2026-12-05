from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.errors import (
    AccountExistsError,
    EmailNotVerifiedError,
    InvalidCredentialsError,
    InvalidLinkError,
    InvalidResetLinkError,
    UsernameTakenError,
    WrongCurrentPasswordError,
)
from app.auth.passwords import hash_password, verify_password
from app.auth.rate_limit import email_cooldown_running
from app.auth.return_to import check_return_to
from app.auth.sessions import SessionStore
from app.models import TokenPurpose, User
from app.services.email_tokens import claim_token, create_token


async def find_user(db: AsyncSession, email: str) -> User | None:
    return await db.scalar(select(User).where(User.email == email))


async def check_username_free(db: AsyncSession, username: str) -> None:
    taken = select(User.id).where(func.lower(User.username) == username.lower())
    if await db.scalar(taken):
        raise UsernameTakenError


async def start_sign_up(
    db: AsyncSession, email: str, username: str, password: str, return_to: str
) -> str | None:
    """Creates an unverified user, or gives the address's unverified user this
    username and password, and returns the token for its verification link.

    A verified address is refused. Returns None for an unverified address while
    its sign-up email cooldown runs: the link sent then stays valid, with its
    return_to, and this return_to is not used."""
    return_to = check_return_to(return_to)
    user = await find_user(db, email)
    if user is not None and user.email_verified:
        raise AccountExistsError
    if user is None or (user.username or "").lower() != username.lower():
        await check_username_free(db, username)
    password_hash = await hash_password(password)
    if user is None:
        db.add(User(email=email, username=username, password_hash=password_hash))
    else:
        user.username = username
        user.password_hash = password_hash
    try:
        await db.flush()
    except IntegrityError as error:
        await db.rollback()
        await check_username_free(db, username)
        raise AccountExistsError from error
    if user is not None and await email_cooldown_running(email, "sign-up"):
        await db.commit()
        return None
    return await create_token(db, email, TokenPurpose.VERIFY_EMAIL, return_to)


async def resend_verification(
    db: AsyncSession, email: str, return_to: str
) -> str | None:
    """A new verification token for the address's unverified user, or None if the
    address has no account or a verified one."""
    user = await find_user(db, email)
    if user is None or user.email_verified:
        return None
    return await create_token(db, email, TokenPurpose.VERIFY_EMAIL, return_to)


async def verify_email(db: AsyncSession, token: str) -> tuple[User, str]:
    """Claims a verification link, marks its user verified and returns the user and
    the path to return to."""
    claimed = await claim_token(db, token, (TokenPurpose.VERIFY_EMAIL,))
    if claimed is None:
        raise InvalidLinkError
    user = await find_user(db, claimed.email)
    if user is None:
        raise InvalidLinkError
    user.email_verified = True
    await db.commit()
    return user, claimed.return_to


async def sign_in_with_password(db: AsyncSession, email: str, password: str) -> User:
    """The user with this email and password. An unverified user is refused only
    after the password matches."""
    user = await find_user(db, email)
    valid = await verify_password(user.password_hash if user else None, password)
    if user is None or not valid:
        raise InvalidCredentialsError
    if not user.email_verified:
        raise EmailNotVerifiedError
    return user


async def start_password_reset(db: AsyncSession, email: str) -> str | None:
    """The token for a reset link, or None if the address has no verified account."""
    user = await find_user(db, email)
    if user is None or not user.email_verified:
        return None
    return await create_token(db, email, TokenPurpose.PASSWORD_RESET)


async def confirm_password_reset(
    db: AsyncSession, store: SessionStore, token: str, password: str
) -> None:
    """Replaces the password of the reset link's user and deletes every session of
    that user."""
    claimed = await claim_token(db, token, (TokenPurpose.PASSWORD_RESET,))
    user = await find_user(db, claimed.email) if claimed else None
    if user is None:
        raise InvalidResetLinkError
    await replace_password(db, store, user, password)


async def set_password(
    db: AsyncSession,
    store: SessionStore,
    user: User,
    current_password: str,
    password: str,
) -> None:
    """Replaces the user's password after checking the current one and deletes every
    session of the user."""
    if not await verify_password(user.password_hash, current_password):
        raise WrongCurrentPasswordError
    await replace_password(db, store, user, password)


async def replace_password(
    db: AsyncSession, store: SessionStore, user: User, password: str
) -> None:
    user_id = user.id
    user.password_hash = await hash_password(password)
    await db.commit()
    await store.delete_all_for_user(user_id)
