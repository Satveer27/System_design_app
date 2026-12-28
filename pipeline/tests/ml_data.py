from pathlib import Path

import pandas as pd

SAVED = Path(__file__).parent / "fixtures" / "ml"
DATASETS = SAVED / "datasets"


def full_history() -> pd.DataFrame:
    """Every real row from 2023-24 to gameweek 15 of 2026-27."""
    return pd.read_csv(SAVED / "history.csv.gz", parse_dates=["kickoff_time"])
