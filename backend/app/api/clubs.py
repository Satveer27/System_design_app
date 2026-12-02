from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import error_responses
from app.db import get_db_session
from app.schemas.clubs import LeagueTable
from app.services import standings
from app.services.fixtures import LAST_GAMEWEEK

router = APIRouter(prefix="/clubs")

Session = Annotated[AsyncSession, Depends(get_db_session)]


@router.get("/table", responses=error_responses(404))
async def league_table(
    session: Session,
    gameweek: Annotated[int | None, Query(ge=1, le=LAST_GAMEWEEK)] = None,
) -> LeagueTable:
    return await standings.league_table(session, gameweek)
