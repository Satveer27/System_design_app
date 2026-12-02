from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import error_responses
from app.db import get_db_session
from app.schemas.clubs import LeagueTable
from app.services import standings

router = APIRouter(prefix="/clubs")

Session = Annotated[AsyncSession, Depends(get_db_session)]


@router.get("/table", responses=error_responses(404))
async def league_table(session: Session) -> LeagueTable:
    return await standings.league_table(session)
