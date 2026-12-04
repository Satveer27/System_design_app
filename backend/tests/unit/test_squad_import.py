from decimal import Decimal
from pathlib import Path

import pytest

from app.fpl.entry import parse_history, parse_transfers
from app.services.squad_import import free_transfers_at, purchase_prices, squad_gameweek

ENTRY_DIR = Path(__file__).parents[1] / "fixtures" / "entry"
TRANSFERS = parse_transfers((ENTRY_DIR / "transfers_1.json").read_bytes())
HISTORY = parse_history((ENTRY_DIR / "history_1.json").read_bytes())
FREE_HIT_GAMEWEEK = 5
BOUGHT_ON_THE_FREE_HIT = 334


def test_a_player_bought_on_a_free_hit_has_no_price_paid() -> None:
    paid = purchase_prices(TRANSFERS, FREE_HIT_GAMEWEEK, {FREE_HIT_GAMEWEEK})

    assert BOUGHT_ON_THE_FREE_HIT not in paid
    assert paid == purchase_prices(TRANSFERS, FREE_HIT_GAMEWEEK - 1, set())


def test_the_price_paid_is_the_latest_one_up_to_the_deadline() -> None:
    bought_on_the_wildcard = 8

    assert purchase_prices(TRANSFERS, 13, {FREE_HIT_GAMEWEEK}) == {
        **purchase_prices(TRANSFERS, 11, {FREE_HIT_GAMEWEEK}),
        BOUGHT_ON_THE_FREE_HIT: Decimal("5.2"),
    }
    assert purchase_prices(TRANSFERS, 13, set())[bought_on_the_wildcard] == Decimal(
        "5.6"
    )
    assert purchase_prices(TRANSFERS, 2, set()) == {}


def test_a_player_bought_twice_has_the_later_purchase_price() -> None:
    assert purchase_prices(TRANSFERS, 13, set())[334] == Decimal("5.2")


@pytest.mark.parametrize(
    ("started", "deadline", "free_hits", "expected"),
    [
        (1, 13, {5}, 13),
        (1, 5, {5}, 4),
        (1, 6, {5, 6}, 4),
        (5, 5, {5}, 5),
        (3, 3, set(), 3),
    ],
)
def test_squad_gameweek_skips_free_hit_gameweeks(
    started: int, deadline: int, free_hits: set[int], expected: int
) -> None:
    assert squad_gameweek(started, deadline, free_hits) == expected


@pytest.mark.parametrize(
    ("deadline", "expected"), [(1, 1), (4, 3), (5, 3), (9, 1), (10, 1), (13, 2)]
)
def test_free_transfers_at_a_deadline_of_team_1(deadline: int, expected: int) -> None:
    assert free_transfers_at(HISTORY, deadline) == expected
