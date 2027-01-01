from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.fpl.bootstrap import Position
from app.models import (
    Gameweek,
    ModelVersion,
    Player,
    PredictedTeam,
    Prediction,
    TeamKind,
    TrainingRun,
)
from tests.api.stored_responses import FETCHED_AT, NEXT_GAMEWEEK
from tests.test_prediction_tables import add_training_run, make_prediction

SEASON = "2026-27"
GAMEWEEK = NEXT_GAMEWEEK.id
PART_NAMES = [
    "playing",
    "goals",
    "assists",
    "clean_sheet",
    "saves",
    "goals_conceded",
    "bonus",
    "defensive_contribution",
    "cards",
]
ZERO_PARTS = dict.fromkeys(PART_NAMES, 0.0)
ERROR = {"detail": "No predictions yet", "code": "no_predictions"}


@pytest.fixture
async def training_run(
    db_session: AsyncSession, stored_players: list[Player]
) -> TrainingRun:
    await db_session.execute(delete(PredictedTeam))
    await db_session.execute(delete(Prediction))
    await db_session.execute(delete(TrainingRun))
    await db_session.execute(delete(ModelVersion))
    return await add_training_run(db_session)


def prediction_for(player: Player, run: TrainingRun, **values: Any) -> Prediction:
    """A stored player's prediction for the next gameweek, changed by `values`."""
    prediction = make_prediction(run.id, SEASON)
    prediction.gameweek = GAMEWEEK
    prediction.code = player.code
    prediction.player_id = player.id
    prediction.club_id = player.club_id
    prediction.position = player.position
    prediction.price = player.price
    for name, value in values.items():
        setattr(prediction, name, value)
    return prediction


async def set_deadline(session: AsyncSession, deadline: datetime) -> None:
    gameweek = await session.get_one(Gameweek, GAMEWEEK)
    gameweek.deadline_time = deadline
    await session.flush()


async def store(session: AsyncSession, *rows: Prediction | PredictedTeam) -> None:
    session.add_all(rows)
    await session.flush()


def player_ids(body: dict[str, Any]) -> list[int]:
    return [item["player"]["id"] for item in body["players"]]


@pytest.mark.parametrize(
    "path",
    ["/api/predictions", "/api/predictions/players/1", "/api/predictions/teams"],
)
async def test_404_when_no_predictions_are_stored(
    fixtures_client: AsyncClient, training_run: TrainingRun, path: str
) -> None:
    response = await fixtures_client.get(path)

    assert response.status_code == 404
    assert response.json() == ERROR


async def test_list_has_the_contract_shape(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    training_run: TrainingRun,
) -> None:
    player = stored_players[0]
    deadline = datetime.now(UTC) + timedelta(days=1)
    await set_deadline(db_session, deadline)
    await store(db_session, prediction_for(player, training_run))

    body = (await fixtures_client.get("/api/predictions")).json()

    summary = body["players"][0].pop("player")
    listed = await fixtures_client.get("/api/players", params={"ids": player.id})
    assert summary == listed.json()["items"][0]
    assert datetime.fromisoformat(body.pop("deadline_time")) == deadline
    predicted_at = datetime.fromisoformat(body.pop("predicted_at"))
    assert predicted_at == make_prediction(training_run.id).predicted_at
    assert datetime.fromisoformat(body.pop("data_updated_at")) == FETCHED_AT
    assert body == {
        "gameweek": GAMEWEEK,
        "locked": False,
        "model_version": "v1",
        "players": [
            {
                "expected_points": 5.25,
                "ruled_out": False,
                "expected_goals": 0.4,
                "expected_assists": 0.2,
                "expected_saves": 0.0,
                "clean_sheet_chance": 0.35,
                "parts": {
                    "playing": 2.0,
                    "goals": 1.0,
                    "assists": 0.5,
                    "clean_sheet": 0.5,
                    "saves": 0.0,
                    "goals_conceded": 0.0,
                    "bonus": 0.75,
                    "defensive_contribution": 0.5,
                    "cards": -0.1,
                },
            }
        ],
    }


