from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.tokens import new_token
from app.models import Club, Player, User
from app.models import Tier as TierRow
from app.models import TierList as TierListRow
from app.models import TierPlayer as TierPlayerRow
from app.schemas.tier_lists import (
    MAX_TIER_LISTS_PER_USER,
    SharedTier,
    SharedTierList,
    ShareLink,
    Tier,
    TierList,
    TierListItems,
    TierListWrite,
)
from app.services.errors import (
    SharedTierListNotFoundError,
    TierListLimitError,
    TierListNotFoundError,
    UnknownPlayersError,
)
from app.services.players import player_summary


async def list_tier_lists(
    session: AsyncSession, user: User, site_url: str
) -> TierListItems:
    rows = await session.scalars(
        select(TierListRow)
        .where(TierListRow.user_id == user.id)
        .order_by(TierListRow.id)
    )
    return TierListItems(items=[tier_list_response(row, site_url) for row in rows])


async def create_tier_list(
    session: AsyncSession, user: User, request: TierListWrite, site_url: str
) -> TierList:
    counted = await session.execute(
        select(func.count()).where(TierListRow.user_id == user.id)
    )
    if counted.scalar_one() >= MAX_TIER_LISTS_PER_USER:
        raise TierListLimitError
    await require_known_players(session, request)
    row = TierListRow(user_id=user.id, name=request.name, tiers=tier_rows(request))
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return tier_list_response(row, site_url)


async def get_tier_list(
    session: AsyncSession, user: User, tier_list_id: int, site_url: str
) -> TierList:
    return tier_list_response(
        await owned_tier_list(session, user, tier_list_id), site_url
    )


async def update_tier_list(
    session: AsyncSession,
    user: User,
    tier_list_id: int,
    request: TierListWrite,
    site_url: str,
) -> TierList:
    row = await owned_tier_list(session, user, tier_list_id)
    await require_known_players(session, request)
    row.name = request.name
    row.updated_at = datetime.now(UTC)
    row.tiers = tier_rows(request)
    await session.commit()
    await session.refresh(row)
    return tier_list_response(row, site_url)


async def delete_tier_list(
    session: AsyncSession, user: User, tier_list_id: int
) -> None:
    await session.delete(await owned_tier_list(session, user, tier_list_id))
    await session.commit()


async def start_sharing(
    session: AsyncSession, user: User, tier_list_id: int, site_url: str
) -> ShareLink:
    row = await owned_tier_list(session, user, tier_list_id)
    if row.share_token is None:
        row.share_token = new_token()
        await session.commit()
    return ShareLink(share_url=share_url(site_url, row.share_token))


async def stop_sharing(session: AsyncSession, user: User, tier_list_id: int) -> None:
    row = await owned_tier_list(session, user, tier_list_id)
    row.share_token = None
    await session.commit()


async def get_shared_tier_list(session: AsyncSession, token: str) -> SharedTierList:
    found_list = await session.execute(
        select(TierListRow, User.username)
        .join(User, TierListRow.user_id == User.id)
        .where(TierListRow.share_token == token)
    )
    result = found_list.one_or_none()
    if result is None:
        raise SharedTierListNotFoundError
    row, owner_username = result
    wanted = {p.player_id for tier in row.tiers for p in tier.players}
    found = await session.execute(
        select(Player, Club)
        .join(Club, Player.club_id == Club.id)
        .where(Player.id.in_(wanted))
    )
    summaries = {player.id: player_summary(player, club) for player, club in found}
    return SharedTierList(
        name=row.name,
        owner_username=owner_username,
        tiers=[
            SharedTier(
                label=tier.label,
                players=[summaries[p.player_id] for p in tier.players],
            )
            for tier in row.tiers
        ],
    )


async def owned_tier_list(
    session: AsyncSession, user: User, tier_list_id: int
) -> TierListRow:
    row = await session.get(TierListRow, tier_list_id)
    if row is None or row.user_id != user.id:
        raise TierListNotFoundError
    return row


async def require_known_players(session: AsyncSession, request: TierListWrite) -> None:
    wanted = {i for tier in request.tiers for i in tier.player_ids}
    known = await session.scalars(select(Player.id).where(Player.id.in_(wanted)))
    if set(known) != wanted:
        raise UnknownPlayersError


def tier_rows(request: TierListWrite) -> list[TierRow]:
    return [
        TierRow(
            position=position,
            label=tier.label,
            players=[
                TierPlayerRow(player_id=player_id, position=index)
                for index, player_id in enumerate(tier.player_ids)
            ],
        )
        for position, tier in enumerate(request.tiers)
    ]


def share_url(site_url: str, token: str) -> str:
    return f"{site_url.rstrip('/')}/shared/tier-lists/{token}"


def tier_list_response(row: TierListRow, site_url: str) -> TierList:
    return TierList(
        id=row.id,
        name=row.name,
        tiers=[
            Tier(
                id=tier.id,
                label=tier.label,
                player_ids=[p.player_id for p in tier.players],
            )
            for tier in row.tiers
        ],
        share_url=share_url(site_url, row.share_token) if row.share_token else None,
        updated_at=row.updated_at,
    )
