<#
What the Windows scheduled task "CrossPrice startup" runs every time you sign in:
start Docker Desktop if it is not running, wait until Docker answers, then start the whole
project (docker compose up -d). Containers that are already up are left as they are.
So after the PC was off or asleep you don't have to open anything: Airflow runs today's
pipeline by itself (catchup=False runs the missed 07:30 run) and the Noon task uploads.
Log: debug\startup.log (ignored by git). Never stops, deletes or rebuilds anything.
#>
$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root
$Log = Join-Path $Root "debug\startup.log"
New-Item -ItemType Directory -Force (Split-Path $Log) | Out-Null
function Note($t) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $t" | Out-File -Append -Encoding utf8 $Log }
function DockerUp { cmd /c "docker info >nul 2>&1"; return $LASTEXITCODE -eq 0 }

Note "==== sign-in"
if (-not (DockerUp)) {
    $exe = Join-Path $env:ProgramFiles "Docker\Docker\Docker Desktop.exe"
    if (-not (Get-Process "Docker Desktop" -ErrorAction SilentlyContinue)) {
        if (Test-Path $exe) { Note "starting Docker Desktop"; Start-Process $exe }
        else { Note "Docker Desktop not found at $exe"; exit 1 }
    }
    for ($i = 0; $i -lt 60 -and -not (DockerUp); $i++) { Start-Sleep -Seconds 5 }   # up to 5 minutes
}
if (-not (DockerUp)) { Note "Docker did not answer after 5 minutes; giving up (open Docker Desktop by hand)"; exit 1 }
Note "Docker is up"

cmd /c "docker compose up -d >> `"$Log`" 2>&1"
Note "docker compose up -d -> exit $LASTEXITCODE"
cmd /c "docker ps --format ""{{.Names}}  {{.Status}}"" >> `"$Log`" 2>&1"
exit 0
