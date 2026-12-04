from collections.abc import Callable
from pathlib import Path

import pytest

from app.fpl.entry import parse_entry, parse_history, parse_transfers
from app.fpl.errors import FplShapeError

ENTRY_DIR = Path(__file__).parents[1] / "fixtures" / "entry"


def test_entry_has_the_first_and_the_latest_gameweek() -> None:
    entry = parse_entry((ENTRY_DIR / "entry_1.json").read_bytes())

    assert (entry.started_event, entry.current_event) == (1, 13)


def test_history_has_each_gameweeks_transfers_and_the_chips_played() -> None:
    history = parse_history((ENTRY_DIR / "history_1.json").read_bytes())

    made = {week.event: week.event_transfers for week in history.current}
    assert len(made) == 13
    assert (made[8], made[9], made[13]) == (2, 3, 0)
    assert [(chip.name, chip.event) for chip in history.chips] == [
        ("bboost", 2),
        ("wildcard", 3),
        ("freehit", 5),
    ]


def test_transfers_have_the_player_bought_and_the_price_paid() -> None:
    transfers = parse_transfers((ENTRY_DIR / "transfers_1.json").read_bytes())

    latest = max(transfers, key=lambda transfer: transfer.time)
    assert len(transfers) == 51
    assert (latest.event, latest.element_in, latest.element_in_cost) == (12, 334, 52)


@pytest.mark.parametrize(
    ("parse", "body"),
    [
        (parse_history, b'{"current": [{"event": 1}], "chips": []}'),
        (parse_history, b'{"current": []}'),
        (parse_transfers, b'[{"element_in": 1, "event": 2}]'),
        (parse_transfers, b'{"detail": "Not found."}'),
        (parse_entry, b'{"current_event": 3}'),
    ],
)
def test_a_response_with_the_wrong_shape_is_refused(
    parse: Callable[[bytes], object], body: bytes
) -> None:
    with pytest.raises(FplShapeError):
        parse(body)
