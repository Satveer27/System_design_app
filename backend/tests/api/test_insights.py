from collections.abc import AsyncIterator
from decimal import Decimal
from statistics import mean, median
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db_session
from app.fpl.live import LivePlayer, parse_live
from app.main import app
from app.models import Club, Fixture, Gameweek, Player, PlayerFixtureStats
from tests.api.stored_responses import BOOTSTRAP, FETCHED_AT, FIXTURES, FIXTURES_DIR
from tests.api.test_players import player_row

MIN_MINUTES = 90
POPULAR_PCT = 10
LIVE_GW1 = parse_live((FIXTURES_DIR / "live_gw1.json").read_bytes()).elements
POSITION_CODES = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
OWNERSHIP = {
    player.id: Decimal(str(player.selected_by_percent)) for player in BOOTSTRAP.players
}
SUMMARY_KEYS = {
    "id",
    "code",
    "web_name",
    "first_name",
    "second_name",
    "club",
    "position",
    "price",
    "total_points",
    "form",
    "ownership_pct",
    "expected_goals",
    "expected_assists",
    "status",
    "news",
    "chance_of_playing_next_round",
    "fpl_expected_points_next",
}


def goal_involvements(live: LivePlayer) -> int:
    return live.stats.goals_scored + live.stats.assists


def expected_involvements(live: LivePlayer) -> Decimal:
    return live.stats.expected_goals + live.stats.expected_assists


def home_side(fixture_id: int) -> dict[str, Any]:
    """The club, opponent and was_home of a player on the fixture's home side."""
    fixture = next(item for item in FIXTURES if item.id == fixture_id)
    return {
        "club_id": fixture.home_club_id,
        "opponent_id": fixture.away_club_id,
        "was_home": True,
    }


@pytest.fixture
async def stored_gameweek_one(db_session: AsyncSession) -> None:
    """The stored real clubs, players and fixtures with the real stats of gameweek 1,
    the only finished gameweek."""
    await db_session.execute(delete(PlayerFixtureStats))
    await db_session.execute(delete(Player))
    await db_session.execute(delete(Fixture))
    await db_session.execute(delete(Gameweek))
    await db_session.execute(delete(Club))
    db_session.add_all(
        Club(**club.model_dump(), fetched_at=FETCHED_AT) for club in BOOTSTRAP.clubs
    )
    db_session.add_all(
        Gameweek(**gameweek.model_dump(), fetched_at=FETCHED_AT)
        for gameweek in BOOTSTRAP.gameweeks
    )
    await db_session.flush()
    db_session.add_all(
        Fixture(**fixture.model_dump(), fetched_at=FETCHED_AT) for fixture in FIXTURES
    )
    db_session.add_all(player_row(source) for source in BOOTSTRAP.players)
    await db_session.flush()
    db_session.add_all(
        PlayerFixtureStats(
            player_id=live.id,
            fixture_id=live.explain[0].fixture,
            gameweek_id=1,
            **home_side(live.explain[0].fixture),
            **live.stats.model_dump(),
        )
        for live in LIVE_GW1
    )
    await db_session.execute(update(Gameweek).values(finished=False))
    await db_session.execute(
        update(Gameweek).where(Gameweek.id == 1).values(finished=True)
    )
    await db_session.flush()


@pytest.fixture
async def insights_client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    app.dependency_overrides[get_db_session] = lambda: db_session
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as http_client:
        yield http_client
    app.dependency_overrides.clear()


async def get_performance(client: AsyncClient, query: str = "") -> dict[str, Any]:
    response = await client.get(f"/api/insights/performance{query}")
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


def gap_ids(live_players: list[LivePlayer], reverse: bool) -> list[int]:
    ranked = sorted(
        (live for live in live_players if live.stats.minutes >= MIN_MINUTES),
        key=lambda live: (
            (-1 if reverse else 1)
            * (goal_involvements(live) - expected_involvements(live)),
            live.id,
        ),
    )
    return [live.id for live in ranked[:10]]


