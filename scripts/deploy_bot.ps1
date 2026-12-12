<#
Publish the WhatsApp bot to Vercel with today's prices, so it answers while this PC is off.

  1. exports today's prices from Gold (scripts/bot_snapshot.py, run inside crossprice-api)
  2. builds a small folder debug\crossprice-bot: main.py (= bot/app.py), assistant\ (the same model
     as the website), transform\cleaning.py, snapshot.json, requirements.txt
  3. vercel deploy --prod, with the WhatsApp settings from .env as the bot's environment

Usage (project root, PowerShell):   .\scripts\deploy_bot.ps1
Only if Gold has a newer day:       .\scripts\deploy_bot.ps1 -IfChanged   (what the scheduled task runs)
Every morning by itself:            .\scripts\schedule_bot_update.ps1
Needs in .env: WHATSAPP_TOKEN, WHATSAPP_PHONE_ID, WHATSAPP_VERIFY_TOKEN, VERCEL_TOKEN
(optional WHATSAPP_APP_SECRET). Needs: Docker running (crossprice-api) and `npm install -g vercel`.
Never touches Bronze/Silver/Gold, MinIO or git. Docs: docs/whatsapp_bot.md
#>
param([switch]$IfChanged)
$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root

# ---- .env --------------------------------------------------------------------------------
$Vars = @{}
foreach ($line in Get-Content (Join-Path $Root ".env")) {
    if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$' -and $Matches[2] -ne "") {
        $Vars[$Matches[1]] = $Matches[2].Trim('"').Trim("'")
    }
}
foreach ($k in @("WHATSAPP_TOKEN", "WHATSAPP_PHONE_ID", "WHATSAPP_VERIFY_TOKEN", "VERCEL_TOKEN")) {
    if (-not $Vars[$k]) { throw "$k is missing in .env (see docs/whatsapp_bot.md)" }
}
if (-not (Get-Command vercel -ErrorAction SilentlyContinue)) { throw "Vercel CLI not found. Run: npm install -g vercel" }
$running = docker ps --filter "name=^crossprice-api$" --format "{{.Names}}"
if ($running -ne "crossprice-api") { throw "crossprice-api is not running. Start the project first: docker compose up -d" }

# ---- 1. today's prices -------------------------------------------------------------------
$Build = Join-Path $Root "debug\crossprice-bot"          # debug\ is ignored by git
New-Item -ItemType Directory -Force $Build | Out-Null
Get-ChildItem $Build -Force | Where-Object { $_.Name -ne ".vercel" } | Remove-Item -Recurse -Force   # keep the Vercel link
New-Item -ItemType Directory -Force (Join-Path $Build "assistant"), (Join-Path $Build "transform") | Out-Null

Write-Host "[bot] 1/3 exporting today's prices from Gold" -ForegroundColor Cyan
docker cp scripts/bot_snapshot.py crossprice-api:/tmp/bot_snapshot.py | Out-Null
docker exec -w /app -e PYTHONPATH=/app crossprice-api python /tmp/bot_snapshot.py /tmp/snapshot.json
if ($LASTEXITCODE -ne 0) { throw "export failed (is Trino up? try http://localhost:8000/api/health)" }
docker cp crossprice-api:/tmp/snapshot.json (Join-Path $Build "snapshot.json") | Out-Null
# 4 Dec 2026: the task runs every 2 hours; deploy only when phones or laptops have a newer day than the last deploy
$Version = (docker exec crossprice-api cat /tmp/snapshot.json.version) -join ""
$Stamp = Join-Path $Root "debug\bot_deployed_version.txt"
$Last = if (Test-Path $Stamp) { (Get-Content $Stamp -Raw).Trim() } else { "" }
if ($IfChanged -and $Version -eq $Last) {
    Write-Host "[bot] $(Get-Date -Format 'yyyy-MM-dd HH:mm') prices unchanged ($Version): nothing to deploy"
    exit 0
}

# ---- 2. the bot folder -------------------------------------------------------------------
Write-Host "[bot] 2/3 building the bot folder" -ForegroundColor Cyan
docker cp crossprice-api:/app/api/assistant/model.npz (Join-Path $Build "assistant\model.npz") | Out-Null
foreach ($f in @("__init__", "answer", "answer_laptops", "catalog", "data", "data_laptops", "eval_v2", "laptops", "model", "nlu", "text", "vocab")) {
    Copy-Item "api\assistant\$f.py" (Join-Path $Build "assistant\$f.py")
}
Copy-Item "transform\cleaning.py" (Join-Path $Build "transform\cleaning.py")
Set-Content -Encoding ascii (Join-Path $Build "transform\__init__.py") ""
Copy-Item "bot\app.py" (Join-Path $Build "main.py")
Set-Content -Encoding ascii (Join-Path $Build "requirements.txt") "fastapi==0.165.0`nnumpy==2.5.3"

# ---- 3. deploy ---------------------------------------------------------------------------
Write-Host "[bot] 3/3 deploying to Vercel" -ForegroundColor Cyan
$EnvArgs = @()
foreach ($k in @("WHATSAPP_TOKEN", "WHATSAPP_PHONE_ID", "WHATSAPP_VERIFY_TOKEN", "WHATSAPP_APP_SECRET")) {
    if ($Vars[$k]) { $EnvArgs += @("--env", "$k=$($Vars[$k])") }
}
Push-Location $Build
# Vercel CLI prints its progress on stderr; with "Stop", Windows PowerShell 5 would treat the first line as an error
$ErrorActionPreference = "Continue"
try {
    $out = vercel deploy --prod --yes --token $Vars["VERCEL_TOKEN"] @EnvArgs 2>&1
    $code = $LASTEXITCODE
} finally { Pop-Location; $ErrorActionPreference = "Stop" }
$out | ForEach-Object { "$_" } | Where-Object { $_ -notmatch [regex]::Escape($Vars["VERCEL_TOKEN"]) } | Write-Host
if ($code -ne 0) { throw "vercel deploy failed (exit $code)" }
Set-Content -Encoding ascii $Stamp $Version

$url = ($out | ForEach-Object { "$_" } | Select-String -Pattern 'https://\S+\.vercel\.app' -AllMatches |
        ForEach-Object { $_.Matches.Value } | Select-Object -Last 1)
Write-Host ""
Write-Host "[bot] deployed: $url" -ForegroundColor Green
Write-Host "[bot] Meta > WhatsApp > Configuration > Callback URL:  https://crossprice-bot.vercel.app/webhook" -ForegroundColor Green
Write-Host "[bot] (if Vercel gave the project another address, use that one + /webhook)"
