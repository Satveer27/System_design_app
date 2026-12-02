"""Checks hourly and saves FPL's expected points about an hour before each deadline."""

from datetime import UTC, datetime, timedelta

from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG

from tasks import pre_deadline

with DAG(
    dag_id="pre_deadline",
    schedule="@hourly",
    start_date=datetime(2026, 1, 1, tzinfo=UTC),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
):
    PythonOperator(
        task_id="save_expected_points",
        python_callable=pre_deadline.run_pre_deadline_task,
    )