async def test_performance_returns_the_contract_shape(
    insights_client: AsyncClient, stored_gameweek_one: None
) -> None:
    body = await get_performance(insights_client, "?window=1")

    assert set(body) == {
        "window",
        "overperforming",
        "underperforming",
        "popular_out_of_form",
        "underrated_in_price_band",
        "overrated_in_price_band",
        "underrated_vs_position",
        "overrated_vs_position",
        "data_updated_at",
    }
    assert body["window"] == 1
    assert body["data_updated_at"] == "2026-11-30T12:00:00Z"
    gap = body["overperforming"][0]
    assert set(gap) == {
        "player",
        "goal_involvements",
        "expected_goal_involvements",
        "difference",
    }
    assert set(gap["player"]) >= SUMMARY_KEYS
    assert gap["player"]["code"] == next(
        p.code for p in BOOTSTRAP.players if p.id == gap["player"]["id"]
    )
    out_of_form = body["popular_out_of_form"][0]
    assert set(out_of_form) == {"player", "ownership_pct", "points_in_window"}
    assert set(out_of_form["player"]) >= SUMMARY_KEYS


async def test_window_defaults_to_five(
    insights_client: AsyncClient, stored_gameweek_one: None
) -> None:
    body = await get_performance(insights_client)

    assert body["window"] == 5
    assert body["overperforming"]


async def test_overperformers_follow_the_real_stats(
    insights_client: AsyncClient, stored_gameweek_one: None
) -> None:
    body = await get_performance(insights_client, "?window=1")

    assert [row["player"]["id"] for row in body["overperforming"]] == gap_ids(
        LIVE_GW1, reverse=True
    )
    first = body["overperforming"][0]
    live = next(live for live in LIVE_GW1 if live.id == first["player"]["id"])
    assert first["goal_involvements"] == goal_involvements(live)
    assert first["expected_goal_involvements"] == float(expected_involvements(live))
    assert first["difference"] == pytest.approx(
        goal_involvements(live) - float(expected_involvements(live))
    )


async def test_underperformers_follow_the_real_stats(
    insights_client: AsyncClient, stored_gameweek_one: None
) -> None:
    body = await get_performance(insights_client, "?window=1")

    assert [row["player"]["id"] for row in body["underperforming"]] == gap_ids(
        LIVE_GW1, reverse=False
    )
    assert all(row["difference"] < 0 for row in body["underperforming"])
    assert all(row["difference"] > 0 for row in body["overperforming"])


async def test_a_list_holds_only_players_on_its_side_of_expectation(
    insights_client: AsyncClient, stored_gameweek_one: None, db_session: AsyncSession
) -> None:
    await db_session.execute(
        update(PlayerFixtureStats).values(goals_scored=0, assists=0)
    )
    body = await get_performance(insights_client, "?window=1")

    assert body["overperforming"] == []
    assert all(row["difference"] < 0 for row in body["underperforming"])


async def test_players_below_the_minutes_threshold_are_left_out(
    insights_client: AsyncClient, stored_gameweek_one: None
) -> None:
    short = {live.id for live in LIVE_GW1 if live.stats.minutes < MIN_MINUTES}
    body = await get_performance(insights_client, "?window=1")

    listed = {
        row["player"]["id"] for row in body["overperforming"] + body["underperforming"]
    }
    assert short
    assert not listed & short


async def test_popular_out_of_form_are_the_lowest_scoring_owned_players(
    insights_client: AsyncClient, stored_gameweek_one: None
) -> None:
    body = await get_performance(insights_client, "?window=1")

    points = {live.id: live.stats.total_points for live in LIVE_GW1}
    popular = sorted(
        (id_ for id_, pct in OWNERSHIP.items() if pct >= POPULAR_PCT),
        key=lambda id_: (points.get(id_, 0), id_),
    )
    rows = body["popular_out_of_form"]
    assert [row["player"]["id"] for row in rows] == popular[:10]
    assert [row["points_in_window"] for row in rows] == [
        points.get(id_, 0) for id_ in popular[:10]
    ]
    assert all(row["ownership_pct"] >= POPULAR_PCT for row in rows)


