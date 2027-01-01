"""Every player's fixtures from the public datasets, in one documented row format.

One row is one player in one fixture. A player's `code` stays the same between seasons;
his `id` changes. Later steps read and write these columns:

    season, gameweek, fixture      when: a season such as "2025-26", then FPL's numbers
    id, code, name, position       who: position is GK, DEF, MID or FWD
    club, was_home                 the player's club and whether it played at home
    kickoff_time                   UTC
    price                          in millions
    team_h_score, team_a_score     the fixture's final score
    team_h_difficulty,
    team_a_difficulty, fpl_difficulty
                                   FPL's 1 to 5 rating from the last copy saved before
                                   the gameweek; fpl_difficulty is his own side's
    ruled_out                      FPL gave him no chance of playing in the gameweek
    the player's stats             minutes, starts, goals_scored, assists, clean_sheets,
                                   goals_conceded, own_goals, penalties_saved,
                                   penalties_missed, yellow_cards, red_cards, saves,
                                   bonus, bps, defensive_contribution, expected_goals,
                                   expected_assists, threat, creativity, influence,
                                   total_points
"""

from http import HTTPStatus
from urllib.error import HTTPError

import pandas as pd

from ml.sources import Datasets

STAT_COLUMNS = [
    "minutes",
    "starts",
    "goals_scored",
    "assists",
    "clean_sheets",
    "goals_conceded",
    "own_goals",
    "penalties_saved",
    "penalties_missed",
    "yellow_cards",
    "red_cards",
    "saves",
    "bonus",
    "bps",
    "defensive_contribution",
    "expected_goals",
    "expected_assists",
    "threat",
    "creativity",
    "influence",
    "total_points",
]
DIFFICULTY = ["team_h_difficulty", "team_a_difficulty"]
HISTORY_COLUMNS = [
    "season",
    "gameweek",
    "fixture",
    "id",
    "code",
    "name",
    "position",
    "club",
    "was_home",
    "kickoff_time",
    "price",
    "team_h_score",
    "team_a_score",
    *DIFFICULTY,
    "fpl_difficulty",
    "ruled_out",
    *STAT_COLUMNS,
]
FIXTURE = ["season", "gameweek", "fixture"]
CURRENT_SEASON = "2026-27"
LAST_GAMEWEEK = 38
HISTORY_CLUB_NAMES = {"Ipswich Town": "Ipswich"}
SHORT_POSITION = {
    "Goalkeeper": "GK",
    "Defender": "DEF",
    "Midfielder": "MID",
    "Forward": "FWD",
}


def load_past_season(datasets: Datasets, season: str) -> pd.DataFrame:
    """One row per player per fixture of a finished season, with the player's code."""
    stats = datasets.season_file(season, "gws/merged_gw.csv", f"{season}.csv")
    players = datasets.season_file(season, "players_raw.csv", f"{season}_players.csv")

    stats = stats.drop(columns="xP").drop_duplicates()
    stats = stats[stats["position"] != "AM"]
    stats = stats.rename(columns={"element": "id", "team": "club", "GW": "gameweek"})
    stats["kickoff_time"] = pd.to_datetime(stats["kickoff_time"])
    stats["price"] = stats["value"] / 10
    stats["season"] = season
    return stats.merge(
        players[["id", "code"]], on="id", how="left", validate="many_to_one"
    )


def load_results(datasets: Datasets, season: str, gameweek: int) -> pd.DataFrame:
    """One row per club per fixture of a gameweek: when, where and the score."""
    teams = datasets.season_file(season, "teams.csv", f"{season}_teams.csv")
    codes = teams.set_index("id")["code"]
    fixtures = datasets.season_file(season, "fixtures.csv", f"{season}_fixtures.csv")
    fixtures = pd.DataFrame(
        {
            "fixture": fixtures["id"],
            "home_team": fixtures["team_h"].map(codes),
            "away_team": fixtures["team_a"].map(codes),
        }
    )
    results = datasets.gameweek_file(season, gameweek, "fixtures")
    results = results[results["tournament"] == "prem"].merge(
        fixtures, on=["home_team", "away_team"], validate="one_to_one"
    )
    results["kickoff_time"] = pd.to_datetime(results["kickoff_time"], utc=True)
    results = results.rename(
        columns={"home_score": "team_h_score", "away_score": "team_a_score"}
    )
    shown = ["fixture", "kickoff_time", "team_h_score", "team_a_score"]
    home = results[[*shown, "home_team"]].rename(columns={"home_team": "team_code"})
    away = results[[*shown, "away_team"]].rename(columns={"away_team": "team_code"})
    sides = pd.concat([home.assign(was_home=True), away.assign(was_home=False)])
    names = teams.set_index("code")["name"].replace(HISTORY_CLUB_NAMES)
    return sides.assign(club=sides["team_code"].map(names))


