from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.errors import SignInError
from app.auth.google import GoogleClient
from app.auth.return_to import check_return_to
from app.auth.sessions import Session, SessionData, SessionStore
from app.auth.tokens import tokens_match
from app.auth.visitors import PendingSignIn, VisitorData
from app.models import User
from app.services.accounts import find_or_create_google_user


def start_sign_in(
    visitor: VisitorData | None, return_to: str
) -> tuple[VisitorData, str]:
    """The visitor, created if needed, and the state to send to Google."""
    pending = PendingSignIn(return_to=check_return_to(return_to))
    visitor = visitor or VisitorData()
    return visitor.model_copy(update={"pending_sign_in": pending}), pending.state


def match_pending_sign_in(visitor: VisitorData | None, state: str) -> PendingSignIn:
    pending = visitor.pending_sign_in if visitor else None
    if not pending or not tokens_match(state, pending.state):
        raise SignInError("Sign-in expired or invalid, try again")
    return pending


async def start_session(
    store: SessionStore, old_session: Session | None, user: User
) -> Session:
    """A new signed-in session for the user, replacing any old one."""
    if old_session:
        await store.delete(old_session.id)
    return await store.create(SessionData(user_id=user.id))


async def finish_sign_in(
    db: AsyncSession,
    store: SessionStore,
    google: GoogleClient,
    visitor: VisitorData | None,
    old_session: Session | None,
    state: str,
    code: str | None,
) -> tuple[Session, str]:
    """A new signed-in session, replacing any old one, and the path to return to."""
    pending = match_pending_sign_in(visitor, state)
    if not code:
        raise SignInError("Google sign-in was not completed")
    user = await find_or_create_google_user(db, await google.fetch_profile(code))
    return await start_session(store, old_session, user), pending.return_to
