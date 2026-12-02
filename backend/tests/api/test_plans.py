from decimal import Decimal
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.fpl.bootstrap import Position
from app.models import (
    Club,
    ExpectedPointsSnapshot,
    Gameweek,
    Plan,
    Player,
    User,
)
from tests.api.test_players import BOOTSTRAP, FETCHED_AT, player_row
from tests.fake_google import sign_in

SQUAD_SHAPE = {
    Position.GOALKEEPER: 2,
    Position.DEFENDER: 5,
    Position.MIDFIELDER: 5,
    Position.FORWARD: 3,
}
STARTERS = {
    Position.GOALKEEPER: 1,
    Position.DEFENDER: 4,
    Position.MIDFIELDER: 4,
    Position.FORWARD: 2,
}


@pytest.fixture
async def stored_players(db_session: AsyncSession) -> list[Player]:
    await db_session.execute(delete(Player))
    await db_session.execute(delete(Club))
    await db_session.execute(delete(Gameweek))
    db_session.add_all(
        Club(**club.model_dump(), fetched_at=FETCHED_AT) for club in BOOTSTRAP.clubs
    )
    db_session.add_all(
        Gameweek(**gameweek.model_dump(), fetched_at=FETCHED_AT)
        for gameweek in BOOTSTRAP.gameweeks
    )
    await db_session.flush()
    players = [player_row(source) for source in BOOTSTRAP.players]
    db_session.add_all(players)
    await db_session.flush()
    return players


def cheapest_squad(players: list[Player]) -> list[dict[str, Any]]:
    """The cheapest legal squad, starting 1-4-4-2, in the PUT body format."""
    picked: list[dict[str, Any]] = []
    per_club: dict[int, int] = {}
    for position, wanted in SQUAD_SHAPE.items():
        chosen: list[Player] = []
        for player in sorted(
            (p for p in players if p.position is position), key=lambda p: p.price
        ):
            if len(chosen) < wanted and per_club.get(player.club_id, 0) < 3:
                chosen.append(player)
                per_club[player.club_id] = per_club.get(player.club_id, 0) + 1
        starters = STARTERS[position]
        for index, player in enumerate(chosen):
            starts = index < starters
            bench_count = sum(p["slot"] == "bench" for p in picked)
            picked.append(
                {
                    "player_id": player.id,
                    "slot": "pitch" if starts else "bench",
                    "bench_order": None if starts else bench_count + 1,
                }
            )
    return picked


def starters_of(squad: list[dict[str, Any]], count: int) -> list[int]:
    return [p["player_id"] for p in squad if p["slot"] == "pitch"][:count]


async def csrf_headers(browser: AsyncClient) -> dict[str, str]:
    token = (await browser.get("/api/session")).json()["csrf_token"]
    return {"X-CSRF-Token": token}


@pytest.fixture
async def signed_in(browser: AsyncClient, stored_players: list[Player]) -> AsyncClient:
    await sign_in(browser)
    return browser


async def create_plan(
    browser: AsyncClient, gameweek: int = 10, name: str = "Plan A"
) -> Any:
    return await browser.post(
        "/api/plans",
        json={"gameweek": gameweek, "name": name, "start_from": "blank"},
        headers=await csrf_headers(browser),
    )


async def save(browser: AsyncClient, plan_id: int, body: dict[str, Any]) -> Any:
    return await browser.put(
        f"/api/plans/{plan_id}", json=body, headers=await csrf_headers(browser)
    )


def valid_body(players: list[Player]) -> dict[str, Any]:
    squad = cheapest_squad(players)
    captain, vice = starters_of(squad, 2)
    return {
        "name": "Saved",
        "players": squad,
        "captain_id": captain,
        "vice_captain_id": vice,
    }


async def test_requests_without_signing_in_get_401(browser: AsyncClient) -> None:
    response = await browser.get("/api/plans", params={"gameweek": 10})

    assert response.status_code == 401
    assert response.json() == {"detail": "Sign in to continue"}


async def test_a_blank_plan_has_the_contract_shape(signed_in: AsyncClient) -> None:
    response = await create_plan(signed_in)

    assert response.status_code == 201
    body = response.json()
    created_at = body.pop("created_at")
    assert body.pop("updated_at") == created_at
    assert isinstance(body.pop("id"), int)
    assert body["validation"]["problems"][0]["code"] == "wrong_squad_size"
    assert {p["code"] for p in body["validation"].pop("problems")} >= {
        "wrong_squad_size",
        "invalid_formation",
        "captain_missing",
        "vice_captain_missing",
    }
    assert body == {
        "gameweek": 10,
        "name": "Plan A",
        "players": [],
        "captain_id": None,
        "vice_captain_id": None,
        "validation": {"valid": False, "budget_remaining": 100.0},
        "fpl_expected_points_total": 0.0,
        "data_updated_at": "2026-11-30T12:00:00Z",
    }


