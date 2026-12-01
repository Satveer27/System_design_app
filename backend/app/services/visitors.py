from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.sessions import Session, SessionData, SessionStore
from app.models import User


async def open_session(
    db: AsyncSession, store: SessionStore, session: Session | None
) -> tuple[Session, User | None]:
    """The browser's session, created if needed, and its signed-in user."""
    if session is None:
        return await store.create(SessionData()), None
    if session.data.user_id is None:
        return session, None
    return session, await db.get(User, session.data.user_id)
