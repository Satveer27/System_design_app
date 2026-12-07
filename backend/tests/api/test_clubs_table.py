from collections import defaultdict
from decimal import Decimal
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Fixture, Player, PlayerFixtureStats
from tests.api.stored_responses import BOOTSTRAP, FIXTURES
from tests.api.test_fixtures import get_json
from tests.api.test_players import player_row

ROW_KEYS = {
    "position",
    "previous_position",
    "movement",
    "club",
    "played",
    "won",
    "drawn",
    "lost",
    "goals_for",
    "goals_against",
    "goal_difference",
    "points",
    "form",
    "xg_for",
    "xg_against",
}
FIRST_GAMEWEEKS = (1, 2)


def row_of(body: dict[str, Any], club_id: int) -> dict[str, Any]:
    found: dict[str, Any] = next(r for r in body["rows"] if r["club"]["id"] == club_id)
    return found


def keep_gameweeks(rows: list[Fixture], gameweeks: tuple[int, ...]) -> list[Fixture]:
    return [r for r in rows if r.gameweek_id in gameweeks]


async def finish_only(
    db_session: AsyncSession, stored: list[Fixture], gameweeks: tuple[int, ...]
) -> None:
    for fixture in stored:
        fixture.finished = fixture.gameweek_id in gameweeks
        if fixture.finished:
            fixture.home_score, fixture.away_score = 1, 0
    await db_session.flush()


async def test_table_returns_the_contract_shape(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_fixtures: list[Fixture],
) -> None:
    await finish_only(db_session, stored_fixtures, (1,))
    first = min(keep_gameweeks(stored_fixtures, (1,)), key=lambda f: f.id)
    club = next(c for c in BOOTSTRAP.clubs if c.id == first.home_club_id)

    body = await get_json(fixtures_client, "/api/clubs/table")

    assert set(body) == {"as_of_gameweek", "rows", "data_updated_at"}
    assert body["as_of_gameweek"] == 1
    assert body["data_updated_at"] == "2026-11-30T12:00:00Z"
    assert len(body["rows"]) == len(BOOTSTRAP.clubs)
    assert set(body["rows"][0]) == ROW_KEYS
    row = row_of(body, club.id)
    assert {k: v for k, v in row.items() if k != "position"} == {
        "previous_position": None,
        "movement": 0,
        "club": {
            "id": club.id,
            "code": club.code,
            "name": club.name,
            "short_name": club.short_name,
        },
        "played": 1,
        "won": 1,
        "drawn": 0,
        "lost": 0,
        "goals_for": 1,
        "goals_against": 0,
        "goal_difference": 1,
        "points": 3,
        "form": ["W"],
        "xg_for": 0.0,
        "xg_against": 0.0,
    }


async def test_table_matches_every_stored_real_result(
    fixtures_client: AsyncClient,
    stored_fixtures: list[Fixture],
) -> None:
    points: dict[int, int] = defaultdict(int)
    goals_for: dict[int, int] = defaultdict(int)
    goals_against: dict[int, int] = defaultdict(int)
    for f in FIXTURES:
        if not f.finished:
            continue
        for club, own, other in (
            (f.home_club_id, f.home_score, f.away_score),
            (f.away_club_id, f.away_score, f.home_score),
        ):
            assert own is not None and other is not None
            points[club] += 3 if own > other else int(own == other)
            goals_for[club] += own
            goals_against[club] += other

    body = await get_json(fixtures_client, "/api/clubs/table")

    assert body["as_of_gameweek"] == 12
    for row in body["rows"]:
        club_id = row["club"]["id"]
        assert row["played"] == 12
        assert row["points"] == points[club_id]
        assert row["goals_for"] == goals_for[club_id]
        assert row["goals_against"] == goals_against[club_id]
        assert row["won"] + row["drawn"] + row["lost"] == 12
        assert len(row["form"]) == 5
    assert [r["position"] for r in body["rows"]] == list(range(1, 21))
    assert [r["points"] for r in body["rows"]] == sorted(
        (r["points"] for r in body["rows"]), reverse=True
    )


