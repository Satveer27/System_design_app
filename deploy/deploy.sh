#!/usr/bin/env bash
# Runs on the server, from a checkout of the commit to deploy.
# Builds the API image, runs the migrations and restarts the services.
set -euo pipefail
cd "$(dirname "$0")"

docker compose build api
docker compose run --rm api alembic upgrade head
docker compose up --detach --wait
docker image prune --force
