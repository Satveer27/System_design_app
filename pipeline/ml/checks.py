"""The checks a gameweek's predictions must pass before they are used."""

import pandas as pd

from ml.model import COUNT_NAMES

MOST_POINTS = 25


def check_predictions(predictions: pd.DataFrame) -> None:
    """Raises ValueError if the predictions are missing or impossible."""
    if predictions.isna().any().any():
        raise ValueError("Predictions have a missing value")
    if (predictions[list(COUNT_NAMES.values())] < 0).any().any():
        raise ValueError("Predictions have a negative count")
    if not predictions["clean_sheet_chance"].between(0, 1).all():
        raise ValueError("Predictions have a chance outside 0 to 1")
    if not (predictions["expected_points"] > 0).any():
        raise ValueError("Predictions have no player above 0 points")
    if (predictions["expected_points"] > MOST_POINTS).any():
        raise ValueError(f"Predictions have a player above {MOST_POINTS} points")