async def test_a_popular_player_without_minutes_is_listed_with_zero_points(
    insights_client: AsyncClient, stored_gameweek_one: None
) -> None:
    benched = {live.id for live in LIVE_GW1 if live.stats.minutes == 0}
    body = await get_performance(insights_client, "?window=1")

    listed = [
        row for row in body["popular_out_of_form"] if row["player"]["id"] in benched
    ]
    assert listed
    assert all(row["points_in_window"] == 0 for row in listed)


async def test_players_without_stats_rows_count_zero_points(
    insights_client: AsyncClient, stored_gameweek_one: None, db_session: AsyncSession
) -> None:
    await db_session.execute(delete(PlayerFixtureStats))
    body = await get_performance(insights_client, "?window=1")

    assert body["overperforming"] == []
    assert body["underperforming"] == []
    assert len(body["popular_out_of_form"]) == 10
    assert {row["points_in_window"] for row in body["popular_out_of_form"]} == {0}


async def test_without_finished_gameweeks_the_lists_are_empty_or_zero(
    insights_client: AsyncClient, stored_gameweek_one: None, db_session: AsyncSession
) -> None:
    await db_session.execute(update(Gameweek).values(finished=False))
    body = await get_performance(insights_client)

    assert body["overperforming"] == []
    assert body["underperforming"] == []
    assert {row["points_in_window"] for row in body["popular_out_of_form"]} == {0}


@pytest.mark.parametrize("window", ["0", "-1", "39", "abc"])
async def test_an_invalid_window_is_rejected(
    insights_client: AsyncClient, window: str
) -> None:
    response = await insights_client.get(f"/api/insights/performance?window={window}")

    assert response.status_code == 422


async def test_the_window_counts_back_from_the_latest_finished_gameweek(
    insights_client: AsyncClient, stored_gameweek_one: None, db_session: AsyncSession
) -> None:
    await db_session.execute(
        update(Gameweek).where(Gameweek.id == 2).values(finished=True)
    )

    outside = await get_performance(insights_client, "?window=1")
    inside = await get_performance(insights_client, "?window=2")

    assert outside["overperforming"] == []
    assert [row["player"]["id"] for row in inside["overperforming"]] == gap_ids(
        LIVE_GW1, reverse=True
    )


VALUE_LISTS = [
    "underrated_in_price_band",
    "overrated_in_price_band",
    "underrated_vs_position",
    "overrated_vs_position",
]


def eligible_by_position(code: str) -> list[tuple[int, Decimal, int]]:
    """(id, price in £m, points) of the position's players with enough minutes."""
    points = {
        live.id: live.stats.total_points
        for live in LIVE_GW1
        if live.stats.minutes >= MIN_MINUTES
    }
    return [
        (player.id, Decimal(player.now_cost) / 10, points[player.id])
        for player in BOOTSTRAP.players
        if player.id in points and POSITION_CODES[player.position] == code
    ]


async def test_value_lists_hold_five_players_per_position(
    insights_client: AsyncClient, stored_gameweek_one: None
) -> None:
    body = await get_performance(insights_client, "?window=1")

    for name in VALUE_LISTS:
        assert set(body[name]) == {"GK", "DEF", "MID", "FWD"}
        assert all(len(rows) <= 5 for rows in body[name].values())
        assert len(body[name]["MID"]) == 5
        for rows in body[name].values():
            for row in rows:
                assert set(row) == {
                    "player",
                    "points_in_window",
                    "compared_with",
                    "difference",
                }
                assert set(row["player"]) >= SUMMARY_KEYS
                assert row["player"]["position"] in POSITION_CODES.values()


