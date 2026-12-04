import json
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.fpl_squad import get_fpl_transport
from app.main import app
from app.models import (
    Gameweek,
    ImportedSquad,
    ImportedSquadPlayer,
    Player,
    User,
)
from app.redis_client import redis_client
from app.rules.squad import Slot
from app.services import squad_import
from tests.api.stored_responses import FIXTURES_DIR
from tests.api.test_plans import create_plan, csrf_headers, save
from tests.conftest import delete_keys

TEAM_ID = 1
ENTRY = FIXTURES_DIR / "entry" / "entry_1.json"
PICKS = {
    10: FIXTURES_DIR / "entry" / "picks_1_gw10.json",
    13: FIXTURES_DIR / "entry" / "picks_1_gw13.json",
}
CAPTAIN, VICE_CAPTAIN = 411, 154
GW10_PICKS = json.loads(PICKS[10].read_text())["picks"]


class FakeFpl:
    """Serves the stored real `entry` and `picks` responses for team 1."""

    def __init__(self) -> None:
        self.requests: list[str] = []
        self.status = 200

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request.url.path)
        if self.status != 200:
            return httpx.Response(self.status)
        path = request.url.path
        if "/event/" not in path:
            if path != f"/api/entry/{TEAM_ID}/":
                return httpx.Response(404)
            return httpx.Response(200, content=ENTRY.read_bytes())
        gameweek = int(path.split("/")[-3])
        if gameweek not in PICKS:
            return httpx.Response(404)
        return httpx.Response(200, content=PICKS[gameweek].read_bytes())


@pytest.fixture
def fpl() -> FakeFpl:
    return FakeFpl()


@pytest.fixture
async def user(signed_in: AsyncClient, db_session: AsyncSession) -> User:
    row = await db_session.scalar(select(User))
    assert isinstance(row, User)
    return row


@pytest.fixture
async def linked(
    signed_in: AsyncClient, user: User, db_session: AsyncSession, fpl: FakeFpl
) -> AsyncIterator[AsyncClient]:
    """The signed-in browser, whose user has linked team 1, with FPL faked."""
    user.fpl_team_id = TEAM_ID
    await db_session.flush()
    app.dependency_overrides[get_fpl_transport] = lambda: httpx.MockTransport(
        fpl.handle
    )
    yield signed_in
    app.dependency_overrides.pop(get_fpl_transport)
    await delete_keys("squad-import-cooldown:*")


