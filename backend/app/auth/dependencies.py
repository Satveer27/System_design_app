from functools import lru_cache
from typing import Annotated

from fastapi import Depends, Request, Response

from app.auth.errors import CsrfError
from app.auth.google import GoogleClient
from app.auth.sessions import Session, SessionStore
from app.auth.tokens import tokens_match
from app.config import AuthSettings
from app.redis_client import redis_client

SESSION_COOKIE = "session_id"
CSRF_HEADER = "X-CSRF-Token"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


@lru_cache
def get_auth_settings() -> AuthSettings:
    return AuthSettings()


def get_google_client(
    settings: Annotated[AuthSettings, Depends(get_auth_settings)],
) -> GoogleClient:
    return GoogleClient(settings)


def get_session_store() -> SessionStore:
    return SessionStore(redis_client)


SessionStoreDependency = Annotated[SessionStore, Depends(get_session_store)]


async def get_current_session(
    request: Request, store: SessionStoreDependency
) -> Session | None:
    session_id = request.cookies.get(SESSION_COOKIE)
    return await store.load(session_id) if session_id else None


CurrentSession = Annotated[Session | None, Depends(get_current_session)]


async def require_csrf_token(request: Request, store: SessionStoreDependency) -> None:
    """Refuses a state-changing request without its session's CSRF token."""
    if request.method in SAFE_METHODS:
        return
    session = await get_current_session(request, store)
    token = request.headers.get(CSRF_HEADER)
    if not session or not token or not tokens_match(token, session.data.csrf_token):
        raise CsrfError


def set_session_cookie(response: Response, session: Session) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        session.id,
        max_age=session.data.lifetime_seconds,
        httponly=True,
        secure=True,
        samesite="lax",
    )


def delete_session_cookie(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, httponly=True, secure=True, samesite="lax")
