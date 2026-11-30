# FPL Analytics

A free, non-commercial website for Fantasy Premier League managers: player and club analytics,
Plans built on a drag-and-drop pitch, shareable tier lists and, in a later phase, machine-learning
predictions with a public scorecard of how they performed.

Work is planned in the [PRD](https://github.com/Satveer27/System_design_app/issues/2) and its
sub-issues; decisions are in `docs/adr/` and terms in `GLOSSARY.md`.

Data comes from Fantasy Premier League. This project is not affiliated with or endorsed by the
Premier League.

## Airflow locally

With a root `.env` (see `.env.slot.example`):

    docker compose --profile airflow up -d --wait

The UI is at `http://127.0.0.1:8088` (`AIRFLOW_PORT`). Trigger the DAGs there, or:

    docker compose exec airflow-scheduler airflow dags trigger sample

The `failing` DAG always fails, to check the Discord alert set by `DISCORD_WEBHOOK_URL`.
