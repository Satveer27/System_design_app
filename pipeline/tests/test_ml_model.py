from pathlib import Path

import pandas as pd
import pytest
from ml_data import SAVED, full_history

from ml.clubs import PENALTY
from ml.model import Model, load, predict, save, train

THIS_SEASON = "2026-27"
LAST_GAMEWEEK = 15
FIXTURE_COLUMNS = [
    "season",
    "gameweek",
    "fixture",
    "club",
    "was_home",
    "kickoff_time",
    "fpl_difficulty",
]
PLAYER_COLUMNS = ["code", "position", "club", "ruled_out"]
COUNTS = [
    "expected_goals",
    "expected_assists",
    "expected_saves",
    "expected_bonus",
    "expected_defensive_contributions",
    "expected_cards",
    "expected_sixty_minutes",
]
PARTS = [
    "playing_points",
    "goals_points",
    "assists_points",
    "clean_sheet_points",
    "saves_points",
    "goals_conceded_points",
    "bonus_points",
    "defensive_contribution_points",
    "cards_points",
]


@pytest.fixture(scope="module")
def rows() -> pd.DataFrame:
    return full_history()


def in_last_gameweek(rows: pd.DataFrame) -> pd.Series:
    return (rows["season"] == THIS_SEASON) & (rows["gameweek"] == LAST_GAMEWEEK)


@pytest.fixture(scope="module")
def history(rows: pd.DataFrame) -> pd.DataFrame:
    return rows[~in_last_gameweek(rows)]


@pytest.fixture(scope="module")
def fixtures(rows: pd.DataFrame) -> pd.DataFrame:
    return rows[in_last_gameweek(rows)][FIXTURE_COLUMNS].drop_duplicates()


@pytest.fixture(scope="module")
def availability(rows: pd.DataFrame) -> pd.DataFrame:
    return rows[in_last_gameweek(rows)][PLAYER_COLUMNS].drop_duplicates("code")


@pytest.fixture(scope="module")
def model(history: pd.DataFrame) -> Model:
    return train(history)


@pytest.fixture(scope="module")
def predictions(
    model: Model,
    history: pd.DataFrame,
    fixtures: pd.DataFrame,
    availability: pd.DataFrame,
) -> pd.DataFrame:
    return predict(model, history, fixtures, availability)


@pytest.mark.parametrize(
    ("stat", "positions", "feature_count"),
    [
        ("goals_scored", ["DEF", "MID", "FWD"], 18),
        ("assists", ["DEF", "MID", "FWD"], 18),
        ("saves", ["GK"], 12),
        ("bonus", ["GK", "DEF", "MID", "FWD"], 20),
        ("defensive_points_won", ["DEF", "MID", "FWD"], 14),
        ("cards", ["GK", "DEF", "MID", "FWD"], 13),
        ("sixty_minutes", ["GK", "DEF", "MID", "FWD"], 14),
    ],
)
def test_each_stat_has_a_poisson_model_with_the_notebooks_settings(
    model: Model,
    history: pd.DataFrame,
    stat: str,
    positions: list[str],
    feature_count: int,
) -> None:
    regression = model.stats[stat].regression
    assert regression is not None
    poisson = regression.named_steps["poissonregressor"]
    played = history[(history["minutes"] > 0) & history["position"].isin(positions)]
    if stat == "defensive_points_won":
        played = played[played["defensive_contribution"].notna()]

    assert (poisson.alpha, poisson.max_iter) == (PENALTY, 300)
    assert regression.n_features_in_ == feature_count
    assert regression.named_steps["standardscaler"].n_samples_seen_ == len(played)


def test_there_are_seven_stat_models(model: Model) -> None:
    assert len(model.stats) == 7


def test_defensive_contribution_trains_only_on_seasons_that_have_it(
    model: Model, history: pd.DataFrame
) -> None:
    regression = model.stats["defensive_points_won"].regression
    assert regression is not None
    played = history[
        (history["minutes"] > 0)
        & (history["position"] != "GK")
        & history["season"].isin(["2025-26", THIS_SEASON])
    ]

    assert regression.named_steps["standardscaler"].n_samples_seen_ == len(played)


def test_a_stat_no_earlier_season_recorded_is_predicted_as_zero(
    rows: pd.DataFrame,
    fixtures: pd.DataFrame,
    availability: pd.DataFrame,
) -> None:
    earlier = rows[rows["season"] == "2024-25"]

    predicted = predict(train(earlier), earlier, fixtures, availability)

    assert predicted["expected_defensive_contributions"].eq(0).all()
    assert predicted["expected_points"].gt(0).any()


