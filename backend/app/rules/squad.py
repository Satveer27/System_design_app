from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from app.fpl.bootstrap import Position

SQUAD_SIZE = 15
STARTERS = 11
BUDGET = Decimal("100.0")
MAX_PER_CLUB = 3
SQUAD_POSITIONS = {
    Position.GOALKEEPER: 2,
    Position.DEFENDER: 5,
    Position.MIDFIELDER: 5,
    Position.FORWARD: 3,
}
MIN_STARTERS = {
    Position.GOALKEEPER: 1,
    Position.DEFENDER: 3,
    Position.MIDFIELDER: 2,
    Position.FORWARD: 1,
}
MAX_STARTERS = {
    Position.GOALKEEPER: 1,
    Position.DEFENDER: 5,
    Position.MIDFIELDER: 5,
    Position.FORWARD: 3,
}


class Slot(StrEnum):
    PITCH = "pitch"
    BENCH = "bench"


@dataclass(frozen=True)
class SquadPlayer:
    player_id: int
    position: Position
    club_id: int
    price: Decimal
    slot: Slot
    bench_order: int | None


@dataclass(frozen=True)
class Problem:
    code: str
    message: str


@dataclass(frozen=True)
class SquadCheck:
    budget_remaining: Decimal
    problems: list[Problem]


def check_squad(
    players: list[SquadPlayer],
    captain_id: int | None,
    vice_captain_id: int | None,
    budget: Decimal = BUDGET,
) -> SquadCheck:
    """Lists every FPL squad rule the players, captain and vice-captain break."""
    problems = [
        *size_problems(players),
        *budget_problems(players, budget),
        *club_problems(players),
        *formation_problems(players),
        *captain_problems(players, captain_id, vice_captain_id),
    ]
    budget_remaining = budget - sum((p.price for p in players), Decimal(0))
    return SquadCheck(budget_remaining, problems)


def size_problems(players: list[SquadPlayer]) -> list[Problem]:
    problems = []
    if len(players) != SQUAD_SIZE:
        problems.append(
            Problem("wrong_squad_size", f"The squad needs {SQUAD_SIZE} players")
        )
    counts = Counter(p.position for p in players)
    for position, wanted in SQUAD_POSITIONS.items():
        if counts[position] != wanted:
            problems.append(
                Problem(
                    "wrong_position_count",
                    f"The squad needs {wanted} {position.name.lower()}s",
                )
            )
    return problems


def budget_problems(players: list[SquadPlayer], budget: Decimal) -> list[Problem]:
    if sum((p.price for p in players), Decimal(0)) > budget:
        return [Problem("over_budget", f"The squad costs more than £{budget}m")]
    return []


def club_problems(players: list[SquadPlayer]) -> list[Problem]:
    counts = Counter(p.club_id for p in players)
    if any(count > MAX_PER_CLUB for count in counts.values()):
        return [
            Problem(
                "too_many_from_club",
                f"At most {MAX_PER_CLUB} players can come from one club",
            )
        ]
    return []


def formation_problems(players: list[SquadPlayer]) -> list[Problem]:
    counts = Counter(p.position for p in players if p.slot is Slot.PITCH)
    valid = sum(counts.values()) == STARTERS and all(
        MIN_STARTERS[position] <= counts[position] <= MAX_STARTERS[position]
        for position in MIN_STARTERS
    )
    if valid:
        return []
    return [
        Problem(
            "invalid_formation",
            "The starting 11 needs 1 goalkeeper, at least 3 defenders,"
            " 2 midfielders and 1 forward",
        )
    ]


def captain_problems(
    players: list[SquadPlayer], captain_id: int | None, vice_captain_id: int | None
) -> list[Problem]:
    starters = {p.player_id for p in players if p.slot is Slot.PITCH}
    problems = [
        *role_problems("captain", captain_id, starters),
        *role_problems("vice_captain", vice_captain_id, starters),
    ]
    if captain_id is not None and captain_id == vice_captain_id:
        problems.append(
            Problem(
                "captain_is_vice_captain",
                "The captain and vice-captain must be different players",
            )
        )
    return problems


def role_problems(
    role: str, player_id: int | None, starters: set[int]
) -> list[Problem]:
    label = role.replace("_", "-")
    if player_id is None:
        return [Problem(f"{role}_missing", f"Pick a {label}")]
    if player_id not in starters:
        return [Problem(f"{role}_not_a_starter", f"The {label} must be a starter")]
    return []
