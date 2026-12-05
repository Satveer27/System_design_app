"""Deletes accounts not verified within a week of sign-up, once a week."""

from datetime import UTC, datetime

from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG

from tasks import clean_unverified_accounts

with DAG(
    dag_id="clean_unverified_accounts",
    schedule="@weekly",
    start_date=datetime(2026, 1, 1, tzinfo=UTC),
    catchup=False,
):
    PythonOperator(
        task_id="delete_stale_unverified_accounts",
        python_callable=clean_unverified_accounts.clean_unverified_accounts_task,
    )
