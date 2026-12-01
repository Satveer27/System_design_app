import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from app.fpl.bootstrap import Position, parse_bootstrap
from app.fpl.errors import FplShapeError

FIXTURE = Path(__file__).parents[1] / "fixtures" / "bootstrap_static.json"

REQUIRED_FIELDS = {
    "teams": ["id", "name", "short_name"],
    "events": [
        "id",
        "deadline_time",
        "is_current",
        "is_next",
        "finished",
        "data_checked",
    ],
    "elements": [
        "id",
        "first_name",
        "second_name",
        "web_name",
        "team",
        "element_type",
        "now_cost",
        "status",
        "news",
        "chance_of_playing_next_round",
        "selected_by_percent",
        "form",
        "ep_next",
        "total_points",
        "minutes",
        "goals_scored",
        "assists",
        "clean_sheets",
        "goals_conceded",
        "saves",
        "bonus",
        "bps",
        "expected_goals",
        "expected_assists",
    ],
}
REQUIRED_PATHS = [
    (section, field) for section, fields in REQUIRED_FIELDS.items() for field in fields
]


@pytest.fixture
def response() -> dict[str, Any]:
    """A copy of the saved response that a test may edit."""
    data: dict[str, Any] = json.loads(FIXTURE.read_bytes())
    return data


def encode(data: dict[str, Any]) -> bytes:
    return json.dumps(data).encode()


def test_parses_every_club_gameweek_and_player() -> None:
    bootstrap = parse_bootstrap(FIXTURE.read_bytes())

    assert len(bootstrap.clubs) == 20
    assert len(bootstrap.gameweeks) == 38
    assert len(bootstrap.players) == 675


def test_parses_typed_values() -> None:
    bootstrap = parse_bootstrap(FIXTURE.read_bytes())

    club = bootstrap.clubs[0]
    assert (club.id, club.name, club.short_name) == (1, "Arsenal", "ARS")

    gameweek = bootstrap.gameweeks[0]
    assert gameweek.id == 1
    assert gameweek.deadline_time == datetime(2026, 8, 21, 17, 30, tzinfo=UTC)
    assert gameweek.finished is True
    assert gameweek.data_checked is True
    assert gameweek.is_current is False
    assert gameweek.is_next is False

    player = bootstrap.players[0]
    assert player.web_name == "Raya"
    assert player.second_name == "Raya Martín"
    assert player.club_id == 1
    assert player.position is Position.GOALKEEPER
    assert player.now_cost == 62
    assert player.selected_by_percent == 42.5
    assert player.form == 3.5
    assert player.ep_next == 3.5
    assert player.total_points == 63
    assert player.expected_assists == 0.01


@pytest.mark.parametrize("field", ["chance_of_playing_next_round", "ep_next"])
def test_nullable_field_may_be_null(response: dict[str, Any], field: str) -> None:
    response["elements"][0][field] = None

    bootstrap = parse_bootstrap(encode(response))

    assert getattr(bootstrap.players[0], field) is None


@pytest.mark.parametrize("section", REQUIRED_FIELDS)
def test_missing_section_is_named(response: dict[str, Any], section: str) -> None:
    del response[section]

    with pytest.raises(FplShapeError, match=section):
        parse_bootstrap(encode(response))


@pytest.mark.parametrize(("section", "field"), REQUIRED_PATHS)
def test_missing_field_is_named(
    response: dict[str, Any], section: str, field: str
) -> None:
    del response[section][-1][field]

    with pytest.raises(FplShapeError, match=rf"{section}\.{field}: "):
        parse_bootstrap(encode(response))


def test_renamed_field_is_named_once(response: dict[str, Any]) -> None:
    for element in response["elements"]:
        element["cost"] = element.pop("now_cost")

    with pytest.raises(FplShapeError) as raised:
        parse_bootstrap(encode(response))

    assert str(raised.value) == (
        "FPL response has an unexpected shape: elements.now_cost: Field required"
    )


def test_every_broken_field_is_named(response: dict[str, Any]) -> None:
    del response["teams"][0]["name"]
    del response["elements"][0]["web_name"]

    with pytest.raises(FplShapeError) as raised:
        parse_bootstrap(encode(response))

    assert "teams.name" in str(raised.value)
    assert "elements.web_name" in str(raised.value)


@pytest.mark.parametrize(
    ("section", "field", "value"),
    [
        ("elements", "now_cost", "expensive"),
        ("elements", "element_type", 5),
        ("elements", "status", "x"),
        ("elements", "status", ""),
        ("elements", "web_name", None),
        ("events", "deadline_time", "2026-08-21T17:30:00"),
    ],
)
def test_invalid_value_is_named(
    response: dict[str, Any], section: str, field: str, value: object
) -> None:
    response[section][0][field] = value

    with pytest.raises(FplShapeError, match=rf"{section}\.{field}: "):
        parse_bootstrap(encode(response))


@pytest.mark.parametrize("raw", [b"", b"<html>The game is updating.</html>", b"[]"])
def test_response_that_is_not_a_json_object_raises(raw: bytes) -> None:
    with pytest.raises(FplShapeError, match="response: "):
        parse_bootstrap(raw)
