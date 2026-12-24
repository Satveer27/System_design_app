import json
from pathlib import Path
from typing import Any

import pytest

from app.fpl.bootstrap import Position
from app.rules.points import FixtureStats, points_by_part

SAVED = Path(__file__).parents[1] / "fixtures"


def stats(**changes: int) -> FixtureStats:
    return FixtureStats(**{"minutes": 90, **changes})


EXPLAIN_PART = {
    "minutes": "playing",
    "goals_scored": "goals",
    "assists": "assists",
    "clean_sheets": "clean_sheet",
    "saves": "saves",
    "goals_conceded": "goals_conceded",
    "bonus": "bonus",
    "defensive_contribution": "defensive_contribution",
    "yellow_cards": "cards",
    "red_cards": "cards",
    "own_goals": "own_goals",
    "penalties_saved": "penalties",
    "penalties_missed": "penalties",
}


def explained_parts(player: dict[str, Any]) -> dict[str, int]:
    """FPL's points for each part, from the player's `explain` of the gameweek."""
    parts = dict.fromkeys(set(EXPLAIN_PART.values()), 0)
    for fixture in player["explain"]:
        for item in fixture["stats"]:
            parts[EXPLAIN_PART[item["identifier"]]] += item["points"]
    return parts


def test_every_player_of_a_stored_gameweek_gets_fpls_points_for_each_part() -> None:
    positions = {
        player["id"]: Position(player["element_type"])
        for player in json.loads((SAVED / "bootstrap_static.json").read_bytes())[
            "elements"
        ]
    }
    live = json.loads((SAVED / "live_gw1.json").read_bytes())["elements"]

    wrong = [
        player["id"]
        for player in live
        if vars(
            points_by_part(
                positions[player["id"]], FixtureStats(**_known(player["stats"]))
            )
        )
        != explained_parts(player)
    ]

    assert len(live) > 500
    assert wrong == []


def _known(raw: dict[str, Any]) -> dict[str, int]:
    return {name: raw[name] for name in FixtureStats.__dataclass_fields__}


@pytest.mark.parametrize(
    ("minutes", "playing"), [(0, 0), (1, 1), (59, 1), (60, 2), (90, 2)]
)
def test_playing_points_depend_on_minutes(minutes: int, playing: int) -> None:
    assert (
        points_by_part(Position.MIDFIELDER, stats(minutes=minutes)).playing == playing
    )


@pytest.mark.parametrize(
    ("position", "goal", "clean_sheet"),
    [
        (Position.GOALKEEPER, 10, 4),
        (Position.DEFENDER, 6, 4),
        (Position.MIDFIELDER, 5, 1),
        (Position.FORWARD, 4, 0),
    ],
)
def test_goal_and_clean_sheet_points_depend_on_position(
    position: Position, goal: int, clean_sheet: int
) -> None:
    parts = points_by_part(position, stats(goals_scored=1, clean_sheets=1))

    assert (parts.goals, parts.clean_sheet) == (goal, clean_sheet)


def test_three_saves_earn_a_point() -> None:
    assert points_by_part(Position.GOALKEEPER, stats(saves=8)).saves == 2


@pytest.mark.parametrize(
    ("position", "conceded", "lost"),
    [
        (Position.GOALKEEPER, 3, -1),
        (Position.DEFENDER, 4, -2),
        (Position.DEFENDER, 1, 0),
        (Position.MIDFIELDER, 4, 0),
    ],
)
def test_goals_conceded_cost_goalkeepers_and_defenders(
    position: Position, conceded: int, lost: int
) -> None:
    assert (
        points_by_part(position, stats(goals_conceded=conceded)).goals_conceded == lost
    )


@pytest.mark.parametrize(
    ("position", "contributions", "points"),
    [
        (Position.DEFENDER, 10, 2),
        (Position.DEFENDER, 9, 0),
        (Position.MIDFIELDER, 12, 2),
        (Position.MIDFIELDER, 11, 0),
        (Position.FORWARD, 12, 2),
        (Position.GOALKEEPER, 30, 0),
    ],
)
def test_defensive_contributions_need_a_position_threshold(
    position: Position, contributions: int, points: int
) -> None:
    parts = points_by_part(position, stats(defensive_contribution=contributions))

    assert parts.defensive_contribution == points


def test_cards_own_goals_and_penalties_lose_or_win_points() -> None:
    parts = points_by_part(
        Position.DEFENDER,
        stats(
            yellow_cards=1,
            red_cards=1,
            own_goals=1,
            penalties_saved=1,
            penalties_missed=1,
            assists=2,
            bonus=3,
        ),
    )

    assert (parts.cards, parts.own_goals, parts.penalties) == (-4, -2, 3)
    assert (parts.assists, parts.bonus) == (6, 3)
