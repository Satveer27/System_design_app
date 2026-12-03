from decimal import Decimal

from sqlalchemy import ColumnElement, Subquery, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Club, Gameweek, Player, PlayerFixtureStats
from app.schemas.insights import (
    OutOfForm,
    PerformanceGap,
    PerformanceInsights,
    ValueByPosition,
    ValueRow,
)
from app.schemas.players import PositionCode
from app.services import player_value
from app.services.player_value import Candidate, Score
from app.services.players import (
    POSITIONS,
    data_updated_at,
    player_summary,
)

LIST_SIZE = 10
MIN_MINUTES = 90
POPULAR_OWNERSHIP_PCT = Decimal(10)


def window_stats(window: int) -> Subquery:
    """Each player's stats summed over the last `window` finished gameweeks."""
    gameweeks = (
        select(Gameweek.id)
        .where(Gameweek.finished)
        .order_by(Gameweek.id.desc())
        .limit(window)
    )
    goal_involvements = PlayerFixtureStats.goals_scored + PlayerFixtureStats.assists
    expected = PlayerFixtureStats.expected_goals + PlayerFixtureStats.expected_assists
    return (
        select(
            PlayerFixtureStats.player_id,
            func.sum(PlayerFixtureStats.minutes).label("minutes"),
            func.sum(goal_involvements).label("goal_involvements"),
            func.sum(expected).label("expected_goal_involvements"),
            func.sum(PlayerFixtureStats.total_points).label("points"),
        )
        .where(PlayerFixtureStats.gameweek_id.in_(gameweeks))
        .group_by(PlayerFixtureStats.player_id)
        .subquery()
    )


async def performance_insights(
    session: AsyncSession, window: int
) -> PerformanceInsights:
    stats = window_stats(window)
    difference = stats.c.goal_involvements - stats.c.expected_goal_involvements
    value = await value_lists(session, stats)
    return PerformanceInsights(
        window=window,
        overperforming=await performance_gaps(
            session, stats, difference > 0, difference.desc()
        ),
        underperforming=await performance_gaps(
            session, stats, difference < 0, difference.asc()
        ),
        popular_out_of_form=await popular_out_of_form(session, stats),
        **value,
        data_updated_at=await data_updated_at(session),
    )


async def performance_gaps(
    session: AsyncSession,
    stats: Subquery,
    only: ColumnElement[bool],
    order: ColumnElement[Decimal],
) -> list[PerformanceGap]:
    """The players matching `only` with at least `MIN_MINUTES` in the window, by gap."""
    query = (
        select(
            Player,
            Club,
            stats.c.goal_involvements,
            stats.c.expected_goal_involvements,
        )
        .join(Club, Player.club_id == Club.id)
        .join(stats, stats.c.player_id == Player.id)
        .where(stats.c.minutes >= MIN_MINUTES, only)
        .order_by(order, Player.id)
        .limit(LIST_SIZE)
    )
    return [
        PerformanceGap(
            player=player_summary(player, club),
            goal_involvements=goal_involvements,
            expected_goal_involvements=float(expected),
            difference=float(goal_involvements - expected),
        )
        for player, club, goal_involvements, expected in await session.execute(query)
    ]


async def popular_out_of_form(
    session: AsyncSession, stats: Subquery
) -> list[OutOfForm]:
    """The widely owned players with the fewest points in the window."""
    points = func.coalesce(stats.c.points, 0)
    query = (
        select(Player, Club, points)
        .join(Club, Player.club_id == Club.id)
        .outerjoin(stats, stats.c.player_id == Player.id)
        .where(Player.ownership_pct >= POPULAR_OWNERSHIP_PCT)
        .order_by(points, Player.id)
        .limit(LIST_SIZE)
    )
    return [
        OutOfForm(
            player=player_summary(player, club),
            ownership_pct=player.ownership_pct,
            points_in_window=points_in_window,
        )
        for player, club, points_in_window in await session.execute(query)
    ]


RANKINGS = {
    "underrated_in_price_band": player_value.underrated_in_price_band,
    "overrated_in_price_band": player_value.overrated_in_price_band,
    "underrated_vs_position": player_value.underrated_vs_position,
    "overrated_vs_position": player_value.overrated_vs_position,
}


async def value_lists(
    session: AsyncSession, stats: Subquery
) -> dict[str, ValueByPosition]:
    """Underrated and overrated players per position, against price bands and the
    position average."""
    query = (
        select(Player, Club, stats.c.points)
        .join(Club, Player.club_id == Club.id)
        .join(stats, stats.c.player_id == Player.id)
        .where(stats.c.minutes >= MIN_MINUTES)
    )
    eligible = (await session.execute(query)).all()
    rows = {player.id: (player, club) for player, club, _ in eligible}
    candidates = {
        code: [
            Candidate(player.id, player.price, points)
            for player, _, points in eligible
            if player.position == POSITIONS[code]
        ]
        for code in PositionCode
    }
    return {
        name: ValueByPosition(
            **{
                code.value: [value_row(score, rows) for score in rank(candidates[code])]
                for code in PositionCode
            }
        )
        for name, rank in RANKINGS.items()
    }


def value_row(score: Score, rows: dict[int, tuple[Player, Club]]) -> ValueRow:
    player, club = rows[score.player_id]
    return ValueRow(
        player=player_summary(player, club),
        points_in_window=score.points,
        compared_with=round(score.compared_with, 2),
        difference=round(score.difference, 2),
    )
