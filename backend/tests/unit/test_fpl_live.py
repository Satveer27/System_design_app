import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.fpl.client import fetch_element_summary, fetch_live
from app.fpl.errors import FplRequestError, FplShapeError
from app.fpl.live import parse_element_summary, parse_live

SAVED = Path(__file__).parents[1] / "fixtures"
LIVE = SAVED / "live_gw1.json"
ELEMENT_SUMMARY = SAVED / "element_summary" / "57.json"
MODEL_STATS = [
    "starts",
    "threat",
    "creativity",
    "influence",
    "yellow_cards",
    "red_cards",
]


def live_response() -> dict[str, Any]:
    response: dict[str, Any] = json.loads(LIVE.read_bytes())
    return response


def test_live_player_has_stats_and_the_fixtures_it_explains() -> None:
    saved = live_response()["elements"][0]

    player = parse_live(LIVE.read_bytes()).elements[0]

    assert player.id == saved["id"]
    assert player.stats.minutes == saved["stats"]["minutes"]
    assert player.stats.expected_goals_conceded == Decimal(
        saved["stats"]["expected_goals_conceded"]
    )
    assert [item.fixture for item in player.explain] == [
        item["fixture"] for item in saved["explain"]
    ]


def test_every_live_player_is_parsed() -> None:
    assert len(parse_live(LIVE.read_bytes()).elements) == len(
        live_response()["elements"]
    )


def test_live_player_has_the_stats_the_model_uses() -> None:
    saved = live_response()["elements"][0]["stats"]

    stats = parse_live(LIVE.read_bytes()).elements[0].stats

    assert stats.model_dump(include=set(MODEL_STATS)) == {
        "starts": saved["starts"],
        "threat": Decimal(saved["threat"]),
        "creativity": Decimal(saved["creativity"]),
        "influence": Decimal(saved["influence"]),
        "yellow_cards": saved["yellow_cards"],
        "red_cards": saved["red_cards"],
    }


def test_element_summary_rows_have_the_stats_the_model_uses() -> None:
    saved = json.loads(ELEMENT_SUMMARY.read_bytes())["history"][0]

    row = parse_element_summary(ELEMENT_SUMMARY.read_bytes()).history[0]

    assert row.model_dump(include=set(MODEL_STATS)) == {
        "starts": saved["starts"],
        "threat": Decimal(saved["threat"]),
        "creativity": Decimal(saved["creativity"]),
        "influence": Decimal(saved["influence"]),
        "yellow_cards": saved["yellow_cards"],
        "red_cards": saved["red_cards"],
    }


@pytest.mark.parametrize(
    "field",
    ["minutes", "bps", "expected_goals", "defensive_contribution", *MODEL_STATS],
)
def test_live_response_without_a_stat_is_rejected(field: str) -> None:
    response = live_response()
    del response["elements"][0]["stats"][field]

    with pytest.raises(FplShapeError, match=field):
        parse_live(json.dumps(response).encode())


def test_live_response_without_explain_is_rejected() -> None:
    response = live_response()
    del response["elements"][0]["explain"]

    with pytest.raises(FplShapeError, match="explain"):
        parse_live(json.dumps(response).encode())


def test_element_summary_history_has_one_row_per_fixture() -> None:
    saved = json.loads(ELEMENT_SUMMARY.read_bytes())["history"]

    history = parse_element_summary(ELEMENT_SUMMARY.read_bytes()).history

    assert [row.fixture for row in history] == [row["fixture"] for row in saved]
    assert history[0].total_points == saved[0]["total_points"]
    assert history[0].bps == saved[0]["bps"]


@pytest.mark.parametrize("field", MODEL_STATS)
def test_element_summary_row_without_a_stat_is_rejected(field: str) -> None:
    response = json.loads(ELEMENT_SUMMARY.read_bytes())
    del response["history"][0][field]

    with pytest.raises(FplShapeError, match=field):
        parse_element_summary(json.dumps(response).encode())


def test_element_summary_without_history_is_rejected() -> None:
    with pytest.raises(FplShapeError, match="history"):
        parse_element_summary(b"{}")


def test_live_request_is_for_the_gameweek() -> None:
    urls: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        urls.append(str(request.url))
        return httpx.Response(200, content=b"{}")

    fetch_live(7, httpx.MockTransport(answer))

    assert urls == ["https://fantasy.premierleague.com/api/event/7/live/"]


def test_element_summary_request_is_for_the_player() -> None:
    urls: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        urls.append(str(request.url))
        return httpx.Response(200, content=b"{}")

    fetch_element_summary(57, httpx.MockTransport(answer))

    assert urls == ["https://fantasy.premierleague.com/api/element-summary/57/"]


def test_live_request_failure_is_a_request_error() -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(503))

    with pytest.raises(FplRequestError, match="503"):
        fetch_live(7, transport)
