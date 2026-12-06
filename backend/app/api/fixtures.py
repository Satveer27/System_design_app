from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import NO_NEXT_GAMEWEEK, NO_SUCH_GAMEWEEK, error_responses
from app.db import get_db_session
from app.schemas.fixtures import DifficultyGrid, GameweekFixtures
from app.services import fixtures

router = APIRouter(prefix="/fixtures", tags=["clubs and fixtures"])

Session = Annotated[AsyncSession, Depends(get_db_session)]


@router.get(
    "/difficulty",
    summary="Fixture difficulty grid",
    responses=error_responses({404: NO_NEXT_GAMEWEEK}),
)
async def difficulty_grid(
    session: Session,
    from_gameweek: Annotated[
        int | None,
        Query(
            ge=1,
            le=fixtures.LAST_GAMEWEEK,
            description="First gameweek of the grid, 1 to 38. "
            "Default: the next gameweek.",
        ),
    ] = None,
    count: Annotated[
        int,
        Query(
            ge=1,
            le=fixtures.LAST_GAMEWEEK,
            description="How many gameweeks the grid covers, 1 to 38; "
            "it stops at gameweek 38. Default: 5.",
        ),
    ] = 5,
) -> DifficultyGrid:
    """Each club's fixtures and their difficulty over the next gameweeks, with doubles
    and blanks. Anyone may call it."""
    return await fixtures.difficulty_grid(session, from_gameweek, count)


@router.get(
    "",
    summary="Fixtures of a gameweek",
    responses=error_responses(
        {
            404: f"{NO_SUCH_GAMEWEEK} Also returned if no gameweek was given and there "
            "is no next gameweek."
        }
    ),
)
async def gameweek_fixtures(
    session: Session,
    gameweek: Annotated[
        int | None,
        Query(
            ge=1,
            le=fixtures.LAST_GAMEWEEK,
            description="The gameweek, 1 to 38. Default: the next gameweek.",
        ),
    ] = None,
) -> GameweekFixtures:
    """The fixtures of one gameweek with its deadline. Anyone may call it."""
    return await fixtures.gameweek_fixtures(session, gameweek)
