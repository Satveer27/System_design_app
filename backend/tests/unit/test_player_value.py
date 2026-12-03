from decimal import Decimal

from app.services.player_value import (
    Candidate,
    Score,
    overrated_in_price_band,
    overrated_vs_position,
    underrated_in_price_band,
    underrated_vs_position,
)


def candidates(*rows: tuple[int, str, int]) -> list[Candidate]:
    return [Candidate(id_, Decimal(price), points) for id_, price, points in rows]


FIVE_AT_SIX = [
    (1, "6.8", 10),
    (2, "6.2", 10),
    (3, "6.4", 10),
    (4, "6.6", 4),
    (5, "6.0", 16),
]
CHEAP = [(11, "5.0", 2), (12, "5.1", 2), (13, "5.2", 2), (14, "5.3", 2), (15, "5.4", 2)]
PRICEY = [
    (21, "9.0", 10),
    (22, "9.1", 10),
    (23, "9.2", 10),
    (24, "9.3", 10),
    (25, "9.4", 10),
]


def ids(scores: list[Score]) -> list[int]:
    return [score.player_id for score in scores]


def test_no_candidates_give_empty_lists() -> None:
    for rank in (
        underrated_in_price_band,
        overrated_in_price_band,
        underrated_vs_position,
        overrated_vs_position,
    ):
        assert rank([]) == []


def test_a_player_is_compared_with_the_median_of_his_price_band() -> None:
    pool = candidates(*CHEAP, *FIVE_AT_SIX, *PRICEY)

    [overrated] = overrated_in_price_band(pool)
    [underrated] = underrated_in_price_band(pool)

    assert (overrated.player_id, overrated.compared_with, overrated.difference) == (
        4,
        10,
        -6,
    )
    assert underrated.player_id == 5
    assert underrated.difference == 6


def test_underrated_in_a_band_must_be_below_the_median_price() -> None:
    pool = candidates(*CHEAP, *FIVE_AT_SIX, *PRICEY)

    assert ids(underrated_in_price_band(pool)) == [5]
    assert ids(overrated_in_price_band(pool)) == [4]


def test_bands_with_fewer_than_five_players_are_skipped() -> None:
    pool = candidates(*FIVE_AT_SIX[:4], *CHEAP, *PRICEY)

    assert overrated_in_price_band(pool) == []
    assert underrated_in_price_band(pool) == []


def test_band_lists_hold_at_most_five_players() -> None:
    low = [(30 + i, f"5.{i}", 20 - i) for i in range(10)]
    high = [(50 + i, f"9.{i}", i) for i in range(10)]

    pool = candidates(*low, *high)

    assert len(underrated_in_price_band(pool)) == 5
    assert len(overrated_in_price_band(pool)) == 5


def test_position_average_splits_players_above_and_below() -> None:
    pool = candidates(*CHEAP, *PRICEY)

    assert ids(underrated_vs_position(pool)) == [21, 22, 23, 24, 25]
    assert ids(overrated_vs_position(pool)) == [15, 14, 13, 12, 11]
    assert underrated_vs_position(pool)[0].compared_with == 6


def test_underrated_vs_position_prefers_the_cheaper_of_equal_gaps() -> None:
    pool = candidates((1, "10.0", 12), (2, "5.0", 12), (3, "7.0", 0), (4, "7.0", 0))

    assert ids(underrated_vs_position(pool)) == [2, 1]


def test_overrated_vs_position_prefers_the_pricier_of_equal_gaps() -> None:
    pool = candidates((1, "10.0", 0), (2, "5.0", 0), (3, "7.0", 12), (4, "7.0", 12))

    assert ids(overrated_vs_position(pool)) == [1, 2]


def test_players_exactly_at_the_average_are_in_neither_list() -> None:
    pool = candidates((1, "5.0", 6), (2, "6.0", 6))

    assert underrated_vs_position(pool) == []
    assert overrated_vs_position(pool) == []


def test_ties_go_to_the_lower_player_id() -> None:
    pool = candidates((9, "5.0", 12), (3, "5.0", 12), (4, "5.0", 0), (5, "5.0", 0))

    assert ids(underrated_vs_position(pool)) == [3, 9]


def test_band_lists_break_ties_by_the_lower_player_id() -> None:
    high = [(9, "5.0", 12), (3, "5.1", 12), (4, "5.2", 0), (5, "5.3", 0), (6, "5.4", 6)]
    pricey = [(70 + i, "9.0", 6) for i in range(5)]
    pool = candidates(*high, *pricey)

    assert ids(underrated_in_price_band(pool)) == [3, 9]
    assert ids(overrated_in_price_band(pool)) == []
