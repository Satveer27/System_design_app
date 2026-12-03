from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.errors import (
    EmailNotVerifiedError,
    InvalidCredentialsError,
    InvalidLinkError,
    InvalidResetLinkError,
    WrongCurrentPasswordError,
)
from app.auth.passwords import hash_password, verify_password
from app.auth.return_to import check_return_to
from app.models import TokenPurpose, User
from app.services.email_tokens import claim_token, create_token


async def find_user(db: AsyncSession, email: str) -> User | None:
    return await db.scalar(select(User).where(User.email == email))


async def start_sign_up(
    db: AsyncSession, email: str, password: str, return_to: str
) -> str | None:
    """The token for a verification link, or None if the address has a verified
    account. Creates an unverified user, or gives the address's unverified user the
    new password."""
    return_to = check_return_to(return_to)
    password_hash = await hash_password(password)
    user = await find_user(db, email)
    if user and user.email_verified:
        return None
    if user:
        user.password_hash = password_hash
    else:
        db.add(User(email=email, password_hash=password_hash))
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        return None
    return await create_token(db, email, TokenPurpose.VERIFY_EMAIL, return_to)


async def resend_verification(
    db: AsyncSession, email: str, return_to: str
) -> str | None:
    """A new verification token for the address's unverified user, or None if the
    address has no account or a verified one."""
    return_to = check_return_to(return_to)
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
