from httpx import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.passwords import hash_password
from app.config import AuthSettings
from app.models import User

SITE_URL = "https://site.test"
API_URL = "https://api.site.test"
AUTH_SETTINGS = AuthSettings(site_url=SITE_URL, api_url=API_URL)
EMAIL = "manager@example.com"
USERNAME = "manager"
PASSWORD = "correct horse battery"


async def add_account(
    db_session: AsyncSession,
    email: str = EMAIL,
    username: str = USERNAME,
    password: str = PASSWORD,
    verified: bool = True,
) -> User:
    user = User(
        email=email,
        username=username,
        password_hash=await hash_password(password),
        email_verified=verified,
    )
    db_session.add(user)
    await db_session.flush()
    return user


async def sign_in(
    browser: AsyncClient, db_session: AsyncSession, email: str = EMAIL
) -> Response:
    """Signs in with the password of the verified account for this email, which is
    created if it does not exist."""
    if await db_session.scalar(select(User).where(User.email == email)) is None:
        await add_account(db_session, email, username=email.split("@")[0][:20])
    csrf_token = (await browser.get("/api/session")).json()["csrf_token"]
    response = await browser.post(
        "/api/auth/sign-in",
        json={"email": email, "password": PASSWORD},
        headers={"X-CSRF-Token": csrf_token},
    )
    assert response.status_code == 200
    return response