async def test_underrated_vs_position_follows_the_position_average(
    insights_client: AsyncClient, stored_gameweek_one: None
) -> None:
    body = await get_performance(insights_client, "?window=1")

    for code in POSITION_CODES.values():
        pool = eligible_by_position(code)
        average = mean(points for _, _, points in pool)
        above = sorted(
            (-(points - average) / float(price), id_)
            for id_, price, points in pool
            if points > average
        )
        rows = body["underrated_vs_position"][code]
        assert [row["player"]["id"] for row in rows] == [id_ for _, id_ in above[:5]]
        assert all(
            row["compared_with"] == pytest.approx(average, abs=0.01) for row in rows
        )
        assert all(row["difference"] > 0 for row in rows)


async def test_overrated_vs_position_follows_the_position_average(
    insights_client: AsyncClient, stored_gameweek_one: None
) -> None:
    body = await get_performance(insights_client, "?window=1")

    for code in POSITION_CODES.values():
        pool = eligible_by_position(code)
        average = mean(points for _, _, points in pool)
        below = sorted(
            ((points - average) * float(price), id_)
            for id_, price, points in pool
            if points < average
        )
        rows = body["overrated_vs_position"][code]
        assert [row["player"]["id"] for row in rows] == [id_ for _, id_ in below[:5]]
        assert all(row["difference"] < 0 for row in rows)


def expected_band_ids(code: str, underrated: bool) -> list[int]:
    pool = eligible_by_position(code)
    median_price = median(price for _, price, _ in pool)
    bands: dict[int, list[int]] = {}
    for _, price, points in pool:
        bands.setdefault(int(price), []).append(points)
    ranked = []
    for id_, price, points in pool:
        band = bands[int(price)]
        difference = points - median(band)
        if len(band) < 5:
            continue
        if underrated and difference > 0 and price < median_price:
            ranked.append((-difference, id_))
        if not underrated and difference < 0 and price > median_price:
            ranked.append((difference, id_))
    return [id_ for _, id_ in sorted(ranked)[:5]]


async def test_price_band_lists_follow_the_median_of_each_band(
    insights_client: AsyncClient, stored_gameweek_one: None
) -> None:
    body = await get_performance(insights_client, "?window=1")

    for code in POSITION_CODES.values():
        for name, underrated in (
            ("underrated_in_price_band", True),
            ("overrated_in_price_band", False),
        ):
            rows = body[name][code]
            assert [row["player"]["id"] for row in rows] == expected_band_ids(
                code, underrated
            )
    assert any(body["underrated_in_price_band"].values())
    assert any(body["overrated_in_price_band"].values())


async def test_value_lists_are_empty_without_finished_gameweeks(
    insights_client: AsyncClient, stored_gameweek_one: None, db_session: AsyncSession
) -> None:
    await db_session.execute(update(Gameweek).values(finished=False))
    body = await get_performance(insights_client)

    for name in VALUE_LISTS:
        assert body[name] == {"GK": [], "DEF": [], "MID": [], "FWD": []}


async def get_opportunities(client: AsyncClient) -> dict[str, Any]:
    response = await client.get("/api/insights/opportunities")
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


async def test_opportunities_return_the_contract_shape(
    insights_client: AsyncClient, stored_gameweek_one: None
) -> None:
    body = await get_opportunities(insights_client)

    assert set(body) == {"step_ups", "cheap_bench", "injured", "data_updated_at"}
    assert body["data_updated_at"] == "2026-11-30T12:00:00Z"
    cheap = body["cheap_bench"][0]
    assert set(cheap) == {"player", "points_per_million"}
    assert set(cheap["player"]) >= SUMMARY_KEYS
    injured = body["injured"][0]
    assert set(injured) == {
        "player",
        "status",
        "news",
        "chance_of_playing_next_round",
    }
    assert set(injured["player"]) >= SUMMARY_KEYS


CHEAP_MAX_PRICE = Decimal("5.0")
CHEAP_MIN_MINUTES = 90