async def test_clubs_level_on_points_and_goal_difference_are_split_by_goals_for(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_fixtures: list[Fixture],
) -> None:
    gameweek_one = sorted(keep_gameweeks(stored_fixtures, (1,)), key=lambda f: f.id)
    await finish_only(db_session, stored_fixtures, (1,))
    first, second, third = gameweek_one[:3]
    first.home_score, first.away_score = 1, 0
    second.home_score, second.away_score = 3, 2
    third.home_score, third.away_score = 4, 3
    await db_session.flush()

    body = await get_json(fixtures_client, "/api/clubs/table")

    leaders = [r for r in body["rows"] if r["points"] == 3]
    assert [r["club"]["id"] for r in leaders[:3]] == [
        third.home_club_id,
        second.home_club_id,
        first.home_club_id,
    ]
    assert [r["goal_difference"] for r in leaders[:3]] == [1, 1, 1]
    assert [r["goals_for"] for r in leaders[:3]] == [4, 3, 1]


async def test_clubs_level_on_points_are_split_by_goal_difference(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_fixtures: list[Fixture],
) -> None:
    gameweek_one = sorted(keep_gameweeks(stored_fixtures, (1,)), key=lambda f: f.id)
    await finish_only(db_session, stored_fixtures, (1,))
    narrow, wide = gameweek_one[:2]
    narrow.home_score, narrow.away_score = 1, 0
    wide.home_score, wide.away_score = 5, 0
    await db_session.flush()

    body = await get_json(fixtures_client, "/api/clubs/table")

    leaders = [r["club"]["id"] for r in body["rows"] if r["points"] == 3]
    assert leaders.index(wide.home_club_id) < leaders.index(narrow.home_club_id)


async def test_clubs_level_on_everything_are_split_by_club_id(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_fixtures: list[Fixture],
) -> None:
    await finish_only(db_session, stored_fixtures, (1,))
    winners = [f.home_club_id for f in keep_gameweeks(stored_fixtures, (1,))]

    body = await get_json(fixtures_client, "/api/clubs/table")

    assert [r["club"]["id"] for r in body["rows"][:10]] == sorted(winners)


async def test_movement_compares_with_the_table_before_the_latest_gameweek(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_fixtures: list[Fixture],
) -> None:
    await finish_only(db_session, stored_fixtures, FIRST_GAMEWEEKS)
    gameweek_two = sorted(keep_gameweeks(stored_fixtures, (2,)), key=lambda f: f.id)
    for fixture in keep_gameweeks(stored_fixtures, (1,)):
        fixture.home_score, fixture.away_score = 0, 0
    for fixture in gameweek_two:
        fixture.home_score, fixture.away_score = 2, 0
    await db_session.flush()

    body = await get_json(fixtures_client, "/api/clubs/table")

    winner = row_of(body, gameweek_two[0].home_club_id)
    loser = row_of(body, gameweek_two[0].away_club_id)
    assert body["as_of_gameweek"] == 2
    assert winner["movement"] > 0
    assert winner["movement"] == winner["previous_position"] - winner["position"]
    assert loser["movement"] < 0
    assert loser["movement"] == loser["previous_position"] - loser["position"]
    assert winner["form"] == ["D", "W"]
    assert loser["form"] == ["D", "L"]


async def test_form_is_the_last_five_results_oldest_first(
    fixtures_client: AsyncClient,
    stored_fixtures: list[Fixture],
) -> None:
    body = await get_json(fixtures_client, "/api/clubs/table")

    club_id = body["rows"][0]["club"]["id"]
    played = [
        f
        for f in FIXTURES
        if f.finished and club_id in (f.home_club_id, f.away_club_id)
    ]
    played.sort(key=lambda f: (str(f.kickoff_time), f.id))
    expected = []
    for f in played:
        own, other = f.home_score, f.away_score
        if f.away_club_id == club_id:
            own, other = other, own
        assert own is not None and other is not None
        expected.append("W" if own > other else "D" if own == other else "L")
    expected = expected[-5:]
    assert row_of(body, club_id)["form"] == expected


