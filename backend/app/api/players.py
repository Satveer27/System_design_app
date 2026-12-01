from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db_session
from app.schemas.players import (
    PlayerList,
    PlayerSort,
    PositionCode,
    SortOrder,
    TopBy,
    TopLimit,
    TopPlayers,
)
from app.services import players

MAX_INTEGER = 2**31 - 1
MAX_PRICE = Decimal("999.9")

router = APIRouter(prefix="/players")

Session = Annotated[AsyncSession, Depends(get_db_session)]


@router.get("")
async def list_players(
    session: Session,
    position: PositionCode | None = None,
    club_id: Annotated[int | None, Query(ge=1, le=MAX_INTEGER)] = None,
    max_price: Annotated[Decimal | None, Query(ge=0, le=MAX_PRICE)] = None,
    q: Annotated[str | None, Query(min_length=1, max_length=50)] = None,
    sort: PlayerSort = PlayerSort.TOTAL_POINTS,
    order: SortOrder = SortOrder.DESC,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=MAX_INTEGER)] = 0,
) -> PlayerList:
    return await players.list_players(
        session,
        position=position,
        club_id=club_id,
        max_price=max_price,
        name=q,
        sort=sort,
        order=order,
        limit=limit,
        offset=offset,
    )


@router.get("/top")
async def top_players(
    session: Session,
    by: TopBy = TopBy.TOTAL_POINTS,
    limit: TopLimit = TopLimit.FIVE,
) -> TopPlayers:
    return await players.top_players(session, by, limit)
