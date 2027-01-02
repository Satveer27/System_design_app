from decimal import Decimal

import pandas as pd
import pytest
from app.rules.squad import (
    SQUAD_POSITIONS,
    Slot,
    SquadPlayer,
    check_squad,
    formation_problems,
)
from ml_data import SAVED, full_history

from ml.points import POSITIONS
from ml.teams import best_squad, team_of_the_week

STRONG_CLUB = "Arsenal"


@pytest.fixture(scope="module")
def players() -> pd.DataFrame:
    """Every player of gameweek 15 of 2026-27, with the notebook's expected points."""
    history = full_history()
    rows = history[(history["season"] == "2026-27") & (history["gameweek"] == 15)]
    expected = pd.read_csv(SAVED / "expected_points_2026-27_gw15.csv")
    return rows.merge(expected, on="code", validate="one_to_one")


@pytest.fixture(scope="module")
def dear_strong_club(players: pd.DataFrame) -> pd.DataFrame:
    """One club's players outscore everyone else and cost £15m each."""
    strong = players["club"] == STRONG_CLUB
    return players.assign(
        expected_points=players["expected_points"] + 100 * strong,
        price=players["price"].mask(strong, 15.0),
    )


def squad_players(team: pd.DataFrame) -> list[SquadPlayer]:
    club_ids = {club: number for number, club in enumerate(sorted(team["club"]))}
    return [
        SquadPlayer(
            player_id=row.code,
            position=POSITIONS[row.position],
            club_id=club_ids[row.club],
            price=Decimal(str(row.price)),
            slot=Slot.PITCH if row.starts else Slot.BENCH,
            bench_order=None,
        )
        for row in team.itertuples()
    ]


def assert_valid_squad(squad: pd.DataFrame) -> None:
    [captain] = squad[squad["is_captain"]]["code"]
    vice_captain = squad[squad["starts"] & ~squad["is_captain"]]["code"].iloc[0]

    check = check_squad(squad_players(squad), captain, vice_captain)

    assert check.problems == []


def assert_valid_team_of_the_week(team: pd.DataFrame) -> None:
    assert len(team) == 11
    assert team["starts"].all()
    assert not team["is_captain"].any()
    assert formation_problems(squad_players(team)) == []


def test_the_team_of_the_week_is_11_players_in_a_valid_formation(
    players: pd.DataFrame,
) -> None:
    assert_valid_team_of_the_week(team_of_the_week(players))


def test_the_best_squad_passes_the_squad_checks(players: pd.DataFrame) -> None:
    squad = best_squad(players)

    assert len(squad) == 15
    assert squad["starts"].sum() == 11
    assert_valid_squad(squad)


def test_the_team_of_the_week_ignores_price_and_clubs(
    dear_strong_club: pd.DataFrame,
) -> None:
    team = team_of_the_week(dear_strong_club)

    assert_valid_team_of_the_week(team)
    assert (team["club"] == STRONG_CLUB).all()


def test_the_best_squad_keeps_the_budget_and_the_club_limit(
    dear_strong_club: pd.DataFrame,
) -> None:
    squad = best_squad(dear_strong_club)

    assert_valid_squad(squad)
    assert (squad["club"] == STRONG_CLUB).sum() == 3


def test_both_teams_have_the_notebooks_expected_points(players: pd.DataFrame) -> None:
    team = team_of_the_week(players)
    squad = best_squad(players)

    starting = squad[squad["starts"]]["expected_points"].sum()
    captain = squad[squad["is_captain"]]["expected_points"].sum()
    assert team["expected_points"].sum() == pytest.approx(51.966555540228185)
    assert starting + captain == pytest.approx(58.03170181306993)


def one_squad() -> pd.DataFrame:
    """15 players of 15 clubs, £90m in total, who make exactly one squad.

    Goalkeeper 1 scores 20, goalkeeper 2 scores nothing and everyone else scores 10.
    """
    positions = [
        short
        for short, position in POSITIONS.items()
        for _ in range(SQUAD_POSITIONS[position])
    ]
    squad = pd.DataFrame(
        {
            "code": range(1, 16),
            "position": positions,
            "club": [f"Club {number}" for number in range(1, 16)],
            "price": 6.0,
            "expected_points": 10.0,
        }
    )
    squad.loc[squad["code"] == 1, "expected_points"] = 20.0
    squad.loc[squad["code"] == 2, "expected_points"] = 0.0
    return squad


@pytest.mark.parametrize(
    ("bench_keeper_points", "chosen", "left_out"), [(9.0, 17, 16), (11.0, 16, 17)]
)
def test_the_bench_counts_for_a_tenth_of_its_points(
    bench_keeper_points: float, chosen: int, left_out: int
) -> None:
    upgrades = pd.DataFrame(
        {
            "code": [16, 17],
            "position": ["GK", "FWD"],
            "club": ["Club 16", "Club 17"],
            "price": 16.0,
            "expected_points": [bench_keeper_points, 11.0],
        }
    )

    squad = best_squad(pd.concat([one_squad(), upgrades], ignore_index=True))

    assert_valid_squad(squad)
    assert chosen in squad["code"].tolist()
    assert left_out not in squad["code"].tolist()


@pytest.mark.parametrize(
    "unusable",
    [
        one_squad().assign(price=7.0),
        one_squad().assign(club="One club"),
        one_squad().iloc[1:],
        one_squad().iloc[:0],
    ],
    ids=["too dear", "one club", "one goalkeeper", "no players"],
)
def test_no_valid_best_squad_is_an_error(unusable: pd.DataFrame) -> None:
    with pytest.raises(ValueError, match="No valid Best Squad"):
        best_squad(unusable)


@pytest.mark.parametrize(
    "unusable",
    [one_squad().iloc[2:], one_squad().iloc[:0]],
    ids=["no goalkeeper", "no players"],
)
def test_no_valid_team_of_the_week_is_an_error(unusable: pd.DataFrame) -> None:
    with pytest.raises(ValueError, match="No valid Team of the Week"):
        team_of_the_week(unusable)
