"""One task that always fails, to check the Discord alert. Triggered by hand."""

from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG


def fail() -> None:
    raise RuntimeError("Deliberate failure to check the alert")


with DAG(dag_id="failing", schedule=None):
    PythonOperator(task_id="fail", python_callable=fail)
