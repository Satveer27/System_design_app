import asyncio
from dataclasses import dataclass
from decimal import Decimal

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.rate_limit import count_request
from app.fpl.client import fetch_entry, fetch_history, fetch_picks, fetch_transfers
from app.fpl.entry import (
    FREE_HIT,
    WILDCARD,
    History,
    Picks,
    Transfer,
    parse_entry,
    parse_history,
    parse_picks,
    parse_transfers,
)
from app.fpl.errors import FplError, FplNotFoundError
from app.models import ExpectedPointsSnapshot, Gameweek, Player, User
from app.models import ImportedSquad as SquadRow
from app.models import ImportedSquadPlayer as SquadPlayerRow
from app.redis_client import redis_client
from app.rules.squad import STARTERS, Slot
from app.rules.transfers import free_transfers_after, selling_price
from app.schemas.fpl_squad import FplSquad, FplSquadPlayer, FreeTransfersUpdate
from app.services.errors import (
    FplTeamNotFoundError,
    FplUnreachableError,
    GameweekNotFoundError,
    ImportCooldownError,
    ImportedSquadNotFoundError,
    ImportLimitError,
    NoFplTeamLinkedError,
    PlayerDataOutOfDateError,
)

FAILED_IMPORT_COOLDOWN_SECONDS = 10
REFRESH_COOLDOWN_SECONDS = 20
IMPORTS_PER_WINDOW = 15
IMPORT_COUNT_KEY = "rate:fpl-squad-import"
TENTHS_PER_MILLION = 10


def import_cooldown_key(user_id: int) -> str:
    return f"squad-import-cooldown:{user_id}"


def refresh_cooldown_key(user_id: int) -> str:
    return f"squad-refresh-cooldown:{user_id}"


@dataclass(frozen=True)
class FplSquadData:
    """One team's squad as FPL holds it after a deadline."""

    source_gameweek: int
    deadline_gameweek: int
    started_gameweek: int
    picks: Picks
    free_transfers: int
    purchase_prices: dict[int, Decimal]  # £m, by player bought in a transfer


async def get_fpl_squad(
    session: AsyncSession,
    user: User,
    gameweek: int,
    transport: httpx.BaseTransport | None,
) -> FplSquad:
    row = await stored_squad(session, user.id, gameweek)
    if row is None:
        row = await import_squad(session, user, gameweek, transport)
    return await squad_response(session, row)


async def refresh_fpl_squad(
    session: AsyncSession,
    user: User,
    gameweek: int,
    transport: httpx.BaseTransport | None,
) -> FplSquad:
    """Imports the squad again and replaces the stored one.

    A stored squad from the latest deadline is returned without calling FPL.
    """
    user_id = user.id
    team_id = await linked_team(session, user, gameweek)
    stored = await stored_squad(session, user_id, gameweek)
    if stored is not None and await from_latest_deadline(session, stored):
        return await squad_response(session, stored)
    cooldown_key = refresh_cooldown_key(user_id)
    if not await redis_client.set(
        cooldown_key, 1, ex=REFRESH_COOLDOWN_SECONDS, nx=True
    ):
        raise ImportCooldownError
    row = await fetch_squad(session, user_id, team_id, gameweek, transport)
    if stored is not None:
        await session.delete(stored)
        await session.flush()
    return await squad_response(session, await save_squad(session, row))


async def from_latest_deadline(session: AsyncSession, squad: SquadRow) -> bool:
    """Whether no deadline up to the squad's gameweek has passed since its import,
    going by the stored current gameweek."""
    current = await session.scalar(select(Gameweek.id).where(Gameweek.is_current))
    if current is None:
        return False
    return squad.deadline_gameweek >= min(squad.gameweek_id, current)


async def set_free_transfers(
    session: AsyncSession, user: User, gameweek: int, request: FreeTransfersUpdate
) -> FplSquad:
    row = await stored_squad(session, user.id, gameweek)
    if row is None:
        raise ImportedSquadNotFoundError
    row.free_transfers = request.free_transfers
    await session.commit()
    return await squad_response(session, row)


async def stored_squad(
    session: AsyncSession, user_id: int, gameweek: int
) -> SquadRow | None:
    return await session.scalar(
        select(SquadRow).where(
            SquadRow.user_id == user_id, SquadRow.gameweek_id == gameweek
        )
    )


