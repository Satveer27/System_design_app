import asyncio
from decimal import Decimal

import httpx
from sqlalchemy import Select, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.fpl.client import fetch_entry, fetch_picks
from app.fpl.entry import Picks, parse_entry, parse_picks
from app.fpl.errors import FplError
from app.models import Gameweek, Player, User
from app.models import ImportedSquad as SquadRow
from app.models import ImportedSquadPlayer as SquadPlayerRow
from app.rules.squad import STARTERS, Slot
from app.schemas.fpl_squad import FplSquad, FreeTransfersUpdate
from app.schemas.plans import PlanPlayer
from app.services.errors import (
    FplUnreachableError,
    GameweekNotFoundError,
    ImportedSquadNotFoundError,
    NoFplTeamLinkedError,
)

DEFAULT_FREE_TRANSFERS = 1


async def get_fpl_squad(
    session: AsyncSession,
    user: User,
    gameweek: int,
    transport: httpx.BaseTransport | None,
) -> FplSquad:
    row = await stored_squad(session, user.id, gameweek)
    if row is None:
        row = await import_squad(session, user, gameweek, transport)
    return squad_response(row)


async def set_free_transfers(
    session: AsyncSession, user: User, gameweek: int, request: FreeTransfersUpdate
) -> FplSquad:
    row = await stored_squad(session, user.id, gameweek)
    if row is None:
        raise ImportedSquadNotFoundError
    row.free_transfers = request.free_transfers
    await session.commit()
    return squad_response(row)


def squad_query(user_id: int, gameweek: int) -> Select[SquadRow]:
    return select(SquadRow).where(
        SquadRow.user_id == user_id, SquadRow.gameweek_id == gameweek
    )


async def stored_squad(
    session: AsyncSession, user_id: int, gameweek: int
) -> SquadRow | None:
    return await session.scalar(squad_query(user_id, gameweek))


async def import_squad(
    session: AsyncSession,
    user: User,
    gameweek: int,
    transport: httpx.BaseTransport | None,
) -> SquadRow:
    if await session.get(Gameweek, gameweek) is None:
        raise GameweekNotFoundError
    if user.fpl_team_id is None:
        raise NoFplTeamLinkedError
    user_id = user.id
    picks = await fetch_current_picks(user.fpl_team_id, gameweek, transport)
    known = set(
        await session.scalars(
            select(Player.id).where(Player.id.in_([p.element for p in picks.picks]))
        )
    )
    if known != {pick.element for pick in picks.picks}:
        raise FplUnreachableError
    row = SquadRow(
        user_id=user_id,
        gameweek_id=gameweek,
        captain_id=next(p.element for p in picks.picks if p.is_captain),
        vice_captain_id=next(p.element for p in picks.picks if p.is_vice_captain),
        bank=Decimal(picks.entry_history.bank) / 10,
        free_transfers=DEFAULT_FREE_TRANSFERS,
        players=[squad_player_row(pick.element, pick.position) for pick in picks.picks],
    )
    session.add(row)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        return await reread_squad(session, user_id, gameweek)
    await session.refresh(row)
    return row


async def reread_squad(session: AsyncSession, user_id: int, gameweek: int) -> SquadRow:
    """The squad another request stored first."""
    return (await session.scalars(squad_query(user_id, gameweek))).one()


async def fetch_current_picks(
    team_id: int, gameweek: int, transport: httpx.BaseTransport | None
) -> Picks:
    """Picks of the gameweek, or of the team's latest gameweek if it has not started."""
    try:
        entry = parse_entry(await asyncio.to_thread(fetch_entry, team_id, transport))
        picks_gameweek = min(gameweek, entry.current_event or gameweek)
        raw = await asyncio.to_thread(fetch_picks, team_id, picks_gameweek, transport)
        return parse_picks(raw)
    except FplError as error:
        raise FplUnreachableError from error


def squad_player_row(player_id: int, position: int) -> SquadPlayerRow:
    starts = position <= STARTERS
    return SquadPlayerRow(
        player_id=player_id,
        slot=Slot.PITCH if starts else Slot.BENCH,
        bench_order=None if starts else position - STARTERS,
    )


def squad_response(row: SquadRow) -> FplSquad:
    return FplSquad(
        gameweek=row.gameweek_id,
        players=[
            PlanPlayer(player_id=p.player_id, slot=p.slot, bench_order=p.bench_order)
            for p in row.players
        ],
        captain_id=row.captain_id,
        vice_captain_id=row.vice_captain_id,
        bank=float(row.bank),
        free_transfers=row.free_transfers,
    )
