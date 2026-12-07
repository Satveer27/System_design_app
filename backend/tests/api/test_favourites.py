import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import FavouriteClub, FavouritePlayer, Player, User
from app.schemas.players import PlayerSummary
from tests.api.stored_responses import BOOTSTRAP
from tests.api.test_plans import csrf_headers

KINDS = ["players", "clubs"]


async def change(browser: AsyncClient, method: str, kind: str, item_id: int) -> int:
    response = await browser.request(
        method, f"/api/favourites/{kind}/{item_id}", headers=await csrf_headers(browser)
    )
    return response.status_code


async def test_listing_without_signing_in_gets_401(browser: AsyncClient) -> None:
    assert (await browser.get("/api/favourites")).status_code == 401


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("method", ["PUT", "DELETE"])
async def test_changing_without_signing_in_gets_401(
    browser: AsyncClient, kind: str, method: str
) -> None:
    assert await change(browser, method, kind, 1) == 401


async def test_a_new_user_has_no_favourites(signed_in: AsyncClient) -> None:
    response = await signed_in.get("/api/favourites")

    assert response.status_code == 200
    body = response.json()
    assert (body["players"], body["clubs"]) == ([], [])


async def test_listing_has_the_contract_shape(
    signed_in: AsyncClient, stored_players: list[Player]
) -> None:
    player = stored_players[0]
    assert await change(signed_in, "PUT", "players", player.id) == 204
    assert await change(signed_in, "PUT", "clubs", player.club_id) == 204

    body = (await signed_in.get("/api/favourites")).json()

    assert set(body) == {"players", "clubs", "data_updated_at"}
    assert body["data_updated_at"] is not None
    assert [item["id"] for item in body["players"]] == [player.id]
    assert set(body["players"][0]) == set(PlayerSummary.model_fields)
    assert set(body["clubs"][0]) == {"id", "code", "name", "short_name"}
    assert body["clubs"][0]["id"] == player.club_id
    club_code = next(c.code for c in BOOTSTRAP.clubs if c.id == player.club_id)
    assert body["clubs"][0]["code"] == club_code
    assert body["players"][0]["code"] == player.code
    assert body["players"][0]["club"]["code"] == club_code


@pytest.mark.parametrize("kind", KINDS)
async def test_adding_twice_and_removing_a_non_favourite_have_no_effect(
    signed_in: AsyncClient, stored_players: list[Player], kind: str
) -> None:
    item_id = stored_players[0].id if kind == "players" else stored_players[0].club_id

    assert await change(signed_in, "DELETE", kind, item_id) == 204
    assert await change(signed_in, "PUT", kind, item_id) == 204
    assert await change(signed_in, "PUT", kind, item_id) == 204
    assert len((await signed_in.get("/api/favourites")).json()[kind]) == 1
    assert await change(signed_in, "DELETE", kind, item_id) == 204
    assert (await signed_in.get("/api/favourites")).json()[kind] == []


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("method", ["PUT", "DELETE"])
@pytest.mark.parametrize("item_id", [999999, 2**31 - 1])
async def test_an_unknown_id_gets_404(
    signed_in: AsyncClient, kind: str, method: str, item_id: int
) -> None:
    response = await signed_in.request(
        method,
        f"/api/favourites/{kind}/{item_id}",
        headers=await csrf_headers(signed_in),
    )

    assert response.status_code == 404
    assert set(response.json()) == {"detail", "code"}


@pytest.mark.parametrize("item_id", [0, 2**31])
async def test_an_id_out_of_range_gets_422(
    signed_in: AsyncClient, item_id: int
) -> None:
    assert await change(signed_in, "PUT", "players", item_id) == 422


async def test_favourites_are_per_user(
    signed_in: AsyncClient, stored_players: list[Player], db_session: AsyncSession
) -> None:
    other = User(email="other@example.com", username="rival")
    db_session.add(other)
    await db_session.flush()
    assert await change(signed_in, "PUT", "players", stored_players[0].id) == 204

    db_session.add(FavouriteClub(user_id=other.id, club_id=stored_players[0].club_id))
    await db_session.flush()

    body = (await signed_in.get("/api/favourites")).json()
    assert body["clubs"] == []
    assert [item["id"] for item in body["players"]] == [stored_players[0].id]


async def test_deleting_leaves_another_users_favourite(
    signed_in: AsyncClient, stored_players: list[Player], db_session: AsyncSession
) -> None:
    other = User(email="other@example.com", username="rival")
    db_session.add(other)
    await db_session.flush()
    player_id = stored_players[0].id
    db_session.add(FavouritePlayer(user_id=other.id, player_id=player_id))
    await db_session.flush()

    assert await change(signed_in, "DELETE", "players", player_id) == 204

    assert await db_session.get(FavouritePlayer, (other.id, player_id)) is not None
