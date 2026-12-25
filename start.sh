#!/usr/bin/env bash
# =============================================================================
# start.sh – Full build and launch script for CommerceOps AI
#
# What this script does:
#   1. Checks required tools (Docker, Docker Compose, Python, Node/npm)
#   2. Creates .env from .env.example if it does not exist
#   3. Runs Python lint  (ruff)
#   4. Runs Python tests (pytest)
#   5. Runs frontend lint + production build (npm)
#   6. Validates compose.yaml
#   7. Stops any currently running containers
#   8. Builds all three Docker images from scratch (--no-cache on fresh flag)
#   9. Pulls the remaining images (redis, prometheus, grafana, phoenix)
#  10. Starts all 7 containers in dependency order
#  11. Waits for the backend health check to pass
#  12. Prints the service URL table
#
# Usage:
#   bash start.sh           # normal build (uses Docker layer cache)
#   bash start.sh --fresh   # force --no-cache on all image builds
#   bash start.sh --skip-tests  # skip Python tests (faster)
# =============================================================================

set -euo pipefail

# ── Colour helpers ─────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
CYAN='\033[0;36m'; BOLD='\033[1m'; RESET='\033[0m'

info()    { echo -e "${CYAN}[INFO]${RESET}  $*"; }
success() { echo -e "${GREEN}[OK]${RESET}    $*"; }
warn()    { echo -e "${YELLOW}[WARN]${RESET}  $*"; }
error()   { echo -e "${RED}[ERROR]${RESET} $*" >&2; exit 1; }
header()  { echo -e "\n${BOLD}${CYAN}══════════════════════════════════════${RESET}"; \
            echo -e "${BOLD}${CYAN}  $*${RESET}"; \
            echo -e "${BOLD}${CYAN}══════════════════════════════════════${RESET}"; }

# ── Flags ──────────────────────────────────────────────────────────
FRESH=""
SKIP_TESTS=""
for arg in "$@"; do
  case $arg in
    --fresh)       FRESH="--no-cache" ;;
    --skip-tests)  SKIP_TESTS="1" ;;
    *) warn "Unknown flag: $arg" ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ── Step 1: Check required tools ───────────────────────────────────
header "Step 1 — Checking required tools"

check_tool() {
  if command -v "$1" &>/dev/null; then
    success "$1 found: $($1 --version 2>&1 | head -1)"
  else
    error "$1 is not installed. Please install it and re-run."
  fi
}

check_tool docker
docker compose version &>/dev/null || error "Docker Compose v2 not found. Update Docker Desktop."
success "docker compose found: $(docker compose version --short 2>/dev/null)"

# Python and Node are only needed for the lint/test/build steps.
# If running --skip-tests with Docker only, they can be absent.
PYTHON=""
NODE_OK=""
if command -v python3 &>/dev/null; then PYTHON="python3"; fi
if command -v python  &>/dev/null; then PYTHON="python";  fi
[[ -n "$PYTHON" ]] && success "Python found: $($PYTHON --version 2>&1)"

if command -v npm &>/dev/null; then
  NODE_OK="1"
  success "Node/npm found: $(node --version) / $(npm --version)"
fi

# ── Step 2: Create .env if missing ─────────────────────────────────
header "Step 2 — Environment file"

if [[ ! -f ".env" ]]; then
  cp .env.example .env
  warn ".env created from .env.example"
  warn "Review .env and set APP_SECRET, JWT_SECRET, and optionally GROQ_API_KEY."
  # Auto-generate secrets if Python is available
  if [[ -n "$PYTHON" ]]; then
    APP_SECRET=$($PYTHON -c "import secrets; print(secrets.token_urlsafe(32))")
    JWT_SECRET=$($PYTHON -c "import secrets; print(secrets.token_urlsafe(32))")
    sed -i "s|APP_SECRET=<generate-with-python-secrets>|APP_SECRET=${APP_SECRET}|" .env
    sed -i "s|JWT_SECRET=<generate-with-python-secrets>|JWT_SECRET=${JWT_SECRET}|" .env
    success "Auto-generated APP_SECRET and JWT_SECRET"
  fi
else
  success ".env already exists"
fi

# ── Step 3: Python lint ────────────────────────────────────────────
header "Step 3 — Python lint (ruff)"

if [[ -n "$PYTHON" ]]; then
  cd backend
  if [[ -d ".venv" ]]; then
    RUFF=".venv/bin/ruff"
    PY=".venv/bin/python"
  else
    RUFF="ruff"
    PY="$PYTHON"
  fi

  if command -v "$RUFF" &>/dev/null || "$PYTHON" -m ruff --version &>/dev/null 2>&1; then
    $PY -m ruff check app tests scripts && success "Lint passed" || error "Lint failed — fix errors before building"
  else
    warn "ruff not installed in this environment — skipping lint"
  fi
  cd ..
else
  warn "Python not found on PATH — skipping lint"
fi

# ── Step 4: Python tests ───────────────────────────────────────────
header "Step 4 — Python tests (pytest)"

if [[ -n "$SKIP_TESTS" ]]; then
  warn "Skipping tests (--skip-tests flag)"
