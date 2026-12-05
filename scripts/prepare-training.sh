#!/bin/sh
set -eu

ROOT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
cd "$ROOT_DIR"

docker compose up --build -d --wait
docker compose exec backend python manage.py prepare_orbital_training "$@"
