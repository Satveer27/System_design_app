from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import (
    CSRF_REJECTED,
    FPL_FAILED,
    NO_FPL_TEAM,
    NO_IMPORTED_SQUAD,
    NO_SUCH_GAMEWEEK,
    NOT_SIGNED_IN,
    RATE_LIMITED,
    error_responses,
)
from app.auth.dependencies import SignedInUser
from app.db import get_db_session
from app.schemas.fpl_squad import FplSquad, FreeTransfersUpdate
from app.services import squad_import

router = APIRouter(
    prefix="/me/fpl-squad",
    tags=["FPL squad"],
    responses=error_responses({401: NOT_SIGNED_IN, 403: CSRF_REJECTED}),
)

Session = Annotated[AsyncSession, Depends(get_db_session)]
Gameweek = Annotated[int, Query(ge=1, le=38, description="The gameweek, 1 to 38.")]


def get_fpl_transport() -> httpx.BaseTransport | None:
    """The network; tests replace it with a fake FPL."""
    return None


@router.get(
    "",
    summary="Get the imported squad",
    responses=error_responses(
        {
            404: NO_SUCH_GAMEWEEK,
            409: NO_FPL_TEAM,
            429: RATE_LIMITED,
            502: FPL_FAILED,
        }
    ),
)
async def get_fpl_squad(
    session: Session,
    user: SignedInUser,
    gameweek: Gameweek,
    transport: Annotated[httpx.BaseTransport | None, Depends(get_fpl_transport)],
) -> FplSquad:
    """The squad of the signed-in user's linked manager for a gameweek, with selling
    prices, bank and free transfers. It is imported from FPL on the first request and
    stored for the gameweek."""
    return await squad_import.get_fpl_squad(session, user, gameweek, transport)


@router.post(
    "/refresh",
    summary="Import the squad again",
    responses=error_responses(
        {
            404: NO_SUCH_GAMEWEEK,
            409: NO_FPL_TEAM,
            429: RATE_LIMITED,
            502: FPL_FAILED,
        }
    ),
)
async def refresh_fpl_squad(
    session: Session,
    user: SignedInUser,
    gameweek: Gameweek,
    transport: Annotated[httpx.BaseTransport | None, Depends(get_fpl_transport)],
) -> FplSquad:
    """Imports the linked manager's squad for a gameweek from FPL again and replaces
    the stored one; a stored squad from the latest deadline is returned without
    calling FPL. Only a signed-in user may call it."""
    return await squad_import.refresh_fpl_squad(session, user, gameweek, transport)


@router.put(
    "",
    summary="Set free transfers for the imported squad",
    responses=error_responses({404: NO_IMPORTED_SQUAD}),
)
async def set_free_transfers(
    session: Session,
    user: SignedInUser,
    gameweek: Gameweek,
    request: FreeTransfersUpdate,
) -> FplSquad:
    """Sets how many free transfers the signed-in user has for the imported squad of a
    gameweek."""
    return await squad_import.set_free_transfers(session, user, gameweek, request)
