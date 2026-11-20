#!/usr/bin/env bash
# Create (or refresh) the four Gold views in Trino from warehouse/views/*.sql.
#   ./scripts/create_gold_views.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CONTAINER=trino

if [ "$(docker ps --filter "name=^${CONTAINER}$" --format '{{.Names}}')" != "$CONTAINER" ]; then
  echo "Container '$CONTAINER' is not running. Start it first: docker compose up -d" >&2
  exit 1
fi

failed=()
for file in "$ROOT"/warehouse/views/*.sql; do
  echo "[views] $(basename "$file")"
  if ! docker exec -i "$CONTAINER" trino --catalog iceberg --schema gold < "$file"; then
    failed+=("$(basename "$file")")
  fi
done

if [ ${#failed[@]} -gt 0 ]; then
  echo "[views] FAILED: ${failed[*]}" >&2
  exit 1
fi
echo "[views] all views created in iceberg.gold"
