import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.fpl.client import FIXTURES_URL, fetch_fixtures
from app.fpl.errors import FplRequestError, FplShapeError
from app.fpl.fixtures import parse_fixtures

SAVED = Path(__file__).parents[1] / "fixtures" / "fixtures.json"

REQUIRED_FIELDS = [
    "id",
    "event",
    "kickoff_time",
    "team_h",
    "team_a",
    "team_h_score",
    "team_a_score",
    "started",
    "finished",
    "team_h_difficulty",
    "team_a_difficulty",
]


@pytest.fixture
def response() -> list[dict[str, Any]]:
    """A copy of the saved response that a test may edit."""
    data: list[dict[str, Any]] = json.loads(SAVED.read_bytes())
    return data


def test_the_saved_response_parses_with_the_stored_names() -> None:
    fixtures = parse_fixtures(SAVED.read_bytes())

    first = json.loads(SAVED.read_bytes())[0]
    assert len(fixtures) == 380
    assert fixtures[0].model_dump(include={"id", "home_club_id", "home_score"}) == {
        "id": first["id"],
        "home_club_id": first["team_h"],
        "home_score": first["team_h_score"],
    }


@pytest.mark.parametrize("field", ["event", "kickoff_time", "started", "finished"])
def test_a_null_is_accepted(response: list[dict[str, Any]], field: str) -> None:
    response[0][field] = None

    assert len(parse_fixtures(json.dumps(response).encode())) == 380


@pytest.mark.parametrize("field", REQUIRED_FIELDS)
def test_a_missing_field_is_a_shape_error_naming_it(
    response: list[dict[str, Any]], field: str
) -> None:
    del response[3][field]

    with pytest.raises(FplShapeError, match=field):
        parse_fixtures(json.dumps(response).encode())


def test_a_non_list_is_a_shape_error() -> None:
    with pytest.raises(FplShapeError):
        parse_fixtures(b'{"id": 1}')


def test_fetch_requests_fixtures_and_returns_the_bytes_unchanged() -> None:
    requests: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, content=b"[ ]")

    assert fetch_fixtures(httpx.MockTransport(respond)) == b"[ ]"
    assert str(requests[0].url) == FIXTURES_URL
    assert FIXTURES_URL.endswith("/api/fixtures/")
    assert requests[0].headers["User-Agent"].startswith("Mozilla/5.0")


def test_fetch_failure_raises_request_error() -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(503))

    with pytest.raises(FplRequestError, match="503"):
        fetch_fixtures(transport)
