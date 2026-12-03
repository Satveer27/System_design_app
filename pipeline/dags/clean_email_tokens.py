"""Deletes expired email verification and password reset tokens every hour."""

from datetime import UTC, datetime

from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG

from tasks import clean_email_tokens

with DAG(
    dag_id="clean_email_tokens",
    schedule="@hourly",
    start_date=datetime(2026, 1, 1, tzinfo=UTC),
    catchup=False,
):
    PythonOperator(
        task_id="delete_expired_tokens",
        python_callable=clean_email_tokens.clean_email_tokens_task,
    )