def expected_players(picks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    players = [
        {
            "player_id": pick["element"],
            "slot": "pitch" if pick["position"] <= 11 else "bench",
            "bench_order": None if pick["position"] <= 11 else pick["position"] - 11,
        }
        for pick in picks
    ]
    return sorted(players, key=lambda player: player["player_id"])


async def get_squad(browser: AsyncClient, gameweek: int = 10) -> Any:
    return await browser.get("/api/me/fpl-squad", params={"gameweek": gameweek})


async def put_free_transfers(
    browser: AsyncClient, free_transfers: int, gameweek: int = 10
) -> Any:
    return await browser.put(
        "/api/me/fpl-squad",
        params={"gameweek": gameweek},
        json={"free_transfers": free_transfers},
        headers=await csrf_headers(browser),
    )


async def create_from_squad(browser: AsyncClient, gameweek: int = 10) -> Any:
    return await browser.post(
        "/api/plans",
        json={"gameweek": gameweek, "name": "Real", "start_from": "imported_squad"},
        headers=await csrf_headers(browser),
    )


async def test_the_squad_has_the_contract_shape(linked: AsyncClient) -> None:
    response = await get_squad(linked)

    assert response.status_code == 200
    assert response.json() == {
        "gameweek": 10,
        "players": expected_players(GW10_PICKS),
        "captain_id": CAPTAIN,
        "vice_captain_id": VICE_CAPTAIN,
        "bank": 0.9,
        "free_transfers": 1,
    }


async def test_a_stored_squad_is_reused_without_calling_fpl(
    linked: AsyncClient, fpl: FakeFpl
) -> None:
    first = await get_squad(linked)
    calls = len(fpl.requests)

    second = await get_squad(linked)

    assert second.json() == first.json()
    assert len(fpl.requests) == calls


async def test_a_gameweek_after_the_latest_uses_the_latest_picks(
    linked: AsyncClient, fpl: FakeFpl
) -> None:
    response = await get_squad(linked, gameweek=14)

    assert response.status_code == 200
    assert response.json()["gameweek"] == 14
    assert response.json()["bank"] == 0.5
    assert fpl.requests[-1] == f"/api/entry/{TEAM_ID}/event/13/picks/"


async def test_no_linked_team_returns_409(signed_in: AsyncClient, fpl: FakeFpl) -> None:
    response = await get_squad(signed_in)

    assert response.status_code == 409
    assert response.json() == {"detail": "No FPL team ID linked"}
    assert fpl.requests == []


async def test_unreachable_fpl_returns_502_and_stores_nothing(
    linked: AsyncClient, fpl: FakeFpl, db_session: AsyncSession
) -> None:
    fpl.status = 503

    response = await get_squad(linked)

    assert response.status_code == 502
    assert response.json() == {"detail": "FPL is not reachable right now"}
    assert await db_session.scalar(select(ImportedSquad)) is None


async def test_a_response_with_the_wrong_shape_returns_502(
    linked: AsyncClient, fpl: FakeFpl, db_session: AsyncSession
) -> None:
    fpl.handle = lambda request: httpx.Response(200, json={"picks": []})  # type: ignore[method-assign]

    response = await get_squad(linked)

    assert response.status_code == 502
    assert await db_session.scalar(select(ImportedSquad)) is None


async def test_the_squad_needs_sign_in(browser: AsyncClient) -> None:
    assert (await get_squad(browser)).status_code == 401


async def test_the_gameweek_must_be_a_real_one(linked: AsyncClient) -> None:
    assert (await get_squad(linked, gameweek=39)).status_code == 422


async def test_free_transfers_can_be_typed_in(linked: AsyncClient) -> None:
    await get_squad(linked)

    response = await put_free_transfers(linked, 3)

    assert response.status_code == 200
    assert response.json()["free_transfers"] == 3
    assert (await get_squad(linked)).json()["free_transfers"] == 3


@pytest.mark.parametrize("free_transfers", [0, 6])
async def test_free_transfers_stay_between_one_and_five(
    linked: AsyncClient, free_transfers: int
) -> None:
    await get_squad(linked)

    assert (await put_free_transfers(linked, free_transfers)).status_code == 422


async def test_free_transfers_need_an_imported_squad(linked: AsyncClient) -> None:
    response = await put_free_transfers(linked, 2)

    assert response.status_code == 404
    assert response.json() == {"detail": "No imported squad for this gameweek"}


async def test_free_transfers_need_the_csrf_token(linked: AsyncClient) -> None:
    await get_squad(linked)

    response = await linked.put(
        "/api/me/fpl-squad", params={"gameweek": 10}, json={"free_transfers": 2}
    )

    assert response.status_code == 403


async def test_a_plan_starts_from_the_imported_squad(linked: AsyncClient) -> None:
    await get_squad(linked)

    response = await create_from_squad(linked)

    assert response.status_code == 201
    plan = response.json()
    assert plan["players"] == expected_players(GW10_PICKS)
    assert plan["captain_id"] == CAPTAIN
    assert plan["vice_captain_id"] == VICE_CAPTAIN
    assert plan["transfers"] == {"count": 0, "free": 1, "cost_points": 0}


async def test_starting_from_the_squad_needs_an_import(linked: AsyncClient) -> None:
    response = await create_from_squad(linked)

    assert response.status_code == 404
    assert response.json() == {"detail": "No imported squad for this gameweek"}


async def test_a_blank_plan_in_an_imported_gameweek_has_no_transfers(
    linked: AsyncClient,
) -> None:
    await get_squad(linked)

    plan = (await create_plan(linked)).json()

    assert plan["transfers"] == {"count": 0, "free": 1, "cost_points": 0}


async def test_transfers_cost_four_points_beyond_the_free_ones(
    linked: AsyncClient, stored_players: list[Player]
) -> None:
    await get_squad(linked)
    plan = (await create_from_squad(linked)).json()
    owned = {p["player_id"] for p in plan["players"]}
    outsiders = [p.id for p in stored_players if p.id not in owned][:3]
    swapped = [
        {**p, "player_id": outsiders.pop()} if index < 3 else p
        for index, p in enumerate(plan["players"])
    ]

    saved = await save(
        linked,
        plan["id"],
        {
            "name": "Swapped",
            "players": swapped,
            "captain_id": CAPTAIN,
            "vice_captain_id": VICE_CAPTAIN,
        },
    )

    assert saved.json()["transfers"] == {"count": 3, "free": 1, "cost_points": 8}
    await put_free_transfers(linked, 3)
    reloaded = await linked.get(f"/api/plans/{plan['id']}")
    assert reloaded.json()["transfers"] == {"count": 3, "free": 3, "cost_points": 0}


async def store_squad_for_another_user(
    db_session: AsyncSession, free_transfers: int
) -> User:
    other = User(email="other@example.com", fpl_team_id=TEAM_ID)
    db_session.add(other)
    await db_session.flush()
    db_session.add(
        ImportedSquad(
            user_id=other.id,
            gameweek_id=10,
            captain_id=CAPTAIN,
            vice_captain_id=VICE_CAPTAIN,
            bank=0,
            free_transfers=free_transfers,
            players=[
                ImportedSquadPlayer(
                    player_id=pick["element"], slot=Slot.PITCH, bench_order=None
                )
                for pick in GW10_PICKS
            ],
        )
    )
    await db_session.commit()
    return other


async def test_another_users_squad_is_never_returned(
    signed_in: AsyncClient, db_session: AsyncSession
) -> None:
    await store_squad_for_another_user(db_session, free_transfers=5)

    response = await get_squad(signed_in)

    assert response.status_code == 409
    assert (await put_free_transfers(signed_in, 2)).status_code == 404
    assert (await create_from_squad(signed_in)).status_code == 404
    assert (await create_plan(signed_in)).json()["transfers"] is None


async def test_each_user_gets_their_own_imported_squad(
    linked: AsyncClient, db_session: AsyncSession
) -> None:
    await store_squad_for_another_user(db_session, free_transfers=5)

    squad = (await get_squad(linked)).json()

    assert squad["free_transfers"] == 1
    assert squad["bank"] == 0.9
    assert (await create_plan(linked)).json()["transfers"]["free"] == 1


async def test_a_gameweek_that_is_not_stored_returns_404(
    linked: AsyncClient, db_session: AsyncSession
) -> None:
    await db_session.execute(delete(Gameweek).where(Gameweek.id == 38))

    response = await get_squad(linked, gameweek=38)

    assert response.status_code == 404
    assert response.json() == {"detail": "Gameweek not found"}


async def test_a_pick_missing_from_our_players_returns_502(
    linked: AsyncClient, fpl: FakeFpl, db_session: AsyncSession
) -> None:
    await db_session.execute(delete(Player).where(Player.id == CAPTAIN))
    await db_session.flush()

    response = await get_squad(linked)

    assert response.status_code == 502
    assert response.json() == {
        "detail": "Unable to load your squad: our player data is out of date"
    }
    assert await db_session.scalar(select(ImportedSquad)) is None


async def test_an_unknown_team_id_returns_409(
    linked: AsyncClient, fpl: FakeFpl, db_session: AsyncSession
) -> None:
    fpl.status = 404

    response = await get_squad(linked)

    assert response.status_code == 409
    assert response.json() == {
        "detail": "FPL has no team with the linked ID, check it on your account"
    }
    assert await db_session.scalar(select(ImportedSquad)) is None


async def test_a_failed_import_blocks_the_next_one_for_ten_seconds(
    linked: AsyncClient, fpl: FakeFpl, user: User
) -> None:
    fpl.status = 503
    await get_squad(linked)
    calls = len(fpl.requests)

    response = await get_squad(linked)

    assert response.status_code == 429
    assert response.json() == {"detail": "Wait a few seconds before importing again"}
    assert len(fpl.requests) == calls
    key = f"squad-import-cooldown:{user.id}"
    assert 0 < await redis_client.ttl(key) <= 10


async def test_a_successful_import_starts_no_cooldown(
    linked: AsyncClient, fpl: FakeFpl
) -> None:
    await get_squad(linked, gameweek=10)

    assert (await get_squad(linked, gameweek=14)).status_code == 200


async def test_an_unchanged_imported_plan_has_the_bank_left(
    linked: AsyncClient,
) -> None:
    await get_squad(linked)

    validation = (await create_from_squad(linked)).json()["validation"]

    assert validation["budget_remaining"] == pytest.approx(0.9)
    assert "over_budget" not in [p["code"] for p in validation["problems"]]


async def test_a_swap_changes_the_budget_left_by_the_price_difference(
    linked: AsyncClient, stored_players: list[Player]
) -> None:
    await get_squad(linked)
    plan = (await create_from_squad(linked)).json()
    prices = {p.id: float(p.price) for p in stored_players}
    owned = {p["player_id"] for p in plan["players"]}
    newcomer = next(p.id for p in stored_players if p.id not in owned)
    swapped = [
        {**p, "player_id": newcomer} if index == 0 else p
        for index, p in enumerate(plan["players"])
    ]

    saved = await save(
        linked,
        plan["id"],
        {
            "name": "Swapped",
            "players": swapped,
            "captain_id": CAPTAIN,
            "vice_captain_id": VICE_CAPTAIN,
        },
    )

    out = plan["players"][0]["player_id"]
    expected = 0.9 + prices[out] - prices[newcomer]
    assert saved.json()["validation"]["budget_remaining"] == pytest.approx(expected)


async def test_a_blank_plan_in_an_imported_gameweek_has_the_whole_budget(
    linked: AsyncClient, stored_players: list[Player]
) -> None:
    await get_squad(linked)
    prices = {p.id: float(p.price) for p in stored_players}
    squad_cost = sum(prices[pick["element"]] for pick in GW10_PICKS)

    blank = (await create_plan(linked)).json()["validation"]

    assert blank["budget_remaining"] == pytest.approx(0.9 + squad_cost)


async def test_a_racing_import_returns_the_squad_stored_first(
    linked: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await get_squad(linked)
    await put_free_transfers(linked, 4)
    real_lookup = squad_import.stored_squad
    lookups = 0

    async def missed_first_time(*args: Any) -> ImportedSquad | None:
        nonlocal lookups
        lookups += 1
        return None if lookups == 1 else await real_lookup(*args)

    monkeypatch.setattr(squad_import, "stored_squad", missed_first_time)

    response = await get_squad(linked)

    assert response.status_code == 200
    assert response.json()["free_transfers"] == 4
