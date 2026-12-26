from pathlib import Path

import pandas as pd

SAVED = Path(__file__).parent / "fixtures" / "ml"
DATASETS = SAVED / "datasets"


def history_extract() -> pd.DataFrame:
    """Real rows of 2023-24 to 2026-27 without the players who had no expected goals.

    Every fixture keeps one row per club, so each club's expected goals and result are
    those of the full history.
    """
    return pd.read_csv(SAVED / "history_extract.csv.gz", parse_dates=["kickoff_time"])
