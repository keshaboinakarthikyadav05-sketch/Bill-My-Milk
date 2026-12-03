#!/usr/bin/env bash
set -euo pipefail

# Usage: TARGET_DATABASE_URL="postgresql://..." ./scripts/restore_postgres.sh <backup_file.dump>
BACKUP_FILE="${1:-}"
if [[ -z "$BACKUP_FILE" || ! -f "$BACKUP_FILE" ]]; then
  echo "ERROR: Valid backup .dump file path required." >&2
  exit 1
fi
if [[ -z "${TARGET_DATABASE_URL:-}" ]]; then
  echo "ERROR: TARGET_DATABASE_URL is required." >&2
  exit 1
fi

if [[ -f "${BACKUP_FILE}.sha256" ]]; then
  sha256sum -c "${BACKUP_FILE}.sha256"
fi

echo "Restoring ${BACKUP_FILE} into TARGET_DATABASE_URL..."
pg_restore --clean --if-exists --no-owner --no-privileges --dbname="$TARGET_DATABASE_URL" "$BACKUP_FILE"
echo "Restore complete. Verify table counts and run: flask --app wsgi:app db current"