async def test_cheap_bench_ranks_cheap_players_by_points_per_million(
    insights_client: AsyncClient, stored_gameweek_one: None
) -> None:
    body = await get_opportunities(insights_client)

    cheap = sorted(
        (-player.total_points / (player.now_cost / 10), player.id)
        for player in BOOTSTRAP.players
        if player.now_cost <= CHEAP_MAX_PRICE * 10
        and player.minutes >= CHEAP_MIN_MINUTES
        and player.status in ("a", "d")
    )
    rows = body["cheap_bench"]
    assert [row["player"]["id"] for row in rows] == [id_ for _, id_ in cheap[:10]]
    assert [row["points_per_million"] for row in rows] == [
        pytest.approx(-value, abs=0.01) for value, _ in cheap[:10]
    ]
    assert all(row["player"]["price"] <= 5.0 for row in rows)
    assert {row["player"]["status"] for row in rows} <= {"available", "doubtful"}


@pytest.mark.parametrize("status", ["i", "s", "u", "n"])
async def test_cheap_bench_leaves_out_players_who_cannot_play(
    insights_client: AsyncClient,
    stored_gameweek_one: None,
    db_session: AsyncSession,
    status: str,
) -> None:
    top = (await get_opportunities(insights_client))["cheap_bench"][0]["player"]["id"]
    await db_session.execute(
        update(Player).where(Player.id == top).values(status=status)
    )

    body = await get_opportunities(insights_client)

    assert top not in [row["player"]["id"] for row in body["cheap_bench"]]
    assert len(body["cheap_bench"]) == 10


async def test_cheap_bench_leaves_out_players_without_enough_minutes(
    insights_client: AsyncClient, stored_gameweek_one: None, db_session: AsyncSession
) -> None:
    await db_session.execute(update(Player).values(minutes=CHEAP_MIN_MINUTES - 1))

    body = await get_opportunities(insights_client)

    assert body["cheap_bench"] == []


async def test_cheap_bench_includes_players_on_exactly_the_minutes_threshold(
    insights_client: AsyncClient, stored_gameweek_one: None, db_session: AsyncSession
) -> None:
    await db_session.execute(update(Player).values(minutes=CHEAP_MIN_MINUTES))

    body = await get_opportunities(insights_client)

    assert len(body["cheap_bench"]) == 10


async def test_injured_lists_doubtful_injured_and_suspended_players(
    insights_client: AsyncClient, stored_gameweek_one: None
) -> None:
    body = await get_opportunities(insights_client)

    unavailable = sorted(
        (player for player in BOOTSTRAP.players if player.status in ("d", "i", "s")),
        key=lambda player: (-OWNERSHIP[player.id], player.id),
    )[:20]
    rows = body["injured"]
    assert [row["player"]["id"] for row in rows] == [p.id for p in unavailable]
    for row, source in zip(rows, unavailable, strict=True):
        assert row["news"] == source.news
        assert (
            row["chance_of_playing_next_round"] == source.chance_of_playing_next_round
        )
        assert row["status"] == row["player"]["status"]
        assert row["status"] != "available"


@pytest.mark.parametrize("status", ["u", "n"])
async def test_injured_leaves_out_players_who_left_the_league(
    insights_client: AsyncClient,
    stored_gameweek_one: None,
    db_session: AsyncSession,
    status: str,
) -> None:
    await db_session.execute(update(Player).values(status=status))

    body = await get_opportunities(insights_client)

    assert body["injured"] == []


async def test_injured_is_empty_when_everyone_is_available(
    insights_client: AsyncClient, stored_gameweek_one: None, db_session: AsyncSession
) -> None:
    await db_session.execute(update(Player).values(status="a"))

    body = await get_opportunities(insights_client)

    assert body["injured"] == []


async def add_stats(
    db_session: AsyncSession, player_id: int, gameweek: int, minutes: int, points: int
) -> None:
    fixture = next(fixture for fixture in FIXTURES if fixture.gameweek_id == gameweek)
    template = next(live for live in LIVE_GW1 if live.id == player_id)
    db_session.add(
        PlayerFixtureStats(
            player_id=player_id,
            fixture_id=fixture.id,
            gameweek_id=gameweek,
            **home_side(fixture.id),
            **{
                **template.stats.model_dump(),
                "minutes": minutes,
                "total_points": points,
            },
        )
    )
    await db_session.flush()


