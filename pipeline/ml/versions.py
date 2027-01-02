"""The Model Versions, and the active one that the weekly job trains."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any

import pandas as pd

from ml import model


@dataclass(frozen=True)
class Version:
    name: str
    summary: str
    released_on: date
    recorded_rmse: float
    """The walk-forward RMSE in points over 2025-26, for players who played."""
    train: Callable[[pd.DataFrame], Any]
    """Fits the version on history rows."""
    predict: Callable[[Any, pd.DataFrame, pd.DataFrame, pd.DataFrame], pd.DataFrame]
    """Takes the fitted model, history, fixtures and availability, as `ml.model`."""


VERSIONS = {
    version.name: version
    for version in [
        Version(
            name="v1",
            summary=(
                "Eight Poisson regressions (goals, assists, saves, bonus, defensive "
                "contribution, cards, 60 minutes, and goals conceded per club), turned "
                "into points with FPL's scoring rules."
            ),
            released_on=date(2026, 12, 19),
            recorded_rmse=2.9957,
            train=model.train,
            predict=model.predict,
        ),
    ]
}
ACTIVE = "v1"
