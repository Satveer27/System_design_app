from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import error_responses
from app.auth.dependencies import SignedInUser
from app.db import get_db_session
from app.schemas.fpl_squad import FplSquad, FreeTransfersUpdate
from app.services import squad_import

router = APIRouter(prefix="/me/fpl-squad", responses=error_responses(401, 403))

Session = Annotated[AsyncSession, Depends(get_db_session)]
Gameweek = Annotated[int, Query(ge=1, le=38)]


def get_fpl_transport() -> httpx.BaseTransport | None:
    """The network; tests replace it with a fake FPL."""
    return None


@router.get("", responses=error_responses(404, 409, 429, 502))
async def get_fpl_squad(
    session: Session,
    user: SignedInUser,
    gameweek: Gameweek,
    transport: Annotated[httpx.BaseTransport | None, Depends(get_fpl_transport)],
) -> FplSquad:
    return await squad_import.get_fpl_squad(session, user, gameweek, transport)


@router.post("/refresh", responses=error_responses(404, 409, 429, 502))
async def refresh_fpl_squad(
    session: Session,
    user: SignedInUser,
    gameweek: Gameweek,
    transport: Annotated[httpx.BaseTransport | None, Depends(get_fpl_transport)],
) -> FplSquad:
    return await squad_import.refresh_fpl_squad(session, user, gameweek, transport)


@router.put("", responses=error_responses(404))
async def set_free_transfers(
    session: Session,
    user: SignedInUser,
    gameweek: Gameweek,
    request: FreeTransfersUpdate,
) -> FplSquad:
    return await squad_import.set_free_transfers(session, user, gameweek, request)
