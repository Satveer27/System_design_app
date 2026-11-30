"""One task that succeeds. Triggered by hand."""

from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG


def say_hello() -> None:
    print("Airflow is running")


with DAG(dag_id="sample", schedule=None):
    PythonOperator(task_id="say_hello", python_callable=say_hello)
