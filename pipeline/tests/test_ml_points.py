from ml_data import full_history

from ml.points import history_points


def test_the_calculator_gives_fpls_points_for_every_real_row() -> None:
    history = full_history()

    parts = history_points(history)

    wrong = history[parts.sum(axis=1) != history["total_points"]]
    assert len(history) == 96705
    assert wrong.empty
    assert set(history["season"]) == {"2023-24", "2024-25", "2025-26", "2026-27"}
