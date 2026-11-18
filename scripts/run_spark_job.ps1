<#
Run a Spark job from this project inside the Spark container.

You edit the code in VS Code; this script:
  1. copies spark_jobs/, transform/ and config/ into the container
  2. passes the values from .env as environment variables
  3. runs spark-submit there

Usage (from the project root, in PowerShell):
    .\scripts\run_spark_job.ps1 spark_jobs/bronze_to_silver.py --date 2026-11-17
    .\scripts\run_spark_job.ps1 spark_jobs/bronze_to_silver.py --all
(Linux / Mac: ./scripts/run_spark_job.sh with the same arguments.)

Settings in .env:
    SPARK_CONTAINER=crossprice-spark        (from docker-compose; or worker4 for the bdss cluster)
    SPARK_MASTER=local[*]                   (or "yarn" on the bdss cluster)
    SPARK_MINIO_ENDPOINT=http://minio:9000  (worker4: http://host.docker.internal:9000)
#>

param(
    [Parameter(Mandatory = $true, Position = 0)][string]$JobFile,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$JobArgs
)

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
$Remote = "/tmp/crossprice"
$Packages = "org.apache.hadoop:hadoop-aws:3.4.2,software.amazon.awssdk:bundle:2.29.52"

# ---- read .env ----------------------------------------------------------------
$EnvFile = Join-Path $Root ".env"
if (-not (Test-Path $EnvFile)) { throw ".env not found in $Root" }
$Vars = @{}
foreach ($line in Get-Content $EnvFile) {
    if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$' -and $Matches[2] -ne "") {
        $Vars[$Matches[1]] = $Matches[2].Trim('"').Trim("'")
    }
}
$Container = if ($Vars["SPARK_CONTAINER"]) { $Vars["SPARK_CONTAINER"] } else { "crossprice-spark" }
$Master    = if ($Vars["SPARK_MASTER"])    { $Vars["SPARK_MASTER"] }    else { "local[*]" }

# ---- checks -------------------------------------------------------------------
$JobPath = Join-Path $Root $JobFile
if (-not (Test-Path $JobPath)) { throw "Job file not found: $JobFile" }
$running = docker ps --filter "name=^$Container$" --format "{{.Names}}"
if ($running -ne $Container) { throw "Container '$Container' is not running. Start it first: docker compose up -d" }

# ---- copy the code into the container (fresh copy every run) ------------------
# "-w /": the folder being replaced may be the container's working directory,
# and docker exec cannot start inside a folder that no longer exists.
Write-Host "[run_spark_job] copying code to ${Container}:$Remote" -ForegroundColor Cyan
docker exec -u root -w / $Container rm -rf $Remote | Out-Null
docker exec -u root -w / $Container mkdir -p $Remote | Out-Null
foreach ($folder in @("spark_jobs", "transform", "config")) {
    if (Test-Path (Join-Path $Root $folder)) {
        docker cp (Join-Path $Root $folder) "${Container}:$Remote/$folder" | Out-Null
    }
}
docker exec -u root -w / $Container chmod -R a+rwX $Remote | Out-Null

# ---- S3A jars: install once into Spark itself -----------------------------------
# With --packages, Spark re-copies the 600MB AWS SDK on every run (~20s, and noisy
# NullPointerException heartbeat errors while it copies). After the first download
# the jars are copied into $SPARK_HOME/jars once, and later runs skip --packages.
$JarState = docker exec -w / $Container bash -lc 'J=${SPARK_HOME:-/opt/spark}/jars; C=$HOME/.ivy2.5.2/jars; if ls $J | grep -q hadoop-aws-3.4.2; then echo installed; elif ls $C 2>/dev/null | grep -q hadoop-aws-3.4.2; then echo cached:$C; else echo missing; fi'
$JarState = ($JarState | Select-Object -Last 1).Trim()
if ($JarState -like "cached:*") {
    $CacheDir = $JarState.Substring(7)
    Write-Host "[run_spark_job] installing S3A jars into Spark (one time only)" -ForegroundColor Cyan
    docker exec -u root -w / $Container bash -lc "cp $CacheDir/*.jar `${SPARK_HOME:-/opt/spark}/jars/" | Out-Null
    $JarState = "installed"
}
$PackagesArg = if ($JarState -eq "installed") { "" } else { "--packages $Packages" }

# ---- run ----------------------------------------------------------------------
$EnvArgs = @()
foreach ($key in $Vars.Keys) { $EnvArgs += @("-e", "$key=$($Vars[$key])") }
$EnvArgs += @("-e", "PYTHONPATH=$Remote")

$Endpoint = if ($Vars["SPARK_MINIO_ENDPOINT"]) { $Vars["SPARK_MINIO_ENDPOINT"] } else { "(not set - default http://minio:9000)" }
Write-Host "[run_spark_job] SPARK_MINIO_ENDPOINT = $Endpoint" -ForegroundColor Cyan

$JobRemote = "$Remote/" + ($JobFile -replace '\\', '/')
$Submit = "`${SPARK_HOME:-/opt/spark}/bin/spark-submit --master '$Master' --conf spark.log.level=WARN $PackagesArg $JobRemote " + ($JobArgs -join " ")

Write-Host "[run_spark_job] $Container -> spark-submit --master $Master $JobFile $($JobArgs -join ' ')" -ForegroundColor Cyan
docker exec @EnvArgs -w $Remote $Container bash -lc $Submit
exit $LASTEXITCODE
