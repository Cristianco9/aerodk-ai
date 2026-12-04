#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${AERODK_ENV_FILE:-$ROOT_DIR/.env.production}"
BACKUP_DIR="${AERODK_BACKUP_DIR:-$ROOT_DIR/backups}"
COMPOSE=(docker compose --env-file "$ENV_FILE" -f "$ROOT_DIR/docker-compose.yml" -f "$ROOT_DIR/docker-compose.production.yml")

if [[ ! -f "$ENV_FILE" ]]; then
  echo "Production environment file not found: $ENV_FILE" >&2
  exit 2
fi
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

running_services="$("${COMPOSE[@]}" ps --status running --services backend worker)"
if [[ -n "$running_services" ]]; then
  echo "Stop backend and worker before a consistent backup. Running: ${running_services//$'\n'/, }" >&2
  exit 2
fi

timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
archive="$BACKUP_DIR/aerodk-$timestamp.tar.gz"
if [[ -e "$archive" ]]; then
  echo "Backup already exists: $archive" >&2
  exit 2
fi
stage="$(mktemp -d "$BACKUP_DIR/.aerodk-backup.XXXXXXXX")"
cleanup() { rm -rf "$stage"; }
trap cleanup EXIT INT TERM
umask 077

"${COMPOSE[@]}" exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$stage/database.dump"
"${COMPOSE[@]}" run --rm --no-deps --user 0 --entrypoint sh backend \
  -c 'tar -C /app/private_media -cf - .' > "$stage/private-files.tar"
test -s "$stage/database.dump"
test -s "$stage/private-files.tar"
(cd "$stage" && shasum -a 256 database.dump private-files.tar > SHA256SUMS)
{
  printf 'created_at_utc=%s\n' "$timestamp"
  printf 'git_revision=%s\n' "$(git -C "$ROOT_DIR" rev-parse HEAD 2>/dev/null || echo unknown)"
  printf 'contents=PostgreSQL custom dump and private dataset/model files\n'
} > "$stage/metadata.txt"
(cd "$stage" && tar -czf "$archive" database.dump private-files.tar SHA256SUMS metadata.txt)
chmod 600 "$archive"
echo "Production backup written: $archive"
echo "Encrypt and copy it to protected off-host storage; no retention policy is applied by this script."
