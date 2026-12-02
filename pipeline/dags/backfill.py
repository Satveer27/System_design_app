"""Loads every finished gameweek of the season that is not stored yet. Run by hand,
after the daily sync has loaded the players: no fixture is flagged complete until
its players are stored."""

from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG

from tasks import backfill

with DAG(dag_id="backfill", schedule=None, catchup=False, max_active_runs=1):
    PythonOperator(
        task_id="store_finished_gameweeks", python_callable=backfill.run_backfill_task
    )
