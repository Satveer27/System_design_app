from dataclasses import dataclass

from app.fpl.bootstrap import Position

GOAL_POINTS = {
    Position.GOALKEEPER: 10,
    Position.DEFENDER: 6,
    Position.MIDFIELDER: 5,
    Position.FORWARD: 4,
}
CLEAN_SHEET_POINTS = {
    Position.GOALKEEPER: 4,
    Position.DEFENDER: 4,
    Position.MIDFIELDER: 1,
    Position.FORWARD: 0,
}
DEFENSIVE_CONTRIBUTIONS_NEEDED = {
    Position.DEFENDER: 10,
    Position.MIDFIELDER: 12,
    Position.FORWARD: 12,
}
LONG_APPEARANCE_MINUTES = 60
ASSIST_POINTS = 3
SAVES_PER_POINT = 3
GOALS_CONCEDED_PER_POINT = 2
DEFENSIVE_CONTRIBUTION_POINTS = 2
YELLOW_CARD_POINTS = -1
RED_CARD_POINTS = -3
OWN_GOAL_POINTS = -2
PENALTY_SAVED_POINTS = 5
PENALTY_MISSED_POINTS = -2


@dataclass(frozen=True)
class FixtureStats:
    """What one player did in one fixture."""

    minutes: int
    goals_scored: int = 0
    assists: int = 0
    clean_sheets: int = 0
    saves: int = 0
    goals_conceded: int = 0
    bonus: int = 0
    defensive_contribution: int = 0
    yellow_cards: int = 0
    red_cards: int = 0
    own_goals: int = 0
    penalties_saved: int = 0
    penalties_missed: int = 0


@dataclass(frozen=True)
class PointsByPart:
    """The points each part of a player's fixture earned."""

    playing: int
    goals: int
    assists: int
    clean_sheet: int
    saves: int
    goals_conceded: int
    bonus: int
    defensive_contribution: int
    cards: int
    own_goals: int
    penalties: int

    @property
    def total(self) -> int:
        return sum(vars(self).values())


def points_by_part(position: Position, stats: FixtureStats) -> PointsByPart:
    """The points each part of a player's fixture earns under FPL's rules."""
    loses_points_for_goals = position in (Position.GOALKEEPER, Position.DEFENDER)
    needed = DEFENSIVE_CONTRIBUTIONS_NEEDED.get(position)
    return PointsByPart(
        playing=(stats.minutes > 0) + (stats.minutes >= LONG_APPEARANCE_MINUTES),
        goals=stats.goals_scored * GOAL_POINTS[position],
        assists=stats.assists * ASSIST_POINTS,
        clean_sheet=stats.clean_sheets * CLEAN_SHEET_POINTS[position],
        saves=stats.saves // SAVES_PER_POINT,
        goals_conceded=(
            -(stats.goals_conceded // GOALS_CONCEDED_PER_POINT)
            if loses_points_for_goals
            else 0
        ),
        bonus=stats.bonus,
        defensive_contribution=(
            DEFENSIVE_CONTRIBUTION_POINTS
            if needed is not None and stats.defensive_contribution >= needed
            else 0
        ),
        cards=stats.yellow_cards * YELLOW_CARD_POINTS
        + stats.red_cards * RED_CARD_POINTS,
        own_goals=stats.own_goals * OWN_GOAL_POINTS,
        penalties=(
            stats.penalties_saved * PENALTY_SAVED_POINTS
            + stats.penalties_missed * PENALTY_MISSED_POINTS
        ),
    )
