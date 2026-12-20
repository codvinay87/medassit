#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if ! docker info >/dev/null 2>&1; then
  echo "Docker is not running. Start Docker Desktop and retry." >&2
  exit 1
fi

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "Created .env from .env.example — set JWT_SECRET, POSTGRES_PASSWORD, N8N_ENCRYPTION_KEY, and INTERNAL_TOKEN."
fi

# shellcheck disable=SC1091
set -a
source .env
set +a

export POSTGRES_USER="${POSTGRES_USER:-medassist}"
export POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-medassist}"
export POSTGRES_DB="${POSTGRES_DB:-medassist}"
N8N_DB_USER="${DB_POSTGRESDB_USER:-n8n}"
N8N_DB_PASS="${DB_POSTGRESDB_PASSWORD:-n8n}"
N8N_DB_NAME="${DB_POSTGRESDB_DATABASE:-n8n}"

wait_for_postgres() {
  echo "Waiting for Postgres..."
  for _ in $(seq 1 60); do
    if docker compose exec -T db pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB" >/dev/null 2>&1; then
      return 0
    fi
    sleep 2
  done
  echo "Postgres did not become ready in time." >&2
  exit 1
}

ensure_n8n_database() {
  echo "Ensuring n8n Postgres role/database (${N8N_DB_NAME})..."
  docker compose exec -T db psql -U "$POSTGRES_USER" -d postgres -v ON_ERROR_STOP=1 <<-EOSQL
	SELECT format('CREATE ROLE %I WITH LOGIN PASSWORD %L', '${N8N_DB_USER}', '${N8N_DB_PASS}')
	WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '${N8N_DB_USER}') \gexec
	SELECT format('CREATE DATABASE %I OWNER %I', '${N8N_DB_NAME}', '${N8N_DB_USER}')
	WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '${N8N_DB_NAME}') \gexec
	GRANT ALL PRIVILEGES ON DATABASE ${N8N_DB_NAME} TO ${N8N_DB_USER};
EOSQL
}

pull_ollama_models() {
  local models="${OLLAMA_MODELS:-nomic-embed-text}"
  echo "Pulling Ollama models: ${models}"
  IFS=',' read -ra MODEL_ARRAY <<< "$models"
  for model in "${MODEL_ARRAY[@]}"; do
    model="$(echo "$model" | xargs)"
    [[ -z "$model" ]] && continue
    docker compose exec -T ollama ollama pull "$model"
  done
}

docker compose up -d db
wait_for_postgres
ensure_n8n_database
docker compose up -d --build

wait_for_postgres

echo "Waiting for Ollama..."
for _ in $(seq 1 60); do
  if docker compose exec -T ollama ollama list >/dev/null 2>&1; then
    break
  fi
  sleep 2
done
pull_ollama_models

if [[ -z "${DATABASE_URL:-}" ]]; then
  export DATABASE_URL="postgresql+psycopg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@localhost:5433/${POSTGRES_DB}"
fi

cd backend
if command -v uv >/dev/null 2>&1; then
  uv sync --quiet 2>/dev/null || uv sync
  uv run alembic upgrade head
  uv run python ../scripts/seed.py
else
  if [[ ! -d .venv ]]; then
    python3.12 -m venv .venv
    .venv/bin/pip install -q -e .
  fi
  .venv/bin/alembic upgrade head
  .venv/bin/python ../scripts/seed.py
fi

cd "$ROOT"
echo ""
echo "MedAssist is up:"
echo "  API:    http://localhost:8000/healthz"
echo "  n8n:    http://localhost:5678"
echo "  Ollama: http://localhost:11434"
echo "Run ./scripts/startup.sh again safely — seed skips existing rows."
docker compose ps