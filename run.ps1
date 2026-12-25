# =============================================================================
# run.ps1 – CommerceOps AI: clean build, Docker image build, and run
#
# Usage:
#   .\run.ps1               # lint + test + build images + start stack
#   .\run.ps1 -SkipTests    # skip pytest (faster iteration)
#   .\run.ps1 -Fresh        # rebuild all Docker images with --no-cache
#   .\run.ps1 -DownOnly     # stop all containers and exit
#   .\run.ps1 -Status       # show running containers and URLs
# =============================================================================
param(
    [switch]$SkipTests,
    [switch]$Fresh,
    [switch]$DownOnly,
    [switch]$Status
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ROOT = $PSScriptRoot

# ── Colour helpers ─────────────────────────────────────────────────
function Write-Step  { param($msg) Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Write-Ok    { param($msg) Write-Host "    [OK]  $msg" -ForegroundColor Green }
function Write-Warn  { param($msg) Write-Host "    [WARN] $msg" -ForegroundColor Yellow }
function Write-Fail  { param($msg) Write-Host "`n[FAILED] $msg" -ForegroundColor Red; exit 1 }

function Run {
    param([string[]]$Cmd, [string]$Dir = $ROOT)
    Push-Location $Dir
    try {
        & $Cmd[0] $Cmd[1..($Cmd.Length-1)]
        if ($LASTEXITCODE -ne 0) { Write-Fail "Command failed: $($Cmd -join ' ')" }
    } finally {
        Pop-Location
    }
}

function Show-Urls {
    Write-Host ""
    Write-Host "  ============================================================" -ForegroundColor Cyan
    Write-Host "   CommerceOps AI is running" -ForegroundColor Cyan -BackgroundColor DarkBlue
    Write-Host "  ============================================================" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "   Service              URL" -ForegroundColor White
    Write-Host "   ──────────────────────────────────────────────────────────"
    Write-Host "   React frontend    →  " -NoNewline; Write-Host "http://localhost:5173" -ForegroundColor Green
    Write-Host "   FastAPI backend   →  " -NoNewline; Write-Host "http://localhost:8000" -ForegroundColor Green
    Write-Host "   API docs          →  " -NoNewline; Write-Host "http://localhost:8000/docs" -ForegroundColor Green
    Write-Host "   Health check      →  " -NoNewline; Write-Host "http://localhost:8000/health" -ForegroundColor Green
    Write-Host "   Prometheus        →  " -NoNewline; Write-Host "http://localhost:9090" -ForegroundColor Green
    Write-Host "   Grafana           →  " -NoNewline; Write-Host "http://localhost:3000  (admin / admin)" -ForegroundColor Green
    Write-Host "   Phoenix traces    →  " -NoNewline; Write-Host "http://localhost:6006" -ForegroundColor Green
    Write-Host ""
    Write-Host "   Demo accounts" -ForegroundColor White
    Write-Host "   ──────────────────────────────────────────────────────────"
    Write-Host "   Employee :  employee@northpeak.local  /  DemoPassword!123"
    Write-Host "   Approver :  approver@northpeak.local  /  DemoPassword!123"
    Write-Host ""
    Write-Host "   Commands" -ForegroundColor White
    Write-Host "   ──────────────────────────────────────────────────────────"
    Write-Host "   Follow logs :  docker compose logs -f"
    Write-Host "   Stop stack  :  docker compose down"
    Write-Host "   Full reset  :  docker compose down -v"
    Write-Host "  ============================================================" -ForegroundColor Cyan
    Write-Host ""
}

# ── Status-only mode ───────────────────────────────────────────────
if ($Status) {
    docker compose ps
    Show-Urls
    exit 0
}

# ── Down-only mode ─────────────────────────────────────────────────
if ($DownOnly) {
    Write-Step "Stopping all containers"
    Run @("docker", "compose", "down", "--remove-orphans")
    Write-Ok "All containers stopped"
    exit 0
}

# ── Step 1: Prerequisites check ────────────────────────────────────
Write-Step "Step 1 - Checking prerequisites"

$requiredTools = @("docker", "python", "node", "npm")
foreach ($tool in $requiredTools) {
    if (Get-Command $tool -ErrorAction SilentlyContinue) {
        Write-Ok "$tool found"
    } else {
        Write-Warn "$tool not found - some steps will be skipped"
    }
}

$dockerCompose = docker compose version 2>&1
if ($LASTEXITCODE -eq 0) { Write-Ok "docker compose found" }
else { Write-Fail "Docker Compose v2 not found. Update Docker Desktop." }

# ── Step 2: .env setup ─────────────────────────────────────────────
Write-Step "Step 2 - Environment file"

if (-not (Test-Path "$ROOT\.env")) {
    Copy-Item "$ROOT\.env.example" "$ROOT\.env"
    Write-Warn ".env created from .env.example"

    # Auto-generate secrets
    $appSecret = python -c "import secrets; print(secrets.token_urlsafe(32))" 2>$null
    $jwtSecret = python -c "import secrets; print(secrets.token_urlsafe(32))" 2>$null
    if ($appSecret) {
        $content = Get-Content "$ROOT\.env" -Raw
        $content = $content -replace 'APP_SECRET=<generate-with-python-secrets>', "APP_SECRET=$appSecret"
        $content = $content -replace 'JWT_SECRET=<generate-with-python-secrets>',  "JWT_SECRET=$jwtSecret"
        $content | Set-Content "$ROOT\.env" -Encoding UTF8 -NoNewline
        Write-Ok "Auto-generated APP_SECRET and JWT_SECRET"
    }
} else {
    Write-Ok ".env already exists"
}

# ── Step 3: Python clean (remove caches) ───────────────────────────
Write-Step "Step 3 - Clean Python caches"

Get-ChildItem -Path "$ROOT\backend" -Recurse -Include "__pycache__", ".ruff_cache", ".pytest_cache" `
    -Directory -ErrorAction SilentlyContinue |
    ForEach-Object { Remove-Item $_.FullName -Recurse -Force -ErrorAction SilentlyContinue }
Get-ChildItem -Path "$ROOT\backend" -Recurse -Include "*.pyc", "*.pyo" `
    -ErrorAction SilentlyContinue |
    ForEach-Object { Remove-Item $_.FullName -Force -ErrorAction SilentlyContinue }
Write-Ok "Python caches cleaned"

# ── Step 4: Python lint ────────────────────────────────────────────
Write-Step "Step 4 - Python lint (ruff)"

$pythonOk = Get-Command python -ErrorAction SilentlyContinue
if ($pythonOk) {
    $venvPython = "$ROOT\backend\.venv\Scripts\python.exe"
    $pyExe = if (Test-Path $venvPython) { $venvPython } else { "python" }

    & $pyExe -m ruff check app tests scripts 2>&1 | ForEach-Object { Write-Host "    $_" }
    if ($LASTEXITCODE -ne 0) { Write-Fail "Lint failed - fix errors before building" }
    Write-Ok "Lint passed"
} else {
    Write-Warn "Python not on PATH - skipping lint"
}

# ── Step 5: Python tests ───────────────────────────────────────────
Write-Step "Step 5 - Python tests (pytest)"

if ($SkipTests) {
    Write-Warn "Skipping tests (-SkipTests flag)"
} elseif ($pythonOk) {
    $venvPython = "$ROOT\backend\.venv\Scripts\python.exe"
    $pyExe = if (Test-Path $venvPython) { $venvPython } else { "python" }

    & $pyExe -m pytest tests -q --tb=short 2>&1 | ForEach-Object { Write-Host "    $_" }
    if ($LASTEXITCODE -ne 0) { Write-Fail "Tests failed - fix failures before building" }
    Write-Ok "All tests passed"
} else {
    Write-Warn "Python not on PATH - skipping tests"
}

# ── Step 6: Frontend clean + build ────────────────────────────────
Write-Step "Step 6 - Frontend clean and production build (npm)"

$nodeOk = Get-Command npm -ErrorAction SilentlyContinue
if ($nodeOk) {
    $distDir = "$ROOT\frontend\dist"
    if (Test-Path $distDir) {
        Remove-Item $distDir -Recurse -Force
        Write-Ok "frontend/dist cleaned"
    }

    Write-Host "    Installing npm dependencies..."
    Run @("npm", "ci", "--ignore-scripts") "$ROOT\frontend"
    Write-Ok "npm ci done"

    Write-Host "    Running ESLint..."
    Run @("npm", "run", "lint") "$ROOT\frontend"
    Write-Ok "ESLint passed"

    Write-Host "    Building production bundle..."
    $env:VITE_API_BASE_URL = "http://localhost:8000"
    Run @("npm", "run", "build") "$ROOT\frontend"
    Write-Ok "Frontend build succeeded → frontend/dist/"
} else {
    Write-Warn "npm not found - skipping frontend build (Docker will build it)"
}

# ── Step 7: Validate compose.yaml ─────────────────────────────────
Write-Step "Step 7 - Validate compose.yaml"

docker compose config --quiet
if ($LASTEXITCODE -ne 0) { Write-Fail "compose.yaml is invalid" }
Write-Ok "compose.yaml is valid"

# ── Step 8: Stop existing containers ──────────────────────────────
Write-Step "Step 8 - Stop existing containers"

$running = docker compose ps --quiet 2>$null
if ($running) {
    Write-Host "    Stopping existing containers..."
    docker compose down --remove-orphans 2>&1 | Out-Null
    Write-Ok "Containers stopped"
} else {
    Write-Ok "No containers were running"
}

# ── Step 9: Build Docker images ────────────────────────────────────
Write-Step "Step 9 - Build Docker images"

$buildFlag = if ($Fresh) { @("--no-cache") } else { @() }

if ($Fresh) { Write-Host "    Building with --no-cache (fresh build)" -ForegroundColor Yellow }

Write-Host "    Building backend image..."
docker compose build @buildFlag backend
if ($LASTEXITCODE -ne 0) { Write-Fail "Backend image build failed" }
Write-Ok "commerceops-ai-backend built"

Write-Host "    Building worker image..."
docker compose build @buildFlag worker
if ($LASTEXITCODE -ne 0) { Write-Fail "Worker image build failed" }
Write-Ok "commerceops-ai-worker built"

Write-Host "    Building frontend image..."
docker compose build @buildFlag frontend
if ($LASTEXITCODE -ne 0) { Write-Fail "Frontend image build failed" }
Write-Ok "commerceops-ai-frontend built"

Write-Host ""
docker images --format "table {{.Repository}}`t{{.Tag}}`t{{.Size}}`t{{.CreatedSince}}" |
    Select-String -Pattern "commerceops|REPO" | ForEach-Object { Write-Host "    $_" }

# ── Step 10: Pull dependency images ───────────────────────────────
Write-Step "Step 10 - Pull dependency images (redis, prometheus, grafana, phoenix)"

docker compose pull redis prometheus grafana phoenix 2>&1 | Out-Null
Write-Ok "Dependency images ready"

# ── Step 11: Start all containers ─────────────────────────────────
Write-Step "Step 11 - Starting all containers"

Write-Host "    Starting Redis..."
docker compose up -d redis 2>&1 | Out-Null

Write-Host "    Waiting for Redis to be healthy..."
$retries = 0
do {
    Start-Sleep -Seconds 2
    $result = docker compose exec -T redis redis-cli ping 2>$null
    $retries++
} until ($result -eq "PONG" -or $retries -ge 15)
if ($result -ne "PONG") { Write-Warn "Redis health check slow - continuing" }
else { Write-Ok "Redis is healthy" }

Write-Host "    Starting Phoenix (Arize traces)..."
docker compose up -d phoenix 2>&1 | Out-Null

Write-Host "    Starting backend (seeds DB + builds RAG/graph on first boot) ..."
docker compose up -d backend 2>&1 | Out-Null

Write-Host "    Waiting for backend health check (up to 90s)..."
$retries = 0
$healthy = $false
do {
    Start-Sleep -Seconds 5
    try {
        $resp = Invoke-WebRequest -Uri "http://localhost:8000/health" -UseBasicParsing -TimeoutSec 4
        if ($resp.StatusCode -eq 200) { $healthy = $true; break }
    } catch {}
    $retries++
    Write-Host "    ... waiting ($($retries * 5)s)" -ForegroundColor DarkGray
} until ($retries -ge 18)

if ($healthy) { Write-Ok "Backend is healthy" }
else { Write-Warn "Backend health check timed out - check: docker compose logs backend" }

Write-Host "    Starting worker, frontend, Prometheus, Grafana..."
docker compose up -d worker frontend prometheus grafana 2>&1 | Out-Null

Write-Host "    Waiting 20s for remaining services..."
Start-Sleep -Seconds 20

# ── Step 12: Final status ─────────────────────────────────────────
Write-Step "Step 12 - Container status"

docker compose ps

Show-Urls

Write-Host "    View backend logs:  docker compose logs -f backend" -ForegroundColor DarkCyan
