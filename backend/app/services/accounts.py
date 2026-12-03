from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.errors import EmailInUseError, SignInError
from app.auth.google import GoogleProfile
from app.models import User
from app.services.email_tokens import delete_tokens_for_email


async def find_or_create_google_user(db: AsyncSession, profile: GoogleProfile) -> User:
    """The user with this Google account, created on first sign-in.

    An unverified email account with the same address becomes this Google account:
    it is marked verified, its password is cleared and its emailed links deleted."""
    if not profile.email_verified:
        raise SignInError("Your Google email address is not verified")
    user = await db.scalar(select(User).where(User.google_account_id == profile.sub))
    if user:
        return user
    email = profile.email.lower()
    user = await db.scalar(select(User).where(User.email == email))
    if user and user.email_verified:
        raise EmailInUseError
    if user:
        user.password_hash = None
        await delete_tokens_for_email(db, email)
    else:
        user = User(email=email)
        db.add(user)
    user.google_account_id = profile.sub
    user.email_verified = True
    try:
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        raise SignInError("Sign-in failed, try again") from error
    return user
