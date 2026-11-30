"""Airflow cluster policies, applied to every DAG."""

from typing import Any

from tasks.alerts import alert_task_failure


def task_policy(task: Any) -> None:
    task.on_failure_callback = [*task.on_failure_callback, alert_task_failure]
