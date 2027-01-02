"""Walk-forward comparison of two model versions, on real rows."""

from dataclasses import replace
from typing import Any

import pandas as pd
import pytest
from ml_data import full_history

from ml.comparison import Score, passes, score, walk_forward
from ml.versions import VERSIONS, Version


@pytest.fixture(scope="module")
def history() -> pd.DataFrame:
    """2024-25 from gameweek 30 to gameweek 2 of 2025-26."""
    rows = full_history()
    late = (rows["season"] == "2024-25") & (rows["gameweek"] >= 30)
    early = (rows["season"] == "2025-26") & (rows["gameweek"] <= 2)
    return rows[late | early]


def halved(
    fitted: Any,
    history: pd.DataFrame,
    fixtures: pd.DataFrame,
    availability: pd.DataFrame,
) -> pd.DataFrame:
    predicted = VERSIONS["v1"].predict(fitted, history, fixtures, availability)
    return predicted.assign(expected_points=predicted["expected_points"] / 2)


def rows_trained_on(history: pd.DataFrame) -> int:
    return len(history)


def predict_rows_trained_on(
    trained_on: int,
    history: pd.DataFrame,
    fixtures: pd.DataFrame,
    availability: pd.DataFrame,
) -> pd.DataFrame:
    return availability[["code"]].assign(
        season=fixtures["season"].iloc[0],
        gameweek=fixtures["gameweek"].iloc[0],
        expected_points=trained_on,
        rows_given=len(history),
    )


@pytest.fixture(scope="module")
def v1_score(history: pd.DataFrame) -> Score:
    return score(walk_forward(VERSIONS["v1"], history), history)


def test_every_gameweek_of_the_tested_seasons_is_predicted_from_earlier_rows(
    history: pd.DataFrame,
) -> None:
    counting: Version = replace(
        VERSIONS["v1"], train=rows_trained_on, predict=predict_rows_trained_on
    )

    predicted = walk_forward(counting, history)

    weeks = predicted.groupby(["season", "gameweek"])[
        ["expected_points", "rows_given"]
    ].first()
    assert weeks.index.tolist() == [("2025-26", 1), ("2025-26", 2)]
    for (season, gameweek), week in weeks.iterrows():
        rows = history[
            (history["season"] == season) & (history["gameweek"] == gameweek)
        ]
        earlier = (history["kickoff_time"] < rows["kickoff_time"].min()).sum()
        assert week.tolist() == [earlier, earlier]


def played_rows() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "season": "2025-26",
            "gameweek": [1, 1, 1, 2],
            "code": [10, 10, 20, 10],
            "minutes": [90, 0, 0, 90],
            "total_points": [5, 1, 0, 2],
        }
    )


def made_predictions() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "season": "2025-26",
            "gameweek": [1, 1, 2],
            "code": [10, 20, 10],
            "expected_points": [3.0, 9.0, 3.0],
        }
    )


def test_the_error_is_over_players_who_played_with_fixtures_added_up() -> None:
    result = score(made_predictions(), played_rows())

    assert result.players == 2
    assert result.overall == pytest.approx(((3**2 + 1**2) / 2) ** 0.5)
    assert result.weekly.to_dict() == {("2025-26", 1): 3.0, ("2025-26", 2): 1.0}


@pytest.mark.parametrize(
    "predicted",
    [
        made_predictions().iloc[1:],
        made_predictions().iloc[:2],
        made_predictions().assign(expected_points=[3.0, 9.0, float("nan")]),
    ],
    ids=["no row", "no gameweek", "not a number"],
)
def test_a_player_who_played_with_no_prediction_is_an_error(
    predicted: pd.DataFrame,
) -> None:
    with pytest.raises(ValueError, match="1 players who played have no prediction"):
        score(predicted, played_rows())


def test_a_player_who_did_not_play_needs_no_prediction() -> None:
    predicted = made_predictions().drop(index=1)

    assert score(predicted, played_rows()).players == 2


def test_two_predictions_for_a_player_gameweek_are_an_error() -> None:
    predicted = pd.concat([made_predictions(), made_predictions().iloc[:1]])

    with pytest.raises(pd.errors.MergeError):
        score(predicted, played_rows())


def made_score(overall: float, weekly: list[float]) -> Score:
    return Score(overall, pd.Series(weekly), players=1)


@pytest.mark.parametrize(
    ("overall", "weekly", "expected"),
    [
        (1.9, [1.9, 1.9, 2.1], True),
        (1.9, [1.9, 2.1, 2.1], False),
        (1.9, [1.9, 1.9, 2.1, 2.1], False),
        (2.1, [1.9, 1.9, 1.9], False),
        (2.0, [1.9, 1.9, 1.9], False),
    ],
)
def test_passing_needs_a_lower_error_overall_and_in_more_than_half_the_gameweeks(
    overall: float, weekly: list[float], expected: bool
) -> None:
    current = made_score(2.0, [2.0] * len(weekly))

    assert passes(made_score(overall, weekly), current) is expected


def test_an_identical_version_does_not_pass(
    history: pd.DataFrame, v1_score: Score
) -> None:
    copy = replace(VERSIONS["v1"], name="copy")

    result = score(walk_forward(copy, history), history)

    assert result.overall == v1_score.overall
    assert not passes(result, v1_score)


def test_a_worse_version_does_not_pass(history: pd.DataFrame, v1_score: Score) -> None:
    worse = replace(VERSIONS["v1"], name="worse", predict=halved)

    result = score(walk_forward(worse, history), history)

    assert result.overall > v1_score.overall
    assert not passes(result, v1_score)
