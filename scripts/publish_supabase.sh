#!/usr/bin/env bash
# Publish today's Gold tables to Supabase (the live website's database). Airflow task publish_supabase runs this
# after Gold; by hand (Git Bash / WSL):  bash scripts/publish_supabase.sh   (PowerShell: scripts/publish_supabase.ps1)
#
# Runs scripts/publish_supabase.py inside crossprice-api (it has the Trino and Postgres clients).
# The connection string comes from .env and is passed by name only (never printed, never on a command line).
# Exit 99 = SUPABASE_DB_URL not set: Airflow marks the task skipped, not failed.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$(command -v python3 || command -v python)"

eval "$(cd "$ROOT" && "$PY" - <<'EOF'
import shlex
from dotenv import dotenv_values
v = dotenv_values(".env")
for k in ("SUPABASE_DB_URL", "SUPABASE_READER_PASSWORD"):
    print(f"export {k}={shlex.quote((v.get(k) or '').strip())}")
EOF
)"

if [ -z "${SUPABASE_DB_URL}" ]; then
  echo "[publish] SUPABASE_DB_URL is not set in .env: skipped (see docs/live_site.md)"
  exit 99
fi
docker cp "$ROOT/scripts/publish_supabase.py" crossprice-api:/tmp/publish_supabase.py
docker exec -w /app -e PYTHONPATH=/app -e SUPABASE_DB_URL -e SUPABASE_READER_PASSWORD \
  crossprice-api python /tmp/publish_supabase.py
