from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import (
    CurrentSession,
    SessionStoreDependency,
    delete_session_cookie,
    get_auth_settings,
    get_google_client,
    set_session_cookie,
)
from app.auth.google import GoogleClient
from app.auth.sessions import SessionData
from app.config import AuthSettings
from app.db import get_db_session
from app.models import User as UserModel
from app.schemas.auth import SessionResponse, User
from app.schemas.error import ErrorResponse
from app.services.google_sign_in import finish_sign_in, start_sign_in

router = APIRouter()

GoogleDependency = Annotated[GoogleClient, Depends(get_google_client)]
DbDependency = Annotated[AsyncSession, Depends(get_db_session)]
SettingsDependency = Annotated[AuthSettings, Depends(get_auth_settings)]


def error_responses(*status_codes: int) -> dict[int | str, dict[str, Any]]:
    return {code: {"model": ErrorResponse} for code in status_codes}


@router.get(
    "/auth/google/start",
    status_code=status.HTTP_302_FOUND,
    response_class=RedirectResponse,
    responses=error_responses(400),
)
async def google_start(
    session: CurrentSession,
    store: SessionStoreDependency,
    google: GoogleDependency,
    return_to: str = "/",
) -> RedirectResponse:
    session, state = await start_sign_in(store, session, return_to)
    response = RedirectResponse(
        google.authorization_url(state), status_code=status.HTTP_302_FOUND
    )
    set_session_cookie(response, session)
    return response


@router.get(
    "/auth/google/callback",
    status_code=status.HTTP_302_FOUND,
    response_class=RedirectResponse,
    responses=error_responses(400, 502),
)
async def google_callback(
    session: CurrentSession,
    store: SessionStoreDependency,
    google: GoogleDependency,
    db: DbDependency,
    settings: SettingsDependency,
    state: str = "",
    code: str | None = None,
) -> RedirectResponse:
    new_session, return_to = await finish_sign_in(
        db, store, google, session, state, code
    )
    response = RedirectResponse(
        settings.site_url.rstrip("/") + return_to, status_code=status.HTTP_302_FOUND
    )
    set_session_cookie(response, new_session)
    return response


@router.get("/session")
async def read_session(
    response: Response,
    session: CurrentSession,
    store: SessionStoreDependency,
    db: DbDependency,
) -> SessionResponse:
    if session is None:
        session = await store.create(SessionData())
        set_session_cookie(response, session)
    user = None
    if session.data.user_id is not None:
        user = await db.get(UserModel, session.data.user_id)
    return SessionResponse(
        user=User.model_validate(user) if user else None,
        csrf_token=session.data.csrf_token,
    )


@router.post(
    "/auth/sign-out",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(403),
)
async def sign_out(
    response: Response, session: CurrentSession, store: SessionStoreDependency
) -> None:
    if session:
        await store.delete(session.id)
    delete_session_cookie(response)
