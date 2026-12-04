from decimal import Decimal

from app.fpl.bootstrap import Position
from app.rules.squad import Slot, SquadPlayer, check_squad

GK, DEF, MID, FWD = (
    Position.GOALKEEPER,
    Position.DEFENDER,
    Position.MIDFIELDER,
    Position.FORWARD,
)
PRICE = Decimal("5.0")


def valid_squad() -> list[SquadPlayer]:
    """A legal squad; ids 1-11 start and 12-15 are on the bench."""
    positions = [GK] + [DEF] * 4 + [MID] * 4 + [FWD] * 2
    bench_positions = [GK, DEF, MID, FWD]
    players = [
        SquadPlayer(i + 1, position, i % 5, PRICE, Slot.PITCH, None)
        for i, position in enumerate(positions)
    ]
    players += [
        SquadPlayer(12 + i, position, i + 1, PRICE, Slot.BENCH, i + 1)
        for i, position in enumerate(bench_positions)
    ]
    return players


def codes(
    players: list[SquadPlayer], captain: int | None = 10, vice: int | None = 9
) -> list[str]:
    return [problem.code for problem in check_squad(players, captain, vice).problems]


def test_a_valid_squad_has_no_problems() -> None:
    result = check_squad(valid_squad(), 10, 9)

    assert result.problems == []
    assert result.budget_remaining == Decimal("25.0")


def test_fewer_than_fifteen_players() -> None:
    assert "wrong_squad_size" in codes(valid_squad()[:14])


def test_wrong_number_in_a_position() -> None:
    squad = valid_squad()
    squad[11] = SquadPlayer(12, DEF, 1, PRICE, Slot.BENCH, 1)

    assert codes(squad) == ["wrong_position_count", "wrong_position_count"]


def test_over_budget() -> None:
    squad = valid_squad()
    squad[0] = SquadPlayer(1, GK, 0, Decimal("30.1"), Slot.PITCH, None)

    result = check_squad(squad, 10, 9)

    assert [p.code for p in result.problems] == ["over_budget"]
    assert result.budget_remaining == Decimal("-0.1")


def test_a_larger_budget_allows_a_dearer_squad() -> None:
    squad = valid_squad()
    squad[0] = SquadPlayer(1, GK, 0, Decimal("30.1"), Slot.PITCH, None)

    result = check_squad(squad, 10, 9, budget=Decimal("101.0"))

    assert result.problems == []
    assert result.budget_remaining == Decimal("0.9")


def test_exactly_the_budget_is_allowed() -> None:
    squad = valid_squad()
    squad[0] = SquadPlayer(1, GK, 0, Decimal("30.0"), Slot.PITCH, None)

    assert codes(squad) == []


def test_four_players_from_one_club() -> None:
    squad = valid_squad()
    squad = [
        SquadPlayer(p.player_id, p.position, 7, p.price, p.slot, p.bench_order)
        if p.player_id in (1, 2, 3, 12)
        else p
        for p in squad
    ]

    assert "too_many_from_club" in codes(squad)


def test_three_players_from_one_club_is_allowed() -> None:
    squad = valid_squad()
    squad = [
        SquadPlayer(p.player_id, p.position, 7, p.price, p.slot, p.bench_order)
        if p.player_id in (1, 2, 3)
        else p
        for p in squad
    ]

    assert codes(squad) == []


def test_starters_must_be_eleven() -> None:
    squad = valid_squad()
    squad[10] = SquadPlayer(11, FWD, 0, PRICE, Slot.BENCH, 5)

    assert "invalid_formation" in codes(squad)


def test_two_starting_goalkeepers_is_not_a_formation() -> None:
    squad = valid_squad()
    squad[1] = SquadPlayer(2, GK, 1, PRICE, Slot.PITCH, None)

    assert "invalid_formation" in codes(squad)


def test_no_starting_goalkeeper_is_not_a_formation() -> None:
    squad = valid_squad()
    squad[0] = SquadPlayer(1, GK, 0, PRICE, Slot.BENCH, 5)
    squad[14] = SquadPlayer(15, FWD, 4, PRICE, Slot.PITCH, None)

    assert "invalid_formation" in codes(squad)


def test_two_defenders_is_not_a_formation() -> None:
    squad = valid_squad()
    squad[1] = SquadPlayer(2, DEF, 1, PRICE, Slot.BENCH, 5)
    squad[2] = SquadPlayer(3, DEF, 2, PRICE, Slot.BENCH, 6)
    squad[13] = SquadPlayer(14, FWD, 1, PRICE, Slot.PITCH, None)
    squad[14] = SquadPlayer(15, FWD, 2, PRICE, Slot.PITCH, None)

    assert "invalid_formation" in codes(squad)


def test_captain_missing() -> None:
    assert codes(valid_squad(), captain=None) == ["captain_missing"]


def test_vice_captain_missing() -> None:
    assert codes(valid_squad(), vice=None) == ["vice_captain_missing"]


def test_captain_on_the_bench() -> None:
    assert codes(valid_squad(), captain=13) == ["captain_not_a_starter"]


def test_vice_captain_not_in_the_squad() -> None:
    assert codes(valid_squad(), vice=999) == ["vice_captain_not_a_starter"]


def test_captain_and_vice_captain_must_differ() -> None:
    assert codes(valid_squad(), captain=10, vice=10) == ["captain_is_vice_captain"]


def test_every_problem_has_a_message() -> None:
    result = check_squad([], None, None)

    assert result.problems
    assert all(problem.message for problem in result.problems)
