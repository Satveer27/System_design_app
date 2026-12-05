from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import error_responses
from app.auth.dependencies import (
    SESSION_COOKIE,
    VISITOR_COOKIE,
    CurrentSession,
    SessionStoreDependency,
    SignedInUser,
    delete_cookie,
    get_auth_settings,
    get_email_sender,
    set_session_cookie,
)
from app.auth.email import EmailSender
from app.auth.links import reset_link, verify_link
from app.auth.rate_limit import (
    limit_email_cooldown,
    limit_failed_password_changes,
    limit_failed_sign_ins,
    limit_sign_ins,
    limit_sign_ups,
    start_email_cooldown,
)
from app.auth.return_to import check_return_to
from app.config import AuthSettings
from app.db import get_db_session
from app.schemas.auth import (
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    PasswordSignInRequest,
    ResendVerificationRequest,
    SetPasswordRequest,
    SignUpRequest,
    User,
)
from app.services.email_accounts import (
    confirm_password_reset,
    resend_verification,
    set_password,
    sign_in_with_password,
    start_password_reset,
    start_sign_up,
)
from app.services.email_tokens import is_single_address, normalise_email
from app.services.sessions import start_session

router = APIRouter()

DbDependency = Annotated[AsyncSession, Depends(get_db_session)]
SettingsDependency = Annotated[AuthSettings, Depends(get_auth_settings)]
EmailSenderDependency = Annotated[EmailSender, Depends(get_email_sender)]


@router.post(
    "/auth/sign-up",
    status_code=status.HTTP_202_ACCEPTED,
    response_class=Response,
    responses=error_responses(400, 403, 409, 422, 429),
)
async def sign_up(
    body: SignUpRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: DbDependency,
    settings: SettingsDependency,
    sender: EmailSenderDependency,
) -> None:
    email = normalise_email(body.email)
    await limit_sign_ups(request)
    if not is_single_address(email):
        return
    token = await start_sign_up(db, email, body.username, body.password, body.return_to)
    if token is None:
        return
    await start_email_cooldown(email, "sign-up")
    link = verify_link(settings, token)
    background_tasks.add_task(sender.send_verification_link, email, link)


@router.post(
    "/auth/sign-up/resend",
    status_code=status.HTTP_202_ACCEPTED,
    response_class=Response,
    responses=error_responses(400, 403, 429),
)
async def resend_verification_link(
    body: ResendVerificationRequest,
    background_tasks: BackgroundTasks,
    db: DbDependency,
    settings: SettingsDependency,
    sender: EmailSenderDependency,
) -> None:
    email = normalise_email(body.email)
    return_to = check_return_to(body.return_to)
    await limit_email_cooldown(email, "sign-up")
    if not is_single_address(email):
        return
    token = await resend_verification(db, email, return_to)
    if token:
        link = verify_link(settings, token)
        background_tasks.add_task(sender.send_verification_link, email, link)


@router.post(
    "/auth/sign-in",
    responses=error_responses(401, 403, 429),
)
async def sign_in(
    body: PasswordSignInRequest,
    request: Request,
    response: Response,
    session: CurrentSession,
    store: SessionStoreDependency,
    db: DbDependency,
) -> User:
    email = normalise_email(body.email)
    await limit_sign_ins(request)
    async with limit_failed_sign_ins(email):
        user = await sign_in_with_password(db, email, body.password)
    set_session_cookie(response, await start_session(store, session, user))
    delete_cookie(response, VISITOR_COOKIE)
    return User.model_validate(user)


@router.post(
    "/auth/password-reset",
    status_code=status.HTTP_202_ACCEPTED,
    response_class=Response,
    responses=error_responses(403, 429),
)
async def request_password_reset(
    body: PasswordResetRequest,
    background_tasks: BackgroundTasks,
    db: DbDependency,
    settings: SettingsDependency,
    sender: EmailSenderDependency,
) -> None:
    email = normalise_email(body.email)
    await limit_email_cooldown(email, "password-reset")
    if not is_single_address(email):
        return
    token = await start_password_reset(db, email)
    if token:
        link = reset_link(settings, token)
        background_tasks.add_task(sender.send_password_reset_link, email, link)


@router.post(
    "/auth/password-reset/confirm",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(400, 403, 422),
)
async def confirm_reset(
    body: PasswordResetConfirmRequest, db: DbDependency, store: SessionStoreDependency
) -> None:
    await confirm_password_reset(db, store, body.token, body.password)


@router.put(
    "/me/password",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(400, 401, 403, 422, 429),
)
async def change_password(
    body: SetPasswordRequest,
    response: Response,
    user: SignedInUser,
    db: DbDependency,
    store: SessionStoreDependency,
) -> None:
    async with limit_failed_password_changes(user.id):
        await set_password(db, store, user, body.current_password, body.password)
    delete_cookie(response, SESSION_COOKIE)
