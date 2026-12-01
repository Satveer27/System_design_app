from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.sessions import Session
from app.auth.visitors import VisitorData
from app.models import User


@dataclass
class BrowserState:
    user: User | None
    csrf_token: str
    new_visitor: VisitorData | None = None


async def read_browser_state(
    db: AsyncSession, session: Session | None, visitor: VisitorData | None
) -> BrowserState:
    """The signed-in user and CSRF token, with a new visitor if the browser has none."""
    if session:
        user = await db.get(User, session.data.user_id)
        return BrowserState(user, session.data.csrf_token)
    if visitor:
        return BrowserState(None, visitor.csrf_token)
    visitor = VisitorData()
    return BrowserState(None, visitor.csrf_token, new_visitor=visitor)
