import pandas as pd

from ml.averages import average_before, recent_average


def double_first_gameweek() -> pd.DataFrame:
    """A club's two fixtures of its first gameweek, then one more gameweek."""
    return pd.DataFrame(
        {
            "club": ["Arsenal"] * 3,
            "season": ["2026-27"] * 3,
            "gameweek": [1, 1, 2],
            "kickoff_time": pd.date_range("2026-08-21", periods=3, freq="3D"),
            "goals": [4, 1, 2],
        }
    )


def test_average_before_gives_a_double_first_gameweek_nothing_known() -> None:
    average = average_before(double_first_gameweek(), "goals", 5, who="club")

    assert average.isna().tolist() == [True, True, False]
    assert average.iloc[2] == 2.5


def test_recent_average_gives_a_double_first_gameweek_nothing_known() -> None:
    average = recent_average(double_first_gameweek(), "goals", 12, who="club")

    assert average.isna().tolist() == [True, True, False]