async def import_squad(
    session: AsyncSession,
    user: User,
    gameweek: int,
    transport: httpx.BaseTransport | None,
) -> SquadRow:
    user_id = user.id
    team_id = await linked_team(session, user, gameweek)
    cooldown_key = import_cooldown_key(user_id)
    if await redis_client.exists(cooldown_key):
        raise ImportCooldownError
    try:
        row = await fetch_squad(session, user_id, team_id, gameweek, transport)
    except (FplTeamNotFoundError, FplUnreachableError, PlayerDataOutOfDateError):
        await redis_client.set(cooldown_key, 1, ex=FAILED_IMPORT_COOLDOWN_SECONDS)
        raise
    return await save_squad(session, row)


async def linked_team(session: AsyncSession, user: User, gameweek: int) -> int:
    """The user's FPL team ID, for a gameweek that is stored."""
    if await session.get(Gameweek, gameweek) is None:
        raise GameweekNotFoundError
    if user.fpl_team_id is None:
        raise NoFplTeamLinkedError
    return user.fpl_team_id


async def save_squad(session: AsyncSession, row: SquadRow) -> SquadRow:
    """Stores the squad, or returns the one a racing request stored first."""
    user_id, gameweek = row.user_id, row.gameweek_id
    session.add(row)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        stored = await stored_squad(session, user_id, gameweek)
        if stored is None:
            raise
        return stored
    await session.refresh(row)
    return row


async def fetch_squad(
    session: AsyncSession,
    user_id: int,
    team_id: int,
    gameweek: int,
    transport: httpx.BaseTransport | None,
) -> SquadRow:
    """The team's squad for the gameweek, read from FPL and not stored."""
    if await count_request(redis_client, IMPORT_COUNT_KEY) > IMPORTS_PER_WINDOW:
        raise ImportLimitError
    data = await fetch_squad_data(team_id, gameweek, transport)
    picks = data.picks.picks
    await require_known_players(session, data.picks)
    first_prices = await first_gameweek_prices(
        session, data.started_gameweek, [pick.element for pick in picks]
    )
    return SquadRow(
        user_id=user_id,
        gameweek_id=gameweek,
        source_gameweek=data.source_gameweek,
        deadline_gameweek=data.deadline_gameweek,
        captain_id=next(p.element for p in picks if p.is_captain),
        vice_captain_id=next(p.element for p in picks if p.is_vice_captain),
        bank=Decimal(data.picks.entry_history.bank) / TENTHS_PER_MILLION,
        free_transfers=data.free_transfers,
        players=[
            squad_player_row(
                pick.element,
                pick.position,
                data.purchase_prices.get(pick.element, first_prices.get(pick.element)),
            )
            for pick in picks
        ],
    )


async def require_known_players(session: AsyncSession, picks: Picks) -> None:
    wanted = {pick.element for pick in picks.picks}
    known = await session.scalars(select(Player.id).where(Player.id.in_(wanted)))
    if set(known) != wanted:
        raise PlayerDataOutOfDateError


async def first_gameweek_prices(
    session: AsyncSession, started_gameweek: int, player_ids: list[int]
) -> dict[int, Decimal]:
    """Each player's price in the team's first gameweek, where it is stored.

    The start price for a team that started in gameweek 1, else the price in that
    gameweek's snapshot.
    """
    if started_gameweek == 1:
        query = select(Player.id, Player.start_price).where(Player.id.in_(player_ids))
    else:
        query = select(
            ExpectedPointsSnapshot.player_id, ExpectedPointsSnapshot.price
        ).where(
            ExpectedPointsSnapshot.gameweek_id == started_gameweek,
            ExpectedPointsSnapshot.player_id.in_(player_ids),
        )
    return {
        player_id: price
        for player_id, price in await session.execute(query)
        if price is not None
    }


async def fetch_squad_data(
    team_id: int, gameweek: int, transport: httpx.BaseTransport | None
) -> FplSquadData:
    """The squad after the gameweek's deadline, or after the team's latest one if
    the gameweek has not started."""
    try:
        entry = parse_entry(await fetch_team(team_id, transport))
        deadline_gameweek = min(gameweek, entry.current_event or gameweek)
        raw_history, raw_transfers = await asyncio.gather(
            asyncio.to_thread(fetch_history, team_id, transport),
            asyncio.to_thread(fetch_transfers, team_id, transport),
        )
        history = parse_history(raw_history)
        transfers = parse_transfers(raw_transfers)
        free_hits = {chip.event for chip in history.chips if chip.name == FREE_HIT}
        source_gameweek = squad_gameweek(
            entry.started_event, deadline_gameweek, free_hits
        )
        raw = await asyncio.to_thread(fetch_picks, team_id, source_gameweek, transport)
        return FplSquadData(
            source_gameweek=source_gameweek,
            deadline_gameweek=deadline_gameweek,
            started_gameweek=entry.started_event,
            picks=parse_picks(raw),
            free_transfers=free_transfers_at(history, deadline_gameweek),
            purchase_prices=purchase_prices(transfers, deadline_gameweek, free_hits),
        )
    except FplError as error:
        raise FplUnreachableError from error


