import pandas as pd
from app.fpl.bootstrap import Position
from app.rules.points import FixtureStats, points_by_part

POSITIONS = {
    "GK": Position.GOALKEEPER,
    "DEF": Position.DEFENDER,
    "MID": Position.MIDFIELDER,
    "FWD": Position.FORWARD,
}
STAT_FIELDS = list(FixtureStats.__dataclass_fields__)


def history_points(history: pd.DataFrame) -> pd.DataFrame:
    """The points each part of every row's fixture earned under FPL's rules."""
    stats = history[STAT_FIELDS].fillna(0).astype(int)
    parts = [
        points_by_part(POSITIONS[position], FixtureStats(**row))
        for position, row in zip(
            history["position"], stats.to_dict("records"), strict=True
        )
    ]
    return pd.DataFrame(parts, index=history.index)
