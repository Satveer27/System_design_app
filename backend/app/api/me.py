from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import error_responses
from app.api.fpl_squad import get_fpl_transport
from app.auth.dependencies import (
    SESSION_COOKIE,
    CurrentSession,
    SessionStoreDependency,
    SignedInUser,
    delete_cookie,
)
from app.db import get_db_session
from app.schemas.auth import MeUpdate, User
from app.services import accounts

router = APIRouter(prefix="/me", responses=error_responses(401, 403))

DbDependency = Annotated[AsyncSession, Depends(get_db_session)]


@router.patch("", responses=error_responses(409, 422, 502))
async def update_me(
    body: MeUpdate,
    user: SignedInUser,
    db: DbDependency,
    transport: Annotated[httpx.BaseTransport | None, Depends(get_fpl_transport)],
) -> User:
    return User.model_validate(await accounts.update_account(db, user, body, transport))


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_me(
    response: Response,
    user: SignedInUser,
    session: CurrentSession,
    store: SessionStoreDependency,
    db: DbDependency,
) -> None:
    await accounts.delete_account(db, user)
    if session:
        await store.delete(session.id)
    delete_cookie(response, SESSION_COOKIE)