async def fetch_team(team_id: int, transport: httpx.BaseTransport | None) -> bytes:
    try:
        return await asyncio.to_thread(fetch_entry, team_id, transport)
    except FplNotFoundError as error:
        raise FplTeamNotFoundError from error


def squad_gameweek(
    started_gameweek: int, deadline_gameweek: int, free_hits: set[int]
) -> int:
    """The latest gameweek up to the deadline's whose squad was not a Free Hit one."""
    kept = [
        gameweek
        for gameweek in range(started_gameweek, deadline_gameweek + 1)
        if gameweek not in free_hits
    ]
    return max(kept, default=deadline_gameweek)


def free_transfers_at(history: History, deadline_gameweek: int) -> int:
    """Free transfers for the gameweek after the deadline's."""
    weeks = sorted(history.current, key=lambda week: week.event)
    made = {
        week.event: week.event_transfers
        for week in weeks
        if week.event <= deadline_gameweek
    }
    chips = {chip.event for chip in history.chips if chip.name in (WILDCARD, FREE_HIT)}
    return free_transfers_after(made, chips)


def purchase_prices(
    transfers: list[Transfer], deadline_gameweek: int, free_hits: set[int]
) -> dict[int, Decimal]:
    """The price paid in each player's latest transfer in, up to the deadline's
    gameweek, leaving out Free Hit gameweeks."""
    kept = [
        transfer
        for transfer in transfers
        if transfer.event <= deadline_gameweek and transfer.event not in free_hits
    ]
    return {
        transfer.element_in: Decimal(transfer.element_in_cost) / TENTHS_PER_MILLION
        for transfer in sorted(kept, key=lambda transfer: transfer.time)
    }


def squad_player_row(
    player_id: int, position: int, purchase_price: Decimal | None
) -> SquadPlayerRow:
    starts = position <= STARTERS
    return SquadPlayerRow(
        player_id=player_id,
        slot=Slot.PITCH if starts else Slot.BENCH,
        bench_order=None if starts else position - STARTERS,
        purchase_price=purchase_price,
    )


async def gameweek_prices(
    session: AsyncSession, gameweek: int, player_ids: list[int]
) -> dict[int, Decimal]:
    """Each player's price in the gameweek's snapshot, else his stored price."""
    stored = await session.scalars(select(Player).where(Player.id.in_(player_ids)))
    snapshots = {
        snapshot.player_id: snapshot
        for snapshot in await session.scalars(
            select(ExpectedPointsSnapshot).where(
                ExpectedPointsSnapshot.gameweek_id == gameweek,
                ExpectedPointsSnapshot.player_id.in_(player_ids),
            )
        )
    }
    return {
        player.id: gameweek_price(snapshots.get(player.id), player) for player in stored
    }


def gameweek_price(snapshot: ExpectedPointsSnapshot | None, player: Player) -> Decimal:
    """The player's price in the gameweek's snapshot, else his stored price."""
    return (snapshot or player).price


async def squad_response(session: AsyncSession, row: SquadRow) -> FplSquad:
    prices = await gameweek_prices(
        session, row.gameweek_id, [p.player_id for p in row.players]
    )
    return FplSquad(
        gameweek=row.gameweek_id,
        source_gameweek=row.source_gameweek,
        players=[
            FplSquadPlayer(
                player_id=p.player_id,
                slot=p.slot,
                bench_order=p.bench_order,
                purchase_price=(
                    None if p.purchase_price is None else float(p.purchase_price)
                ),
                selling_price=float(
                    selling_price(p.purchase_price, prices[p.player_id])
                ),
            )
            for p in row.players
        ],
        captain_id=row.captain_id,
        vice_captain_id=row.vice_captain_id,
        bank=float(row.bank),
        free_transfers=row.free_transfers,
        budget_exact=all(p.purchase_price is not None for p in row.players),
    )
