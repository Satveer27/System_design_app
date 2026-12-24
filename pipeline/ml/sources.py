"""The public datasets, saved once to a folder and then read from disk."""

import json
from collections.abc import Callable
from pathlib import Path
from urllib.request import urlretrieve

import pandas as pd

SEASON_SOURCE = (
    "https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/master/data"
)
GAMEWEEK_SOURCE = (
    "https://raw.githubusercontent.com/olbauday/FPL-Elo-Insights/main/data/"
    "{years}/By%20Gameweek/GW{gameweek}/{name}.csv"
)
VERSIONS_SOURCE = (
    "https://api.github.com/repos/vaastav/Fantasy-Premier-League/commits"
    "?path=data/{season}/fixtures.csv&per_page=100"
)
VERSION_SOURCE = "https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League"

Fetch = Callable[[str, Path], object]


class Datasets:
    """Reads the files of the public datasets, fetching any that are not saved yet."""

    def __init__(self, folder: Path, fetch: Fetch = urlretrieve) -> None:
        self.folder = folder
        self.fetch = fetch

    def season_file(
        self, season: str, source_path: str, saved_name: str
    ) -> pd.DataFrame:
        """One of vaastav's files for a season."""
        url = f"{SEASON_SOURCE}/{season}/{source_path}"
        return pd.read_csv(self._saved(self.folder / saved_name, url))

    def gameweek_file(self, season: str, gameweek: int, name: str) -> pd.DataFrame:
        """One of the files FPL-Elo-Insights saved after a gameweek."""
        years = season.replace("-", "-20")
        url = GAMEWEEK_SOURCE.format(years=years, gameweek=gameweek, name=name)
        saved = self.folder / "gameweeks" / season / f"GW{gameweek}_{name}.csv"
        return pd.read_csv(self._saved(saved, url), low_memory=False)

    def difficulty_copies(self, season: str) -> pd.DataFrame:
        """Every saved copy of a season's fixtures, with the time it was saved."""
        folder = self.folder / "difficulty" / season
        versions = self._saved(
            folder / "versions.json", VERSIONS_SOURCE.format(season=season)
        )
        copies = []
        for version in json.loads(versions.read_text(encoding="utf-8")):
            url = f"{VERSION_SOURCE}/{version['sha']}/data/{season}/fixtures.csv"
            saved = self._saved(folder / f"{version['sha']}.csv", url)
            saved_at = pd.Timestamp(version["commit"]["committer"]["date"])
            copies.append(pd.read_csv(saved).assign(season=season, saved_at=saved_at))
        return pd.concat(copies)

    def _saved(self, saved: Path, url: str) -> Path:
        if not saved.exists():
            saved.parent.mkdir(parents=True, exist_ok=True)
            unfinished = saved.with_name(saved.name + ".part")
            self.fetch(url, unfinished)
            unfinished.replace(saved)
        return saved
