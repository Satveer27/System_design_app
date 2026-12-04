"""Refreshes clubs, gameweeks, players and fixtures from FPL every hour, and saves
FPL's expected points about an hour before each deadline."""

from datetime import UTC, datetime, timedelta

from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG

from tasks import hourly_sync

with DAG(
    dag_id="hourly_sync",
    schedule="@hourly",
    start_date=datetime(2026, 1, 1, tzinfo=UTC),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
):
    save_player_list = PythonOperator(
        task_id="save_player_list", python_callable=hourly_sync.save_player_list_task
    )
    check_stored_players = PythonOperator(
        task_id="check_stored_players",
        python_callable=hourly_sync.check_stored_players_task,
    )
    load_clubs_gameweeks = PythonOperator(
        task_id="load_clubs_gameweeks",
        python_callable=hourly_sync.load_clubs_gameweeks_task,
    )
    load_players = PythonOperator(
        task_id="load_players", python_callable=hourly_sync.load_players_task
    )
    save_expected_points = PythonOperator(
        task_id="save_expected_points",
        python_callable=hourly_sync.save_expected_points_task,
    )
    save_fixtures = PythonOperator(
        task_id="save_fixtures", python_callable=hourly_sync.save_fixtures_task
    )
    load_fixtures = PythonOperator(
        task_id="load_fixtures", python_callable=hourly_sync.load_fixtures_task
    )

    save_player_list >> check_stored_players >> load_clubs_gameweeks
    load_clubs_gameweeks >> load_players >> save_expected_points
    load_clubs_gameweeks >> save_fixtures >> load_fixtures
