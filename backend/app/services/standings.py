from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Club, Fixture, Player, PlayerFixtureStats
from app.schemas.clubs import LeagueTable, TableClub, TableRow
from app.services.errors import GameweekNotFoundError
from app.services.fixtures import data_updated_at

FORM_LENGTH = 5

Result = Literal["W", "D", "L"]


@dataclass
class Standing:
    club_id: int
    won: int = 0
    drawn: int = 0
    lost: int = 0
    goals_for: int = 0
    goals_against: int = 0
    results: list[Result] = field(default_factory=list)

    @property
    def played(self) -> int:
        return self.won + self.drawn + self.lost

    @property
    def goal_difference(self) -> int:
        return self.goals_for - self.goals_against

    @property
    def points(self) -> int:
        return 3 * self.won + self.drawn

    def record(self, goals_for: int, goals_against: int) -> None:
        self.goals_for += goals_for
        self.goals_against += goals_against
        if goals_for > goals_against:
            self.won += 1
            self.results.append("W")
        elif goals_for == goals_against:
            self.drawn += 1
            self.results.append("D")
        else:
            self.lost += 1
            self.results.append("L")


def build_table(club_ids: Iterable[int], finished: Sequence[Fixture]) -> list[Standing]:
    """Standings ordered by points, goal difference, goals for, then club id.

    `finished` must be in kickoff order so each club's results are too.
    """
    standings = {club_id: Standing(club_id) for club_id in club_ids}
    for fixture in finished:
        if fixture.home_score is None or fixture.away_score is None:
            continue
        standings[fixture.home_club_id].record(fixture.home_score, fixture.away_score)
        standings[fixture.away_club_id].record(fixture.away_score, fixture.home_score)
    return sorted(
        standings.values(),
        key=lambda s: (-s.points, -s.goal_difference, -s.goals_for, s.club_id),
    )


async def league_table(session: AsyncSession, gameweek: int | None) -> LeagueTable:
    """The table from finished fixtures up to `gameweek` (default all of them).

    Movement is measured against the table before the last gameweek counted.
    """
    query = (
        select(Fixture)
        .where(Fixture.finished.is_(True), Fixture.home_score.is_not(None))
        .where(Fixture.away_score.is_not(None), Fixture.gameweek_id.is_not(None))
        .order_by(Fixture.kickoff_time, Fixture.id)
    )
    if gameweek is not None:
        query = query.where(Fixture.gameweek_id <= gameweek)
    finished = list(await session.scalars(query))
    if not finished:
        raise GameweekNotFoundError
    as_of_gameweek = max(f.gameweek_id for f in finished if f.gameweek_id is not None)
    clubs = {club.id: club for club in await session.scalars(select(Club))}
    table = build_table(clubs, finished)
    before = build_table(
        clubs, [f for f in finished if (f.gameweek_id or 0) < as_of_gameweek]
    )
    previous_positions = (
        {s.club_id: position for position, s in enumerate(before, start=1)}
        if any(s.played for s in before)
        else {}
    )
    xg = await expected_goals_by_club(session, finished)
    return LeagueTable(
        as_of_gameweek=as_of_gameweek,
        rows=[
            table_row(position, standing, clubs, previous_positions, xg)
            for position, standing in enumerate(table, start=1)
        ],
        data_updated_at=await data_updated_at(session),
    )


def table_row(
    position: int,
    standing: Standing,
    clubs: dict[int, Club],
    previous_positions: dict[int, int],
    xg: dict[int, tuple[Decimal, Decimal]],
) -> TableRow:
    club = clubs[standing.club_id]
    previous_position = previous_positions.get(club.id)
    xg_for, xg_against = xg.get(club.id, (Decimal(0), Decimal(0)))
    return TableRow(
        position=position,
        previous_position=previous_position,
        movement=0 if previous_position is None else previous_position - position,
        club=TableClub(
            id=club.id, code=club.code, name=club.name, short_name=club.short_name
        ),
        played=standing.played,
        won=standing.won,
        drawn=standing.drawn,
        lost=standing.lost,
        goals_for=standing.goals_for,
        goals_against=standing.goals_against,
        goal_difference=standing.goal_difference,
        points=standing.points,
        form=standing.results[-FORM_LENGTH:],
        xg_for=float(xg_for),
        xg_against=float(xg_against),
    )


async def expected_goals_by_club(
    session: AsyncSession, finished: Sequence[Fixture]
) -> dict[int, tuple[Decimal, Decimal]]:
    """Each club's expected goals for and against: the sum of player stats."""
    rows = await session.execute(
        select(
            PlayerFixtureStats.fixture_id,
            Player.club_id,
            func.sum(PlayerFixtureStats.expected_goals),
        )
        .join(Player, Player.id == PlayerFixtureStats.player_id)
        .where(PlayerFixtureStats.fixture_id.in_([f.id for f in finished]))
        .group_by(PlayerFixtureStats.fixture_id, Player.club_id)
    )
    by_fixture: dict[int, dict[int, Decimal]] = defaultdict(dict)
    for fixture_id, club_id, total in rows:
        by_fixture[fixture_id][club_id] = total
    totals: dict[int, tuple[Decimal, Decimal]] = {}
    for fixture in finished:
        home = by_fixture[fixture.id].get(fixture.home_club_id, Decimal(0))
        away = by_fixture[fixture.id].get(fixture.away_club_id, Decimal(0))
        for club_id, own, opponent in (
            (fixture.home_club_id, home, away),
            (fixture.away_club_id, away, home),
        ):
            for_, against = totals.get(club_id, (Decimal(0), Decimal(0)))
            totals[club_id] = (for_ + own, against + opponent)
    return totals
