from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ExpectedPointsSnapshot, Gameweek, ImportedSquad, Player, User
from app.models import Plan as PlanRow
from app.models import PlanPlayer as PlanPlayerRow
from app.rules.squad import BUDGET, Slot, SquadPlayer, check_squad
from app.rules.transfers import count_transfers, selling_price, transfer_cost
from app.schemas.plans import (
    MAX_PLANS_PER_GAMEWEEK,
    Plan,
    PlanCreate,
    PlanList,
    PlanPlayer,
    PlanProblem,
    PlanUpdate,
    PlanValidation,
    Transfers,
)
from app.services.errors import (
    GameweekNotFoundError,
    ImportedSquadNotFoundError,
    PlanLimitError,
    PlanNotFoundError,
    UnknownPlayersError,
)
from app.services.players import data_updated_at
from app.services.squad_import import gameweek_price, stored_squad


async def list_plans(session: AsyncSession, user: User, gameweek: int) -> PlanList:
    rows = await session.scalars(
        select(PlanRow)
        .where(PlanRow.user_id == user.id, PlanRow.gameweek_id == gameweek)
        .order_by(PlanRow.id)
    )
    plan_rows = list(rows)
    return PlanList(
        items=await plan_responses(session, plan_rows),
        data_updated_at=await data_updated_at(session),
    )


async def create_plan(session: AsyncSession, user: User, request: PlanCreate) -> Plan:
    if await session.get(Gameweek, request.gameweek) is None:
        raise GameweekNotFoundError
    counted = await session.execute(
        select(func.count()).where(
            PlanRow.user_id == user.id, PlanRow.gameweek_id == request.gameweek
        )
    )
    count = counted.scalar_one()
    if count >= MAX_PLANS_PER_GAMEWEEK:
        raise PlanLimitError
    row = PlanRow(user_id=user.id, gameweek_id=request.gameweek, name=request.name)
    if request.start_from == "imported_squad":
        squad = await stored_squad(session, user.id, request.gameweek)
        if squad is None:
            raise ImportedSquadNotFoundError
        copy_squad(row, squad)
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return (await plan_responses(session, [row]))[0]


def copy_squad(row: PlanRow, squad: ImportedSquad) -> None:
    row.captain_id = squad.captain_id
    row.vice_captain_id = squad.vice_captain_id
    row.players = [
        PlanPlayerRow(
            player_id=player.player_id, slot=player.slot, bench_order=player.bench_order
        )
        for player in squad.players
    ]


async def get_plan(session: AsyncSession, user: User, plan_id: int) -> Plan:
    row = await owned_plan(session, user, plan_id)
    return (await plan_responses(session, [row]))[0]


async def update_plan(
    session: AsyncSession, user: User, plan_id: int, request: PlanUpdate
) -> Plan:
    row = await owned_plan(session, user, plan_id)
    await require_known_players(session, request)
    row.name = request.name
    row.captain_id = request.captain_id
    row.vice_captain_id = request.vice_captain_id
    row.chip = request.chip
    row.updated_at = func.now()
    row.players = [
        PlanPlayerRow(
            player_id=player.player_id, slot=player.slot, bench_order=player.bench_order
        )
        for player in request.players
    ]
    await session.commit()
    await session.refresh(row)
    return (await plan_responses(session, [row]))[0]


async def delete_plan(session: AsyncSession, user: User, plan_id: int) -> None:
    await session.delete(await owned_plan(session, user, plan_id))
    await session.commit()


async def owned_plan(session: AsyncSession, user: User, plan_id: int) -> PlanRow:
    row = await session.get(PlanRow, plan_id)
    if row is None or row.user_id != user.id:
        raise PlanNotFoundError
    return row


async def require_known_players(session: AsyncSession, request: PlanUpdate) -> None:
    wanted = {player.player_id for player in request.players}
    wanted |= {
        player_id
        for player_id in (request.captain_id, request.vice_captain_id)
        if player_id is not None
    }
    known = await session.scalars(select(Player.id).where(Player.id.in_(wanted)))
    if set(known) != wanted:
        raise UnknownPlayersError


