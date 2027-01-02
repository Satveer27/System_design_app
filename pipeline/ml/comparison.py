"""Walk-forward comparison of Model Versions: every gameweek is predicted by a model
trained only on the fixtures that kicked off before it."""

from dataclasses import dataclass

import pandas as pd
from joblib import Parallel, delayed

from ml.history import CURRENT_SEASON
from ml.model import PLAYER_GAMEWEEK
from ml.versions import Version

RECORDED_SEASON = "2025-26"
TESTED_SEASONS = [RECORDED_SEASON, CURRENT_SEASON]
GAMEWEEK = ["season", "gameweek"]
FIXTURE_COLUMNS = [
    "season",
    "gameweek",
    "fixture",
    "club",
    "was_home",
    "kickoff_time",
    "fpl_difficulty",
]
PLAYER_COLUMNS = ["code", "position", "club", "ruled_out"]


@dataclass
class Score:
    """The RMSE in points of one version's predictions, for players who played."""

    overall: float
    weekly: pd.Series
    """One RMSE per season and gameweek."""
    players: int
    """The number of player gameweeks scored."""


def predict_gameweek(
    version: Version, history: pd.DataFrame, gameweek: pd.DataFrame
) -> pd.DataFrame:
    """The version's predictions for the rows of one gameweek."""
    earlier = history[history["kickoff_time"] < gameweek["kickoff_time"].min()]
    fixtures = gameweek[FIXTURE_COLUMNS].drop_duplicates()
    availability = gameweek[PLAYER_COLUMNS].drop_duplicates("code")
    return version.predict(version.train(earlier), earlier, fixtures, availability)


def walk_forward(version: Version, history: pd.DataFrame) -> pd.DataFrame:
    """Predictions for every gameweek of the tested seasons, using every processor."""
    tested = history[history["season"].isin(TESTED_SEASONS)]
    predictions = Parallel(n_jobs=-1)(
        delayed(predict_gameweek)(version, history, gameweek)
        for _, gameweek in tested.groupby(GAMEWEEK)
    )
    return pd.concat(predictions, ignore_index=True)


def score(
    predictions: pd.DataFrame,
    history: pd.DataFrame,
    seasons: list[str] = TESTED_SEASONS,
) -> Score:
    """The score over the players who played in the seasons of `history`. Raises
    ValueError if one of them has no prediction."""
    rows = history[history["season"].isin(seasons)]
    actual = rows.groupby(PLAYER_GAMEWEEK)[["minutes", "total_points"]].sum()
    played = actual[actual["minutes"] > 0]
    expected = predictions.set_index(PLAYER_GAMEWEEK)["expected_points"]
    scored = played.join(expected, validate="one_to_one")
    missing = scored["expected_points"].isna().sum()
    if missing:
        raise ValueError(f"{missing} players who played have no prediction")
    squared = (scored["expected_points"] - scored["total_points"]) ** 2
    weekly = squared.groupby(level=GAMEWEEK).mean() ** 0.5
    return Score(float(squared.mean() ** 0.5), weekly, len(scored))


def gameweeks_lower(new: Score, current: Score) -> int:
    return int((new.weekly < current.weekly).sum())


def passes(new: Score, current: Score) -> bool:
    """Whether the new RMSE is lower overall and in more than half of the gameweeks."""
    lower_in_most = gameweeks_lower(new, current) > len(current.weekly) / 2
    return new.overall < current.overall and lower_in_most
