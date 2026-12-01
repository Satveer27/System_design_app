from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import error_responses
from app.db import get_db_session
from app.schemas.fixtures import DifficultyGrid, GameweekFixtures
from app.services import fixtures

router = APIRouter(prefix="/fixtures")

Session = Annotated[AsyncSession, Depends(get_db_session)]
GameweekNumber = Annotated[int, Query(ge=1, le=fixtures.LAST_GAMEWEEK)]


@router.get("/difficulty", responses=error_responses(404))
async def difficulty_grid(
    session: Session,
    from_gameweek: GameweekNumber | None = None,
    count: GameweekNumber = 5,
) -> DifficultyGrid:
    return await fixtures.difficulty_grid(session, from_gameweek, count)


@router.get("", responses=error_responses(404))
async def gameweek_fixtures(
    session: Session, gameweek: GameweekNumber | None = None
) -> GameweekFixtures:
    return await fixtures.gameweek_fixtures(session, gameweek)
