"""Compares Model Versions walk-forward on the public datasets and prints a table.

`compare_versions v1 v2` fails unless v2 passes against v1.
`compare_versions --previous-active v1` is the check of a pull request, given the
version that was active before it.
"""

import argparse
import math
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from ml.comparison import (
    RECORDED_SEASON,
    Score,
    gameweeks_lower,
    passes,
    score,
    walk_forward,
)
from ml.sources import Datasets
from ml.versions import ACTIVE, VERSIONS
from scripts.upload_history import build_history

RECORDED_TOLERANCE = 0.0005


def score_versions(names: list[str]) -> tuple[dict[str, Score], dict[str, float]]:
    """Each version's score over every tested gameweek and over the recorded season."""
    with TemporaryDirectory() as folder:
        history = build_history(Datasets(Path(folder)))
    scores, recorded = {}, {}
    for name in names:
        predictions = walk_forward(VERSIONS[name], history)
        scores[name] = score(predictions, history)
        of_season = predictions[predictions["season"] == RECORDED_SEASON]
        recorded[name] = score(of_season, history).overall
    return scores, recorded


def table(scores: dict[str, Score]) -> str:
    """A Markdown table with a row per gameweek and one for all of them."""
    weekly = pd.DataFrame({name: result.weekly for name, result in scores.items()})
    rows = [
        ["Season", "Gameweek", *(f"{name} RMSE" for name in scores)],
        *(
            [season, str(gameweek), *(f"{value:.4f}" for value in values)]
            for (season, gameweek), values in weekly.iterrows()
        ),
        [
            "All",
            f"{next(iter(scores.values())).players} players",
            *(f"{result.overall:.4f}" for result in scores.values()),
        ],
    ]
    lines = [f"| {' | '.join(row)} |" for row in rows]
    lines.insert(1, "|---" * len(rows[0]) + "|")
    return "\n".join(lines)


def verdict(new: str, current: str, scores: dict[str, Score]) -> str:
    result = "passes" if passes(scores[new], scores[current]) else "does not pass"
    lower = gameweeks_lower(scores[new], scores[current])
    return (
        f"{new} {result} against {current}: lower in {lower} of "
        f"{len(scores[current].weekly)} gameweeks."
    )


def compare(current: str, new: str) -> bool:
    scores, _ = score_versions([current, new])
    print(table(scores))
    print()
    print(verdict(new, current, scores))
    return passes(scores[new], scores[current])


def check_pull_request(previous: str) -> bool:
    """Whether every compared version gives its recorded RMSE and a newly activated
    version passes. Versions registered after the active one are only compared."""
    registered = list(VERSIONS)
    later = registered[registered.index(ACTIVE) + 1 :]
    names = list(dict.fromkeys([previous, ACTIVE, *later]))
    scores, recorded = score_versions(names)
    print(table(scores))
    print()

    succeeded = True
    for name in names:
        expected = VERSIONS[name].recorded_rmse
        same = math.isclose(recorded[name], expected, abs_tol=RECORDED_TOLERANCE)
        gives = "gives" if same else "does not give"
        print(
            f"{name} {gives} its recorded {RECORDED_SEASON} RMSE of {expected:.4f} "
            f"(now {recorded[name]:.4f})."
        )
        succeeded = succeeded and same
    for name in later:
        print(verdict(name, ACTIVE, scores))
    if previous != ACTIVE:
        print(verdict(ACTIVE, previous, scores))
        succeeded = succeeded and passes(scores[ACTIVE], scores[previous])
    return succeeded


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("versions", nargs="*", choices=VERSIONS, metavar="name")
    parser.add_argument("--previous-active", choices=VERSIONS, metavar="name")
    options = parser.parse_args(arguments)

    if options.previous_active and not options.versions:
        succeeded = check_pull_request(options.previous_active)
    elif len(options.versions) == 2 and not options.previous_active:
        succeeded = compare(*options.versions)
    else:
        parser.error("give two version names, or --previous-active")
    if not succeeded:
        sys.exit(1)


if __name__ == "__main__":
    main()
