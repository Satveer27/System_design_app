"""Stores player stats for fixtures that have started, ten minutes after each hourly
sync."""

from datetime import UTC, datetime, timedelta

from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG

from tasks import post_gameweek

with DAG(
    dag_id="post_gameweek",
    schedule="10 * * * *",
    start_date=datetime(2026, 1, 1, tzinfo=UTC),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
):
    PythonOperator(
        task_id="store_player_fixture_stats",
        python_callable=post_gameweek.run_post_gameweek_task,
    )
