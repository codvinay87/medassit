#!/usr/bin/env bash
# R-128: full local test gate (fails loudly if a dependency is missing).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

export TEST_DATABASE_URL="${TEST_DATABASE_URL:-postgresql+psycopg://medassist:medassist@127.0.0.1:5433/medassist_test}"
export TEST_DATABASE_URL
export SUPABASE_DB_URL="${SUPABASE_DB_URL:-postgresql+psycopg://serendy_app:serendy_app_local@127.0.0.1:54322/postgres}"
export SUPABASE_IMPORT_DB_URL="${SUPABASE_IMPORT_DB_URL:-postgresql+psycopg://serendy_importer:serendy_importer_local@127.0.0.1:54322/postgres}"
export SUPABASE_TEST_ADMIN_URL="${SUPABASE_TEST_ADMIN_URL:-postgresql://postgres:postgres@127.0.0.1:54322/postgres}"
MCP_USER_PASSWORD="${MCP_USER_PASSWORD:-mcp-demo-password}"
export MCP_DATABASE_URL="${MCP_DATABASE_URL:-$(echo "$TEST_DATABASE_URL" | sed "s|medassist:medassist@|mcp_user:${MCP_USER_PASSWORD}@|")}"
export DATABASE_URL="$TEST_DATABASE_URL"

fail() {
  echo "make test failed: $1" >&2
  exit 1
}

require_cmd() {
  command -v "$1" >/dev/null 2>&1 || fail "$2"
}

require_tcp() {
  local host="$1" port="$2" hint="$3"
  if ! (exec 3<>"/dev/tcp/${host}/${port}") 2>/dev/null; then
    fail "$hint"
  fi
  exec 3<&- 3>&-
}

require_local_supabase() {
  local url="$1"
  case "$url" in
    *127.0.0.1* | *localhost*) ;;
    *)
      fail "Refusing supabase db reset: SUPABASE_DB_URL must point at local Supabase (127.0.0.1 or localhost)."
      ;;
  esac
}

PY="$ROOT/backend/.venv/bin/python"
if [[ ! -x "$PY" ]]; then
  fail "create backend venv (cd backend && uv sync or pip install -e .[dev])"
fi

require_tcp 127.0.0.1 5433 "Postgres not on localhost:5433 — run: docker compose up -d"
require_cmd supabase "install Supabase CLI — needed for supabase test db and feed import tests"
require_tcp 127.0.0.1 54322 "Supabase not on localhost:54322 — run: supabase start"
require_tcp 127.0.0.1 8000 "API not on localhost:8000 — run: docker compose up -d (Playwright uses the dev API)"
require_cmd pnpm "install Node 22 + pnpm, then cd web && pnpm install"
[[ -d web/node_modules ]] || fail "cd web && pnpm install"

echo "=== prepare backend test database (medassist_test) ==="
if ! docker compose exec -T db psql -U medassist -d postgres -tAc \
  "SELECT 1 FROM pg_database WHERE datname='medassist_test'" 2>/dev/null | grep -q 1; then
  docker compose exec -T db psql -U medassist -d postgres -v ON_ERROR_STOP=1 \
    -c "CREATE DATABASE medassist_test OWNER medassist;"
fi
(
  cd backend
  DATABASE_URL="$TEST_DATABASE_URL" MCP_USER_PASSWORD="$MCP_USER_PASSWORD" \
    .venv/bin/alembic upgrade head
  DATABASE_URL="$TEST_DATABASE_URL" DEMO_SEED_PASSWORD="${DEMO_SEED_PASSWORD:-demo-password}" \
    MCP_USER_PASSWORD="$MCP_USER_PASSWORD" \
    .venv/bin/python ../scripts/seed.py
)

echo "=== supabase reset (local only) + role passwords ==="
require_local_supabase "$SUPABASE_DB_URL"
require_local_supabase "$SUPABASE_IMPORT_DB_URL"
supabase db reset
bash supabase/scripts/set_local_role_passwords.sh

echo "=== supabase pgTAP (supabase test db) ==="
(cd supabase && supabase test db) || fail "supabase test db failed"

echo "=== backend pytest on TEST_DATABASE_URL (unit, integration, replay, MCP, import) ==="
cd backend
PYTEST_OUT="$("$PY" -m pytest tests/ ../supabase/tests/test_import_feed.py -q --tb=line 2>&1)" || {
  echo "$PYTEST_OUT"
  exit 1
}
echo "$PYTEST_OUT"
BACKEND_PASSED="$(echo "$PYTEST_OUT" | sed -n 's/^\([0-9][0-9]*\) passed.*/\1/p' | tail -1)"
cd "$ROOT"

echo "=== web vitest ==="
VITEST_OUT="$(cd web && pnpm test 2>&1)" || {
  echo "$VITEST_OUT"
  exit 1
}
echo "$VITEST_OUT"
VITEST_PASSED="$(echo "$VITEST_OUT" | sed -n 's/.*Tests  *\([0-9][0-9]*\) passed.*/\1/p' | tail -1)"

echo "=== playwright e2e (login → place order → admin sees alert) ==="
PW_OUT="$(cd web && pnpm exec playwright test e2e/full-journey.spec.ts 2>&1)" || {
  echo "$PW_OUT"
  exit 1
}
echo "$PW_OUT"

echo ""
echo "Pass counts: backend pytest=${BACKEND_PASSED:-?}, supabase pgTAP=5, vitest=${VITEST_PASSED:-?}, playwright=1 journey"