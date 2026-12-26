import pandas as pd
import pytest
from ml_data import SAVED, history_extract

from ml.clubs import (
    START,
    club_features,
    predict_conceded,
)

THIS_SEASON = "2026-27"
LAST_GAMEWEEK = 15


@pytest.fixture(scope="module")
def history() -> pd.DataFrame:
    return history_extract()


@pytest.fixture(scope="module")
def clubs(history: pd.DataFrame) -> pd.DataFrame:
    return club_features(history)


def forecasts_of(clubs: pd.DataFrame, season: str, gameweek: int) -> pd.Series:
    week = clubs[(clubs["season"] == season) & (clubs["gameweek"] == gameweek)]
    return predict_conceded(clubs, week).set_axis(
        week["fixture"].astype(str) + week["club"]
    )


def test_goals_conceded_for_a_gameweek_agree_with_the_notebook(
    clubs: pd.DataFrame,
) -> None:
    saved = pd.read_csv(SAVED / "expected_conceded_2026-27_gw15.csv")
    expected = saved.set_index(saved["fixture"].astype(str) + saved["club"])[
        "expected_conceded"
    ]

    forecast = forecasts_of(clubs, THIS_SEASON, LAST_GAMEWEEK)

    assert len(forecast) == 20
    assert forecast.sort_index().to_numpy() == pytest.approx(
        expected.sort_index().to_numpy(), abs=1e-6
    )


def changed_results(history: pd.DataFrame, gameweek: int) -> pd.DataFrame:
    """The history with every score and expected goal of a gameweek replaced."""
    changed = history.copy()
    in_gameweek = (changed["season"] == THIS_SEASON) & (changed["gameweek"] == gameweek)
    changed.loc[in_gameweek, ["team_h_score", "team_a_score"]] = [7, 0]
    changed.loc[in_gameweek, "expected_goals"] += 3
    return changed


def test_changing_a_gameweeks_results_does_not_change_its_forecasts(
    history: pd.DataFrame, clubs: pd.DataFrame
) -> None:
    changed = club_features(changed_results(history, LAST_GAMEWEEK))

    assert forecasts_of(changed, THIS_SEASON, LAST_GAMEWEEK).equals(
        forecasts_of(clubs, THIS_SEASON, LAST_GAMEWEEK)
    )


def test_changing_a_gameweeks_results_changes_the_next_gameweeks_forecasts(
    history: pd.DataFrame, clubs: pd.DataFrame
) -> None:
    changed = club_features(changed_results(history, LAST_GAMEWEEK - 1))

    assert not forecasts_of(changed, THIS_SEASON, LAST_GAMEWEEK).equals(
        forecasts_of(clubs, THIS_SEASON, LAST_GAMEWEEK)
    )


OWN_FEATURES = ["strength", "xg_conceded_recent", "goals_conceded_recent"]
FEATURES = [
    *OWN_FEATURES,
    "opponent_strength",
    "opponent_xg_recent",
    "opponent_goals_recent",
]


def double_gameweek(clubs: pd.DataFrame) -> pd.DataFrame:
    """The two fixtures of the first club to play twice in a gameweek."""
    in_gameweek = clubs.groupby(["season", "gameweek", "club"])
    twice = clubs[in_gameweek["fixture"].transform("size") == 2]
    first = twice.sort_values("kickoff_time").iloc[0]
    return twice[
        (twice["season"] == first["season"])
        & (twice["gameweek"] == first["gameweek"])
        & (twice["club"] == first["club"])
    ]


def test_both_fixtures_of_a_double_gameweek_share_the_clubs_numbers(
    clubs: pd.DataFrame,
) -> None:
    fixtures = double_gameweek(clubs)

    assert fixtures["club"].nunique() == 1
    assert fixtures[OWN_FEATURES].nunique().eq(1).all()


def test_a_double_gameweek_uses_only_fixtures_from_before_the_gameweek(
    history: pd.DataFrame, clubs: pd.DataFrame
) -> None:
    first = double_gameweek(clubs).iloc[0]
    in_first_fixture = (history["season"] == first["season"]) & (
        history["fixture"] == first["fixture"]
    )
    changed = history.copy()
    changed.loc[in_first_fixture, ["team_h_score", "team_a_score"]] = [9, 0]
    changed.loc[in_first_fixture, "expected_goals"] += 5
    keys = ["season", "gameweek", "fixture", "club"]

    after = club_features(changed).merge(clubs, on=keys, suffixes=("_after", "_before"))

    gameweek = after[
        (after["season"] == first["season"]) & (after["gameweek"] == first["gameweek"])
    ]
    for feature in FEATURES:
        assert gameweek[f"{feature}_after"].equals(gameweek[f"{feature}_before"])


def test_clubs_start_with_the_same_strength(clubs: pd.DataFrame) -> None:
    opening = clubs.sort_values("kickoff_time").iloc[:2]

    assert opening["strength"].tolist() == [START, START]


def test_a_win_in_the_first_gameweek_raises_the_winners_strength(
    clubs: pd.DataFrame,
) -> None:
    ordered = clubs.sort_values("kickoff_time")
    first_gameweek = ordered[ordered["gameweek"] == 1].iloc[:20]
    winners = first_gameweek[first_gameweek["goals"] > first_gameweek["goals_conceded"]]
    club = winners.iloc[0]["club"]

    next_fixture = ordered[(ordered["club"] == club) & (ordered["gameweek"] == 2)]

    assert next_fixture.iloc[0]["strength"] > START


def test_a_gameweeks_forecasts_are_between_a_third_and_three_and_a_half_goals(
    clubs: pd.DataFrame,
) -> None:
    forecast = forecasts_of(clubs, THIS_SEASON, LAST_GAMEWEEK)

    assert forecast.between(0.3, 3.5).all()


def test_the_first_gameweek_of_all_has_no_forecast(clubs: pd.DataFrame) -> None:
    first = clubs[clubs["kickoff_time"] == clubs["kickoff_time"].min()]

    assert predict_conceded(clubs, first).isna().all()
