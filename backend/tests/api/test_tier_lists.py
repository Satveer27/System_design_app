from datetime import datetime
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Player, TierList, User
from tests.accounts import SITE_URL
from tests.api.stored_responses import BOOTSTRAP
from tests.api.test_plans import csrf_headers


def body(players: list[Player], name: str = "My tiers") -> dict[str, Any]:
    return {
        "name": name,
        "tiers": [
            {"label": "S", "player_ids": [players[1].id, players[0].id]},
            {"label": "A", "player_ids": [players[2].id]},
        ],
    }


async def create(browser: AsyncClient, payload: dict[str, Any]) -> Any:
    return await browser.post(
        "/api/tier-lists", json=payload, headers=await csrf_headers(browser)
    )


async def others_tier_list(db_session: AsyncSession, token: str | None = None) -> int:
    other = User(email="other@example.com", username="rival")
    db_session.add(other)
    await db_session.flush()
    row = TierList(user_id=other.id, name="Theirs", share_token=token)
    db_session.add(row)
    await db_session.flush()
    return row.id


async def test_requests_without_signing_in_get_401(browser: AsyncClient) -> None:
    response = await browser.get("/api/tier-lists")

    assert response.status_code == 401


async def test_a_created_tier_list_has_the_contract_shape(
    signed_in: AsyncClient, stored_players: list[Player]
) -> None:
    response = await create(signed_in, body(stored_players))

    assert response.status_code == 201
    created = response.json()
    assert set(created) == {"id", "name", "tiers", "share_url", "updated_at"}
    assert created["name"] == "My tiers"
    assert created["share_url"] is None
    assert [
        (tier["label"], tier["player_ids"], isinstance(tier["id"], int))
        for tier in created["tiers"]
    ] == [
        ("S", [stored_players[1].id, stored_players[0].id], True),
        ("A", [stored_players[2].id], True),
    ]


async def test_listing_returns_only_own_tier_lists(
    signed_in: AsyncClient, stored_players: list[Player], db_session: AsyncSession
) -> None:
    await others_tier_list(db_session)
    await create(signed_in, body(stored_players))

    response = await signed_in.get("/api/tier-lists")

    assert response.status_code == 200
    assert [item["name"] for item in response.json()["items"]] == ["My tiers"]
    assert set(response.json()) == {"items"}


