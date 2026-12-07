import json
from collections.abc import AsyncIterator
from decimal import Decimal
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select, update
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
from tests.api.test_plans import create_plan, csrf_headers, save, snapshot_prices
from tests.conftest import delete_keys

TEAM_ID = 1
ENTRY = FIXTURES_DIR / "entry" / "entry_1.json"
HISTORY = FIXTURES_DIR / "entry" / "history_1.json"
TRANSFERS = FIXTURES_DIR / "entry" / "transfers_1.json"
PICKS = {
    gameweek: FIXTURES_DIR / "entry" / f"picks_1_gw{gameweek}.json"
    for gameweek in (4, 5, 10, 13)
}
CAPTAIN, VICE_CAPTAIN = 411, 154
GW4_PICKS = json.loads(PICKS[4].read_text())["picks"]
GW10_PICKS = json.loads(PICKS[10].read_text())["picks"]
GW13_PICKS = json.loads(PICKS[13].read_text())["picks"]
# Player: (purchase price, selling price) of the gameweek 10 squad.
GW10_PRICES = {
    1: (6.2, 6.2),
    8: (5.6, 5.7),
    31: (4.4, 4.6),
    40: (8.0, 8.1),
    124: (5.5, 5.9),
    154: (9.5, 9.6),
    166: (6.7, 7.0),
    173: (4.0, 4.0),
    277: (4.0, 4.0),
    302: (4.0, 4.0),
    368: (7.0, 6.8),
    411: (15.5, 15.6),
    427: (7.8, 7.7),
    566: (5.0, 5.0),
    569: (6.0, 5.7),
}
GW10_SELLING_TOTAL = 99.9
HELD_SINCE_THE_START = 165
IMPORT_COUNT_KEY = "rate:fpl-squad-import"
IMPORTS_PER_MINUTE = 15


class FakeFpl:
    """Serves the stored real responses for team 1."""

    def __init__(self) -> None:
        self.requests: list[str] = []
        self.status = 200
        self.entry = json.loads(ENTRY.read_text())

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request.url.path)
        if self.status != 200:
            return httpx.Response(self.status)
        path = request.url.path
        if path == f"/api/entry/{TEAM_ID}/":
            return httpx.Response(200, json=self.entry)
        if path == f"/api/entry/{TEAM_ID}/history/":
            return httpx.Response(200, content=HISTORY.read_bytes())
        if path == f"/api/entry/{TEAM_ID}/transfers/":
            return httpx.Response(200, content=TRANSFERS.read_bytes())
        if "/event/" not in path:
            return httpx.Response(404)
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
    await redis_client.delete(IMPORT_COUNT_KEY)
    yield signed_in
    app.dependency_overrides.pop(get_fpl_transport)
    await delete_keys("squad-*-cooldown:*")
    await redis_client.delete(IMPORT_COUNT_KEY)


def expected_squad_players(
    picks: list[dict[str, Any]], prices: dict[int, tuple[float, float]]
) -> list[dict[str, Any]]:
    return [
        {
            **player,
            "purchase_price": prices[player["player_id"]][0],
            "selling_price": prices[player["player_id"]][1],
        }
        for player in expected_players(picks)
    ]


def squad_player(squad: dict[str, Any], player_id: int) -> dict[str, Any]:
    return next(p for p in squad["players"] if p["player_id"] == player_id)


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


