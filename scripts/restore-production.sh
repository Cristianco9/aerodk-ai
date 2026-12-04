#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "Usage: $0 --verify ARCHIVE | --confirm ARCHIVE" >&2
  echo "--verify checks archive contents and checksums without changing services." >&2
  echo "--confirm destructively replaces the production database and private files." >&2
}

if [[ $# -ne 2 || ( "$1" != "--verify" && "$1" != "--confirm" ) ]]; then
  usage
  exit 2
fi
mode="$1"
archive="$(cd "$(dirname "$2")" && pwd)/$(basename "$2")"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${AERODK_ENV_FILE:-$ROOT_DIR/.env.production}"
COMPOSE=(docker compose --env-file "$ENV_FILE" -f "$ROOT_DIR/docker-compose.yml" -f "$ROOT_DIR/docker-compose.production.yml")

if [[ ! -f "$ENV_FILE" || ! -f "$archive" ]]; then
  echo "Production environment file or backup archive is missing." >&2
  exit 2
fi

stage="$(mktemp -d)"
cleanup() { rm -rf "$stage"; }
trap cleanup EXIT INT TERM
tar -xzf "$archive" -C "$stage" -- database.dump private-files.tar SHA256SUMS metadata.txt
(cd "$stage" && shasum -a 256 -c SHA256SUMS)
test -s "$stage/database.dump"
test -s "$stage/private-files.tar"

if [[ "$mode" == "--verify" ]]; then
  tar -tf "$stage/private-files.tar" >/dev/null
  cat "$stage/metadata.txt"
  echo "Backup verified; no production resources were changed."
  exit 0
fi

running_services="$("${COMPOSE[@]}" ps --status running --services backend worker)"
if [[ -n "$running_services" ]]; then
  echo "Stop backend and worker before restore. Running: ${running_services//$'\n'/, }" >&2
  exit 2
fi

echo "This will replace the configured production database and every file in the private media volume."
echo "Restore archive: $archive"
read -r -p 'Type RESTORE to continue: ' confirmation
if [[ "$confirmation" != "RESTORE" ]]; then
  echo "Restore cancelled." >&2
  exit 2
fi

"${COMPOSE[@]}" exec -T db sh -c \
  'dropdb --force --if-exists -U "$POSTGRES_USER" "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB" && pg_restore --no-owner -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < "$stage/database.dump"
"${COMPOSE[@]}" run --rm --no-deps --user 0 --entrypoint sh backend -ec \
  'find /app/private_media -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +; tar -C /app/private_media -xf -' \
  < "$stage/private-files.tar"
echo "Restore completed. Verify application access and dataset/model artifacts before restarting backend and worker."
