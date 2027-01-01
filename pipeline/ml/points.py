import numpy as np
import pandas as pd
from app.fpl.bootstrap import Position
from app.rules.points import (
    ASSIST_POINTS,
    CLEAN_SHEET_POINTS,
    DEFENSIVE_CONTRIBUTION_POINTS,
    GOAL_POINTS,
    GOALS_CONCEDED_PER_POINT,
    SAVES_PER_POINT,
    FixtureStats,
    points_by_part,
)
from scipy.stats import poisson

POSITIONS = {
    "GK": Position.GOALKEEPER,
    "DEF": Position.DEFENDER,
    "MID": Position.MIDFIELDER,
    "FWD": Position.FORWARD,
}
STAT_FIELDS = list(FixtureStats.__dataclass_fields__)


def history_points(history: pd.DataFrame) -> pd.DataFrame:
    """The points each part of every row's fixture earned under FPL's rules."""
    stats = history[STAT_FIELDS].fillna(0).astype(int)
    parts = [
        points_by_part(POSITIONS[position], FixtureStats(**row))
        for position, row in zip(
            history["position"], stats.to_dict("records"), strict=True
        )
    ]
    return pd.DataFrame(parts, index=history.index)


def expected_sets(average: pd.Series, size: int) -> np.ndarray:
    """The expected number of complete sets in a count with the given average."""
    chances = [poisson.sf(size * sets - 1, average) for sets in range(1, 11)]
    return np.sum(chances, axis=0)


def expected_points_by_part(rows: pd.DataFrame) -> pd.DataFrame:
    """The points each part of every row's fixture is expected to earn.

    `rows` holds the position, the stat forecasts and the club model's forecasts.
    """
    position = rows["position"].map(POSITIONS)
    sixty = rows["sixty_minutes"].clip(upper=1)
    loses_points_for_goals = rows["position"].isin(["GK", "DEF"])
    goal_points = position.map(GOAL_POINTS).astype(int)
    clean_sheet_points = position.map(CLEAN_SHEET_POINTS).astype(int)
    conceded_sets = expected_sets(rows["expected_conceded"], GOALS_CONCEDED_PER_POINT)
    return pd.DataFrame(
        {
            "playing": rows["expected_to_play"] + sixty,
            "goals": rows["goals_scored"] * goal_points,
            "assists": rows["assists"] * ASSIST_POINTS,
            "clean_sheet": rows["clean_sheet_chance"] * sixty * clean_sheet_points,
            "saves": expected_sets(rows["saves"], SAVES_PER_POINT),
            "goals_conceded": -conceded_sets * sixty * loses_points_for_goals,
            "bonus": rows["bonus"],
            "defensive_contribution": (
                rows["defensive_points_won"] * DEFENSIVE_CONTRIBUTION_POINTS
            ),
            "cards": -rows["cards"],
        }
    )
