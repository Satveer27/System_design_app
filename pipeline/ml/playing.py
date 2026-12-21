import pandas as pd

from ml.averages import average_before


def expected_to_play(history: pd.DataFrame) -> pd.Series:
    """Whether each player played his last fixture and FPL has not ruled him out."""
    minutes_last_fixture = average_before(history, "minutes", 1)
    return (minutes_last_fixture > 0) & ~history["ruled_out"]