async def test_reading_returns_the_saved_order(
    signed_in: AsyncClient, stored_players: list[Player]
) -> None:
    created = (await create(signed_in, body(stored_players))).json()

    response = await signed_in.get(f"/api/tier-lists/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


async def test_updating_replaces_the_name_and_tiers(
    signed_in: AsyncClient, stored_players: list[Player]
) -> None:
    created = (await create(signed_in, body(stored_players))).json()
    update = {"name": "Renamed", "tiers": [{"label": "B", "player_ids": []}]}

    response = await signed_in.put(
        f"/api/tier-lists/{created['id']}",
        json=update,
        headers=await csrf_headers(signed_in),
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Renamed"
    assert [(t["label"], t["player_ids"]) for t in response.json()["tiers"]] == [
        ("B", [])
    ]


async def test_deleting_removes_the_tier_list(
    signed_in: AsyncClient, stored_players: list[Player]
) -> None:
    created = (await create(signed_in, body(stored_players))).json()
    url = f"/api/tier-lists/{created['id']}"

    deleted = await signed_in.delete(url, headers=await csrf_headers(signed_in))

    assert deleted.status_code == 204
    assert (await signed_in.get(url)).status_code == 404


async def test_another_users_tier_list_returns_404(
    signed_in: AsyncClient, db_session: AsyncSession, stored_players: list[Player]
) -> None:
    url = f"/api/tier-lists/{await others_tier_list(db_session)}"
    headers = await csrf_headers(signed_in)

    responses = [
        await signed_in.get(url),
        await signed_in.put(url, json=body(stored_players), headers=headers),
        await signed_in.delete(url, headers=headers),
        await signed_in.post(f"{url}/share", headers=headers),
        await signed_in.delete(f"{url}/share", headers=headers),
    ]

    assert [r.status_code for r in responses] == [404] * 5
    assert responses[0].json() == {
        "detail": "Tier list not found",
        "code": "tier_list_not_found",
    }


@pytest.mark.parametrize(
    ("tiers", "problem"),
    [
        ([{"label": "S", "player_ids": [999999]}], "Unknown players"),
        ([{"label": "S", "player_ids": [9999999999]}], "less than or equal"),
        ([{"label": "S", "player_ids": [0]}], "greater than or equal"),
        ([{"label": "", "player_ids": []}], "at least 1 character"),
        ([{"label": "   ", "player_ids": []}], "at least 1 character"),
        ([{"label": "x" * 31, "player_ids": []}], "at most 30 characters"),
        (
            [{"label": "S", "player_ids": [1]}, {"label": "A", "player_ids": [1]}],
            "A player can only appear once",
        ),
        ([{"label": str(n), "player_ids": []} for n in range(11)], "at most 10 items"),
        (
            [{"label": "S", "player_ids": list(range(1, 1002))}],
            "Too many players",
        ),
    ],
)
async def test_invalid_tiers_are_rejected(
    signed_in: AsyncClient, tiers: list[dict[str, Any]], problem: str
) -> None:
    response = await create(signed_in, {"name": "Bad", "tiers": tiers})

    assert response.status_code == 422
    assert problem in str(response.json()["detail"])


@pytest.mark.parametrize(
    ("name", "problem"),
    [
        ("", "at least 1 character"),
        ("   ", "at least 1 character"),
        ("x" * 51, "at most 50 characters"),
    ],
)
async def test_an_invalid_name_is_rejected(
    signed_in: AsyncClient, name: str, problem: str
) -> None:
    response = await create(signed_in, {"name": name, "tiers": []})

    assert response.status_code == 422
    assert problem in str(response.json()["detail"])


async def test_a_tier_only_update_advances_updated_at(
    signed_in: AsyncClient, stored_players: list[Player]
) -> None:
    created = (await create(signed_in, body(stored_players))).json()
    update = body(stored_players)
    update["tiers"] = [{"label": "S", "player_ids": [stored_players[0].id]}]

    response = await signed_in.put(
        f"/api/tier-lists/{created['id']}",
        json=update,
        headers=await csrf_headers(signed_in),
    )

    assert datetime.fromisoformat(
        response.json()["updated_at"]
    ) > datetime.fromisoformat(created["updated_at"])


async def test_a_user_cannot_have_more_than_twenty_tier_lists(
    signed_in: AsyncClient, stored_players: list[Player], db_session: AsyncSession
) -> None:
    for number in range(20):
        assert (
            await create(signed_in, body(stored_players, f"List {number}"))
        ).status_code == 201

    response = await create(signed_in, body(stored_players))

    assert response.status_code == 409
    assert response.json() == {
        "detail": "You already have twenty tier lists",
        "code": "tier_list_limit_reached",
    }


async def test_another_users_tier_lists_do_not_count_towards_the_limit(
    signed_in: AsyncClient, stored_players: list[Player], db_session: AsyncSession
) -> None:
    other = User(email="other@example.com", username="rival")
    db_session.add(other)
    await db_session.flush()
    db_session.add_all(TierList(user_id=other.id, name="Theirs") for _ in range(20))
    await db_session.flush()

    response = await create(signed_in, body(stored_players))

    assert response.status_code == 201


async def test_changes_need_a_csrf_token(
    signed_in: AsyncClient, stored_players: list[Player]
) -> None:
    response = await signed_in.post("/api/tier-lists", json=body(stored_players))

    assert response.status_code == 403


async def test_sharing_creates_a_url_with_an_unguessable_token(
    signed_in: AsyncClient, stored_players: list[Player]
) -> None:
    created = (await create(signed_in, body(stored_players))).json()
    url = f"/api/tier-lists/{created['id']}"
    headers = await csrf_headers(signed_in)

    shared = await signed_in.post(f"{url}/share", headers=headers)
    again = await signed_in.post(f"{url}/share", headers=headers)

    assert shared.status_code == 200
    share_url = shared.json()["share_url"]
    assert set(shared.json()) == {"share_url"}
    assert share_url.startswith(f"{SITE_URL}/shared/tier-lists/")
    assert len(share_url.rsplit("/", 1)[1]) >= 43
    assert again.json() == shared.json()
    assert (await signed_in.get(url)).json()["share_url"] == share_url


async def test_the_shared_view_has_the_tier_list_and_owner_username_only(
    signed_in: AsyncClient, stored_players: list[Player], db_session: AsyncSession
) -> None:
    created = (await create(signed_in, body(stored_players))).json()
    headers = await csrf_headers(signed_in)
    share_url = (
        await signed_in.post(f"/api/tier-lists/{created['id']}/share", headers=headers)
    ).json()["share_url"]
    owner = await db_session.scalar(select(User).where(User.email.like("manager%")))
    assert owner is not None
    owner.username = "manager"
    await db_session.flush()
    token = share_url.rsplit("/", 1)[1]

    response = await signed_in.get(f"/api/shared/tier-lists/{token}")

    assert response.status_code == 200
    shared = response.json()
    assert set(shared) == {"name", "owner_username", "tiers"}
    assert shared["owner_username"] == "manager"
    assert [(t["label"], [p["id"] for p in t["players"]]) for t in shared["tiers"]] == [
        ("S", [stored_players[1].id, stored_players[0].id]),
        ("A", [stored_players[2].id]),
    ]
    assert set(shared["tiers"][0]) == {"label", "players"}
    first = shared["tiers"][0]["players"][0]
    assert first["web_name"] == stored_players[1].web_name
    assert first["code"] == stored_players[1].code
    club = next(c for c in BOOTSTRAP.clubs if c.id == stored_players[1].club_id)
    assert first["club"]["code"] == club.code


async def test_the_shared_view_needs_no_sign_in(
    browser: AsyncClient, db_session: AsyncSession, stored_players: list[Player]
) -> None:
    await others_tier_list(db_session, token="public-token")

    response = await browser.get("/api/shared/tier-lists/public-token")

    assert response.status_code == 200
    assert response.json() == {"name": "Theirs", "owner_username": "rival", "tiers": []}


async def test_turning_sharing_off_invalidates_the_token(
    signed_in: AsyncClient, stored_players: list[Player]
) -> None:
    created = (await create(signed_in, body(stored_players))).json()
    url = f"/api/tier-lists/{created['id']}"
    headers = await csrf_headers(signed_in)
    share_url = (await signed_in.post(f"{url}/share", headers=headers)).json()[
        "share_url"
    ]
    token = share_url.rsplit("/", 1)[1]

    stopped = await signed_in.delete(f"{url}/share", headers=headers)

    assert stopped.status_code == 204
    assert (await signed_in.get(f"/api/shared/tier-lists/{token}")).status_code == 404
    assert (await signed_in.get(url)).json()["share_url"] is None
    assert (await signed_in.delete(f"{url}/share", headers=headers)).status_code == 204


async def test_sharing_again_creates_a_new_token(
    signed_in: AsyncClient, stored_players: list[Player]
) -> None:
    created = (await create(signed_in, body(stored_players))).json()
    url = f"/api/tier-lists/{created['id']}/share"
    headers = await csrf_headers(signed_in)
    first = (await signed_in.post(url, headers=headers)).json()
    await signed_in.delete(url, headers=headers)

    second = (await signed_in.post(url, headers=headers)).json()

    assert second != first


async def test_an_invalid_token_returns_404(browser: AsyncClient) -> None:
    response = await browser.get("/api/shared/tier-lists/not-a-real-token")

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Shared tier list not found",
        "code": "shared_tier_list_not_found",
    }
