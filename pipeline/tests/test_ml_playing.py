import pandas as pd

from ml.playing import expected_to_play


def fixtures(minutes: list[int], ruled_out: list[bool]) -> pd.DataFrame:
    """One player's fixtures, one a week."""
    count = len(minutes)
    return pd.DataFrame(
        {
            "code": [1] * count,
            "season": ["2026-27"] * count,
            "gameweek": range(1, count + 1),
            "kickoff_time": pd.date_range("2026-08-21", periods=count, freq="7D"),
            "minutes": minutes,
            "ruled_out": ruled_out,
        }
    )


def test_a_player_is_expected_to_play_if_he_played_his_last_fixture() -> None:
    history = fixtures([90, 0, 12], [False, False, False])

    assert expected_to_play(history).tolist() == [False, True, False]


def test_a_player_ruled_out_by_fpl_is_not_expected_to_play() -> None:
    history = fixtures([90, 90, 90], [False, True, False])

    assert expected_to_play(history).tolist() == [False, False, True]


def test_both_fixtures_of_a_double_gameweek_use_the_fixture_before_it() -> None:
    history = fixtures([90, 0, 90, 0], [False] * 4)
    history["gameweek"] = [1, 2, 2, 3]

    assert expected_to_play(history).tolist() == [False, True, True, True]


def test_a_double_first_gameweek_has_nothing_known_for_either_fixture() -> None:
    history = fixtures([90, 90], [False, False])
    history["gameweek"] = [1, 1]

    assert expected_to_play(history).tolist() == [False, False]
