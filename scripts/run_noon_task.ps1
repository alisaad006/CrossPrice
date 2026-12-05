<#
What the Windows scheduled task "CrossPrice Noon scraper" runs every morning:
scrape Noon with your real Chrome and upload to Bronze (MinIO on localhost:9000).
Airflow (task wait_noon_bronze) picks the file up and continues to Silver and Gold.
Log: debug\noon_task.log (ignored by git). Needs Docker Desktop running (MinIO); waits up to 10 min for it.
#>
$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root
$Log = Join-Path $Root "debug\noon_task.log"
New-Item -ItemType Directory -Force (Split-Path $Log) | Out-Null
"==== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') start" | Out-File -Append -Encoding utf8 $Log
$Python = if ($env:CROSSPRICE_PYTHON) { $env:CROSSPRICE_PYTHON } else { "python" }
# Right after sign-in Docker may still be starting (the "CrossPrice startup" task starts it):
# wait up to 10 minutes for MinIO, so the upload does not fail and lose the day.
for ($i = 0; $i -lt 60; $i++) {
    try { Invoke-WebRequest -UseBasicParsing "http://localhost:9000/minio/health/live" -TimeoutSec 5 | Out-Null; break }
    catch { if ($i -eq 0) { "MinIO not up yet, waiting (max 10 min)" | Out-File -Append -Encoding utf8 $Log }; Start-Sleep -Seconds 10 }
}
# -u: write each line to the log at once (a hung run used to leave the log empty).
# A normal run takes ~10 min; after 40 min it is stuck (Chrome hanging): kill it and its Chrome windows,
# so the log says what happened and tomorrow's run starts clean.
$MaxMinutes = 40
$proc = Start-Process -FilePath "cmd.exe" -PassThru -WindowStyle Minimized -WorkingDirectory $Root `
    -ArgumentList "/c `"`"$Python`" -u scripts\run_noon_ingestion.py >> `"$Log`" 2>&1`""
$null = $proc.Handle   # keep the handle, or ExitCode comes back empty
if (-not $proc.WaitForExit($MaxMinutes * 60 * 1000)) {
    taskkill /PID $proc.Id /T /F | Out-Null
    Start-Sleep -Seconds 3
    "Noon run stuck for $MaxMinutes min - killed it (and its Chrome)" | Out-File -Append -Encoding utf8 $Log
    $code = 124
} else {
    $code = $proc.ExitCode
}
"==== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') exit $code" | Out-File -Append -Encoding utf8 $Log
exit $code
