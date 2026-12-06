#!/usr/bin/env bash
# Runs on the server, from a checkout of the commit to deploy.
# Builds the images, runs the migrations and restarts the services.
set -euo pipefail
cd "$(dirname "$0")"

docker compose build
docker compose run --rm api alembic upgrade head
docker compose run --rm airflow-apiserver airflow db migrate
docker compose up --detach --wait
docker image prune --force