async def test_the_latest_predicted_gameweek_is_returned(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    training_run: TrainingRun,
) -> None:
    first, second, third = stored_players[:3]
    await store(
        db_session,
        prediction_for(first, training_run, gameweek=GAMEWEEK - 1),
        prediction_for(second, training_run),
        prediction_for(third, training_run, season="2025-26", gameweek=38),
    )

    body = (await fixtures_client.get("/api/predictions")).json()

    assert body["gameweek"] == GAMEWEEK
    assert player_ids(body) == [second.id]


async def test_locked_once_the_deadline_has_passed(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    training_run: TrainingRun,
) -> None:
    await set_deadline(db_session, datetime.now(UTC) - timedelta(seconds=1))
    await store(db_session, prediction_for(stored_players[0], training_run))

    for path in (
        "/api/predictions",
        f"/api/predictions/players/{stored_players[0].id}",
    ):
        assert (await fixtures_client.get(path)).json()["locked"] is True


async def test_locked_when_the_predicted_gameweek_is_not_the_next_one(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    training_run: TrainingRun,
) -> None:
    await set_deadline(db_session, datetime.now(UTC) + timedelta(days=1))
    gameweek = await db_session.get_one(Gameweek, GAMEWEEK)
    gameweek.is_next = False
    await store(db_session, prediction_for(stored_players[0], training_run))

    body = (await fixtures_client.get("/api/predictions")).json()

    assert body["locked"] is True


async def test_a_ruled_out_player_has_0_points_counts_and_parts(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    training_run: TrainingRun,
) -> None:
    player = stored_players[0]
    await store(db_session, prediction_for(player, training_run, ruled_out=True))

    body = (await fixtures_client.get(f"/api/predictions/players/{player.id}")).json()

    prediction = body["prediction"]
    assert prediction["ruled_out"] is True
    assert prediction["expected_points"] == 0
    assert prediction["expected_goals"] == 0
    assert prediction["expected_assists"] == 0
    assert prediction["expected_saves"] == 0
    assert prediction["parts"] == ZERO_PARTS


@pytest.mark.parametrize(
    ("sort", "column"),
    [
        ("expected_points", "expected_points"),
        ("goals", "expected_goals"),
        ("assists", "expected_assists"),
        ("saves", "expected_saves"),
    ],
)
async def test_sorts_highest_first_with_ruled_out_players_as_0(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    training_run: TrainingRun,
    sort: str,
    column: str,
) -> None:
    low, high, ruled_out = stored_players[:3]
    await store(
        db_session,
        prediction_for(low, training_run, **{column: Decimal("1")}),
        prediction_for(high, training_run, **{column: Decimal("2")}),
        prediction_for(
            ruled_out, training_run, ruled_out=True, **{column: Decimal("3")}
        ),
    )

    body = (await fixtures_client.get("/api/predictions", params={"sort": sort})).json()

    assert player_ids(body) == [high.id, low.id, ruled_out.id]


async def test_equal_values_are_ordered_by_player_id(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    training_run: TrainingRun,
) -> None:
    players = stored_players[:3]
    await store(
        db_session,
        *(prediction_for(player, training_run) for player in reversed(players)),
    )

    body = (await fixtures_client.get("/api/predictions")).json()

    assert player_ids(body) == sorted(player.id for player in players)


