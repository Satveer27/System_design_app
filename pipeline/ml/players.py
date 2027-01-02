"""The player models: how much of each stat a player is expected to get in a fixture.

`defensive_points_won` is 1 when a player reaches the defensive contributions his
position needs, and `cards` is the points he loses to cards.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from app.rules.points import (
    DEFENSIVE_CONTRIBUTIONS_NEEDED,
    LONG_APPEARANCE_MINUTES,
    RED_CARD_POINTS,
    YELLOW_CARD_POINTS,
)
from sklearn.pipeline import Pipeline

from ml.averages import average_before, recent_average
from ml.clubs import columns_of, linear_model
from ml.history import FIXTURE
from ml.playing import expected_to_play
from ml.points import POSITIONS

RECENT_HALF_LIFE = 10
LATEST_HALF_LIFE = 3
FEWEST_MINUTES_PER_90 = 10
OUTFIELD = ["DEF", "MID", "FWD"]
EVERYONE = ["GK", *OUTFIELD]

POSITIONS_OF = {
    "goals_scored": OUTFIELD,
    "assists": OUTFIELD,
    "saves": ["GK"],
    "bonus": EVERYONE,
    "defensive_points_won": OUTFIELD,
    "cards": EVERYONE,
    "sixty_minutes": EVERYONE,
}
OWN_COLUMNS = {
    "goals_scored": [
        "goals_scored_recent",
        "expected_goals_recent",
        "expected_goals_latest",
        "expected_goals_per_90",
        "threat_recent",
        "threat_per_90",
    ],
    "assists": [
        "assists_recent",
        "expected_assists_recent",
        "expected_assists_latest",
        "expected_assists_per_90",
        "creativity_recent",
        "creativity_per_90",
    ],
    "saves": ["saves_recent"],
    "bonus": [
        "bonus_recent",
        "bps_recent",
        "bps_latest",
        "expected_goals_recent",
        "expected_assists_recent",
        "threat_recent",
        "creativity_recent",
        "influence_recent",
    ],
    "defensive_points_won": [
        "defensive_points_won_recent",
        "defensive_contribution_recent",
    ],
    "cards": ["cards_recent"],
    "sixty_minutes": ["sixty_minutes_recent", "sixty_minutes_latest"],
}
RECENT_COLUMNS = [
    "minutes",
    "starts",
    "goals_scored",
    "expected_goals",
    "threat",
    "assists",
    "expected_assists",
    "creativity",
    "influence",
    "saves",
    "bonus",
    "bps",
    "defensive_points_won",
    "defensive_contribution",
    "cards",
    "sixty_minutes",
]
LATEST_COLUMNS = [
    "minutes",
    "expected_goals",
    "expected_assists",
    "bps",
    "sixty_minutes",
]
PER_90_COLUMNS = ["expected_goals", "threat", "expected_assists", "creativity"]


def feature_columns(stat: str) -> list[str]:
    opponent = ["opponent_form_5", f"{stat}_against_opponent"]
    if stat == "saves":
        opponent = ["opponent_goals_last_5"]
    return columns_of(
        {
            "his own numbers": OWN_COLUMNS[stat],
            "playing time": [
                "minutes_last_1",
                "minutes_recent",
                "minutes_latest",
                "starts_recent",
            ],
            "position": ["is_GK", "is_MID", "is_FWD"],
            "fixture": ["was_home", "expected_club_goals", "expected_conceded"],
            "opponent": opponent,
        }
    )


def counted_stats(history: pd.DataFrame) -> pd.DataFrame:
    """Adds the stats the models predict that the history does not hold as such."""
    needed = history["position"].map(
        {
            short: DEFENSIVE_CONTRIBUTIONS_NEEDED.get(position)
            for short, position in POSITIONS.items()
        }
    )
    reached = (history["defensive_contribution"] >= needed).astype(float)
    return history.assign(
        plays=history["minutes"] > 0,
        defensive_points_won=reached.where(history["defensive_contribution"].notna()),
        cards=-(
            history["yellow_cards"] * YELLOW_CARD_POINTS
            + history["red_cards"] * RED_CARD_POINTS
        ),
        sixty_minutes=(history["minutes"] >= LONG_APPEARANCE_MINUTES).astype(float),
    )


def own_numbers(rows: pd.DataFrame) -> pd.DataFrame:
    """Each player's averages over the earlier fixtures he played."""
    when_he_played = rows[["code", "season", "gameweek", "kickoff_time"]].join(
        rows[RECENT_COLUMNS].where(rows["plays"])
    )
    numbers = {
        f"{column}_recent": recent_average(when_he_played, column, RECENT_HALF_LIFE)
        for column in RECENT_COLUMNS
    }
    for column in LATEST_COLUMNS:
        numbers[f"{column}_latest"] = recent_average(
            when_he_played, column, LATEST_HALF_LIFE
        )
    minutes = numbers["minutes_recent"].clip(lower=FEWEST_MINUTES_PER_90)
    for column in PER_90_COLUMNS:
        numbers[f"{column}_per_90"] = numbers[f"{column}_recent"] / minutes * 90
    return pd.DataFrame(numbers)


