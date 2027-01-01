from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import ColumnElement, Select, SQLColumnExpression, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.fpl.bootstrap import Position
from app.models import Club, Player
from app.schemas.players import (
    ClubSummary,
    PlayerList,
    PlayerSort,
    PlayerStatus,
    PlayerSummary,
    PositionCode,
    SortOrder,
    TopBy,
    TopLimit,
    TopPlayers,
)

POSITIONS = {
    PositionCode.GK: Position.GOALKEEPER,
    PositionCode.DEF: Position.DEFENDER,
    PositionCode.MID: Position.MIDFIELDER,
    PositionCode.FWD: Position.FORWARD,
}
COPIED_FIELDS = PlayerSummary.model_fields.keys() - {"club", "position", "status"}
POSITION_CODES = {position: code for code, position in POSITIONS.items()}
STATUSES = {
    "a": PlayerStatus.AVAILABLE,
    "d": PlayerStatus.DOUBTFUL,
    "i": PlayerStatus.INJURED,
    "s": PlayerStatus.SUSPENDED,
    "u": PlayerStatus.UNAVAILABLE,
    "n": PlayerStatus.UNAVAILABLE,
}
UNAVAILABLE_STATUSES = [
    letter for letter, status in STATUSES.items() if status is PlayerStatus.UNAVAILABLE
]
SORT_COLUMNS: Mapping[PlayerSort, SQLColumnExpression[Any]] = {
    PlayerSort.TOTAL_POINTS: Player.total_points,
    PlayerSort.FORM: Player.form,
    PlayerSort.PRICE: Player.price,
    PlayerSort.OWNERSHIP_PCT: Player.ownership_pct,
    PlayerSort.EXPECTED_GOALS: Player.expected_goals,
    PlayerSort.EXPECTED_ASSISTS: Player.expected_assists,
    PlayerSort.FPL_EXPECTED_POINTS_NEXT: Player.fpl_expected_points_next,
    PlayerSort.GOALS_SCORED: Player.goals_scored,
    PlayerSort.ASSISTS: Player.assists,
    PlayerSort.GOAL_INVOLVEMENTS: Player.goals_scored + Player.assists,
    PlayerSort.CLEAN_SHEETS: Player.clean_sheets,
    PlayerSort.GOALS_CONCEDED: Player.goals_conceded,
    PlayerSort.SAVES: Player.saves,
    PlayerSort.BONUS: Player.bonus,
    PlayerSort.MINUTES: Player.minutes,
    PlayerSort.BPS: Player.bps,
}


async def list_players(
    session: AsyncSession,
    *,
    ids: list[int] | None,
    position: PositionCode | None,
    club_id: int | None,
    max_price: Decimal | None,
    name: str | None,
    sort: PlayerSort,
    order: SortOrder,
    limit: int,
    offset: int,
) -> PlayerList:
    filtered = select(Player, Club).join(Club, Player.club_id == Club.id)
    if ids is not None:
        filtered = filtered.where(Player.id.in_(ids))
    if position is not None:
        filtered = filtered.where(Player.position == POSITIONS[position])
    if club_id is not None:
        filtered = filtered.where(Player.club_id == club_id)
    if max_price is not None:
        filtered = filtered.where(Player.price <= max_price)
    if name is not None:
        filtered = filtered.where(name_contains(name))
    total = await session.scalar(select(func.count()).select_from(filtered.subquery()))
    page = filtered.order_by(*sort_order(sort, order)).limit(limit).offset(offset)
    return PlayerList(
        items=await summaries(session, page),
        total=total or 0,
        data_updated_at=await data_updated_at(session),
    )


def name_contains(text: str) -> ColumnElement[bool]:
    """Matches a player whose web, first or second name contains the text."""
    return (
        Player.web_name.icontains(text, autoescape=True)
        | Player.first_name.icontains(text, autoescape=True)
        | Player.second_name.icontains(text, autoescape=True)
    )


async def top_players(session: AsyncSession, by: TopBy, limit: TopLimit) -> TopPlayers:
    """The best available players of each position."""
    sort = PlayerSort(by.value)
    top = {
        code.value: await summaries(
            session,
            select(Player, Club)
            .join(Club, Player.club_id == Club.id)
            .where(
                Player.position == position,
                Player.status.not_in(UNAVAILABLE_STATUSES),
            )
            .order_by(*sort_order(sort, SortOrder.DESC))
            .limit(limit),
        )
        for code, position in POSITIONS.items()
    }
    return TopPlayers(**top, data_updated_at=await data_updated_at(session))


def sort_order(sort: PlayerSort, order: SortOrder) -> list[ColumnElement[Any]]:
    """Sorts by the column with empty values last, then by id."""
    column = SORT_COLUMNS[sort]
    ordered = column.desc() if order is SortOrder.DESC else column.asc()
    return [ordered.nulls_last(), Player.id.asc()]


async def summaries(
    session: AsyncSession, query: Select[Player, Club]
) -> list[PlayerSummary]:
    return [
        player_summary(player, club) for player, club in await session.execute(query)
    ]


def player_summary(player: Player, club: Club) -> PlayerSummary:
    return PlayerSummary(
        **{name: getattr(player, name) for name in COPIED_FIELDS},
        club=club_summary(club),
        position=POSITION_CODES[player.position],
        status=STATUSES[player.status],
    )


def club_summary(club: Club) -> ClubSummary:
    return ClubSummary(
        id=club.id, code=club.code, name=club.name, short_name=club.short_name
    )


async def data_updated_at(session: AsyncSession) -> datetime | None:
    return await session.scalar(select(func.max(Player.fetched_at)))