async def test_a_valid_plan_is_saved_and_reported_valid(
    signed_in: AsyncClient, stored_players: list[Player]
) -> None:
    plan_id = (await create_plan(signed_in)).json()["id"]
    body = valid_body(stored_players)

    response = await save(signed_in, plan_id, body)

    assert response.status_code == 200
    saved = response.json()
    assert saved["validation"]["problems"] == []
    assert saved["validation"]["valid"] is True
    assert saved["name"] == "Saved"
    assert saved["captain_id"] == body["captain_id"]
    assert sorted(saved["players"], key=lambda p: p["player_id"]) == sorted(
        body["players"], key=lambda p: p["player_id"]
    )
    assert saved["updated_at"] >= saved["created_at"]
    assert (await signed_in.get(f"/api/plans/{plan_id}")).json() == saved


async def test_expected_points_total_doubles_the_captain(
    signed_in: AsyncClient, stored_players: list[Player]
) -> None:
    plan_id = (await create_plan(signed_in)).json()["id"]
    body = valid_body(stored_players)
    expected = {p.id: float(p.fpl_expected_points_next or 0) for p in stored_players}
    starters = [p["player_id"] for p in body["players"] if p["slot"] == "pitch"]

    saved = (await save(signed_in, plan_id, body)).json()

    total = sum(expected[i] for i in starters) + expected[body["captain_id"]]
    assert saved["fpl_expected_points_total"] == pytest.approx(total)


async def test_an_invalid_plan_can_be_saved_with_its_problems(
    signed_in: AsyncClient, stored_players: list[Player]
) -> None:
    plan_id = (await create_plan(signed_in)).json()["id"]
    body = valid_body(stored_players)
    body["players"] = body["players"][:3]
    body["captain_id"] = None

    response = await save(signed_in, plan_id, body)

    assert response.status_code == 200
    validation = response.json()["validation"]
    assert validation["valid"] is False
    assert {p["code"] for p in validation["problems"]} >= {
        "wrong_squad_size",
        "captain_missing",
    }
    assert all(p["message"] for p in validation["problems"])


async def test_a_sixth_plan_for_a_gameweek_is_refused(signed_in: AsyncClient) -> None:
    for number in range(5):
        assert (await create_plan(signed_in, name=f"Plan {number}")).status_code == 201

    response = await create_plan(signed_in)

    assert response.status_code == 409
    assert response.json() == {
        "detail": "You already have five Plans for this gameweek"
    }
    assert (await create_plan(signed_in, gameweek=11)).status_code == 201


async def test_the_limit_is_per_user(
    signed_in: AsyncClient, db_session: AsyncSession
) -> None:
    for number in range(5):
        await create_plan(signed_in, name=f"Plan {number}")
    other = User(email="other@example.com")
    db_session.add(other)
    await db_session.flush()
    db_session.add_all(
        Plan(user_id=other.id, gameweek_id=10, name=f"Theirs {n}") for n in range(5)
    )
    await db_session.flush()

    assert (await create_plan(signed_in, gameweek=11)).status_code == 201
    assert (await create_plan(signed_in, gameweek=10)).status_code == 409


async def test_a_plan_for_a_gameweek_after_38_is_422(signed_in: AsyncClient) -> None:
    response = await create_plan(signed_in, gameweek=39)

    assert response.status_code == 422


@pytest.fixture
async def others_plan(db_session: AsyncSession, signed_in: AsyncClient) -> int:
    other = User(email="other@example.com")
    db_session.add(other)
    await db_session.flush()
    plan = Plan(user_id=other.id, gameweek_id=10, name="Theirs")
    db_session.add(plan)
    await db_session.flush()
    return plan.id


async def test_another_users_plan_is_404_to_read(
    signed_in: AsyncClient, others_plan: int
) -> None:
    response = await signed_in.get(f"/api/plans/{others_plan}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Plan not found"}


async def test_another_users_plan_is_404_to_change(
    signed_in: AsyncClient, others_plan: int, stored_players: list[Player]
) -> None:
    updated = await save(signed_in, others_plan, valid_body(stored_players))
    deleted = await signed_in.delete(
        f"/api/plans/{others_plan}", headers=await csrf_headers(signed_in)
    )

    assert updated.status_code == 404
    assert deleted.status_code == 404


async def test_a_missing_plan_is_404(signed_in: AsyncClient) -> None:
    assert (await signed_in.get("/api/plans/999999")).status_code == 404


async def test_the_list_only_has_the_requested_gameweek(
    signed_in: AsyncClient,
) -> None:
    await create_plan(signed_in, gameweek=10, name="Ten")
    await create_plan(signed_in, gameweek=11, name="Eleven")

    body = (await signed_in.get("/api/plans", params={"gameweek": 11})).json()

    assert [item["name"] for item in body["items"]] == ["Eleven"]
    assert body["data_updated_at"] == "2026-11-30T12:00:00Z"


async def test_the_list_needs_a_valid_gameweek(signed_in: AsyncClient) -> None:
    assert (await signed_in.get("/api/plans")).status_code == 422
    assert (
        await signed_in.get("/api/plans", params={"gameweek": 0})
    ).status_code == 422


