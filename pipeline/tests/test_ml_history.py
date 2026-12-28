from email.message import Message
from pathlib import Path
from urllib.error import HTTPError

import pandas as pd
import pytest
from ml_data import DATASETS, full_history, no_download, not_published

from ml.history import (
    HISTORY_COLUMNS,
    add_difficulty,
    finished_gameweeks,
    load_history,
)
from ml.sources import Datasets


@pytest.fixture(scope="module")
def history() -> pd.DataFrame:
    return load_history(
        Datasets(DATASETS, fetch=no_download),
        past_seasons=["2023-24", "2024-25", "2025-26"],
        current_season="2026-27",
        current_gameweeks=2,
        gameweeks_played={"2026-27": 2},
    )


def test_history_has_the_documented_columns(history: pd.DataFrame) -> None:
    assert list(history.columns) == HISTORY_COLUMNS


def test_the_saved_extract_has_the_documented_columns() -> None:
    assert list(full_history().columns) == HISTORY_COLUMNS


def test_every_row_has_a_code_and_no_player_appears_twice_in_a_fixture(
    history: pd.DataFrame,
) -> None:
    assert history["code"].notna().all()
    assert not history.duplicated(["season", "code", "fixture"]).any()


def test_a_season_of_each_kind_is_loaded(history: pd.DataFrame) -> None:
    assert set(history["season"]) == {"2023-24", "2024-25", "2025-26", "2026-27"}


def test_assistant_managers_are_dropped(history: pd.DataFrame) -> None:
    assert set(history["position"]) == {"GK", "DEF", "MID", "FWD"}
    assert history[history["season"] == "2024-25"]["fixture"].eq(223).all()


def test_repeated_rows_are_dropped(history: pd.DataFrame) -> None:
    saved = pd.read_csv(DATASETS / "2025-26.csv")

    assert saved.drop(columns="xP").duplicated().sum() == 2
    assert (history["season"] == "2025-26").sum() == len(saved) - 2


def test_each_fixture_of_the_running_season_has_a_home_and_an_away_club(
    history: pd.DataFrame,
) -> None:
    this_season = history[history["season"] == "2026-27"]

    assert set(this_season["gameweek"]) == {1, 2}
    assert this_season.groupby("fixture")["club"].nunique().eq(2).all()
    assert this_season.groupby("fixture")["was_home"].nunique().eq(2).all()


def test_difficulty_is_from_the_last_copy_saved_before_the_gameweek(
    history: pd.DataFrame,
) -> None:
    fixture = history[(history["season"] == "2026-27") & (history["fixture"] == 11)]

    assert fixture["team_a_difficulty"].eq(3).all()
    assert fixture["team_h_difficulty"].eq(4).all()


def test_difficulty_follows_the_players_own_side(history: pd.DataFrame) -> None:
    fixture = history[(history["season"] == "2026-27") & (history["fixture"] == 11)]

    assert fixture[fixture["was_home"]]["fpl_difficulty"].eq(4).all()
    assert fixture[~fixture["was_home"]]["fpl_difficulty"].eq(3).all()


def test_a_fixture_with_no_copy_saved_before_its_gameweek_is_an_error(
    history: pd.DataFrame,
) -> None:
    too_late = pd.DataFrame(
        {
            "id": [1],
            "season": ["2026-27"],
            "saved_at": [history["kickoff_time"].max() + pd.Timedelta(days=1)],
            "team_h_difficulty": [2],
            "team_a_difficulty": [5],
        }
    )
    without = history.drop(columns=["team_h_difficulty", "team_a_difficulty"])

    with pytest.raises(ValueError, match="no difficulty"):
        add_difficulty(without[without["fixture"] == 1], too_late)


def test_players_fpl_gave_no_chance_are_ruled_out_of_the_next_gameweek(
    history: pd.DataFrame,
) -> None:
    ruled_out = history[history["ruled_out"]]

    assert set(ruled_out["id"]) == {206, 208, 220, 225, 394, 400, 402, 404, 408}
    assert set(ruled_out["gameweek"]) == {2}
    assert set(ruled_out["season"]) == {"2026-27"}


def test_a_doubtful_player_is_not_ruled_out(history: pd.DataFrame) -> None:
    assert not history[history["id"] == 389]["ruled_out"].any()


def test_a_missing_file_is_fetched_once_and_then_read_from_disk(
    tmp_path: Path,
) -> None:
    fetched = []

    def fetch(url: str, saved: Path) -> None:
        fetched.append(url)
        saved.write_text("id,code\n1,100\n")

    datasets = Datasets(tmp_path, fetch=fetch)

    first = datasets.season_file("2025-26", "players_raw.csv", "players.csv")
    second = datasets.season_file("2025-26", "players_raw.csv", "players.csv")

    assert fetched == [
        "https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/master/"
        "data/2025-26/players_raw.csv"
    ]
    assert first.equals(second)
    assert list(tmp_path.glob("*.part")) == []


def gameweek_fixtures(gameweek: int) -> pd.DataFrame:
    saved = DATASETS / "gameweeks" / "2026-27" / f"GW{gameweek}_fixtures.csv"
    return pd.read_csv(saved)


def finished_in(gameweeks: list[pd.DataFrame], folder: Path) -> int:
    saved = folder / "gameweeks" / "2026-27"
    saved.mkdir(parents=True)
    for number, fixtures in enumerate(gameweeks, start=1):
        fixtures.to_csv(saved / f"GW{number}_fixtures.csv", index=False)
    return finished_gameweeks(Datasets(folder, fetch=not_published), "2026-27")


def test_counting_stops_at_the_first_unpublished_gameweek(tmp_path: Path) -> None:
    assert finished_in([gameweek_fixtures(1), gameweek_fixtures(2)], tmp_path) == 2


def test_counting_stops_before_a_gameweek_with_an_unfinished_fixture(
    tmp_path: Path,
) -> None:
    second = gameweek_fixtures(2)
    second.loc[second.index[second["tournament"] == "prem"][0], "finished"] = False

    assert finished_in([gameweek_fixtures(1), second], tmp_path) == 1


def test_a_gameweek_with_no_league_fixture_is_not_counted(tmp_path: Path) -> None:
    cups_only = gameweek_fixtures(2).assign(tournament="league-cup")

    assert finished_in([gameweek_fixtures(1), cups_only], tmp_path) == 1


def test_a_download_that_fails_for_another_reason_is_an_error(tmp_path: Path) -> None:
    def unavailable(url: str, saved: Path) -> None:
        raise HTTPError(url, 503, "Service Unavailable", Message(), None)

    with pytest.raises(HTTPError, match="503"):
        finished_gameweeks(Datasets(tmp_path, fetch=unavailable), "2026-27")
