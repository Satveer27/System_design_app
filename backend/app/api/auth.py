import logging
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import error_responses
from app.auth.dependencies import (
    SESSION_COOKIE,
    VISITOR_COOKIE,
    CurrentSession,
    CurrentVisitor,
    SessionStoreDependency,
    VisitorSignerDependency,
    delete_cookie,
    get_auth_settings,
    get_email_sender,
    get_google_client,
    set_session_cookie,
    set_visitor_cookie,
)
from app.auth.email import EmailSender
from app.auth.errors import SignInError
from app.auth.google import GoogleClient
from app.auth.rate_limit import limit_email_link_requests, limit_google_requests
from app.config import AuthSettings
from app.db import get_db_session
from app.schemas.auth import EmailLinkRequest, SessionResponse, User
from app.services.email_sign_in import (
    create_sign_in_token,
    is_single_address,
    normalise_email,
    use_sign_in_token,
)
from app.services.google_sign_in import finish_sign_in, start_sign_in
from app.services.sessions import start_session
from app.services.visitors import read_browser_state

logger = logging.getLogger(__name__)
router = APIRouter()

GoogleDependency = Annotated[GoogleClient, Depends(get_google_client)]
DbDependency = Annotated[AsyncSession, Depends(get_db_session)]
SettingsDependency = Annotated[AuthSettings, Depends(get_auth_settings)]
EmailSenderDependency = Annotated[EmailSender, Depends(get_email_sender)]


def redirect_to_site(settings: AuthSettings, path: str) -> RedirectResponse:
    return RedirectResponse(
        settings.site_url.rstrip("/") + path, status_code=status.HTTP_302_FOUND
    )


@router.get(
    "/auth/google/start",
    status_code=status.HTTP_302_FOUND,
    response_class=RedirectResponse,
    responses=error_responses(400, 429),
    dependencies=[Depends(limit_google_requests)],
)
async def google_start(
    visitor: CurrentVisitor,
    signer: VisitorSignerDependency,
    google: GoogleDependency,
    return_to: str = "/",
) -> RedirectResponse:
    visitor, state = start_sign_in(visitor, return_to)
    response = RedirectResponse(
        google.authorization_url(state), status_code=status.HTTP_302_FOUND
    )
    set_visitor_cookie(response, signer, visitor)
    return response


@router.get(
    "/auth/google/callback",
    status_code=status.HTTP_302_FOUND,
    response_class=RedirectResponse,
    responses=error_responses(429),
    dependencies=[Depends(limit_google_requests)],
)
async def google_callback(
    visitor: CurrentVisitor,
    session: CurrentSession,
    store: SessionStoreDependency,
    google: GoogleDependency,
    db: DbDependency,
    settings: SettingsDependency,
    state: str = "",
    code: str | None = None,
) -> RedirectResponse:
    try:
        new_session, return_to = await finish_sign_in(
            db, store, google, visitor, session, state, code
        )
    except SignInError as error:
        cause = type(error.__cause__).__name__ if error.__cause__ else "no cause"
        logger.warning("Google sign-in failed: %s (%s)", error, cause)
        return redirect_to_site(settings, f"/sign-in?error={error.code}")
    response = redirect_to_site(settings, return_to)
    set_session_cookie(response, new_session)
    delete_cookie(response, VISITOR_COOKIE)
    return response


@router.post(
    "/auth/email-link",
    status_code=status.HTTP_202_ACCEPTED,
    response_class=Response,
    responses=error_responses(400, 403, 429),
)
async def request_email_link(
    body: EmailLinkRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: DbDependency,
    settings: SettingsDependency,
    sender: EmailSenderDependency,
) -> None:
    email = normalise_email(body.email)
    await limit_email_link_requests(request, email)
    if not is_single_address(email):
        return
    token = await create_sign_in_token(db, email, body.return_to)
    link = f"{settings.api_url.rstrip('/')}/api/auth/email-link/verify?" + urlencode(
        {"token": token}
    )
    background_tasks.add_task(sender.send_sign_in_link, email, link)


@router.get(
    "/auth/email-link/verify",
    status_code=status.HTTP_302_FOUND,
    response_class=RedirectResponse,
)
async def verify_email_link(
    session: CurrentSession,
    store: SessionStoreDependency,
    db: DbDependency,
    settings: SettingsDependency,
    token: str = "",
) -> RedirectResponse:
    try:
        user, return_to = await use_sign_in_token(db, token)
    except SignInError as error:
        logger.warning("Email link sign-in failed: %s", error)
        return redirect_to_site(settings, f"/sign-in?error={error.code}")
    new_session = await start_session(store, session, user)
    response = redirect_to_site(settings, return_to)
    set_session_cookie(response, new_session)
    delete_cookie(response, VISITOR_COOKIE)
    return response


@router.get("/session")
async def read_session(
    response: Response,
    session: CurrentSession,
    visitor: CurrentVisitor,
    signer: VisitorSignerDependency,
    db: DbDependency,
) -> SessionResponse:
    state = await read_browser_state(db, session, visitor)
    if state.new_visitor:
        set_visitor_cookie(response, signer, state.new_visitor)
    return SessionResponse(
        user=User.model_validate(state.user) if state.user else None,
        csrf_token=state.csrf_token,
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
    delete_cookie(response, SESSION_COOKIE)
    delete_cookie(response, VISITOR_COOKIE)