def is_finished(datasets: Datasets, season: str, gameweek: int) -> bool:
    """Whether the gameweek is published and every league fixture in it has finished."""
    try:
        results = datasets.gameweek_file(season, gameweek, "fixtures")
    except HTTPError as error:
        if error.code == HTTPStatus.NOT_FOUND:
            return False
        raise
    league = results[results["tournament"] == "prem"]
    return not league.empty and bool(league["finished"].all())


def finished_gameweeks(datasets: Datasets, season: str) -> int:
    """The number of gameweeks, counted from 1, that have finished."""
    gameweek = 0
    while gameweek < LAST_GAMEWEEK and is_finished(datasets, season, gameweek + 1):
        gameweek += 1
    return gameweek


def load_current_gameweek(
    datasets: Datasets, season: str, gameweek: int
) -> pd.DataFrame:
    """One row per player for a gameweek of the running season, one fixture per club."""
    stats = datasets.gameweek_file(season, gameweek, "player_gameweek_stats")
    players = datasets.gameweek_file(season, gameweek, "players")
    players = players[["player_id", "player_code", "team_code", "position"]].rename(
        columns={"player_id": "id", "player_code": "code"}
    )
    stats = stats.merge(players, on="id", validate="one_to_one")
    stats = stats.merge(
        load_results(datasets, season, gameweek), on="team_code", validate="many_to_one"
    )
    stats["name"] = stats["first_name"] + " " + stats["second_name"]
    stats["position"] = stats["position"].map(SHORT_POSITION)
    stats["price"] = stats["now_cost"]
    return stats.assign(season=season, gameweek=gameweek)


def add_difficulty(history: pd.DataFrame, copies: pd.DataFrame) -> pd.DataFrame:
    """Adds each side's difficulty from the last copy saved before the gameweek."""
    ratings = copies[["id", "season", "saved_at", *DIFFICULTY]].rename(
        columns={"id": "fixture"}
    )
    ratings["saved_at"] = ratings["saved_at"].astype(history["kickoff_time"].dtype)

    first_kickoff = history.groupby(["season", "gameweek"])["kickoff_time"].transform(
        "min"
    )
    fixtures = history[FIXTURE].assign(first_kickoff=first_kickoff).drop_duplicates()
    difficulty = pd.merge_asof(
        fixtures.sort_values("first_kickoff"),
        ratings.sort_values("saved_at"),
        left_on="first_kickoff",
        right_on="saved_at",
        by=["season", "fixture"],
    )
    if difficulty[DIFFICULTY].isna().any().any():
        raise ValueError("A fixture has no difficulty saved before its gameweek")

    history = history.merge(difficulty[[*FIXTURE, *DIFFICULTY]], on=FIXTURE, how="left")
    history["fpl_difficulty"] = history["team_h_difficulty"].where(
        history["was_home"], history["team_a_difficulty"]
    )
    return history


def ruled_out_by_fpl(datasets: Datasets, season: str, gameweek: int) -> pd.DataFrame:
    """The players FPL gave no chance of playing, from the list saved before it."""
    snapshot = datasets.gameweek_file(season, gameweek - 1, "playerstats")
    no_chance = snapshot["chance_of_playing_next_round"] == 0
    out = snapshot[(snapshot["status"] != "a") & no_chance]
    return out[["id"]].assign(season=season, gameweek=gameweek, ruled_out=True)


def add_ruled_out(
    history: pd.DataFrame, datasets: Datasets, gameweeks_played: dict[str, int]
) -> pd.DataFrame:
    """Adds `ruled_out`. Gameweek 1 and past seasons have no list before them."""
    ruled_out = pd.concat(
        [
            ruled_out_by_fpl(datasets, season, gameweek)
            for season, played in gameweeks_played.items()
            for gameweek in range(2, played + 1)
        ]
    )
    history = history.merge(ruled_out, on=["season", "gameweek", "id"], how="left")
    history["ruled_out"] = history["ruled_out"].eq(True)
    return history


def load_history(
    datasets: Datasets,
    past_seasons: list[str],
    current_season: str,
    current_gameweeks: int,
    gameweeks_played: dict[str, int],
) -> pd.DataFrame:
    """The row format above for finished seasons and the running season's gameweeks.

    `gameweeks_played` gives the gameweeks of each season that has injury news.
    """
    past = pd.concat([load_past_season(datasets, season) for season in past_seasons])
    current = pd.concat(
        [
            load_current_gameweek(datasets, current_season, gameweek)
            for gameweek in range(1, current_gameweeks + 1)
        ]
    )
    shared = past.columns.intersection(current.columns)
    history = pd.concat([past, current[shared]], ignore_index=True)

    copies = pd.concat(
        [
            datasets.difficulty_copies(season)
            for season in [*past_seasons, current_season]
        ]
    )
    history = add_difficulty(history, copies)
    history = add_ruled_out(history, datasets, gameweeks_played)
    return history[HISTORY_COLUMNS]
