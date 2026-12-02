from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Club, Fixture, Gameweek, Player, PlayerFixtureStats
from app.schemas.fixtures import ClubRef
from app.schemas.players import (
    PlayerDetail,
    PlayerMatch,
    SeasonTotals,
    UpcomingFixture,
)
from app.services import players
from app.services.errors import PlayerNotFoundError
from app.services.fixtures import LAST_GAMEWEEK, club_ref

UPCOMING_GAMEWEEKS = 5


async def get_player_detail(session: AsyncSession, player_id: int) -> PlayerDetail:
    """A player's season totals, every match played and the next five gameweeks."""
    row = (
        await session.execute(
            select(Player, Club)
            .join(Club, Player.club_id == Club.id)
            .where(Player.id == player_id)
        )
    ).one_or_none()
    if row is None:
        raise PlayerNotFoundError
    player, club = row
    matches = await player_matches(session, player)
    return PlayerDetail(
        **players.player_summary(player, club).model_dump(),
        season=season_totals(player),
        gameweeks=matches,
        best_match=max(reversed(matches), key=lambda m: m.total_points, default=None),
        worst_match=min(reversed(matches), key=lambda m: m.total_points, default=None),
        upcoming=await upcoming_fixtures(session, player.club_id),
        data_updated_at=await players.data_updated_at(session),
    )


def season_totals(player: Player) -> SeasonTotals:
    return SeasonTotals(
        minutes=player.minutes,
        goals=player.goals_scored,
        assists=player.assists,
        clean_sheets=player.clean_sheets,
        saves=player.saves,
        bonus=player.bonus,
        bps=player.bps,
        expected_goals=float(player.expected_goals),
        expected_assists=float(player.expected_assists),
    )


async def player_matches(session: AsyncSession, player: Player) -> list[PlayerMatch]:
    """One entry per fixture the player has stats for, oldest first."""
    clubs = {club.id: club_ref(club) for club in await session.scalars(select(Club))}
    rows = await session.execute(
        select(PlayerFixtureStats, Fixture)
        .join(Fixture, PlayerFixtureStats.fixture_id == Fixture.id)
        .where(PlayerFixtureStats.player_id == player.id)
        .order_by(PlayerFixtureStats.gameweek_id, Fixture.kickoff_time, Fixture.id)
    )
    return [
        PlayerMatch(
            gameweek=stats.gameweek_id,
            fixture_id=stats.fixture_id,
            opponent=clubs[
                fixture.away_club_id
                if fixture.home_club_id == player.club_id
                else fixture.home_club_id
            ],
            was_home=fixture.home_club_id == player.club_id,
            minutes=stats.minutes,
            total_points=stats.total_points,
            bps=stats.bps,
            goals=stats.goals_scored,
            assists=stats.assists,
            expected_goals=float(stats.expected_goals),
            expected_assists=float(stats.expected_assists),
        )
        for stats, fixture in rows
    ]


async def upcoming_fixtures(
    session: AsyncSession, club_id: int
) -> list[UpcomingFixture]:
    """The club's fixtures for five gameweeks from the next one, blank ones empty."""
    next_gameweek = await session.scalar(select(Gameweek.id).where(Gameweek.is_next))
    if next_gameweek is None:
        return []
    gameweeks = range(
        next_gameweek, min(next_gameweek + UPCOMING_GAMEWEEKS, LAST_GAMEWEEK + 1)
    )
    clubs = {club.id: club_ref(club) for club in await session.scalars(select(Club))}
    fixtures = list(
        await session.scalars(
            select(Fixture)
            .where(
                Fixture.gameweek_id.in_(gameweeks),
                (Fixture.home_club_id == club_id) | (Fixture.away_club_id == club_id),
            )
            .order_by(Fixture.kickoff_time, Fixture.id)
        )
    )
    return [
        entry
        for gameweek in gameweeks
        for entry in upcoming_in(gameweek, fixtures, clubs, club_id)
    ]


def upcoming_in(
    gameweek: int,
    fixtures: list[Fixture],
    clubs: dict[int, ClubRef],
    club_id: int,
) -> list[UpcomingFixture]:
    own = [fixture for fixture in fixtures if fixture.gameweek_id == gameweek]
    if not own:
        return [
            UpcomingFixture(
                gameweek=gameweek,
                opponent=None,
                was_home=None,
                difficulty=None,
                kickoff_time=None,
            )
        ]
    return [
        UpcomingFixture(
            gameweek=gameweek,
            opponent=clubs[
                fixture.away_club_id
                if fixture.home_club_id == club_id
                else fixture.home_club_id
            ],
            was_home=fixture.home_club_id == club_id,
            difficulty=(
                fixture.home_difficulty
                if fixture.home_club_id == club_id
                else fixture.away_difficulty
            ),
            kickoff_time=fixture.kickoff_time,
        )
        for fixture in own
    ]