elif [[ -n "$PYTHON" ]]; then
  cd backend
  PY=".venv/bin/python"
  [[ ! -f ".venv/bin/python" ]] && PY="$PYTHON"

  if $PY -m pytest --version &>/dev/null 2>&1; then
    $PY -m pytest tests -q --tb=short && success "All tests passed" \
      || error "Tests failed — fix failures before building"
  else
    warn "pytest not available — skipping tests"
  fi
  cd ..
else
  warn "Python not found on PATH — skipping tests"
fi

# ── Step 5: Frontend lint + build ─────────────────────────────────
header "Step 5 — Frontend lint and production build (npm)"

if [[ -n "$NODE_OK" ]]; then
  cd frontend
  info "Installing npm dependencies …"
  npm ci --ignore-scripts --silent
  info "Running ESLint …"
  npm run lint && success "ESLint passed"
  info "Building React production bundle …"
  VITE_API_BASE_URL=http://localhost:8000 npm run build && success "Frontend build succeeded"
  cd ..
else
  warn "Node/npm not found — skipping frontend lint and build (Docker will build it)"
fi

# ── Step 6: Validate compose.yaml ─────────────────────────────────
header "Step 6 — Validate compose.yaml"

docker compose config --quiet && success "compose.yaml is valid"

# ── Step 7: Stop existing containers ──────────────────────────────
header "Step 7 — Stop existing containers"

if docker compose ps --quiet 2>/dev/null | grep -q .; then
  info "Stopping existing containers …"
  docker compose down --remove-orphans
  success "Containers stopped"
else
  success "No containers running"
fi

# ── Step 8: Build Docker images ────────────────────────────────────
header "Step 8 — Build Docker images"

[[ -n "$FRESH" ]] && info "Building with --no-cache (fresh build)"

info "Building backend image …"
docker compose build $FRESH backend
success "commerceops-ai-backend built"

info "Building worker image …"
docker compose build $FRESH worker
success "commerceops-ai-worker built"

info "Building frontend image …"
docker compose build $FRESH frontend
success "commerceops-ai-frontend built"

echo ""
docker images --format "table {{.Repository}}\t{{.Tag}}\t{{.Size}}\t{{.CreatedSince}}" \
  | grep -E "REPO|commerceops"

# ── Step 9: Pull dependency images ────────────────────────────────
header "Step 9 — Pull dependency images"

docker compose pull redis prometheus grafana phoenix --quiet 2>/dev/null \
  || docker compose pull redis prometheus grafana phoenix
success "Dependency images ready"

# ── Step 10: Start all containers ─────────────────────────────────
header "Step 10 — Start all containers"

info "Starting Redis …"
docker compose up -d redis
info "Waiting for Redis to be healthy …"
timeout 60 bash -c 'until docker compose exec -T redis redis-cli ping 2>/dev/null | grep -q PONG; do sleep 2; done'
success "Redis is healthy"

info "Starting Phoenix …"
docker compose up -d phoenix

info "Starting backend (seeds DB + builds RAG/graph on first boot) …"
docker compose up -d backend

info "Waiting for backend to be healthy (up to 90s) …"
timeout 90 bash -c '
  until curl -sf http://localhost:8000/health > /dev/null 2>&1; do
    sleep 3
    printf "."
  done
  echo ""
' && success "Backend is healthy" || warn "Backend health check timed out — check: docker compose logs backend"

info "Starting worker, frontend, Prometheus, Grafana …"
docker compose up -d worker frontend prometheus grafana

info "Waiting for remaining services (up to 60s) …"
sleep 20

# ── Step 11: Health summary ────────────────────────────────────────
header "Step 11 — Container status"

docker compose ps

# ── Step 12: URL summary ───────────────────────────────────────────
header "CommerceOps AI is running!"

echo ""
echo -e "  ${BOLD}Service              URL${RESET}"
echo    "  ─────────────────────────────────────────────────"
echo -e "  ${GREEN}React frontend${RESET}       http://localhost:5173"
echo -e "  ${GREEN}FastAPI backend${RESET}      http://localhost:8000"
echo -e "  ${GREEN}API docs (Swagger)${RESET}   http://localhost:8000/docs"
echo -e "  ${GREEN}Health check${RESET}         http://localhost:8000/health"
echo -e "  ${GREEN}Metrics${RESET}              http://localhost:8000/metrics"
echo -e "  ${GREEN}Prometheus${RESET}           http://localhost:9090"
echo -e "  ${GREEN}Grafana${RESET}              http://localhost:3000  (admin / admin)"
echo -e "  ${GREEN}Phoenix traces${RESET}       http://localhost:6006"
echo ""
echo -e "  ${BOLD}Demo accounts${RESET}"
echo    "  ─────────────────────────────────────────────────"
echo    "  Employee:  employee@northpeak.local / DemoPassword!123"
echo    "  Approver:  approver@northpeak.local / DemoPassword!123"
echo ""
echo -e "  ${CYAN}Follow logs:${RESET}  docker compose logs -f"
echo -e "  ${CYAN}Stop stack:${RESET}   docker compose down"
echo -e "  ${CYAN}Full reset:${RESET}   docker compose down -v"
echo ""
