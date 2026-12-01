"""Refreshes clubs, gameweeks, players and fixtures from FPL once a day."""

from datetime import UTC, datetime

from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG

from tasks import daily_sync

with DAG(
    dag_id="daily_sync",
    schedule="@daily",
    start_date=datetime(2026, 1, 1, tzinfo=UTC),
    catchup=False,
):
    save_player_list = PythonOperator(
        task_id="save_player_list", python_callable=daily_sync.save_player_list_task
    )
    save_fixtures = PythonOperator(
        task_id="save_fixtures", python_callable=daily_sync.save_fixtures_task
    )
    check_stored_players = PythonOperator(
        task_id="check_stored_players",
        python_callable=daily_sync.check_stored_players_task,
    )
    load_clubs_gameweeks = PythonOperator(
        task_id="load_clubs_gameweeks",
        python_callable=daily_sync.load_clubs_gameweeks_task,
    )
    load_players = PythonOperator(
        task_id="load_players", python_callable=daily_sync.load_players_task
    )
    load_fixtures = PythonOperator(
        task_id="load_fixtures", python_callable=daily_sync.load_fixtures_task
    )

    (
        save_player_list
        >> save_fixtures
        >> check_stored_players
        >> load_clubs_gameweeks
        >> load_players
        >> load_fixtures
    )
