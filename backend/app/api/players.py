from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import NO_SUCH_PLAYER, error_responses
from app.db import get_db_session
from app.schemas.players import (
    PlayerDetail,
    PlayerList,
    PlayerSort,
    PositionCode,
    SortOrder,
    TopBy,
    TopLimit,
    TopPlayers,
)
from app.services import player_detail, players

MAX_INTEGER = 2**31 - 1
MAX_PRICE = Decimal("999.9")
MAX_IDS = 100

router = APIRouter(prefix="/players", tags=["players"])

Session = Annotated[AsyncSession, Depends(get_db_session)]


@router.get("", summary="Search and rank players")
async def list_players(
    session: Session,
    ids: Annotated[
        list[Annotated[int, Query(ge=1, le=MAX_INTEGER)]] | None,
        Query(
            max_length=MAX_IDS,
            description="Only these player IDs; repeat the parameter, up to 100 times. "
            "Default: every player.",
        ),
    ] = None,
    position: Annotated[
        PositionCode | None,
        Query(description="Only players in this position: GK, DEF, MID or FWD."),
    ] = None,
    club_id: Annotated[
        int | None,
        Query(ge=1, le=MAX_INTEGER, description="Only players of this club ID."),
    ] = None,
    max_price: Annotated[
        Decimal | None,
        Query(
            ge=0,
            le=MAX_PRICE,
            description="Only players priced at or below this, in millions of pounds, "
            "0 to 999.9.",
        ),
    ] = None,
    q: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=50,
            description="Only players whose name contains this text, "
            "1 to 50 characters.",
        ),
    ] = None,
    sort: Annotated[
        PlayerSort,
        Query(
            description="The stat to rank by: total_points, form, price, "
            "ownership_pct, "
            "expected_goals, expected_assists, fpl_expected_points_next, goals_scored, "
            "assists, goal_involvements, clean_sheets, goals_conceded, saves, bonus, "
            "minutes or bps. Default: total_points."
        ),
    ] = PlayerSort.TOTAL_POINTS,
    order: Annotated[
        SortOrder,
        Query(
            description="asc for lowest first, desc for highest first. Default: desc."
        ),
    ] = SortOrder.DESC,
    limit: Annotated[
        int, Query(ge=1, le=100, description="Players per page, 1 to 100. Default: 50.")
    ] = 50,
    offset: Annotated[
        int,
        Query(
            ge=0,
            le=MAX_INTEGER,
            description="How many players to skip, for paging. Default: 0.",
        ),
    ] = 0,
) -> PlayerList:
    """A page of players matching the filters, ranked by one stat. Anyone may call
    it."""
    return await players.list_players(
        session,
        ids=ids,
        position=position,
        club_id=club_id,
        max_price=max_price,
        name=q,
        sort=sort,
        order=order,
        limit=limit,
        offset=offset,
    )


@router.get("/top", summary="Best players by position")
async def top_players(
    session: Session,
    by: Annotated[
        TopBy,
        Query(
            description="The stat to rank by: total_points or form. "
            "Default: total_points."
        ),
    ] = TopBy.TOTAL_POINTS,
    limit: Annotated[
        TopLimit,
        Query(description="How many players per position: 5 or 10. Default: 5."),
    ] = TopLimit.FIVE,
) -> TopPlayers:
    """The best available players in each position by one stat. Anyone may call it."""
    return await players.top_players(session, by, limit)


@router.get(
    "/{player_id}",
    summary="Player page",
    responses=error_responses({404: NO_SUCH_PLAYER}),
)
async def get_player(
    session: Session,
    player_id: Annotated[int, Path(ge=1, le=MAX_INTEGER, description="The player ID.")],
) -> PlayerDetail:
    """A player's points by gameweek, best and worst fixture and next fixtures. Anyone
    may call it."""
    return await player_detail.get_player_detail(session, player_id)