def average_against_opponent(rows: pd.DataFrame, column: str) -> pd.Series:
    """A player's average of a column in his earlier fixtures against the same club."""
    in_order = rows.sort_values("kickoff_time")
    when_he_played = in_order[column].where(in_order["plays"]).astype(float)
    same_opponent = [in_order["code"], in_order["opponent"]]
    total = when_he_played.fillna(0).groupby(same_opponent).cumsum()
    count = when_he_played.notna().groupby(same_opponent).cumsum()
    before = count - when_he_played.notna()
    return (total - when_he_played.fillna(0)) / before.where(before > 0)


def add_club_forecasts(rows: pd.DataFrame, clubs: pd.DataFrame) -> pd.DataFrame:
    """Adds the opponent and the goals each side is expected to concede and score."""
    own_side = clubs[
        [
            *FIXTURE,
            "was_home",
            "opponent",
            "opponent_form_5",
            "opponent_goals_last_5",
            "expected_conceded",
        ]
    ]
    other_side = clubs[[*FIXTURE, "was_home", "expected_conceded"]].rename(
        columns={"expected_conceded": "expected_club_goals"}
    )
    other_side["was_home"] = ~other_side["was_home"]
    rows = rows.merge(own_side, on=[*FIXTURE, "was_home"], how="left")
    rows = rows.merge(other_side, on=[*FIXTURE, "was_home"], how="left")
    return rows.assign(clean_sheet_chance=np.exp(-rows["expected_conceded"]))


def player_features(history: pd.DataFrame, clubs: pd.DataFrame) -> pd.DataFrame:
    """The rows of `history`, in order, with what is known before each gameweek.

    `clubs` is the club features with the `expected_conceded` of every fixture.
    """
    rows = add_club_forecasts(counted_stats(history), clubs)
    rows = rows.join(own_numbers(rows))
    positions = {
        f"is_{name}": rows["position"] == name for name in ["GK", "MID", "FWD"]
    }
    against = {
        f"{stat}_against_opponent": average_against_opponent(rows, stat)
        for stat in POSITIONS_OF
    }
    return rows.assign(
        minutes_last_1=average_before(rows, "minutes", 1),
        expected_to_play=expected_to_play(rows),
        **positions,
        **against,
    )


def fill_gaps(
    rows: pd.DataFrame, typical: pd.DataFrame, columns: list[str]
) -> pd.DataFrame:
    """The columns as numbers, with gaps replaced by the average for the position."""
    by_position = rows[["position"]].join(typical, on="position")[columns]
    return rows[columns].astype(float).fillna(by_position).fillna(0)


@dataclass
class StatModel:
    """A fitted model of one stat."""

    stat: str
    regression: Pipeline | None
    """None if no fixture in training recorded the stat."""
    typical: pd.DataFrame
    """The average of each column by position in training, which fills gaps."""

    def predict(self, rows: pd.DataFrame) -> pd.Series:
        """The expected count of each row, 0 for players it does not apply to and
        for a stat the model was not fitted on."""
        wanted = rows[
            rows["position"].isin(POSITIONS_OF[self.stat]) & rows["expected_to_play"]
        ]
        expected = pd.Series(0.0, index=rows.index)
        if self.regression is not None and not wanted.empty:
            columns = feature_columns(self.stat)
            features = fill_gaps(wanted, self.typical, columns)
            expected[wanted.index] = self.regression.predict(features)
        return expected


def fit_stat(stat: str, rows: pd.DataFrame) -> StatModel:
    """A model of a stat, trained on the fixtures the players took part in."""
    columns = feature_columns(stat)
    in_position = rows["position"].isin(POSITIONS_OF[stat])
    known = rows[in_position & rows["plays"] & rows[stat].notna()]
    typical = known[columns].astype(float).groupby(known["position"]).mean()
    regression = None
    if not known.empty:
        features = fill_gaps(known, typical, columns)
        regression = linear_model().fit(features, known[stat])
    return StatModel(stat, regression, typical)
