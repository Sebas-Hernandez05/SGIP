#!/usr/bin/env bash
set -euo pipefail

# Ejecuta componentes o la suite de verificación de SGIP en macOS.
# Uso: ./scripts/entorno/ejecutar_macos.sh <postgres|api|web|movil|qa>

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
NODE24_BIN="/opt/homebrew/opt/node@24/bin"
if [[ -d "$NODE24_BIN" ]]; then
  export PATH="$NODE24_BIN:$PATH"
fi

PG_USER="${PGUSER:-$USER}"
DB_DEV_URL="${DATABASE_URL:-postgresql://${PG_USER}@localhost:5432/sgip_dev}"
DB_TEST_URL="${TEST_DATABASE_URL:-postgresql://${PG_USER}@localhost:5432/sgip_pruebas}"
API_PORT="${API_PORT:-8000}"
WEB_PORT="${WEB_PORT:-5173}"
EXPO_PORT="${EXPO_PORT:-8081}"

COMPONENTE="${1:-}"
case "$COMPONENTE" in
  postgres)
    brew services start postgresql@16
    pg_isready
    ;;
  api)
    export DATABASE_URL="$DB_DEV_URL"
    export CORS_ORIGINS="${CORS_ORIGINS:-http://127.0.0.1:${WEB_PORT},http://localhost:${EXPO_PORT}}"
    export SGIP_QA_ADMIN_ORIGIN="${SGIP_QA_ADMIN_ORIGIN:-http://127.0.0.1:${WEB_PORT}}"
    exec "$ROOT_DIR/backend/.venv/bin/python" -m uvicorn app.main:app \
      --app-dir "$ROOT_DIR/backend" --host 127.0.0.1 --port "$API_PORT"
    ;;
  web)
    export VITE_API_URL="${VITE_API_URL:-http://127.0.0.1:${API_PORT}}"
    exec npm --prefix "$ROOT_DIR/web" run dev -- --host 127.0.0.1 --port "$WEB_PORT"
    ;;
  movil)
    export EXPO_PUBLIC_API_URL="${EXPO_PUBLIC_API_URL:-http://127.0.0.1:${API_PORT}}"
    cd "$ROOT_DIR/mobile"
    exec npx expo start --port "$EXPO_PORT"
    ;;
  qa)
    echo "==> Ejecutando pytest contra PostgreSQL ($DB_TEST_URL)..."
    (cd "$ROOT_DIR/backend" && TEST_DATABASE_URL="$DB_TEST_URL" "$ROOT_DIR/backend/.venv/bin/python" -m pytest -v)

    echo "==> Ejecutando pruebas de scripts..."
    "$ROOT_DIR/backend/.venv/bin/python" -B "$ROOT_DIR/scripts/tests/test_entrega.py"
    "$ROOT_DIR/backend/.venv/bin/python" -B "$ROOT_DIR/scripts/tests/test_qa_rf001_respuestas.py"

    echo "==> Ejecutando lint y build web..."
    npm --prefix "$ROOT_DIR/web" run lint
    VITE_API_URL="https://api.sgip.example" npm --prefix "$ROOT_DIR/web" run build

    echo "==> Ejecutando lint, typecheck y pruebas unitarias móvil..."
    cd "$ROOT_DIR/mobile"
    npm run lint
    npx tsc --noEmit
    node --test tests/*.test.mjs
    ;;
  *)
    echo "Uso: $0 <postgres|api|web|movil|qa>"
    exit 1
    ;;
esac
