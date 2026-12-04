from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Club, FavouriteClub, FavouritePlayer, Player, User
from app.schemas.favourites import Favourites
from app.schemas.players import ClubSummary
from app.services.errors import ClubNotFoundError, PlayerNotFoundError
from app.services.players import data_updated_at, summaries


async def list_favourites(session: AsyncSession, user: User) -> Favourites:
    players = await summaries(
        session,
        select(Player, Club)
        .join(Club, Player.club_id == Club.id)
        .join(FavouritePlayer, FavouritePlayer.player_id == Player.id)
        .where(FavouritePlayer.user_id == user.id)
        .order_by(Player.id),
    )
    clubs = await session.scalars(
        select(Club)
        .join(FavouriteClub, FavouriteClub.club_id == Club.id)
        .where(FavouriteClub.user_id == user.id)
        .order_by(Club.id)
    )
    return Favourites(
        players=players,
        clubs=[
            ClubSummary(id=club.id, name=club.name, short_name=club.short_name)
            for club in clubs
        ],
        data_updated_at=await data_updated_at(session),
    )


async def add_player(session: AsyncSession, user: User, player_id: int) -> None:
    await require_player(session, player_id)
    await session.execute(
        insert(FavouritePlayer)
        .values(user_id=user.id, player_id=player_id)
        .on_conflict_do_nothing()
    )
    await session.commit()


async def remove_player(session: AsyncSession, user: User, player_id: int) -> None:
    await require_player(session, player_id)
    await session.execute(
        delete(FavouritePlayer).where(
            FavouritePlayer.user_id == user.id, FavouritePlayer.player_id == player_id
        )
    )
    await session.commit()


async def add_club(session: AsyncSession, user: User, club_id: int) -> None:
    await require_club(session, club_id)
    await session.execute(
        insert(FavouriteClub)
        .values(user_id=user.id, club_id=club_id)
        .on_conflict_do_nothing()
    )
    await session.commit()


async def remove_club(session: AsyncSession, user: User, club_id: int) -> None:
    await require_club(session, club_id)
    await session.execute(
        delete(FavouriteClub).where(
            FavouriteClub.user_id == user.id, FavouriteClub.club_id == club_id
        )
    )
    await session.commit()


async def require_player(session: AsyncSession, player_id: int) -> None:
    if await session.get(Player, player_id) is None:
        raise PlayerNotFoundError


async def require_club(session: AsyncSession, club_id: int) -> None:
    if await session.get(Club, club_id) is None:
        raise ClubNotFoundError
