from datetime import date, datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class ModelVersion(Base):
    """A released version of the points model, such as `v1`."""

    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    summary: Mapped[str]
    released_on: Mapped[date]
    results: Mapped[dict[str, Any]] = mapped_column(JSONB)  # backtest and ablation


class TrainingRun(Base):
    """One training of a model version."""

    __tablename__ = "training_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"))
    season: Mapped[str]  # such as 2026-27
    last_gameweek: Mapped[int]
    row_count: Mapped[int]
    model_s3_key: Mapped[str]
    mlflow_run_id: Mapped[str | None]
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
