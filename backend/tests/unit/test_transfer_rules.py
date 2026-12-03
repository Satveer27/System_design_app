import pytest

from app.rules.transfers import count_transfers, transfer_cost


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
