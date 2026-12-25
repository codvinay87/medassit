#!/usr/bin/env bash
# Local only: login passwords for Serendy DB roles (read from env). Run after `supabase db reset`.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PGURL="${SUPABASE_TEST_ADMIN_URL:-postgresql://postgres:postgres@127.0.0.1:54322/postgres}"
APP_PW="${SERENDY_APP_PASSWORD:-serendy_app_local}"
IMP_PW="${SERENDY_IMPORTER_PASSWORD:-serendy_importer_local}"
export PGPASSWORD="${PGPASSWORD:-postgres}"
psql "$PGURL" -v ON_ERROR_STOP=1 <<SQL
ALTER ROLE serendy_app WITH LOGIN PASSWORD '${APP_PW}' NOINHERIT NOBYPASSRLS;
ALTER ROLE serendy_importer WITH LOGIN PASSWORD '${IMP_PW}';
SQL
echo "Serendy role passwords applied (serendy_app / serendy_importer)."