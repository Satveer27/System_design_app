from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import error_responses
from app.db import get_db_session
from app.schemas.clubs import LeagueTable
from app.services import standings
from app.services.fixtures import LAST_GAMEWEEK

router = APIRouter(prefix="/clubs", tags=["clubs and fixtures"])

Session = Annotated[AsyncSession, Depends(get_db_session)]


@router.get(
    "/table",
    summary="Premier League table",
    responses=error_responses(
        {404: "No fixture has finished yet, up to the gameweek if one is given."}
    ),
)
async def league_table(
    session: Session,
    gameweek: Annotated[
        int | None,
        Query(
            ge=1,
            le=LAST_GAMEWEEK,
            description="Count finished fixtures up to this gameweek, 1 to 38. "
            "Default: every finished fixture.",
        ),
    ] = None,
) -> LeagueTable:
    """The Premier League table with each club's movement, form and expected goals.
    Anyone may call it."""
    return await standings.league_table(session, gameweek)
