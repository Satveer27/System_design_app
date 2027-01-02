"""Saves an ended gameweek to the training history, trains and checks the model,
predicts the next gameweek and picks its teams, checked every hour twenty minutes after
the player stats are stored."""

from datetime import UTC, datetime, timedelta

from airflow.providers.standard.operators.python import (
    PythonOperator,
    ShortCircuitOperator,
)
from airflow.sdk import DAG

from tasks import weekly_model

with DAG(
    dag_id="weekly_model",
    schedule="30 * * * *",
    start_date=datetime(2026, 1, 1, tzinfo=UTC),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
):
    check_gameweek = ShortCircuitOperator(
        task_id="check_gameweek", python_callable=weekly_model.check_gameweek_task
    )
    save_history = PythonOperator(
        task_id="save_history", python_callable=weekly_model.save_history_task
    )
    train = PythonOperator(task_id="train", python_callable=weekly_model.train_task)
    check_model = PythonOperator(
        task_id="check_model", python_callable=weekly_model.check_model_task
    )
    predict = PythonOperator(
        task_id="predict",
        python_callable=weekly_model.predict_task,
        op_args=[check_model.output],
    )
    pick_teams = PythonOperator(
        task_id="pick_teams", python_callable=weekly_model.pick_teams_task
    )

    check_gameweek >> save_history >> train >> check_model >> predict >> pick_teams
