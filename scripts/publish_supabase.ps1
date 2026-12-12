<#
Publish today's Gold tables to Supabase by hand (Airflow does it every day after Gold: task publish_supabase).

    .\scripts\publish_supabase.ps1

Needs in .env: SUPABASE_DB_URL (Supabase > Connect > Session pooler) and, for the live API's read-only login,
SUPABASE_READER_PASSWORD. Needs crossprice-api running and built with psycopg (docker compose up -d --build api).
Reads the lakehouse only; writes only the gold / gold_laptops schemas in Supabase, in one transaction.
Docs: docs/live_site.md
#>
$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root

$Vars = @{}
foreach ($line in Get-Content (Join-Path $Root ".env")) {
    if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$' -and $Matches[2] -ne "") {
        $Vars[$Matches[1]] = $Matches[2].Trim('"').Trim("'")
    }
}
if (-not $Vars["SUPABASE_DB_URL"]) { throw "SUPABASE_DB_URL is missing in .env (see docs/live_site.md)" }
if ($Vars["SUPABASE_DB_URL"] -notmatch '^postgres(ql)?://') {
    throw "SUPABASE_DB_URL in .env must start with postgresql:// (one line: SUPABASE_DB_URL=postgresql://..., the name only once)"
}
$running = docker ps --filter "name=^crossprice-api$" --format "{{.Names}}"
if ($running -ne "crossprice-api") { throw "crossprice-api is not running. Start the project first: docker compose up -d" }

# passed to docker by name only, so the secrets never appear on a command line or in the console
$env:SUPABASE_DB_URL = $Vars["SUPABASE_DB_URL"]
$env:SUPABASE_READER_PASSWORD = if ($Vars["SUPABASE_READER_PASSWORD"]) { $Vars["SUPABASE_READER_PASSWORD"] } else { "" }
try {
    docker cp scripts/publish_supabase.py crossprice-api:/tmp/publish_supabase.py | Out-Null
    docker exec -w /app -e PYTHONPATH=/app -e SUPABASE_DB_URL -e SUPABASE_READER_PASSWORD crossprice-api python /tmp/publish_supabase.py
    if ($LASTEXITCODE -ne 0) { throw "publish failed (exit $LASTEXITCODE)" }
} finally {
    Remove-Item Env:SUPABASE_DB_URL, Env:SUPABASE_READER_PASSWORD -ErrorAction SilentlyContinue
}
