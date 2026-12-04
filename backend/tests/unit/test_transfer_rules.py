from decimal import Decimal

import pytest

from app.rules.transfers import (
    count_transfers,
    free_transfers_after,
    selling_price,
    transfer_cost,
)


@pytest.mark.parametrize(
    ("squad", "plan", "expected"),
    [
        ({1, 2, 3}, {1, 2, 3}, 0),
        ({1, 2, 3}, {1, 2, 9}, 1),
        ({1, 2, 3}, {7, 8, 9}, 3),
        ({1, 2, 3}, set(), 0),
        (set(), {1, 2}, 2),
    ],
)
def test_count_transfers(squad: set[int], plan: set[int], expected: int) -> None:
    assert count_transfers(squad, plan) == expected


@pytest.mark.parametrize(
    ("count", "free", "cost"),
    [(0, 1, 0), (1, 1, 0), (2, 1, 4), (3, 1, 8), (1, 5, 0), (6, 5, 4), (2, 0, 8)],
)
def test_transfer_cost(count: int, free: int, cost: int) -> None:
    assert transfer_cost(count, free) == cost


@pytest.mark.parametrize(
    ("purchase", "price", "expected"),
    [
        ("6.0", "6.0", "6.0"),
        ("6.0", "6.1", "6.0"),
        ("6.0", "6.2", "6.1"),
        ("6.0", "6.3", "6.1"),
        ("5.5", "6.4", "5.9"),
        ("6.0", "5.7", "5.7"),
        (None, "6.4", "6.4"),
    ],
)
def test_selling_price_keeps_half_of_a_rise_rounded_down(
    purchase: str | None, price: str, expected: str
) -> None:
    bought_for = None if purchase is None else Decimal(purchase)

    assert selling_price(bought_for, Decimal(price)) == Decimal(expected)


@pytest.mark.parametrize(
    ("made_by_gameweek", "chip_gameweeks", "expected"),
    [
        ({1: 0}, set(), 1),
        ({1: 0, 2: 0}, set(), 2),
        ({1: 0, 2: 1}, set(), 1),
        ({1: 0, 2: 3}, set(), 1),
        ({1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0, 7: 0}, set(), 5),
        ({1: 0, 2: 0, 3: 0, 4: 2}, set(), 2),
        ({1: 0, 2: 0, 3: 0}, {3}, 2),
        ({1: 0, 2: 0, 3: 0, 4: 0}, {3}, 3),
        ({4: 0}, set(), 1),
        ({4: 0, 5: 0}, set(), 2),
        ({}, set(), 1),
    ],
)
def test_free_transfers_after(
    made_by_gameweek: dict[int, int], chip_gameweeks: set[int], expected: int
) -> None:
    assert free_transfers_after(made_by_gameweek, chip_gameweeks) == expected
