import pandas as pd


def average_before(
    stats: pd.DataFrame, column: str, fixtures: int, who: str = "code"
) -> pd.Series:
    """A player's or club's average of a column over fixtures before the gameweek."""
    in_order = stats.sort_values("kickoff_time")
    average = in_order.groupby(who)[column].transform(
        lambda values: values.shift().rolling(fixtures, min_periods=1).mean()
    )
    return first_of_gameweek(average, in_order, who)


def recent_average(
    rows: pd.DataFrame, column: str, half_life: int, who: str = "code"
) -> pd.Series:
    """An average over earlier gameweeks in which recent fixtures count more."""
    in_order = rows.sort_values("kickoff_time")
    average = in_order.groupby(who)[column].transform(
        lambda values: (
            values.astype(float).shift().ewm(halflife=half_life, ignore_na=True).mean()
        )
    )
    return first_of_gameweek(average, in_order, who)


def first_of_gameweek(
    average: pd.Series, in_order: pd.DataFrame, who: str
) -> pd.Series:
    """Gives a double gameweek's fixtures the first one's value, even if missing."""
    same_gameweek = [in_order[who], in_order["season"], in_order["gameweek"]]
    return average.groupby(same_gameweek).transform(lambda values: values.iloc[0])
