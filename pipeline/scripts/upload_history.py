"""Builds the training history from the public datasets and uploads it to S3."""

import argparse
from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from app.config import S3Settings

from ml.history import finished_gameweeks, load_history
from ml.history_store import HistoryStore, history_key
from ml.sources import Datasets

PAST_SEASONS = ["2023-24", "2024-25", "2025-26"]
CURRENT_SEASON = "2026-27"
SEASONS_WITH_INJURY_NEWS = {"2025-26": 38}


def build_history(datasets: Datasets) -> pd.DataFrame:
    """The past seasons and every finished gameweek of the current one."""
    gameweeks = finished_gameweeks(datasets, CURRENT_SEASON)
    return load_history(
        datasets,
        PAST_SEASONS,
        CURRENT_SEASON,
        gameweeks,
        {**SEASONS_WITH_INJURY_NEWS, CURRENT_SEASON: gameweeks},
    )


def history_files(
    history: pd.DataFrame,
) -> Iterator[tuple[str, int | None, pd.DataFrame]]:
    """The season, gameweek and rows of each file. A past season has no gameweek."""
    for season, rows in history.groupby("season"):
        if season != CURRENT_SEASON:
            yield season, None, rows
            continue
        for gameweek, gameweek_rows in rows.groupby("gameweek"):
            yield season, int(gameweek), gameweek_rows


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run", action="store_true", help="list the files without uploading"
    )
    dry_run = parser.parse_args(arguments).dry_run
    store = None if dry_run else HistoryStore(S3Settings())

    with TemporaryDirectory() as folder:
        history = build_history(Datasets(Path(folder)))

    for season, gameweek, rows in history_files(history):
        if store is not None:
            if gameweek is None:
                store.write_season(season, rows)
            else:
                store.write_gameweek(season, gameweek, rows)
        print(history_key(season, gameweek))


if __name__ == "__main__":
    main()
