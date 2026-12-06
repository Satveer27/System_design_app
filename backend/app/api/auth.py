import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import CSRF_REJECTED, error_responses
from app.auth.dependencies import (
    SESSION_COOKIE,
    VISITOR_COOKIE,
    CurrentSession,
    CurrentVisitor,
    SessionStoreDependency,
    VisitorSignerDependency,
    delete_cookie,
    get_auth_settings,
    set_session_cookie,
    set_visitor_cookie,
)
from app.auth.errors import InvalidLinkError
from app.config import AuthSettings
from app.db import get_db_session
from app.schemas.auth import SessionResponse, User
from app.services.email_accounts import verify_email
from app.services.sessions import start_session
from app.services.visitors import read_browser_state

logger = logging.getLogger(__name__)
router = APIRouter(tags=["accounts"])

DbDependency = Annotated[AsyncSession, Depends(get_db_session)]
SettingsDependency = Annotated[AuthSettings, Depends(get_auth_settings)]


def redirect_to_site(settings: AuthSettings, path: str) -> RedirectResponse:
    return RedirectResponse(
        settings.site_url.rstrip("/") + path, status_code=status.HTTP_302_FOUND
    )


@router.get(
    "/auth/verify-email",
    summary="Confirm an email address",
    status_code=status.HTTP_302_FOUND,
    response_class=RedirectResponse,
)
async def verify_email_address(
    session: CurrentSession,
    store: SessionStoreDependency,
    db: DbDependency,
    settings: SettingsDependency,
    token: Annotated[
        str,
        Query(
            description="The token from the emailed verification link. "
            "Default: empty, which redirects with an error."
        ),
    ] = "",
) -> RedirectResponse:
    """Opens the emailed verification link: confirms the address, signs the user in and
    redirects to the site. A link that is invalid, used or expired redirects to the
    sign-in page with an error code instead. Anyone with the link may call it."""
    try:
        user, return_to = await verify_email(db, token)
    except InvalidLinkError as error:
        logger.warning("Email verification failed: %s", error)
        return redirect_to_site(settings, f"/sign-in?error={error.code}")
    new_session = await start_session(store, session, user)
    response = redirect_to_site(settings, return_to)
    set_session_cookie(response, new_session)
    delete_cookie(response, VISITOR_COOKIE)
    return response


@router.get("/session", summary="Read the current session")
async def read_session(
    response: Response,
    session: CurrentSession,
    visitor: CurrentVisitor,
    signer: VisitorSignerDependency,
    db: DbDependency,
) -> SessionResponse:
    """Returns the signed-in user, or null, and the CSRF token for later requests.
    Anyone may call it; a browser without a visitor cookie gets one."""
    state = await read_browser_state(db, session, visitor)
    if state.new_visitor:
        set_visitor_cookie(response, signer, state.new_visitor)
    return SessionResponse(
        user=User.model_validate(state.user) if state.user else None,
        csrf_token=state.csrf_token,
    )


@router.post(
    "/auth/sign-out",
    summary="Sign out of the site",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses({403: CSRF_REJECTED}),
)
async def sign_out(
    response: Response, session: CurrentSession, store: SessionStoreDependency
) -> None:
    """Ends the current session and clears its cookies. Works whether or not the user
    is signed in."""
    if session:
        await store.delete(session)
    delete_cookie(response, SESSION_COOKIE)
    delete_cookie(response, VISITOR_COOKIE)