async def test_sorting_filters_and_limit_work_together(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    training_run: TrainingRun,
) -> None:
    club_id = stored_players[0].club_id
    midfielders = [
        player
        for player in stored_players
        if player.club_id == club_id and player.position is Position.MIDFIELDER
    ][:3]
    for player in midfielders:
        player.web_name = f"Sharedname {player.id}"
    other_name = next(
        player
        for player in stored_players
        if player.club_id == club_id
        and player.position is Position.MIDFIELDER
        and player not in midfielders
    )
    other_club = next(
        player
        for player in stored_players
        if player.club_id != club_id and player.position is Position.MIDFIELDER
    )
    other_club.web_name = "Sharedname elsewhere"
    other_position = next(
        player
        for player in stored_players
        if player.club_id == club_id and player.position is Position.DEFENDER
    )
    other_position.web_name = "Sharedname defender"
    first, second, third = midfielders
    await store(
        db_session,
        prediction_for(first, training_run, expected_goals=Decimal("0.1")),
        prediction_for(second, training_run, expected_goals=Decimal("0.3")),
        prediction_for(third, training_run, expected_goals=Decimal("0.2")),
        *(
            prediction_for(player, training_run, expected_goals=Decimal("0.9"))
            for player in (other_name, other_club, other_position)
        ),
    )

    body = (
        await fixtures_client.get(
            "/api/predictions",
            params={
                "position": "MID",
                "club_id": club_id,
                "search": "sharedNAME",
                "sort": "goals",
                "limit": 2,
            },
        )
    ).json()

    assert player_ids(body) == [second.id, third.id]


async def test_a_filter_matching_nobody_gives_an_empty_list(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    training_run: TrainingRun,
) -> None:
    await store(db_session, prediction_for(stored_players[0], training_run))

    response = await fixtures_client.get("/api/predictions", params={"search": "%"})

    assert response.status_code == 200
    assert response.json()["players"] == []


@pytest.mark.parametrize(
    "params",
    [
        {"position": "XYZ"},
        {"club_id": 0},
        {"club_id": 2**31},
        {"search": ""},
        {"search": "a" * 51},
        {"sort": "price"},
        {"limit": 0},
        {"limit": 2**31},
    ],
)
async def test_invalid_parameters_are_rejected(
    fixtures_client: AsyncClient, params: dict[str, Any]
) -> None:
    response = await fixtures_client.get("/api/predictions", params=params)

    assert response.status_code == 422


async def test_player_prediction_has_the_contract_shape(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    training_run: TrainingRun,
) -> None:
    player = stored_players[0]
    deadline = datetime.now(UTC) + timedelta(days=1)
    await set_deadline(db_session, deadline)
    await store(db_session, prediction_for(player, training_run))

    body = (await fixtures_client.get(f"/api/predictions/players/{player.id}")).json()

    listed = (await fixtures_client.get("/api/predictions")).json()
    assert datetime.fromisoformat(body.pop("deadline_time")) == deadline
    assert body == {
        "gameweek": GAMEWEEK,
        "locked": False,
        "model_version": "v1",
        "prediction": listed["players"][0],
    }


async def test_404_for_a_player_without_a_prediction_in_the_latest_gameweek(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    training_run: TrainingRun,
) -> None:
    predicted, earlier = stored_players[:2]
    await store(
        db_session,
        prediction_for(predicted, training_run),
        prediction_for(earlier, training_run, gameweek=GAMEWEEK - 1),
    )

    response = await fixtures_client.get(f"/api/predictions/players/{earlier.id}")

    assert response.status_code == 404
    assert response.json() == ERROR


@pytest.mark.parametrize("player_id", [0, 2**31, "one"])
async def test_an_invalid_player_id_is_rejected(
    fixtures_client: AsyncClient, player_id: int | str
) -> None:
    response = await fixtures_client.get(f"/api/predictions/players/{player_id}")

    assert response.status_code == 422


def team_row(
    player: Player, team: TeamKind, *, starts: bool = True, is_captain: bool = False
) -> PredictedTeam:
    return PredictedTeam(
        season=SEASON,
        gameweek=GAMEWEEK,
        team=team,
        code=player.code,
        starts=starts,
        is_captain=is_captain,
    )


