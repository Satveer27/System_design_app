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

To run the DAGs without touching the slot's database or a real S3 bucket, add the local file. It points
the DAGs at the database `<DB_NAME>_airflow` and at a local S3 emulator:

    docker compose up -d --wait db
    cd backend
    DB_NAME=<DB_NAME>_airflow uv run python -m scripts.create_db
    DB_NAME=<DB_NAME>_airflow uv run alembic upgrade head
    cd ..
    docker compose -f docker-compose.yml -f docker-compose.airflow-local.yml --profile airflow up -d --wait

Create the bucket once with
`docker compose exec airflow-scheduler python -c "import boto3; boto3.client('s3', region_name='eu-west-2').create_bucket(Bucket='local-raw-bucket', CreateBucketConfiguration={'LocationConstraint': 'eu-west-2'})"`.
Stop only Airflow with
`docker compose -f docker-compose.yml -f docker-compose.airflow-local.yml --profile airflow stop moto airflow-apiserver airflow-scheduler airflow-dag-processor airflow-db`.
A plain `docker compose stop` also stops the database and Redis.

The `failing` DAG always fails, to check the Discord alert set by `DISCORD_WEBHOOK_URL`.
