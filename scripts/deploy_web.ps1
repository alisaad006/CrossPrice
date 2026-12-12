<#
Put the website online: the API on Vercel (reads Supabase) and the React site on Vercel (calls that API).

    .\scripts\deploy_web.ps1             API, then site
    .\scripts\deploy_web.ps1 -ApiOnly    after a change in api\ (or a new assistant model)
    .\scripts\deploy_web.ps1 -SiteOnly   after a change in frontend\

Prices do NOT need a redeploy: Airflow publishes Gold to Supabase every day (task publish_supabase) and the
live API reads Supabase. Redeploy only when the code changes.

  1. API  -> debug\crossprice-api  (FastAPI + the assistant + its model), env DATA_BACKEND=postgres,
            DATABASE_URL = Supabase transaction pooler, logged in as crossprice_reader (SELECT only)
  2. site -> npm run build, then debug\crossprice (the built files + vercel.json: /api/* is forwarded to the API,
            so the browser talks to one address and needs no CORS)

Needs in .env: VERCEL_TOKEN, SUPABASE_DB_URL, SUPABASE_READER_PASSWORD (run scripts\publish_supabase.ps1 once
first: it creates the tables and the reader login). Optional: WEB_API_URL (if Vercel gave the API another
address than https://crossprice-api.vercel.app). Needs: Docker (crossprice-api, for the trained model),
Node (frontend\node_modules) and `npm install -g vercel`. Never touches git, Bronze/Silver/Gold or MinIO.
Docs: docs/live_site.md
#>
param([switch]$ApiOnly, [switch]$SiteOnly)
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
if (-not $Vars["VERCEL_TOKEN"]) { throw "VERCEL_TOKEN is missing in .env" }
if (-not (Get-Command vercel -ErrorAction SilentlyContinue)) { throw "Vercel CLI not found. Run: npm install -g vercel" }
$Secrets = @($Vars["VERCEL_TOKEN"], $Vars["SUPABASE_DB_URL"], $Vars["SUPABASE_READER_PASSWORD"]) | Where-Object { $_ }

function Deploy($folder, [string[]]$envArgs) {
    Push-Location $folder
    $ErrorActionPreference = "Continue"      # the Vercel CLI prints progress on stderr
    try {
        $out = vercel deploy --prod --yes --token $Vars["VERCEL_TOKEN"] @envArgs 2>&1
        $code = $LASTEXITCODE
    } finally { Pop-Location; $ErrorActionPreference = "Stop" }
    foreach ($l in $out) {
        $t = "$l"
        foreach ($s in $Secrets) { $t = $t.Replace($s, "***") }
        Write-Host $t
    }
    if ($code -ne 0) { throw "vercel deploy failed in $folder (exit $code)" }
    $aliased = $out | ForEach-Object { "$_" } | Where-Object { $_ -match 'Aliased' } |
               Select-String -Pattern 'https://\S+\.vercel\.app' | ForEach-Object { $_.Matches[0].Value } | Select-Object -Last 1
    return $aliased
}

function Fresh($folder) {
    New-Item -ItemType Directory -Force $folder | Out-Null
    Get-ChildItem $folder -Force | Where-Object { $_.Name -ne ".vercel" } | Remove-Item -Recurse -Force   # keep the Vercel link
}

# The live API logs in as crossprice_reader through the transaction pooler (port 6543, made for serverless).
function ReaderUrl($url, $password) {
    if ($url -notmatch '^(postgres(?:ql)?://)([^:@/]+)(?::[^@]*)?@([^:/?]+)(?::(\d+))?(/.*)?$') {
        throw "SUPABASE_DB_URL does not look like postgresql://user:password@host:port/postgres"
    }
    $scheme, $user, $hostName, $port, $rest = $Matches[1], $Matches[2], $Matches[3], $Matches[4], $Matches[5]
    $suffix = if ($user -match '^postgres(\..+)$') { $Matches[1] } else { "" }     # pooler logins: user.projectref
    if ($hostName -like "*pooler.supabase.com") { $port = "6543" }
    if (-not $port) { $port = "5432" }
    if (-not $rest) { $rest = "/postgres" }
    return "$scheme" + "crossprice_reader$suffix" + ":" + [uri]::EscapeDataString($password) + "@" + $hostName + ":" + $port + $rest
}

$ApiUrl = if ($Vars["WEB_API_URL"]) { $Vars["WEB_API_URL"].TrimEnd("/") } else { "https://crossprice-api.vercel.app" }

# ---- 1. API ------------------------------------------------------------------------------
if (-not $SiteOnly) {
    foreach ($k in @("SUPABASE_DB_URL", "SUPABASE_READER_PASSWORD")) {
        if (-not $Vars[$k]) { throw "$k is missing in .env (see docs/live_site.md)" }
    }
    $running = docker ps --filter "name=^crossprice-api$" --format "{{.Names}}"
    if ($running -ne "crossprice-api") { throw "crossprice-api is not running (it holds the trained model). Run: docker compose up -d" }

    Write-Host "[web] 1/2 building the API folder" -ForegroundColor Cyan
    $Build = Join-Path $Root "debug\crossprice-api"           # debug\ is ignored by git
    Fresh $Build
    # the package goes under lib\ : a top-level folder named api\ means something else to Vercel
    $Lib = Join-Path $Build "lib"
    New-Item -ItemType Directory -Force (Join-Path $Lib "api\assistant"), (Join-Path $Lib "transform") | Out-Null
    foreach ($f in @("__init__", "config", "db", "main", "repository")) { Copy-Item "api\$f.py" (Join-Path $Lib "api\$f.py") }
    foreach ($f in @("__init__", "answer", "answer_laptops", "catalog", "laptops", "model", "nlu", "text", "vocab")) {
        Copy-Item "api\assistant\$f.py" (Join-Path $Lib "api\assistant\$f.py")
    }
    docker cp crossprice-api:/app/api/assistant/model.npz (Join-Path $Lib "api\assistant\model.npz") | Out-Null
    Copy-Item "transform\cleaning.py" (Join-Path $Lib "transform\cleaning.py")
    Set-Content -Encoding ascii (Join-Path $Lib "transform\__init__.py") ""
    Set-Content -Encoding ascii (Join-Path $Build "main.py") @'
"""CrossPrice API on Vercel: the same FastAPI app as in Docker, reading the Gold copy in Supabase."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib"))
os.environ.setdefault("DATA_BACKEND", "postgres")

from api.main import app  # noqa: E402,F401
'@
    Set-Content -Encoding ascii (Join-Path $Build "requirements.txt") "fastapi==0.165.0`nnumpy==2.5.3`npsycopg[binary]==3.3.10"

    Write-Host "[web] deploying the API to Vercel" -ForegroundColor Cyan
    $envArgs = @("--env", "DATA_BACKEND=postgres",
                 "--env", "DATABASE_URL=$(ReaderUrl $Vars['SUPABASE_DB_URL'] $Vars['SUPABASE_READER_PASSWORD'])",
                 "--env", "TRUST_PROXY=1", "--env", "API_CACHE_SECONDS=300")
    foreach ($k in @("DATA_FROM", "ASK_PER_MINUTE")) { if ($Vars.ContainsKey($k)) { $envArgs += @("--env", "$k=$($Vars[$k])") } }
    $alias = Deploy $Build $envArgs
    if ($alias -and -not $Vars["WEB_API_URL"]) { $ApiUrl = $alias }
    Write-Host "[web] API: $ApiUrl/api/docs" -ForegroundColor Green
    try {
        $h = Invoke-RestMethod "$ApiUrl/api/health" -TimeoutSec 60
        Write-Host "[web] API health: $($h.status), latest day $($h.latest_date)" -ForegroundColor Green
    } catch { Write-Warning "API health check failed: $($_.Exception.Message). Has scripts\publish_supabase.ps1 run?" }
}

# ---- 2. site -----------------------------------------------------------------------------
if (-not $ApiOnly) {
    Write-Host "[web] 2/2 building the website" -ForegroundColor Cyan
    Push-Location frontend
    $env:VITE_API_BASE_URL = "/api"; $env:VITE_DATA_MODE = "api"
    $ErrorActionPreference = "Continue"
    try { npm run build; $code = $LASTEXITCODE } finally {
        Pop-Location; $ErrorActionPreference = "Stop"
        Remove-Item Env:VITE_API_BASE_URL, Env:VITE_DATA_MODE -ErrorAction SilentlyContinue
    }
    if ($code -ne 0) { throw "npm run build failed (exit $code)" }

    $Site = Join-Path $Root "debug\crossprice"
    Fresh $Site
    Copy-Item "frontend\dist\*" $Site -Recurse
    @{ rewrites = @(
        @{ source = "/api/:path*"; destination = "$ApiUrl/api/:path*" },   # one address for the browser
        @{ source = "/(.*)"; destination = "/index.html" }                 # React routes (/phones, /product/...)
    ) } | ConvertTo-Json -Depth 4 | Set-Content -Encoding ascii (Join-Path $Site "vercel.json")

    Write-Host "[web] deploying the site to Vercel" -ForegroundColor Cyan
    $siteUrl = Deploy $Site @()
    if (-not $siteUrl) { $siteUrl = "https://crossprice.vercel.app" }
    Write-Host ""
    Write-Host "[web] website: $siteUrl" -ForegroundColor Green
    try {
        $h = Invoke-RestMethod "$siteUrl/api/health" -TimeoutSec 60
        Write-Host "[web] site -> API -> Supabase: $($h.status), latest day $($h.latest_date)" -ForegroundColor Green
    } catch { Write-Warning "the site could not reach the API through /api: $($_.Exception.Message)" }
}
