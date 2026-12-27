import pandas as pd
import pytest

from ml.checks import check_predictions


def predictions() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "code": [1, 2],
            "expected_goals": [0.4, 0.0],
            "expected_assists": [0.2, 0.0],
            "expected_saves": [0.0, 0.0],
            "expected_bonus": [0.3, 0.0],
            "expected_defensive_contributions": [0.1, 0.0],
            "expected_cards": [0.1, 0.0],
            "expected_sixty_minutes": [0.9, 0.0],
            "goals_conceded_points": [-0.5, 0.0],
            "expected_points": [25.0, 0.0],
            "clean_sheet_chance": [1.0, 0.0],
        }
    )


def test_possible_predictions_pass_at_the_limits() -> None:
    check_predictions(predictions())


@pytest.mark.parametrize(
    ("column", "value", "message"),
    [
        ("expected_points", None, "missing value"),
        ("goals_conceded_points", None, "missing value"),
        ("expected_goals", -0.1, "negative count"),
        ("expected_sixty_minutes", -0.1, "negative count"),
        ("clean_sheet_chance", -0.01, "chance outside 0 to 1"),
        ("clean_sheet_chance", 1.01, "chance outside 0 to 1"),
        ("expected_points", 25.01, "above 25 points"),
    ],
)
def test_one_impossible_value_is_rejected(
    column: str, value: float | None, message: str
) -> None:
    impossible = predictions()
    impossible.loc[0, column] = value

    with pytest.raises(ValueError, match=message):
        check_predictions(impossible)


def test_predictions_with_no_player_above_zero_are_rejected() -> None:
    nothing = predictions().assign(expected_points=0.0)

    with pytest.raises(ValueError, match="no player above 0"):
        check_predictions(nothing)


def test_no_predictions_are_rejected() -> None:
    with pytest.raises(ValueError, match="no player above 0"):
        check_predictions(predictions().iloc[:0])