async def test_step_ups_compare_the_last_three_gameweeks_with_the_season(
    insights_client: AsyncClient, stored_gameweek_one: None, db_session: AsyncSession
) -> None:
    rising, steady = [live.id for live in LIVE_GW1 if live.stats.minutes == 90][:2]
    await db_session.execute(
        update(Gameweek).values(finished=True).where(Gameweek.id <= 4)
    )
    await db_session.execute(
        update(PlayerFixtureStats)
        .where(PlayerFixtureStats.player_id.in_([rising, steady]))
        .values(minutes=0, total_points=0)
    )
    for gameweek in (2, 3, 4):
        await add_stats(db_session, rising, gameweek, minutes=90, points=6)
        await add_stats(db_session, steady, gameweek, minutes=0, points=0)

    body = await get_opportunities(insights_client)

    assert [
        (
            row["player"]["id"],
            row["metric"],
            row["recent_average"],
            row["season_average"],
            row["rise"],
        )
        for row in body["step_ups"]
    ] == [
        (rising, "minutes", 90.0, 67.5, 22.5),
        (rising, "points", 6.0, 4.5, 1.5),
    ]
    for row in body["step_ups"]:
        assert set(row) == {
            "player",
            "metric",
            "recent_average",
            "season_average",
            "rise",
        }
        assert set(row["player"]) >= SUMMARY_KEYS


@pytest.mark.parametrize("status", ["i", "s", "u", "n"])
async def test_step_ups_leave_out_players_who_cannot_play(
    insights_client: AsyncClient,
    stored_gameweek_one: None,
    db_session: AsyncSession,
    status: str,
) -> None:
    rising = next(live.id for live in LIVE_GW1 if live.stats.minutes == 90)
    await db_session.execute(
        update(Gameweek).values(finished=True).where(Gameweek.id <= 4)
    )
    await db_session.execute(
        update(PlayerFixtureStats)
        .where(PlayerFixtureStats.player_id == rising)
        .values(minutes=0, total_points=0)
    )
    for gameweek in (2, 3, 4):
        await add_stats(db_session, rising, gameweek, minutes=90, points=6)
    await db_session.execute(
        update(Player).where(Player.id == rising).values(status="d")
    )
    listed = await get_opportunities(insights_client)
    await db_session.execute(
        update(Player).where(Player.id == rising).values(status=status)
    )

    body = await get_opportunities(insights_client)

    assert {row["player"]["id"] for row in listed["step_ups"]} == {rising}
    assert body["step_ups"] == []


async def test_step_ups_hold_five_players_per_metric_in_rise_order(
    insights_client: AsyncClient, stored_gameweek_one: None, db_session: AsyncSession
) -> None:
    players = [live.id for live in LIVE_GW1 if live.stats.minutes == 90][:7]
    await db_session.execute(
        update(Gameweek).values(finished=True).where(Gameweek.id <= 4)
    )
    await db_session.execute(
        update(PlayerFixtureStats)
        .where(PlayerFixtureStats.player_id.in_(players))
        .values(minutes=0, total_points=0)
    )
    for index, player_id in enumerate(players):
        for gameweek in (2, 3, 4):
            await add_stats(
                db_session,
                player_id,
                gameweek,
                minutes=20 + 10 * index,
                points=7 - index,
            )

    body = await get_opportunities(insights_client)

    assert [(row["metric"], row["player"]["id"]) for row in body["step_ups"]] == [
        ("minutes", player_id) for player_id in reversed(players[2:])
    ] + [("points", player_id) for player_id in players[:5]]


async def test_step_ups_are_empty_without_finished_gameweeks(
    insights_client: AsyncClient, stored_gameweek_one: None, db_session: AsyncSession
) -> None:
    await db_session.execute(update(Gameweek).values(finished=False))

    body = await get_opportunities(insights_client)

    assert body["step_ups"] == []
