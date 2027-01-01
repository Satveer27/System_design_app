"""Model Version v1: trains the club and player models and predicts a gameweek."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import joblib
import pandas as pd

from ml.clubs import ConcededModel, club_features, fit_conceded, predict_conceded
from ml.players import POSITIONS_OF, StatModel, fit_stat, player_features
from ml.points import expected_points_by_part

VERSION = "v1"
SUMMARY = (
    "Eight Poisson regressions (goals, assists, saves, bonus, defensive contribution, "
    "cards, 60 minutes, and goals conceded per club), turned into points with FPL's "
    "scoring rules."
)
RELEASED_ON = date(2026, 12, 19)
PLAYER_GAMEWEEK = ["season", "gameweek", "code"]
COUNT_NAMES = {
    "goals_scored": "expected_goals",
    "assists": "expected_assists",
    "saves": "expected_saves",
    "bonus": "expected_bonus",
    "defensive_points_won": "expected_defensive_contributions",
    "cards": "expected_cards",
    "sixty_minutes": "expected_sixty_minutes",
}


@dataclass
class Model:
    """Every fitted model."""

    club: ConcededModel
    stats: dict[str, StatModel]


def train(history: pd.DataFrame) -> Model:
    """Fits every model on `history`, rows in the format of `ml.history`."""
    clubs = club_features(history)
    clubs["expected_conceded"] = predict_conceded(clubs, clubs)
    rows = player_features(history, clubs)
    stats = {stat: fit_stat(stat, rows) for stat in POSITIONS_OF}
    return Model(fit_conceded(clubs), stats)


def predict(
    model: Model,
    history: pd.DataFrame,
    fixtures: pd.DataFrame,
    availability: pd.DataFrame,
) -> pd.DataFrame:
    """Each player's counts, points by part and total for the gameweek of `fixtures`.

    `history` holds the rows before that gameweek. `fixtures` has one row per club per
    fixture: season, gameweek, fixture, club, was_home, kickoff_time, fpl_difficulty.
    `availability` has one row per player: code, position, club, ruled_out. A player
    whose club has no fixture has no row in the result.
    """
    upcoming = availability.merge(fixtures, on="club")
    rows = pd.concat([history, upcoming], ignore_index=True)
    clubs = club_features(rows)
    clubs["expected_conceded"] = model.club.predict(clubs)
    ahead = player_features(rows, clubs).iloc[len(history) :]
    counts = {stat: fitted.predict(ahead) for stat, fitted in model.stats.items()}
    return gameweek_totals(ahead.assign(**counts))


def gameweek_totals(rows: pd.DataFrame) -> pd.DataFrame:
    """One row per player per gameweek, from a row per fixture.

    Counts and points are added up. `clean_sheet_chance` is the chance of at least
    one clean sheet.
    """
    parts = expected_points_by_part(rows).add_suffix("_points")
    fixtures = pd.concat(
        [
            rows[PLAYER_GAMEWEEK],
            rows[list(COUNT_NAMES)].rename(columns=COUNT_NAMES),
            parts,
        ],
        axis=1,
    )
    fixtures["expected_points"] = parts.sum(axis=1)
    totals = fixtures.groupby(PLAYER_GAMEWEEK).sum()

    players = rows.assign(no_clean_sheet=1 - rows["clean_sheet_chance"]).groupby(
        PLAYER_GAMEWEEK
    )
    totals["clean_sheet_chance"] = 1 - players["no_clean_sheet"].prod()
    totals["expected_to_play"] = players["expected_to_play"].any()
    return totals.reset_index()


def save(model: Model, path: Path) -> None:
    joblib.dump(model, path)


def load(path: Path) -> Model:
    """Reads a saved model. Loading runs code from the file."""
    model: Model = joblib.load(path)
    return model