async def plan_responses(session: AsyncSession, rows: list[PlanRow]) -> list[Plan]:
    squads = {
        (squad.user_id, squad.gameweek_id): squad
        for squad in await session.scalars(
            select(ImportedSquad).where(
                ImportedSquad.user_id.in_({r.user_id for r in rows}),
                ImportedSquad.gameweek_id.in_({r.gameweek_id for r in rows}),
            )
        )
    }
    player_ids = {p.player_id for row in rows for p in row.players}
    player_ids |= {p.player_id for squad in squads.values() for p in squad.players}
    stored = {
        player.id: player
        for player in await session.scalars(
            select(Player).where(Player.id.in_(player_ids))
        )
    }
    snapshots = {
        (snapshot.gameweek_id, snapshot.player_id): snapshot
        for snapshot in await session.scalars(
            select(ExpectedPointsSnapshot).where(
                ExpectedPointsSnapshot.gameweek_id.in_({r.gameweek_id for r in rows}),
                ExpectedPointsSnapshot.player_id.in_(player_ids),
            )
        )
    }
    updated = await data_updated_at(session)
    return [
        plan_response(
            row, stored, snapshots, squads.get((row.user_id, row.gameweek_id)), updated
        )
        for row in rows
    ]


def plan_response(
    row: PlanRow,
    stored: dict[int, Player],
    snapshots: dict[tuple[int, int], ExpectedPointsSnapshot],
    imported: ImportedSquad | None,
    updated: datetime | None,
) -> Plan:
    """Figures come from the gameweek's snapshot, else from the player. A player of
    the imported squad costs his selling price."""
    squad = []
    expected: dict[int, Decimal | None] = {}
    owned = selling_prices(row.gameweek_id, imported, stored, snapshots)
    for p in row.players:
        snapshot = snapshots.get((row.gameweek_id, p.player_id))
        player = stored[p.player_id]
        figures = snapshot or player
        squad.append(
            SquadPlayer(
                p.player_id,
                figures.position,
                figures.club_id,
                owned.get(p.player_id, figures.price),
                p.slot,
                p.bench_order,
            )
        )
        expected[p.player_id] = (
            snapshot.expected_points if snapshot else player.fpl_expected_points_next
        )
    budget = BUDGET if imported is None else imported.bank + sum(owned.values())
    check = check_squad(squad, row.captain_id, row.vice_captain_id, budget)
    return Plan(
        id=row.id,
        gameweek=row.gameweek_id,
        name=row.name,
        players=[
            PlanPlayer(player_id=p.player_id, slot=p.slot, bench_order=p.bench_order)
            for p in row.players
        ],
        captain_id=row.captain_id,
        vice_captain_id=row.vice_captain_id,
        validation=PlanValidation(
            valid=not check.problems,
            budget_remaining=float(check.budget_remaining),
            problems=[
                PlanProblem(code=p.code, message=p.message) for p in check.problems
            ],
        ),
        transfers=transfers_against(row, imported),
        chip=row.chip,
        fpl_expected_points_total=float(expected_points_total(row, expected)),
        data_updated_at=updated,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def selling_prices(
    gameweek: int,
    imported: ImportedSquad | None,
    stored: dict[int, Player],
    snapshots: dict[tuple[int, int], ExpectedPointsSnapshot],
) -> dict[int, Decimal]:
    """Selling price of each imported player, from the gameweek's snapshot price,
    else from the player's."""
    if imported is None:
        return {}
    return {
        p.player_id: selling_price(
            p.purchase_price,
            gameweek_price(snapshots.get((gameweek, p.player_id)), stored[p.player_id]),
        )
        for p in imported.players
    }


def transfers_against(row: PlanRow, squad: ImportedSquad | None) -> Transfers | None:
    if squad is None:
        return None
    count = count_transfers(
        {p.player_id for p in squad.players}, {p.player_id for p in row.players}
    )
    return Transfers(
        count=count,
        free=squad.free_transfers,
        cost_points=0 if row.chip else transfer_cost(count, squad.free_transfers),
    )


def expected_points_total(row: PlanRow, expected: dict[int, Decimal | None]) -> Decimal:
    """Starters' expected points, with the captain's counted twice."""
    starters = [p.player_id for p in row.players if p.slot is Slot.PITCH]
    total = sum((expected[i] or Decimal(0) for i in starters), Decimal(0))
    if row.captain_id in starters:
        total += expected[row.captain_id] or Decimal(0)
    return total