async def test_unknown_players_are_422(
    signed_in: AsyncClient, stored_players: list[Player]
) -> None:
    plan_id = (await create_plan(signed_in)).json()["id"]
    body = valid_body(stored_players)
    body["players"][0]["player_id"] = 999999

    response = await save(signed_in, plan_id, body)

    assert response.status_code == 422
    assert response.json() == {"detail": "Unknown players"}


@pytest.mark.parametrize(
    "change",
    [
        {"name": ""},
        {"players": [{"player_id": 1, "slot": "bench", "bench_order": None}]},
        {"players": [{"player_id": 1, "slot": "pitch", "bench_order": 1}]},
        {"players": [{"player_id": 1, "slot": "bench", "bench_order": 5}]},
        {"players": [{"player_id": 1, "slot": "sofa", "bench_order": None}]},
        {"players": [{"player_id": 1, "slot": "pitch", "bench_order": None}] * 2},
        {
            "players": [
                {"player_id": 1, "slot": "bench", "bench_order": 1},
                {"player_id": 2, "slot": "bench", "bench_order": 1},
            ]
        },
        {
            "players": [
                {"player_id": i, "slot": "pitch", "bench_order": None}
                for i in range(16)
            ]
        },
    ],
)
async def test_a_malformed_body_is_422(
    signed_in: AsyncClient, change: dict[str, Any]
) -> None:
    plan_id = (await create_plan(signed_in)).json()["id"]
    body = {
        "name": "Plan",
        "players": [],
        "captain_id": None,
        "vice_captain_id": None,
    } | change

    assert (await save(signed_in, plan_id, body)).status_code == 422


async def test_deleting_a_plan_removes_it_and_its_players(
    signed_in: AsyncClient, stored_players: list[Player], db_session: AsyncSession
) -> None:
    plan_id = (await create_plan(signed_in)).json()["id"]
    await save(signed_in, plan_id, valid_body(stored_players))

    response = await signed_in.delete(
        f"/api/plans/{plan_id}", headers=await csrf_headers(signed_in)
    )

    assert response.status_code == 204
    assert (await signed_in.get(f"/api/plans/{plan_id}")).status_code == 404
    assert await db_session.scalar(select(Plan).where(Plan.id == plan_id)) is None


async def test_changes_need_the_csrf_token(signed_in: AsyncClient) -> None:
    response = await signed_in.post(
        "/api/plans", json={"gameweek": 10, "name": "x", "start_from": "blank"}
    )

    assert response.status_code == 403


async def save_valid_plan(
    client: AsyncClient, players: list[Player], gameweek: int
) -> tuple[dict[str, Any], dict[str, Any]]:
    plan_id = (await create_plan(client, gameweek=gameweek)).json()["id"]
    body = valid_body(players)
    return (await save(client, plan_id, body)).json(), body


async def snapshot_prices(
    db_session: AsyncSession,
    gameweek: int,
    players: list[Player],
    price: Decimal,
    expected_points: Decimal,
) -> None:
    db_session.add_all(
        ExpectedPointsSnapshot(
            gameweek_id=gameweek,
            player_id=player.id,
            expected_points=expected_points,
            price=price,
            club_id=player.club_id,
            position=player.position,
            saved_at=FETCHED_AT,
        )
        for player in players
    )
    await db_session.flush()


async def test_a_plan_is_priced_from_its_gameweeks_snapshot(
    signed_in: AsyncClient, stored_players: list[Player], db_session: AsyncSession
) -> None:
    saved, body = await save_valid_plan(signed_in, stored_players, gameweek=10)
    assert saved["validation"]["valid"] is True
    await snapshot_prices(
        db_session, 10, stored_players, Decimal("7.0"), Decimal("2.0")
    )

    plan = (await signed_in.get(f"/api/plans/{saved['id']}")).json()

    assert plan["validation"]["budget_remaining"] == pytest.approx(100 - 15 * 7)
    assert [p["code"] for p in plan["validation"]["problems"]] == ["over_budget"]
    assert plan["fpl_expected_points_total"] == 12 * 2.0


async def test_another_gameweeks_snapshot_does_not_change_a_plan(
    signed_in: AsyncClient, stored_players: list[Player], db_session: AsyncSession
) -> None:
    saved, _ = await save_valid_plan(signed_in, stored_players, gameweek=10)
    await snapshot_prices(
        db_session, 11, stored_players, Decimal("9.0"), Decimal("2.0")
    )

    plan = (await signed_in.get(f"/api/plans/{saved['id']}")).json()

    assert plan["validation"] == saved["validation"]


async def test_a_plan_keeps_the_clubs_its_players_had_that_gameweek(
    signed_in: AsyncClient, stored_players: list[Player], db_session: AsyncSession
) -> None:
    saved, body = await save_valid_plan(signed_in, stored_players, gameweek=10)
    await snapshot_prices(
        db_session, 10, stored_players, Decimal("5.0"), Decimal("2.0")
    )
    moved = [
        p for p in stored_players if p.id in {x["player_id"] for x in body["players"]}
    ]
    for player in moved:
        player.club_id = moved[0].club_id
    await db_session.flush()

    plan = (await signed_in.get(f"/api/plans/{saved['id']}")).json()

    assert plan["validation"]["problems"] == []
