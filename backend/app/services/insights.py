from decimal import Decimal
from typing import Literal

from sqlalchemy import ColumnElement, Subquery, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.models import Club, Gameweek, Player, PlayerFixtureStats
from app.schemas.insights import (
    CheapBenchOption,
    InjuredPlayer,
    OpportunityInsights,
    OutOfForm,
    PerformanceGap,
    PerformanceInsights,
    StepUp,
    ValueByPosition,
    ValueRow,
)
from app.schemas.players import PositionCode
from app.services import player_value
from app.services.player_value import Candidate, Score
from app.services.players import (
    POSITIONS,
    STATUSES,
    data_updated_at,
    player_summary,
)

LIST_SIZE = 10
MIN_MINUTES = 90
POPULAR_OWNERSHIP_PCT = Decimal(10)
STEP_UP_GAMEWEEKS = 3
STEP_UP_LIST_SIZE = 5
STEP_UP_COLUMNS: dict[Literal["minutes", "points"], InstrumentedAttribute[int]] = {
    "minutes": PlayerFixtureStats.minutes,
    "points": PlayerFixtureStats.total_points,
}
CHEAP_MAX_PRICE = Decimal("5.0")
INJURED_LIST_SIZE = 20
PLAYABLE_STATUSES = ["a", "d"]
INJURED_STATUSES = ["d", "i", "s"]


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


async def opportunity_insights(session: AsyncSession) -> OpportunityInsights:
    return OpportunityInsights(
        step_ups=await step_ups(session),
        cheap_bench=await cheap_bench(session),
        injured=await injured(session),
        data_updated_at=await data_updated_at(session),
    )


async def step_ups(session: AsyncSession) -> list[StepUp]:
    """Per metric, the available or doubtful players whose average over the last
    `STEP_UP_GAMEWEEKS` finished gameweeks is furthest above their season average."""
    return [
        step_up
        for metric, column in STEP_UP_COLUMNS.items()
        for step_up in await metric_step_ups(session, metric, column)
    ]


async def metric_step_ups(
    session: AsyncSession,
    metric: Literal["minutes", "points"],
    column: InstrumentedAttribute[int],
) -> list[StepUp]:
    recent_gameweeks = (
        select(Gameweek.id)
        .where(Gameweek.finished)
        .order_by(Gameweek.id.desc())
        .limit(STEP_UP_GAMEWEEKS)
    )
    recent = func.avg(column).filter(
        PlayerFixtureStats.gameweek_id.in_(recent_gameweeks)
    )
    season = func.avg(column)
    query = (
        select(Player, Club, recent, season)
        .join(Club, Player.club_id == Club.id)
        .join(PlayerFixtureStats, PlayerFixtureStats.player_id == Player.id)
        .join(Gameweek, PlayerFixtureStats.gameweek_id == Gameweek.id)
        .where(Gameweek.finished, Player.status.in_(PLAYABLE_STATUSES))
        .group_by(Player.id, Club.id)
        .having(recent > season)
        .order_by((recent - season).desc(), Player.id)
        .limit(STEP_UP_LIST_SIZE)
    )
    return [
        StepUp(
            player=player_summary(player, club),
            metric=metric,
            recent_average=round(recent_average, 2),
            season_average=round(season_average, 2),
            rise=round(recent_average - season_average, 2),
        )
        for player, club, recent_average, season_average in await session.execute(query)
    ]


async def cheap_bench(session: AsyncSession) -> list[CheapBenchOption]:
    """The players at `CHEAP_MAX_PRICE` or less with at least `MIN_MINUTES` this
    season, by season points per £m."""
    points_per_million = Player.total_points / Player.price
    query = (
        select(Player, Club, points_per_million)
        .join(Club, Player.club_id == Club.id)
        .where(
            Player.price <= CHEAP_MAX_PRICE,
            Player.minutes >= MIN_MINUTES,
            Player.status.in_(PLAYABLE_STATUSES),
        )
        .order_by(points_per_million.desc(), Player.id)
        .limit(LIST_SIZE)
    )
    return [
        CheapBenchOption(
            player=player_summary(player, club),
            points_per_million=round(value, 2),
        )
        for player, club, value in await session.execute(query)
    ]


async def injured(session: AsyncSession) -> list[InjuredPlayer]:
    """The most owned players who are doubtful, injured or suspended."""
    query = (
        select(Player, Club)
        .join(Club, Player.club_id == Club.id)
        .where(Player.status.in_(INJURED_STATUSES))
        .order_by(Player.ownership_pct.desc(), Player.id)
        .limit(INJURED_LIST_SIZE)
    )
    return [
        InjuredPlayer(
            player=player_summary(player, club),
            status=STATUSES[player.status],
            news=player.news,
            chance_of_playing_next_round=player.chance_of_playing_next_round,
        )
        for player, club in await session.execute(query)
    ]