async def test_expected_goals_sum_player_stats_for_and_against(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_fixtures: list[Fixture],
) -> None:
    await finish_only(db_session, stored_fixtures, (1,))
    fixture = min(keep_gameweeks(stored_fixtures, (1,)), key=lambda f: f.id)
    home_player, away_player = (
        next(p for p in BOOTSTRAP.players if p.club_id == club_id)
        for club_id in (fixture.home_club_id, fixture.away_club_id)
    )
    db_session.add_all(player_row(p) for p in (home_player, away_player))
    await db_session.flush()
    sides = (
        (home_player, "1.25", fixture.home_club_id, fixture.away_club_id, True),
        (away_player, "0.50", fixture.away_club_id, fixture.home_club_id, False),
    )
    for player, xg, club_id, opponent_id, was_home in sides:
        db_session.add(
            PlayerFixtureStats(
                player_id=player.id,
                fixture_id=fixture.id,
                gameweek_id=1,
                club_id=club_id,
                opponent_id=opponent_id,
                was_home=was_home,
                minutes=90,
                goals_scored=0,
                assists=0,
                clean_sheets=0,
                goals_conceded=0,
                saves=0,
                bonus=0,
                bps=0,
                expected_goals=Decimal(xg),
                expected_assists=Decimal(0),
                expected_goals_conceded=Decimal(0),
                defensive_contribution=0,
                total_points=0,
            )
        )
    await db_session.flush()

    body = await get_json(fixtures_client, "/api/clubs/table")

    home = row_of(body, fixture.home_club_id)
    away = row_of(body, fixture.away_club_id)
    assert (home["xg_for"], home["xg_against"]) == (1.25, 0.5)
    assert (away["xg_for"], away["xg_against"]) == (0.5, 1.25)


@pytest.mark.parametrize("remove", ["fixtures", "unfinished"])
async def test_table_without_finished_fixtures_is_not_found(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_fixtures: list[Fixture],
    remove: str,
) -> None:
    await db_session.execute(delete(Player))
    if remove == "fixtures":
        await db_session.execute(delete(Fixture))
    else:
        await db_session.execute(update(Fixture).values(finished=False))

    response = await fixtures_client.get("/api/clubs/table")

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Gameweek not found",
        "code": "gameweek_not_found",
    }


async def test_table_for_a_gameweek_counts_only_fixtures_up_to_it(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_fixtures: list[Fixture],
) -> None:
    await finish_only(db_session, stored_fixtures, FIRST_GAMEWEEKS)

    first = await get_json(fixtures_client, "/api/clubs/table", gameweek=1)
    latest = await get_json(fixtures_client, "/api/clubs/table")

    assert first["as_of_gameweek"] == 1
    assert {r["played"] for r in first["rows"]} == {1}
    assert {r["previous_position"] for r in first["rows"]} == {None}
    assert latest["as_of_gameweek"] == 2
    assert {r["played"] for r in latest["rows"]} == {2}


async def test_table_for_a_later_gameweek_uses_the_latest_finished_one(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_fixtures: list[Fixture],
) -> None:
    await finish_only(db_session, stored_fixtures, (1,))

    body = await get_json(fixtures_client, "/api/clubs/table", gameweek=5)

    assert body["as_of_gameweek"] == 1


async def test_table_for_a_gameweek_before_any_finished_fixture_is_not_found(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_fixtures: list[Fixture],
) -> None:
    await finish_only(db_session, stored_fixtures, (2,))

    response = await fixtures_client.get("/api/clubs/table", params={"gameweek": 1})

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Gameweek not found",
        "code": "gameweek_not_found",
    }


@pytest.mark.parametrize("gameweek", [0, 39])
async def test_table_rejects_a_gameweek_out_of_range(
    fixtures_client: AsyncClient, gameweek: int
) -> None:
    response = await fixtures_client.get(
        "/api/clubs/table", params={"gameweek": gameweek}
    )

    assert response.status_code == 422
