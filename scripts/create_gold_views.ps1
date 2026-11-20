<#
Create (or refresh) the four Gold views in Trino from warehouse/views/*.sql.
Run after the first successful silver_to_gold.py run; re-run whenever a view file changes.

    .\scripts\create_gold_views.ps1

Then check:
    docker exec -it trino trino --execute "SHOW TABLES FROM iceberg.gold"
#>

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
$Container = "trino"

$running = docker ps --filter "name=^$Container$" --format "{{.Names}}"
if ($running -ne $Container) { throw "Container '$Container' is not running. Start it first: docker compose up -d" }

$failed = @()
foreach ($file in Get-ChildItem (Join-Path $Root "warehouse\views") -Filter "*.sql" | Sort-Object Name) {
    Write-Host "[views] $($file.Name)" -ForegroundColor Cyan
    Get-Content $file.FullName -Raw | docker exec -i $Container trino --catalog iceberg --schema gold
    if ($LASTEXITCODE -ne 0) { $failed += $file.Name }
}

if ($failed.Count -gt 0) {
    Write-Host "[views] FAILED: $($failed -join ', ')" -ForegroundColor Red
    exit 1
}
Write-Host "[views] all views created in iceberg.gold" -ForegroundColor Green
