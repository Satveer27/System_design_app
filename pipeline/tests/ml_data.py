from email.message import Message
from pathlib import Path
from urllib.error import HTTPError

import pandas as pd

SAVED = Path(__file__).parent / "fixtures" / "ml"
DATASETS = SAVED / "datasets"


def no_download(url: str, saved: Path) -> None:
    raise AssertionError(f"Tried to download {url}")


def not_published(url: str, saved: Path) -> None:
    raise HTTPError(url, 404, "Not Found", Message(), None)


def full_history() -> pd.DataFrame:
    """Every real row from 2023-24 to gameweek 15 of 2026-27."""
    return pd.read_csv(SAVED / "history.csv.gz", parse_dates=["kickoff_time"])
