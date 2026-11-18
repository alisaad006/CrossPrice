#!/usr/bin/env bash
# Run a Spark job from this project inside the Spark container (Linux / Mac / Git Bash).
# Same behaviour as scripts/run_spark_job.ps1:
#   1. copies spark_jobs/, transform/ and config/ into the container
#   2. passes the values from .env as environment variables
#   3. runs spark-submit there
#
# Usage (from anywhere):
#   ./scripts/run_spark_job.sh spark_jobs/bronze_to_silver.py --date 2026-11-17
#   ./scripts/run_spark_job.sh spark_jobs/bronze_to_silver.py --all
set -euo pipefail
export MSYS_NO_PATHCONV=1   # Git Bash on Windows: keep /tmp/... paths as they are

if [ $# -lt 1 ]; then
    echo "usage: $0 <job file> [job args...]" >&2
    exit 2
fi
JOB_FILE="$1"; shift

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REMOTE=/tmp/crossprice
ENV_FILE="$ROOT/.env"
[ -f "$ENV_FILE" ] || { echo ".env not found in $ROOT (copy .env.example to .env)" >&2; exit 1; }
[ -f "$ROOT/$JOB_FILE" ] || { echo "Job file not found: $JOB_FILE" >&2; exit 1; }

# ---- read .env (KEY=VALUE lines, comments and empty values skipped) ----------------
ENV_ARGS=()
CONTAINER=crossprice-spark
MASTER='local[*]'
ENDPOINT='(not set - default http://minio:9000)'
while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"                                   # files saved on Windows
    [[ "$line" =~ ^[[:space:]]*([A-Za-z_][A-Za-z0-9_]*)[[:space:]]*=[[:space:]]*(.*)$ ]] || continue
    key="${BASH_REMATCH[1]}"
    value="${BASH_REMATCH[2]}"
    value="${value%"${value##*[![:space:]]}"}"             # trim right
    value="${value#\"}"; value="${value%\"}"; value="${value#\'}"; value="${value%\'}"
    [ -n "$value" ] || continue
    ENV_ARGS+=(-e "$key=$value")
    case "$key" in
        SPARK_CONTAINER) CONTAINER="$value" ;;
        SPARK_MASTER) MASTER="$value" ;;
        SPARK_MINIO_ENDPOINT) ENDPOINT="$value" ;;
    esac
done < "$ENV_FILE"
ENV_ARGS+=(-e "PYTHONPATH=$REMOTE")

if [ "$(docker ps --filter "name=^${CONTAINER}$" --format '{{.Names}}')" != "$CONTAINER" ]; then
    echo "Container '$CONTAINER' is not running. Start it first: docker compose up -d" >&2
    exit 1
fi

# ---- copy the code into the container (fresh copy every run) ----------------------
echo "[run_spark_job] copying code to ${CONTAINER}:${REMOTE}"
docker exec -u root -w / "$CONTAINER" rm -rf "$REMOTE"
docker exec -u root -w / "$CONTAINER" mkdir -p "$REMOTE"
for folder in spark_jobs transform config; do
    [ -d "$ROOT/$folder" ] && docker cp "$ROOT/$folder" "${CONTAINER}:${REMOTE}/${folder}" >/dev/null
done
docker exec -u root -w / "$CONTAINER" chmod -R a+rwX "$REMOTE"

# ---- S3A jars: baked into crossprice-spark; on other containers fall back to --packages
PACKAGES_ARG=""
if ! docker exec -w / "$CONTAINER" bash -lc 'ls ${SPARK_HOME:-/opt/spark}/jars | grep -q hadoop-aws-'; then
    PACKAGES_ARG="--packages org.apache.hadoop:hadoop-aws:3.4.2,software.amazon.awssdk:bundle:2.29.52"
fi

echo "[run_spark_job] SPARK_MINIO_ENDPOINT = $ENDPOINT"
echo "[run_spark_job] $CONTAINER -> spark-submit --master $MASTER $JOB_FILE $*"

JOB_REMOTE="$REMOTE/${JOB_FILE//\\//}"
QUOTED_ARGS=""
for a in "$@"; do QUOTED_ARGS+=" $(printf '%q' "$a")"; done

docker exec "${ENV_ARGS[@]}" -w "$REMOTE" "$CONTAINER" bash -lc \
    "\${SPARK_HOME:-/opt/spark}/bin/spark-submit --master '$MASTER' --conf spark.log.level=WARN $PACKAGES_ARG $JOB_REMOTE$QUOTED_ARGS"
