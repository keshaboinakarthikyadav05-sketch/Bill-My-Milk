#!/usr/bin/env bash
set -euo pipefail

# Usage: DATABASE_URL="postgresql://..." ./scripts/backup_postgres.sh [output_dir]
OUT_DIR="${1:-./backups}"
mkdir -p "$OUT_DIR"

if [[ -z "${DATABASE_URL:-}" ]]; then
  echo "ERROR: DATABASE_URL is required." >&2
  exit 1
fi

TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${OUT_DIR}/dairyflow_${TIMESTAMP}.dump"

echo "Creating compressed PostgreSQL custom-format backup: ${OUT_FILE}"
pg_dump "$DATABASE_URL" --format=custom --no-owner --no-privileges --file="$OUT_FILE"
sha256sum "$OUT_FILE" > "${OUT_FILE}.sha256"
echo "Backup complete and checksum recorded."
