from app.auth.sessions import Session, SessionData, SessionStore
from app.models import User


async def start_session(
    store: SessionStore, old_session: Session | None, user: User
) -> Session:
    """A new signed-in session for the user, replacing any old one."""
    if old_session:
        await store.delete(old_session.id)
    return await store.create(SessionData(user_id=user.id))
