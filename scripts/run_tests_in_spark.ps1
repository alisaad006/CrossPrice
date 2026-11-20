<#
Run the pytest suite inside the Spark container (no local Java / PySpark / winutils needed).

What it does:
  1. copies spark_jobs/, transform/, config/, tests/, docs/ and warehouse/ into the container
  2. installs pytest in the container if it is missing (once per container)
  3. runs pytest there with RUN_SPARK_TESTS=1

Usage (from the project root, in PowerShell):
    .\scripts\run_tests_in_spark.ps1                                  # all tests except tests/test_bronze.py
    .\scripts\run_tests_in_spark.ps1 tests/test_gold.py tests/test_gold_contract.py
    .\scripts\run_tests_in_spark.ps1 tests/test_gold.py -k idempotent
    .\scripts\run_tests_in_spark.ps1 tests -x                         # stop at the first failure

Anything you pass is handed to pytest as it is. With no arguments the default is
"tests --ignore=tests/test_bronze.py -q" (the Bronze tests need the scraper packages,
which are not in the Spark image).

The container name comes from SPARK_CONTAINER in .env (default crossprice-spark).
The tests start their own small local Spark session in the container. They do not touch
MinIO, Iceberg or your real data.
#>

param(
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$PytestArgs
)

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
$Remote = "/tmp/crossprice"

# ---- container name from .env (same rule as run_spark_job.ps1) ------------------
$Container = "crossprice-spark"
$EnvFile = Join-Path $Root ".env"
if (Test-Path $EnvFile) {
    foreach ($line in Get-Content $EnvFile) {
        if ($line -match '^\s*SPARK_CONTAINER\s*=\s*(.*?)\s*$' -and $Matches[1] -ne "") {
            $Container = $Matches[1].Trim('"').Trim("'")
        }
    }
}

# ---- checks ---------------------------------------------------------------------
$running = docker ps --filter "name=^$Container$" --format "{{.Names}}"
if ($running -ne $Container) {
    throw "Container '$Container' is not running. Start it first: docker compose up -d"
}

# ---- copy the code into the container (fresh copy every run) --------------------
Write-Host "[run_tests] copying code to ${Container}:$Remote" -ForegroundColor Cyan
docker exec -u root -w / $Container rm -rf $Remote | Out-Null
docker exec -u root -w / $Container mkdir -p $Remote | Out-Null
foreach ($folder in @("spark_jobs", "transform", "config", "tests", "docs", "warehouse")) {
    $path = Join-Path $Root $folder
    if (Test-Path $path) {
        docker cp $path "${Container}:$Remote/$folder" | Out-Null
    }
}
docker exec -u root -w / $Container chmod -R a+rwX $Remote | Out-Null

# ---- pytest: install once -------------------------------------------------------
$ErrorActionPreference = "Continue"
docker exec -u root $Container python3 -c "import pytest" 2>$null | Out-Null
$hasPytest = ($LASTEXITCODE -eq 0)
$ErrorActionPreference = "Stop"

if (-not $hasPytest) {
    Write-Host "[run_tests] installing pytest in the container (one time only)" -ForegroundColor Cyan
    docker exec -u root $Container pip3 install --no-cache-dir pytest | Out-Null
    if ($LASTEXITCODE -ne 0) {
        # newer Debian/Ubuntu pythons refuse system-wide pip installs without this flag
        docker exec -u root $Container pip3 install --no-cache-dir --break-system-packages pytest | Out-Null
    }
    if ($LASTEXITCODE -ne 0) { throw "Could not install pytest in the container (no internet from the container?)" }
}

# ---- run ------------------------------------------------------------------------
if (-not $PytestArgs -or $PytestArgs.Count -eq 0) {
    $PytestArgs = @("tests", "--ignore=tests/test_bronze.py", "-q")
}

# The image sets PYTHONPATH itself, which hides pyspark from plain python3, so add it back.
$Inner = 'export RUN_SPARK_TESTS=1 PYTHONPATH=/tmp/crossprice:/opt/spark/python:$(ls /opt/spark/python/lib/py4j-*.zip); ' +
         'python3 -m pytest -p no:cacheprovider ' + ($PytestArgs -join " ")

Write-Host "[run_tests] $Container -> pytest $($PytestArgs -join ' ')" -ForegroundColor Cyan
docker exec -u root -w $Remote $Container bash -c $Inner
exit $LASTEXITCODE
