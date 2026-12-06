from datetime import datetime
from typing import cast

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Club, Fixture, Gameweek
from app.schemas.fixtures import (
    ClubDifficulty,
    ClubRef,
    DifficultyCell,
    DifficultyFixture,
    DifficultyGrid,
    GameweekFixture,
    GameweekFixtures,
)
from app.services.errors import GameweekNotFoundError

LAST_GAMEWEEK = 38


async def difficulty_grid(
    session: AsyncSession, from_gameweek: int | None, count: int
) -> DifficultyGrid:
    """Each club's fixtures for `count` gameweeks from `from_gameweek`."""
    if from_gameweek is None:
        from_gameweek = (await next_gameweek(session)).id
    gameweeks = list(
        range(from_gameweek, min(from_gameweek + count, LAST_GAMEWEEK + 1))
    )
    clubs = list(await session.scalars(select(Club).order_by(Club.short_name)))
    refs = {club.id: club_ref(club) for club in clubs}
    cells: dict[int, dict[int, list[DifficultyFixture]]] = {
        club.id: {gameweek: [] for gameweek in gameweeks} for club in clubs
    }
    fixtures = await session.scalars(
        select(Fixture)
        .where(Fixture.gameweek_id.in_(gameweeks))
        .order_by(Fixture.kickoff_time, Fixture.id)
    )
    for fixture in fixtures:
        gameweek_id = cast(int, fixture.gameweek_id)
        cells[fixture.home_club_id][gameweek_id].append(
            DifficultyFixture(
                opponent=refs[fixture.away_club_id],
                was_home=True,
                difficulty=fixture.home_difficulty,
            )
        )
        cells[fixture.away_club_id][gameweek_id].append(
            DifficultyFixture(
                opponent=refs[fixture.home_club_id],
                was_home=False,
                difficulty=fixture.away_difficulty,
            )
        )
    return DifficultyGrid(
        gameweeks=gameweeks,
        clubs=[
            ClubDifficulty(
                club=refs[club.id],
                cells=[
                    DifficultyCell(gameweek=gameweek, fixtures=cells[club.id][gameweek])
                    for gameweek in gameweeks
                ],
            )
            for club in clubs
        ],
        data_updated_at=await data_updated_at(session),
    )


async def gameweek_fixtures(
    session: AsyncSession, gameweek_id: int | None
) -> GameweekFixtures:
    """The fixtures of one gameweek (default next) with its deadline."""
    if gameweek_id is None:
        gameweek = await next_gameweek(session)
    else:
        stored = await session.get(Gameweek, gameweek_id)
        if stored is None:
            raise GameweekNotFoundError
        gameweek = stored
    clubs = {club.id: club_ref(club) for club in await session.scalars(select(Club))}
    fixtures = await session.scalars(
        select(Fixture)
        .where(Fixture.gameweek_id == gameweek.id)
        .order_by(Fixture.kickoff_time, Fixture.id)
    )
    return GameweekFixtures(
        gameweek=gameweek.id,
        deadline_time=gameweek.deadline_time,
        fixtures=[
            GameweekFixture(
                id=fixture.id,
                kickoff_time=fixture.kickoff_time,
                home=clubs[fixture.home_club_id],
                away=clubs[fixture.away_club_id],
                home_score=fixture.home_score,
                away_score=fixture.away_score,
                started=fixture.started,
                finished=fixture.finished,
                home_difficulty=fixture.home_difficulty,
                away_difficulty=fixture.away_difficulty,
            )
            for fixture in fixtures
        ],
        data_updated_at=await data_updated_at(session),
    )


async def next_gameweek(session: AsyncSession) -> Gameweek:
    gameweek = await session.scalar(select(Gameweek).where(Gameweek.is_next))
    if gameweek is None:
        raise GameweekNotFoundError
    return gameweek


def club_ref(club: Club) -> ClubRef:
    return ClubRef(id=club.id, code=club.code, short_name=club.short_name)


async def data_updated_at(session: AsyncSession) -> datetime | None:
    return await session.scalar(select(func.max(Fixture.fetched_at)))