def test_predictions_have_the_counts_the_nine_parts_and_the_total(
    predictions: pd.DataFrame,
) -> None:
    assert list(predictions.columns) == [
        "season",
        "gameweek",
        "code",
        *COUNTS,
        *PARTS,
        "expected_points",
        "clean_sheet_chance",
        "expected_to_play",
    ]
    assert predictions[PARTS].sum(axis=1).to_numpy() == pytest.approx(
        predictions["expected_points"].to_numpy()
    )


def test_expected_points_agree_with_the_notebook(predictions: pd.DataFrame) -> None:
    notebook = pd.read_csv(SAVED / "expected_points_2026-27_gw15.csv")
    expected = notebook.set_index("code")["expected_points"].sort_index()

    ours = predictions.set_index("code")["expected_points"].sort_index()

    assert ours.index.tolist() == expected.index.tolist()
    assert ours.to_numpy() == pytest.approx(expected.to_numpy(), abs=1e-6)


def test_a_loaded_model_predicts_the_same(
    tmp_path: Path,
    model: Model,
    history: pd.DataFrame,
    fixtures: pd.DataFrame,
    availability: pd.DataFrame,
    predictions: pd.DataFrame,
) -> None:
    saved = tmp_path / "model.joblib"

    save(model, saved)
    again = predict(load(saved), history, fixtures, availability)

    pd.testing.assert_frame_equal(again, predictions)


def test_a_player_with_no_earlier_fixtures_gets_zero(
    model: Model, history: pd.DataFrame, fixtures: pd.DataFrame
) -> None:
    newcomers = pd.DataFrame(
        {
            "code": [-1, -2],
            "position": ["GK", "FWD"],
            "club": fixtures["club"].iloc[:2].tolist(),
            "ruled_out": [False, False],
        }
    )

    predicted = predict(model, history, fixtures, newcomers)

    assert predicted["code"].tolist() == [-2, -1]
    assert predicted[[*COUNTS, *PARTS, "expected_points"]].eq(0).all().all()
    assert not predicted["expected_to_play"].any()


def test_a_ruled_out_player_gets_zero(
    model: Model,
    history: pd.DataFrame,
    fixtures: pd.DataFrame,
    availability: pd.DataFrame,
    predictions: pd.DataFrame,
) -> None:
    best = predictions.loc[predictions["expected_points"].idxmax(), "code"]
    player = availability[availability["code"] == best].assign(ruled_out=True)

    predicted = predict(model, history, fixtures, player)

    assert predicted["expected_points"].tolist() == [0]


def one_player(predictions: pd.DataFrame, availability: pd.DataFrame) -> pd.DataFrame:
    """The availability of the outfield player with the most expected points."""
    outfield = availability[availability["position"] != "GK"]
    ranked = predictions[predictions["code"].isin(outfield["code"])]
    best = ranked.loc[ranked["expected_points"].idxmax(), "code"]
    return availability[availability["code"] == best]


def test_two_fixtures_are_added_up(
    model: Model,
    history: pd.DataFrame,
    fixtures: pd.DataFrame,
    availability: pd.DataFrame,
    predictions: pd.DataFrame,
) -> None:
    player = one_player(predictions, availability)
    single = predict(model, history, fixtures, player)
    first = fixtures[fixtures["club"] == player["club"].iloc[0]]
    second = first.assign(
        fixture=999, kickoff_time=first["kickoff_time"] + pd.Timedelta(days=3)
    )

    double = predict(model, history, pd.concat([first, second]), player)

    assert len(double) == 1
    added = [*COUNTS, *PARTS, "expected_points"]
    assert double[added].to_numpy() == pytest.approx(2 * single[added].to_numpy())
    chance = single["clean_sheet_chance"].iloc[0]
    assert double["clean_sheet_chance"].iloc[0] == pytest.approx(1 - (1 - chance) ** 2)


def test_no_fixture_gives_no_prediction(
    model: Model,
    history: pd.DataFrame,
    fixtures: pd.DataFrame,
    availability: pd.DataFrame,
) -> None:
    blank_club = fixtures["club"].iloc[0]

    predicted = predict(
        model, history, fixtures[fixtures["club"] != blank_club], availability
    )

    without = availability[availability["club"] == blank_club]["code"]
    assert not predicted["code"].isin(without).any()
    assert len(predicted) == len(availability) - len(without)


def test_a_gameweek_with_no_fixtures_gives_no_predictions(
    model: Model,
    history: pd.DataFrame,
    fixtures: pd.DataFrame,
    availability: pd.DataFrame,
) -> None:
    predicted = predict(model, history, fixtures.iloc[:0], availability)

    assert predicted.empty
