<#
What the Windows scheduled task "CrossPrice Noon scraper" runs every morning:
scrape Noon with your real Chrome and upload to Bronze (MinIO on localhost:9000).
Airflow (task wait_noon_bronze) picks the file up and continues to Silver and Gold.
Log: debug\noon_task.log (ignored by git). Needs Docker Desktop running (MinIO).
#>
$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root
$Log = Join-Path $Root "debug\noon_task.log"
New-Item -ItemType Directory -Force (Split-Path $Log) | Out-Null
"==== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') start" | Out-File -Append -Encoding utf8 $Log
$Python = if ($env:CROSSPRICE_PYTHON) { $env:CROSSPRICE_PYTHON } else { "python" }
cmd /c "`"$Python`" scripts\run_noon_ingestion.py >> `"$Log`" 2>&1"
$code = $LASTEXITCODE
"==== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') exit $code" | Out-File -Append -Encoding utf8 $Log
exit $code