async def refresh(browser: AsyncClient, gameweek: int = 10) -> Any:
    return await browser.post(
        "/api/me/fpl-squad/refresh",
        params={"gameweek": gameweek},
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
        "source_gameweek": 10,
        "players": expected_squad_players(GW10_PICKS, GW10_PRICES),
        "captain_id": CAPTAIN,
        "vice_captain_id": VICE_CAPTAIN,
        "bank": 0.9,
        "free_transfers": 1,
        "budget_exact": True,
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
    assert response.json()["source_gameweek"] == 13
    assert response.json()["bank"] == 0.5
    assert f"/api/entry/{TEAM_ID}/event/13/picks/" in fpl.requests


async def test_the_purchase_price_is_the_price_paid_in_the_latest_transfer(
    linked: AsyncClient,
) -> None:
    squad = (await get_squad(linked, gameweek=14)).json()

    bought_again = squad_player(squad, 334)
    assert bought_again["purchase_price"] == 5.2
    assert bought_again["selling_price"] == 5.2
    assert squad_player(squad, 115)["purchase_price"] == 5.5
    assert squad_player(squad, 115)["selling_price"] == 5.5


async def test_a_player_held_since_gameweek_1_was_bought_at_the_start_price(
    linked: AsyncClient,
) -> None:
    squad = (await get_squad(linked, gameweek=4)).json()

    assert squad_player(squad, HELD_SINCE_THE_START)["purchase_price"] == 7.5
    assert squad["budget_exact"] is True


async def test_a_missing_start_price_makes_the_budget_inexact(
    linked: AsyncClient, db_session: AsyncSession
) -> None:
    player = await db_session.get(Player, HELD_SINCE_THE_START)
    assert player is not None
    player.start_price = None
    await db_session.flush()

    squad = (await get_squad(linked, gameweek=4)).json()

    held = squad_player(squad, HELD_SINCE_THE_START)
    assert held["purchase_price"] is None
    assert held["selling_price"] == float(player.price)
    assert squad["budget_exact"] is False


async def test_a_team_that_started_later_uses_its_first_gameweeks_snapshot_price(
    linked: AsyncClient,
    fpl: FakeFpl,
    stored_players: list[Player],
    db_session: AsyncSession,
) -> None:
    fpl.entry["started_event"] = 3
    await snapshot_prices(db_session, 3, stored_players, Decimal("7.1"), Decimal(0))

    squad = (await get_squad(linked, gameweek=4)).json()

    assert squad_player(squad, HELD_SINCE_THE_START)["purchase_price"] == 7.1
    assert squad["budget_exact"] is True


async def test_a_team_that_started_later_without_a_snapshot_has_an_inexact_budget(
    linked: AsyncClient, fpl: FakeFpl
) -> None:
    fpl.entry["started_event"] = 3

    squad = (await get_squad(linked, gameweek=4)).json()

    assert squad_player(squad, HELD_SINCE_THE_START)["purchase_price"] is None
    assert squad["budget_exact"] is False


async def test_the_selling_price_follows_the_gameweeks_snapshot_price(
    linked: AsyncClient, stored_players: list[Player], db_session: AsyncSession
) -> None:
    await snapshot_prices(db_session, 10, stored_players, Decimal("7.0"), Decimal(0))

    squad = (await get_squad(linked)).json()

    assert squad_player(squad, 124)["selling_price"] == 6.2
    assert squad_player(squad, 427)["selling_price"] == 7.0


async def test_free_transfers_are_worked_out_from_the_history(
    linked: AsyncClient,
) -> None:
    assert (await get_squad(linked, gameweek=10)).json()["free_transfers"] == 1
    assert (await get_squad(linked, gameweek=14)).json()["free_transfers"] == 2


async def test_after_a_free_hit_the_squad_is_the_one_before_it(
    linked: AsyncClient,
) -> None:
    squad = (await get_squad(linked, gameweek=5)).json()

    assert squad["gameweek"] == 5
    assert squad["source_gameweek"] == 4
    assert [p["player_id"] for p in squad["players"]] == sorted(
        pick["element"] for pick in GW4_PICKS
    )
    assert squad["bank"] == 0.0
    assert squad["free_transfers"] == 3


async def test_refresh_replaces_the_stored_squad(
    linked: AsyncClient, fpl: FakeFpl
) -> None:
    fpl.entry["current_event"] = 10
    stale = (await get_squad(linked, gameweek=14)).json()
    fpl.entry["current_event"] = 13

    response = await refresh(linked, gameweek=14)

    assert stale["source_gameweek"] == 10
    assert response.status_code == 200
    squad = response.json()
    assert squad["source_gameweek"] == 13
    assert squad["bank"] == 0.5
    assert [p["player_id"] for p in squad["players"]] == sorted(
        pick["element"] for pick in GW13_PICKS
    )
    calls = len(fpl.requests)
    assert (await get_squad(linked, gameweek=14)).json() == squad
    assert len(fpl.requests) == calls


async def import_before_fpl_has_gameweek_13(browser: AsyncClient, fpl: FakeFpl) -> Any:
    """Imports the gameweek 14 squad while FPL's latest gameweek for the team is 10."""
    fpl.entry["current_event"] = 10
    return (await get_squad(browser, gameweek=14)).json()


async def test_refresh_works_out_the_free_transfers_again(
    linked: AsyncClient, fpl: FakeFpl
) -> None:
    await import_before_fpl_has_gameweek_13(linked, fpl)
    await put_free_transfers(linked, 4, gameweek=14)
    fpl.entry["current_event"] = 13

    assert (await refresh(linked, gameweek=14)).json()["free_transfers"] == 2


async def test_refresh_of_a_squad_from_the_latest_deadline_does_not_call_fpl(
    linked: AsyncClient, fpl: FakeFpl
) -> None:
    stored = (await get_squad(linked, gameweek=14)).json()
    await put_free_transfers(linked, 4, gameweek=14)
    calls = len(fpl.requests)

    first = await refresh(linked, gameweek=14)
    second = await refresh(linked, gameweek=14)

    assert (first.status_code, second.status_code) == (200, 200)
    assert first.json() == second.json() == {**stored, "free_transfers": 4}
    assert len(fpl.requests) == calls


async def test_refresh_of_a_squad_from_before_a_free_hit_does_not_call_fpl(
    linked: AsyncClient, fpl: FakeFpl
) -> None:
    stored = (await get_squad(linked, gameweek=5)).json()
    calls = len(fpl.requests)

    response = await refresh(linked, gameweek=5)

    assert stored["source_gameweek"] == 4
    assert response.json() == stored
    assert len(fpl.requests) == calls


async def test_refresh_calls_fpl_when_no_gameweek_is_stored_as_current(
    linked: AsyncClient, fpl: FakeFpl, db_session: AsyncSession
) -> None:
    await get_squad(linked)
    await db_session.execute(update(Gameweek).values(is_current=False))
    calls = len(fpl.requests)

    response = await refresh(linked)

    assert response.status_code == 200
    assert len(fpl.requests) == calls + 4


async def test_the_sixteenth_import_in_a_minute_is_429_for_every_user(
    linked: AsyncClient, fpl: FakeFpl, db_session: AsyncSession
) -> None:
    await redis_client.set(IMPORT_COUNT_KEY, IMPORTS_PER_MINUTE, ex=60)

    response = await get_squad(linked)

    assert response.status_code == 429
    assert response.json() == {
        "detail": "Too many squads are being imported right now, try again in a minute",
        "code": "import_limit_reached",
    }
    assert fpl.requests == []
    assert await db_session.scalar(select(ImportedSquad)) is None


async def test_the_fifteenth_import_in_a_minute_is_allowed(
    linked: AsyncClient,
) -> None:
    await redis_client.set(IMPORT_COUNT_KEY, IMPORTS_PER_MINUTE - 1, ex=60)

    assert (await get_squad(linked)).status_code == 200
    assert 0 < await redis_client.ttl(IMPORT_COUNT_KEY) <= 60


async def test_a_refresh_over_the_import_limit_keeps_the_stored_squad(
    linked: AsyncClient, fpl: FakeFpl
) -> None:
    stale = await import_before_fpl_has_gameweek_13(linked, fpl)
    calls = len(fpl.requests)
    await redis_client.set(IMPORT_COUNT_KEY, IMPORTS_PER_MINUTE, ex=60)

    response = await refresh(linked, gameweek=14)

    assert response.status_code == 429
    assert len(fpl.requests) == calls
    assert (await get_squad(linked, gameweek=14)).json() == stale


async def test_a_stored_squad_is_served_over_the_import_limit(
    linked: AsyncClient,
) -> None:
    stored = (await get_squad(linked)).json()
    await redis_client.set(IMPORT_COUNT_KEY, IMPORTS_PER_MINUTE, ex=60)

    assert (await get_squad(linked)).json() == stored
    assert (await refresh(linked)).json() == stored


async def test_refresh_without_a_stored_squad_imports_it(
    linked: AsyncClient, db_session: AsyncSession
) -> None:
    response = await refresh(linked)

    assert response.status_code == 200
    assert response.json()["players"] == expected_squad_players(GW10_PICKS, GW10_PRICES)
    assert await db_session.scalar(select(ImportedSquad)) is not None


async def test_a_second_refresh_within_twenty_seconds_is_429(
    linked: AsyncClient, fpl: FakeFpl, user: User
) -> None:
    await import_before_fpl_has_gameweek_13(linked, fpl)
    await refresh(linked, gameweek=14)
    calls = len(fpl.requests)

    response = await refresh(linked, gameweek=14)

    assert response.status_code == 429
    assert response.json() == {
        "detail": "Wait a few seconds before importing again",
        "code": "import_cooldown",
    }
    assert len(fpl.requests) == calls
    assert 10 < await redis_client.ttl(f"squad-refresh-cooldown:{user.id}") <= 20


async def test_a_failed_refresh_keeps_the_stored_squad_and_starts_the_cooldown(
    linked: AsyncClient, fpl: FakeFpl
) -> None:
    stored = await import_before_fpl_has_gameweek_13(linked, fpl)
    await put_free_transfers(linked, 4, gameweek=14)
    fpl.status = 503

    response = await refresh(linked, gameweek=14)

    assert response.status_code == 502
    assert response.json() == {
        "detail": "FPL is not reachable right now",
        "code": "fpl_unreachable",
    }
    assert (await get_squad(linked, gameweek=14)).json() == {
        **stored,
        "free_transfers": 4,
    }
    assert (await refresh(linked, gameweek=14)).status_code == 429


async def test_a_badly_shaped_transfers_log_saves_nothing(
    linked: AsyncClient, fpl: FakeFpl, db_session: AsyncSession
) -> None:
    served = fpl.handle

    def broken_log(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/transfers/"):
            return httpx.Response(200, json=[{"element_in": 1}])
        return served(request)

    fpl.handle = broken_log  # type: ignore[method-assign]

    response = await refresh(linked)

    assert response.status_code == 502
    assert await db_session.scalar(select(ImportedSquad)) is None


async def test_refresh_needs_sign_in(browser: AsyncClient) -> None:
    assert (await refresh(browser)).status_code == 401


async def test_refresh_needs_the_csrf_token(linked: AsyncClient) -> None:
    response = await linked.post("/api/me/fpl-squad/refresh", params={"gameweek": 10})

    assert response.status_code == 403


async def test_refresh_without_a_linked_team_is_409(
    signed_in: AsyncClient, fpl: FakeFpl
) -> None:
    response = await refresh(signed_in)

    assert response.status_code == 409
    assert response.json() == {
        "detail": "No FPL team ID linked",
        "code": "no_fpl_team_linked",
    }


async def test_refresh_of_a_gameweek_that_is_not_stored_is_404(
    linked: AsyncClient, fpl: FakeFpl, db_session: AsyncSession
) -> None:
    await db_session.execute(delete(Gameweek).where(Gameweek.id == 38))

    response = await refresh(linked, gameweek=38)

    assert response.status_code == 404
    assert fpl.requests == []


async def test_no_linked_team_returns_409(signed_in: AsyncClient, fpl: FakeFpl) -> None:
    response = await get_squad(signed_in)

    assert response.status_code == 409
    assert response.json() == {
        "detail": "No FPL team ID linked",
        "code": "no_fpl_team_linked",
    }
    assert fpl.requests == []


async def test_unreachable_fpl_returns_502_and_stores_nothing(
    linked: AsyncClient, fpl: FakeFpl, db_session: AsyncSession
) -> None:
    fpl.status = 503

    response = await get_squad(linked)

    assert response.status_code == 502
    assert response.json() == {
        "detail": "FPL is not reachable right now",
        "code": "fpl_unreachable",
    }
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
    assert response.json() == {
        "detail": "No imported squad for this gameweek",
        "code": "imported_squad_not_found",
    }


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
    assert response.json() == {
        "detail": "No imported squad for this gameweek",
        "code": "imported_squad_not_found",
    }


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
            source_gameweek=10,
            deadline_gameweek=10,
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
    assert response.json() == {
        "detail": "Gameweek not found",
        "code": "gameweek_not_found",
    }


async def test_a_pick_missing_from_our_players_returns_502(
    linked: AsyncClient, fpl: FakeFpl, db_session: AsyncSession
) -> None:
    await db_session.execute(delete(Player).where(Player.id == CAPTAIN))
    await db_session.flush()

    response = await get_squad(linked)

    assert response.status_code == 502
    assert response.json() == {
        "detail": "Unable to load your squad: our player data is out of date",
        "code": "player_data_out_of_date",
    }
    assert await db_session.scalar(select(ImportedSquad)) is None


async def test_an_unknown_team_id_returns_409(
    linked: AsyncClient, fpl: FakeFpl, db_session: AsyncSession
) -> None:
    fpl.status = 404

    response = await get_squad(linked)

    assert response.status_code == 409
    assert response.json() == {
        "detail": "FPL has no team with the linked ID, check it on your account",
        "code": "linked_fpl_team_not_found",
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
    assert response.json() == {
        "detail": "Wait a few seconds before importing again",
        "code": "import_cooldown",
    }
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
    sold = 124
    swapped = [
        {**p, "player_id": newcomer} if p["player_id"] == sold else p
        for p in plan["players"]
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

    expected = 0.9 + GW10_PRICES[sold][1] - prices[newcomer]
    assert saved.json()["validation"]["budget_remaining"] == pytest.approx(expected)


async def test_a_blank_plan_in_an_imported_gameweek_has_the_whole_budget(
    linked: AsyncClient,
) -> None:
    await get_squad(linked)

    blank = (await create_plan(linked)).json()["validation"]

    assert blank["budget_remaining"] == pytest.approx(0.9 + GW10_SELLING_TOTAL)


async def save_three_transfers(
    browser: AsyncClient, stored_players: list[Player], chip: str | None
) -> Any:
    plan = (await create_from_squad(browser)).json()
    owned = {p["player_id"] for p in plan["players"]}
    outsiders = [p.id for p in stored_players if p.id not in owned][:3]
    swapped = [
        {**p, "player_id": outsiders.pop()} if index < 3 else p
        for index, p in enumerate(plan["players"])
    ]
    return await save(
        browser,
        plan["id"],
        {
            "name": "Chip",
            "players": swapped,
            "captain_id": CAPTAIN,
            "vice_captain_id": VICE_CAPTAIN,
            "chip": chip,
        },
    )


@pytest.mark.parametrize(
    ("chip", "cost_points"), [("wildcard", 0), ("free_hit", 0), (None, 8)]
)
async def test_a_wildcard_or_free_hit_plan_has_no_points_cost(
    linked: AsyncClient,
    stored_players: list[Player],
    chip: str | None,
    cost_points: int,
) -> None:
    await get_squad(linked)

    saved = (await save_three_transfers(linked, stored_players, chip)).json()

    assert saved["chip"] == chip
    assert saved["transfers"] == {"count": 3, "free": 1, "cost_points": cost_points}
    reloaded = (await linked.get(f"/api/plans/{saved['id']}")).json()
    assert reloaded["chip"] == chip


async def test_a_plan_saved_without_a_chip_has_none(
    linked: AsyncClient, stored_players: list[Player]
) -> None:
    await get_squad(linked)
    saved = (await save_three_transfers(linked, stored_players, "wildcard")).json()
    body = {key: saved[key] for key in ("name", "players")}
    body |= {"captain_id": CAPTAIN, "vice_captain_id": VICE_CAPTAIN}

    cleared = (await save(linked, saved["id"], body)).json()

    assert cleared["chip"] is None
    assert cleared["transfers"]["cost_points"] == 8


async def test_an_unknown_chip_is_422(
    linked: AsyncClient, stored_players: list[Player]
) -> None:
    await get_squad(linked)

    response = await save_three_transfers(linked, stored_players, "bboost")

    assert response.status_code == 422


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
