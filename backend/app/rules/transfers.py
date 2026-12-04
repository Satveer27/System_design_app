from decimal import ROUND_DOWN, Decimal
from enum import StrEnum

TRANSFER_COST_POINTS = 4
MAX_FREE_TRANSFERS = 5
TENTH = Decimal("0.1")


class Chip(StrEnum):
    """The chips that make every transfer of a gameweek free."""

    WILDCARD = "wildcard"
    FREE_HIT = "free_hit"


def count_transfers(squad_ids: set[int], plan_ids: set[int]) -> int:
    """Players in the Plan who are not in the squad."""
    return len(plan_ids - squad_ids)


def transfer_cost(count: int, free: int) -> int:
    """Points lost: 4 for each transfer beyond the free ones."""
    return max(0, count - free) * TRANSFER_COST_POINTS


def selling_price(purchase_price: Decimal | None, price: Decimal) -> Decimal:
    """The purchase price plus half of any rise, rounded down to £0.1m.

    The price itself when it has not risen or the purchase price is unknown.
    """
    if purchase_price is None or price <= purchase_price:
        return price
    half_rise = ((price - purchase_price) / 2).quantize(TENTH, rounding=ROUND_DOWN)
    return purchase_price + half_rise


def free_transfers_after(
    made_by_gameweek: dict[int, int], chip_gameweeks: set[int]
) -> int:
    """Free transfers for the gameweek after the last one given.

    `made_by_gameweek` holds the transfers made in each gameweek of the team, oldest
    first. A gameweek in `chip_gameweeks` leaves the number unchanged.
    """
    free = 1
    for gameweek, made in list(made_by_gameweek.items())[1:]:
        if gameweek not in chip_gameweeks:
            free = min(MAX_FREE_TRANSFERS, max(0, free - made) + 1)
    return free
