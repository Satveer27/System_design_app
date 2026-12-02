from functools import lru_cache
from typing import Annotated

from fastapi import Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.email import EmailSender, SmtpEmailSender
from app.auth.errors import CsrfError, NotSignedInError
from app.auth.google import GoogleClient
from app.auth.sessions import SESSION_LIFETIME_SECONDS, Session, SessionStore
from app.auth.tokens import tokens_match
from app.auth.visitors import VISITOR_LIFETIME_SECONDS, VisitorData, VisitorSigner
from app.config import AuthSettings, EmailSettings, VisitorSettings
from app.db import get_db_session
from app.models import User
from app.redis_client import redis_client

SESSION_COOKIE = "session_id"
VISITOR_COOKIE = "visitor"
CSRF_HEADER = "X-CSRF-Token"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


@lru_cache
def get_auth_settings() -> AuthSettings:
    return AuthSettings()


def get_google_client(
    settings: Annotated[AuthSettings, Depends(get_auth_settings)],
) -> GoogleClient:
    return GoogleClient(settings)


def get_email_sender() -> EmailSender:
    return SmtpEmailSender(EmailSettings())


def get_session_store() -> SessionStore:
    return SessionStore(redis_client)


@lru_cache
def get_visitor_signer() -> VisitorSigner:
    return VisitorSigner(VisitorSettings().session_secret.get_secret_value())


SessionStoreDependency = Annotated[SessionStore, Depends(get_session_store)]
VisitorSignerDependency = Annotated[VisitorSigner, Depends(get_visitor_signer)]


async def get_current_session(
    request: Request, store: SessionStoreDependency
) -> Session | None:
    session_id = request.cookies.get(SESSION_COOKIE)
    return await store.load(session_id) if session_id else None


def get_current_visitor(
    request: Request, signer: VisitorSignerDependency
) -> VisitorData | None:
    value = request.cookies.get(VISITOR_COOKIE)
    return signer.read(value) if value else None


CurrentSession = Annotated[Session | None, Depends(get_current_session)]
CurrentVisitor = Annotated[VisitorData | None, Depends(get_current_visitor)]


async def require_user(
    session: CurrentSession, db: Annotated[AsyncSession, Depends(get_db_session)]
) -> User:
    user = await db.get(User, session.data.user_id) if session else None
    if user is None:
        raise NotSignedInError
    return user


SignedInUser = Annotated[User, Depends(require_user)]


async def require_csrf_token(request: Request, store: SessionStoreDependency) -> None:
    """Refuses a state-changing request without its browser's CSRF token.

    The expected token is the signed-in session's, or else the visitor cookie's.
    """
    if request.method in SAFE_METHODS:
        return
    session = await get_current_session(request, store)
    visitor = get_current_visitor(request, get_visitor_signer())
    owner = session.data if session else visitor
    token = request.headers.get(CSRF_HEADER)
    if not owner or not token or not tokens_match(token, owner.csrf_token):
        raise CsrfError


def set_cookie(response: Response, name: str, value: str, max_age: int) -> None:
    response.set_cookie(
        name, value, max_age=max_age, httponly=True, secure=True, samesite="lax"
    )


def delete_cookie(response: Response, name: str) -> None:
    response.delete_cookie(name, httponly=True, secure=True, samesite="lax")


def set_session_cookie(response: Response, session: Session) -> None:
    set_cookie(response, SESSION_COOKIE, session.id, SESSION_LIFETIME_SECONDS)


def set_visitor_cookie(
    response: Response, signer: VisitorSigner, visitor: VisitorData
) -> None:
    set_cookie(response, VISITOR_COOKIE, signer.sign(visitor), VISITOR_LIFETIME_SECONDS)