async def test_teams_have_the_contract_shape(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    training_run: TrainingRun,
) -> None:
    captain, starter, substitute = stored_players[:3]
    captain.price, starter.price, substitute.price = (
        Decimal("10.1"),
        Decimal("5.2"),
        Decimal("4.0"),
    )
    deadline = datetime.now(UTC) + timedelta(days=1)
    await set_deadline(db_session, deadline)
    await store(
        db_session,
        prediction_for(captain, training_run, expected_points=Decimal("6.1")),
        prediction_for(starter, training_run, expected_points=Decimal("4.2")),
        prediction_for(substitute, training_run, expected_points=Decimal("3.3")),
        team_row(substitute, TeamKind.BEST_SQUAD, starts=False),
        team_row(starter, TeamKind.BEST_SQUAD),
        team_row(captain, TeamKind.BEST_SQUAD, is_captain=True),
        team_row(captain, TeamKind.TEAM_OF_THE_WEEK),
        team_row(starter, TeamKind.TEAM_OF_THE_WEEK),
    )

    body = (await fixtures_client.get("/api/predictions/teams")).json()

    listed = await fixtures_client.get(
        "/api/players", params={"ids": [captain.id, starter.id, substitute.id]}
    )
    summaries = {item["id"]: item for item in listed.json()["items"]}

    def team_player(
        player: Player, points: float, *, starts: bool, is_captain: bool
    ) -> dict[str, Any]:
        return {
            "player": summaries[player.id],
            "expected_points": points,
            "starts": starts,
            "is_captain": is_captain,
        }

    def in_order(players: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return sorted(players, key=lambda item: item["player"]["id"])

    for team in (body["team_of_the_week"], body["best_squad"]):
        team["players"] = in_order(team["players"])
    assert datetime.fromisoformat(body.pop("deadline_time")) == deadline
    assert datetime.fromisoformat(body.pop("data_updated_at")) == FETCHED_AT
    assert body == {
        "gameweek": GAMEWEEK,
        "locked": False,
        "model_version": "v1",
        "team_of_the_week": {
            "expected_points": 10.3,
            "players": in_order(
                [
                    team_player(captain, 6.1, starts=True, is_captain=False),
                    team_player(starter, 4.2, starts=True, is_captain=False),
                ]
            ),
        },
        "best_squad": {
            "expected_points": 16.4,
            "price": 19.3,
            "players": in_order(
                [
                    team_player(captain, 6.1, starts=True, is_captain=True),
                    team_player(starter, 4.2, starts=True, is_captain=False),
                    team_player(substitute, 3.3, starts=False, is_captain=False),
                ]
            ),
        },
    }


async def test_team_players_are_ordered_starters_first_then_by_position(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    training_run: TrainingRun,
) -> None:
    by_position = {player.position: player for player in stored_players}
    goalkeeper, defender, forward = (
        by_position[position]
        for position in (Position.GOALKEEPER, Position.DEFENDER, Position.FORWARD)
    )
    await store(
        db_session,
        *(
            prediction_for(player, training_run)
            for player in (goalkeeper, defender, forward)
        ),
        team_row(goalkeeper, TeamKind.BEST_SQUAD, starts=False),
        team_row(forward, TeamKind.BEST_SQUAD),
        team_row(defender, TeamKind.BEST_SQUAD),
    )

    body = (await fixtures_client.get("/api/predictions/teams")).json()

    assert player_ids(body["best_squad"]) == [defender.id, forward.id, goalkeeper.id]


async def test_a_ruled_out_player_counts_0_in_the_teams(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    training_run: TrainingRun,
) -> None:
    player = stored_players[0]
    await store(
        db_session,
        prediction_for(player, training_run, ruled_out=True),
        team_row(player, TeamKind.BEST_SQUAD, is_captain=True),
    )

    body = (await fixtures_client.get("/api/predictions/teams")).json()

    assert body["best_squad"]["players"][0]["expected_points"] == 0
    assert body["best_squad"]["expected_points"] == 0


async def test_teams_404_when_the_latest_gameweek_has_none(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    training_run: TrainingRun,
) -> None:
    await store(db_session, prediction_for(stored_players[0], training_run))

    response = await fixtures_client.get("/api/predictions/teams")

    assert response.status_code == 404
    assert response.json() == ERROR
