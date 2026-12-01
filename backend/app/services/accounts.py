from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.errors import SignInError
from app.auth.google import GoogleProfile
from app.models import User


async def find_or_create_google_user(db: AsyncSession, profile: GoogleProfile) -> User:
    """The user with this Google account, created on first sign-in."""
    if not profile.email_verified:
        raise SignInError("Your Google email address is not verified")
    user = await db.scalar(select(User).where(User.google_account_id == profile.sub))
    if user:
        return user
    email = profile.email.lower()
    if await db.scalar(select(User).where(User.email == email)):
        raise SignInError("This email belongs to another account")
    user = User(email=email, google_account_id=profile.sub)
    db.add(user)
    await db.commit()
    return user
