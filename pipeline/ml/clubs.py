"""The club model: how many goals each club is expected to concede in a fixture."""

import numpy as np
import pandas as pd
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

from ml.averages import recent_average
from ml.history import FIXTURE

START, STEP, HOME_ADVANTAGE = 1500, 25, 60
RECENT_HALF_LIFE = 12
PENALTY = 0.01
CONCEDED_GROUPS = {
    "own defence": ["xg_conceded_recent", "goals_conceded_recent"],
    "opponent attack": ["opponent_xg_recent", "opponent_goals_recent"],
    "home or away": ["was_home"],
    "FPL difficulty": ["fpl_difficulty"],
    "club strength": ["strength", "opponent_strength"],
}


def club_results(history: pd.DataFrame) -> pd.DataFrame:
    """One row per club per fixture: its result and what it conceded."""
    clubs = history.groupby([*FIXTURE, "was_home"], as_index=False).agg(
        club=("club", "first"),
        kickoff_time=("kickoff_time", "first"),
        xg=("expected_goals", "sum"),
        home_score=("team_h_score", "first"),
        away_score=("team_a_score", "first"),
    )
    at_home = clubs["was_home"]
    clubs["goals"] = clubs["home_score"].where(at_home, clubs["away_score"])
    clubs["goals_conceded"] = clubs["away_score"].where(at_home, clubs["home_score"])
    won = clubs["goals"] > clubs["goals_conceded"]
    drew = clubs["goals"] == clubs["goals_conceded"]
    clubs["league_points"] = won * 3 + drew * 1
    faced = clubs[[*FIXTURE, "was_home", "xg"]].assign(was_home=~at_home)
    faced = faced.rename(columns={"xg": "xg_conceded"})
    return clubs.merge(faced, on=[*FIXTURE, "was_home"])


def strength_before(clubs: pd.DataFrame) -> pd.DataFrame:
    """Both clubs' Elo ratings before each fixture's gameweek."""
    home, away = clubs[clubs["was_home"]], clubs[~clubs["was_home"]]
    fixtures = home.merge(away, on=FIXTURE, suffixes=("_home", "_away"))
    ratings: dict[str, float] = {}
    rows = []
    for _, week in fixtures.groupby(["season", "gameweek"]):
        before = dict(ratings)
        for fixture in week.sort_values("kickoff_time_home").itertuples():
            names = fixture.club_home, fixture.club_away
            known = [before.get(name, START) for name in names]
            rows.append([fixture.season, fixture.gameweek, fixture.fixture, *known])

            rating_home, rating_away = (ratings.get(name, START) for name in names)
            gap = rating_away - rating_home - HOME_ADVANTAGE
            expected = 1 / (1 + 10 ** (gap / 400))
            margin = fixture.goals_home - fixture.goals_away
            result = 0.5 + 0.5 * np.sign(margin)
            change = STEP * max(1, abs(margin)) ** 0.5 * (result - expected)
            ratings[names[0]] = rating_home + change
            ratings[names[1]] = rating_away - change
    return pd.DataFrame(rows, columns=[*FIXTURE, "strength_home", "strength_away"])


def club_features(history: pd.DataFrame) -> pd.DataFrame:
    """One row per club per fixture with what is known before its gameweek."""
    clubs = club_results(history)
    clubs = clubs.merge(strength_before(clubs), on=FIXTURE)
    at_home = clubs["was_home"]
    clubs["strength"] = clubs["strength_home"].where(at_home, clubs["strength_away"])
    clubs["opponent_strength"] = clubs["strength_away"].where(
        at_home, clubs["strength_home"]
    )

    for column in ["xg", "goals", "xg_conceded", "goals_conceded"]:
        clubs[f"{column}_recent"] = recent_average(
            clubs, column, RECENT_HALF_LIFE, who="club"
        )
    other_side = clubs[
        [*FIXTURE, "was_home", "club", "xg_recent", "goals_recent"]
    ].rename(
        columns={
            "club": "opponent",
            "xg_recent": "opponent_xg_recent",
            "goals_recent": "opponent_goals_recent",
        }
    )
    other_side["was_home"] = ~other_side["was_home"]
    clubs = clubs.merge(other_side, on=[*FIXTURE, "was_home"])

    difficulty = history[[*FIXTURE, "was_home", "fpl_difficulty"]].drop_duplicates()
    return clubs.merge(difficulty, on=[*FIXTURE, "was_home"])


def columns_of(groups: dict[str, list[str]]) -> list[str]:
    return [column for columns in groups.values() for column in columns]


def linear_model() -> Pipeline:
    return make_pipeline(
        StandardScaler(), PoissonRegressor(alpha=PENALTY, max_iter=300)
    )


def predict_conceded(
    clubs: pd.DataFrame,
    rows: pd.DataFrame,
    groups: dict[str, list[str]] = CONCEDED_GROUPS,
) -> pd.Series:
    """The goals each club in `rows` is expected to concede, one gameweek at a time.

    Each gameweek is predicted by a model trained on the fixtures of `clubs` that kicked
    off before it. A gameweek with no earlier fixtures has no forecast.
    """
    columns = columns_of(groups)
    forecast = pd.Series(np.nan, index=rows.index)
    for _, week in rows.groupby(["season", "gameweek"]):
        known = clubs[clubs["kickoff_time"] < week["kickoff_time"].min()]
        if known.empty:
            continue
        typical = known[columns].astype(float).mean().fillna(0)
        model = linear_model()
        model.fit(known[columns].astype(float).fillna(typical), known["goals_conceded"])
        expected = model.predict(week[columns].astype(float).fillna(typical))
        forecast[week.index] = expected
    return forecast
