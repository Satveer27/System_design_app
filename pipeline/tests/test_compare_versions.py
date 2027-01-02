"""The comparison command, with stand-in versions that predict a fixed total."""

from dataclasses import replace
from functools import partial
from typing import Any

import pandas as pd
import pytest
from ml_data import full_history

from ml.versions import VERSIONS, Version
from scripts import compare_versions


def no_training(history: pd.DataFrame) -> None:
    return None


def predict_total(
    total: float,
    fitted: Any,
    history: pd.DataFrame,
    fixtures: pd.DataFrame,
    availability: pd.DataFrame,
) -> pd.DataFrame:
    return availability[["code"]].assign(
        season=fixtures["season"].iloc[0],
        gameweek=fixtures["gameweek"].iloc[0],
        expected_points=total,
    )


@pytest.fixture(scope="module")
def history() -> pd.DataFrame:
    rows = full_history()
    return rows[(rows["season"] == "2025-26") & (rows["gameweek"] <= 2)]


def rmse_of(total: float, history: pd.DataFrame) -> float:
    played = history[history["minutes"] > 0]
    actual = played.groupby(["gameweek", "code"])["total_points"].sum()
    return float(((actual - total) ** 2).mean() ** 0.5)


@pytest.fixture
def register(monkeypatch: pytest.MonkeyPatch, history: pd.DataFrame) -> Any:
    """Replaces the registry with versions predicting the given totals."""
    monkeypatch.setattr(compare_versions, "build_history", lambda datasets: history)

    def register_totals(active: str, **totals: float) -> dict[str, Version]:
        versions = {
            name: replace(
                VERSIONS["v1"],
                name=name,
                recorded_rmse=rmse_of(total, history),
                train=no_training,
                predict=partial(predict_total, total),
            )
            for name, total in totals.items()
        }
        monkeypatch.setattr(compare_versions, "VERSIONS", versions)
        monkeypatch.setattr(compare_versions, "ACTIVE", active)
        return versions

    return register_totals


def exit_code(arguments: list[str]) -> int:
    try:
        compare_versions.main(arguments)
    except SystemExit as stopped:
        return int(stopped.code or 0)
    return 0


def test_a_better_version_passes_and_the_table_has_every_gameweek(
    register: Any, history: pd.DataFrame, capsys: pytest.CaptureFixture[str]
) -> None:
    register("v1", v1=30, v2=3)

    assert exit_code(["v1", "v2"]) == 0

    players = (
        history[history["minutes"] > 0].drop_duplicates(["gameweek", "code"]).shape[0]
    )
    lines = capsys.readouterr().out.splitlines()
    assert lines[:2] == [
        "| Season | Gameweek | v1 RMSE | v2 RMSE |",
        "|---|---|---|---|",
    ]
    assert [line.split(" | ")[:2] for line in lines[2:4]] == [
        ["| 2025-26", "1"],
        ["| 2025-26", "2"],
    ]
    assert lines[4] == (
        f"| All | {players} players | {rmse_of(30, history):.4f} "
        f"| {rmse_of(3, history):.4f} |"
    )
    assert lines[-1] == "v2 passes against v1: lower in 2 of 2 gameweeks."


def test_a_worse_version_fails_the_command(
    register: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    register("v1", v1=3, v2=30)

    assert exit_code(["v1", "v2"]) == 1

    last = capsys.readouterr().out.splitlines()[-1]
    assert last == "v2 does not pass against v1: lower in 0 of 2 gameweeks."


def test_a_version_that_is_not_registered_is_refused(register: Any) -> None:
    register("v1", v1=3)

    assert exit_code(["v1", "v9"]) == 2


@pytest.mark.parametrize("arguments", [[], ["v1"], ["--previous-active", "v9"]])
def test_incomplete_arguments_are_refused(register: Any, arguments: list[str]) -> None:
    register("v1", v1=3)

    assert exit_code(arguments) == 2


def test_one_version_passes_the_check_with_its_recorded_error(
    register: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    register("v1", v1=3)

    assert exit_code(["--previous-active", "v1"]) == 0

    assert "v1 gives its recorded 2025-26 RMSE" in capsys.readouterr().out


def test_the_check_fails_when_a_version_no_longer_gives_its_recorded_error(
    register: Any,
    capsys: pytest.CaptureFixture[str],
) -> None:
    versions = register("v1", v1=3)
    v1 = versions["v1"]
    versions["v1"] = replace(v1, recorded_rmse=v1.recorded_rmse + 0.001)

    assert exit_code(["--previous-active", "v1"]) == 1

    assert "v1 does not give its recorded 2025-26 RMSE" in capsys.readouterr().out


@pytest.mark.parametrize(("new_total", "expected"), [(3, 0), (30, 1), (10, 1)])
def test_the_check_fails_when_the_new_active_version_does_not_pass(
    register: Any, new_total: float, expected: int
) -> None:
    register("v2", v1=10, v2=new_total)

    assert exit_code(["--previous-active", "v1"]) == expected


def test_a_version_added_without_being_activated_is_compared_but_does_not_fail(
    register: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    register("v1", v1=3, v2=30)

    assert exit_code(["--previous-active", "v1"]) == 0

    assert "v2 does not pass against v1" in capsys.readouterr().out
