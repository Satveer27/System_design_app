"""The Team of the Week and the Best Squad, chosen exactly from predicted points.

`players` has one row per player: code, position (GK, DEF, MID or FWD), club, price in
millions and expected_points. Both functions return the chosen rows with `starts` and
`is_captain` added, and raise ValueError when no valid team exists.
"""

import numpy as np
import pandas as pd
from app.rules.squad import (
    BUDGET,
    MAX_PER_CLUB,
    MAX_STARTERS,
    MIN_STARTERS,
    SQUAD_POSITIONS,
    STARTERS,
)
from scipy.optimize import Bounds, LinearConstraint, milp

from ml.points import POSITIONS

BENCH_WEIGHT = 0.1

# A weighted sum of the yes-or-no choices, and the least and most it may be.
Rule = tuple[np.ndarray, float, float]


def team_of_the_week(players: pd.DataFrame) -> pd.DataFrame:
    """The 11 players with the most expected points in a valid formation.

    Price and clubs are ignored.
    """
    points = players["expected_points"].to_numpy()
    chosen = solve(points, formation_rules(players), "Team of the Week")
    return players[chosen].assign(starts=True, is_captain=False)


def best_squad(players: pd.DataFrame) -> pd.DataFrame:
    """The squad FPL's rules allow with the most expected points.

    The captain's points count twice and the bench counts for `BENCH_WEIGHT` of its
    points.
    """
    points = players["expected_points"].to_numpy()
    # One choice per player for each of: in the squad, starts, is captain.
    value = np.concatenate([points * BENCH_WEIGHT, points * (1 - BENCH_WEIGHT), points])
    chosen = solve(value, best_squad_rules(players), "Best Squad")
    squad, starts, captain = np.split(chosen, 3)
    return players.assign(starts=starts, is_captain=captain)[squad]


def formation_rules(players: pd.DataFrame) -> list[Rule]:
    """11 players in a valid formation."""
    rules: list[Rule] = [(np.ones(len(players)), STARTERS, STARTERS)]
    for short, position in POSITIONS.items():
        in_position = (players["position"] == short).to_numpy()
        rules.append((in_position, MIN_STARTERS[position], MAX_STARTERS[position]))
    return rules


def best_squad_rules(players: pd.DataFrame) -> list[Rule]:
    nobody = np.zeros(len(players))

    def rule(
        lowest: float,
        highest: float,
        squad: np.ndarray = nobody,
        starts: np.ndarray = nobody,
        captain: np.ndarray = nobody,
    ) -> Rule:
        return np.concatenate([squad, starts, captain]), lowest, highest

    price = players["price"].to_numpy()
    rules = [
        rule(0, float(BUDGET), squad=price),
        rule(1, 1, captain=np.ones(len(players))),
    ]
    for short, position in POSITIONS.items():
        in_position = (players["position"] == short).to_numpy()
        size = SQUAD_POSITIONS[position]
        rules.append(rule(size, size, squad=in_position))
    for club in players["club"].unique():
        in_club = (players["club"] == club).to_numpy()
        rules.append(rule(0, MAX_PER_CLUB, squad=in_club))
    for starters, fewest, most in formation_rules(players):
        rules.append(rule(fewest, most, starts=starters))
    for player in np.eye(len(players)):
        # A starter is in the squad, and the captain starts.
        rules.append(rule(0, 1, squad=player, starts=-player))
        rules.append(rule(0, 1, starts=player, captain=-player))
    return rules


def solve(value: np.ndarray, rules: list[Rule], team: str) -> np.ndarray:
    """The yes-or-no choices with the highest total value that keep every rule."""
    if value.size:
        rows, lowest, highest = zip(*rules, strict=True)
        solution = milp(
            -value,
            constraints=LinearConstraint(np.vstack(rows), lowest, highest),
            integrality=np.ones(value.size),
            bounds=Bounds(0, 1),
            options={"mip_rel_gap": 0},
        )
        if solution.success:
            chosen: np.ndarray = solution.x.round().astype(bool)
            return chosen
    raise ValueError(f"No valid {team} can be picked from these players")
