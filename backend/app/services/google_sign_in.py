from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.errors import SignInError
from app.auth.google import GoogleClient
from app.auth.return_to import check_return_to
from app.auth.sessions import PendingSignIn, Session, SessionData, SessionStore
from app.auth.tokens import tokens_match
from app.services.accounts import find_or_create_google_user


async def start_sign_in(
    store: SessionStore, session: Session | None, return_to: str
) -> tuple[Session, str]:
    """The browser's session, created if needed, and the state to send to Google."""
    pending = PendingSignIn(return_to=check_return_to(return_to))
    if session is None:
        session = await store.create(SessionData(pending_sign_in=pending))
    else:
        session.data.pending_sign_in = pending
        await store.update(session)
    return session, pending.state


async def take_pending_sign_in(
    store: SessionStore, session: Session, state: str
) -> PendingSignIn:
    """The sign-in matching `state`, removed from the session so it works once."""
    pending = session.data.pending_sign_in
    if not pending or not tokens_match(state, pending.state):
        raise SignInError("Sign-in expired or invalid, try again")
    session.data.pending_sign_in = None
    await store.update(session)
    return pending


async def finish_sign_in(
    db: AsyncSession,
    store: SessionStore,
    google: GoogleClient,
    session: Session | None,
    state: str,
    code: str | None,
) -> tuple[Session, str]:
    """A signed-in session replacing the old one, and the path to return to."""
    if session is None:
        raise SignInError("Sign-in expired or invalid, try again")
    pending = await take_pending_sign_in(store, session, state)
    if not code:
        raise SignInError("Google sign-in was not completed")
    user = await find_or_create_google_user(db, await google.fetch_profile(code))
    await store.delete(session.id)
    new_session = await store.create(SessionData(user_id=user.id))
    return new_session, pending.return_to
