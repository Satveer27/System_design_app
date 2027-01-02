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

## Uploading the model's history

The model trains on the history under `ml/history/` in the S3 bucket. Run this once to fill it from
the public datasets, with `S3_BUCKET`, `AWS_REGION`, `AWS_ACCESS_KEY_ID` and
`AWS_SECRET_ACCESS_KEY` of the real bucket set in the root `.env` or the shell:

    cd pipeline
    uv run python -m scripts.upload_history --dry-run
    uv run python -m scripts.upload_history

The first command lists the files and writes nothing. The list ends at the last finished gameweek
of 2026-27. The second uploads them, replacing files that exist. Each run downloads the datasets
again, and no key outside `ml/history/` is written.

## Comparing Model Versions

The versions are registered in `pipeline/ml/versions.py`, which also names the active one. This
predicts every gameweek of 2025-26 and of 2026-27 so far with two of them, each gameweek from the
fixtures before it, and fails unless the second has the lower RMSE overall and in more than half of
the gameweeks:

    cd pipeline
    uv run python -m scripts.compare_versions v1 v2

It downloads the public datasets on every run and needs no keys. The `model-versions` CI job runs
the same comparison for a pull request that changes `pipeline/ml/`, `pipeline/uv.lock`,
`compare_versions.py` or `upload_history.py`.

## Deploying the API and Airflow

The API runs on the Oracle server at `https://api.fplanalytics.app`, as the services in
`deploy/docker-compose.yml`: the API, Redis, and Caddy, which serves HTTPS and passes requests to
the API. Airflow runs beside them (API server, scheduler, DAG processor and its own PostgreSQL)
and runs the DAGs in `pipeline/dags` on their schedules. The API and the DAGs connect to RDS over
SSL and check the server's certificate against Amazon's certificate authorities.

A push to `main` is deployed by the `deploy` job in `.github/workflows/ci.yml` once the other
jobs pass, if any commit in the push changed a file under `backend/`, `pipeline/` or `deploy/`, or
`.github/workflows/ci.yml`. A push that changes only other paths (for example `frontend/`, `docs/`
or Markdown files) skips the job. A later push that changes none of those paths does not retry a
failed deploy. After a failed deploy, re-run the `deploy` job from the Actions tab. After a skipped
job, run the same deploy by hand:

    ssh ubuntu@api.fplanalytics.app "cd fpl && git fetch origin && git checkout --detach origin/main && deploy/deploy.sh"

`deploy/deploy.sh` builds the API and Airflow images from the checked-out commit, runs the
migrations of both and restarts the services. To go back to an earlier version, use its commit in place of `origin/main`;
migrations are not downgraded.

### Airflow on the server

The Airflow UI listens only on the server itself. To open it at `http://localhost:8080`, forward
the port over SSH and leave the command running:

    ssh -N -L 8080:localhost:8080 ubuntu@api.fplanalytics.app

To run a DAG now, for example `failing` to check the Discord alert, run on the server:

    cd fpl/deploy && docker compose exec airflow-scheduler airflow dags trigger failing

### Setting up a server

1. Install Docker, open ports 80 and 443, and point the `api.` DNS record at the server.
2. Allow the server's address in the RDS security group.
3. Clone the repository and fill in the settings:

       git clone https://github.com/Satveer27/System_design_app.git fpl
       cp fpl/deploy/.env.example fpl/deploy/.env

4. Add the public half of a deploy key to `~/.ssh/authorized_keys`, and the private half to the
   `DEPLOY_SSH_KEY` secret of the `production` environment on GitHub.
5. Put the server's SSH host key in `deploy/known_hosts` (`ssh-keyscan -t ed25519 <host>`).
