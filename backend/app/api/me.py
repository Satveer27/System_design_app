from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import (
    CSRF_REJECTED,
    NOT_SIGNED_IN,
    RATE_LIMITED,
    error_responses,
    validation_or_refusal_response,
)
from app.api.fpl_squad import get_fpl_transport
from app.auth.dependencies import (
    SESSION_COOKIE,
    SessionStoreDependency,
    SignedInUser,
    delete_cookie,
)
from app.db import get_db_session
from app.schemas.auth import MeUpdate, User
from app.services import accounts

router = APIRouter(
    prefix="/me",
    tags=["accounts"],
    responses=error_responses({401: NOT_SIGNED_IN, 403: CSRF_REJECTED}),
)

DbDependency = Annotated[AsyncSession, Depends(get_db_session)]


@router.patch(
    "",
    summary="Update the account",
    responses={
        **error_responses(
            {
                409: "The username is taken.",
                429: RATE_LIMITED,
                502: "FPL could not be reached to check the team ID.",
            }
        ),
        **validation_or_refusal_response(
            "The username is null or not 3 to 20 letters, digits or "
            "underscores, the team ID is not a whole number from 1 to 2147483647, "
            "or FPL has no manager with this team ID."
        ),
    },
)
async def update_me(
    body: MeUpdate,
    user: SignedInUser,
    db: DbDependency,
    transport: Annotated[httpx.BaseTransport | None, Depends(get_fpl_transport)],
) -> User:
    """Changes the signed-in user's username or linked FPL team ID."""
    return User.model_validate(await accounts.update_account(db, user, body, transport))


@router.delete("", summary="Delete the account", status_code=status.HTTP_204_NO_CONTENT)
async def delete_me(
    response: Response,
    user: SignedInUser,
    store: SessionStoreDependency,
    db: DbDependency,
) -> None:
    """Deletes the signed-in user with their Plans, tier lists, favourites and imported
    squads, and ends every session of the user."""
    await accounts.delete_account(db, user, store)
    delete_cookie(response, SESSION_COOKIE)
