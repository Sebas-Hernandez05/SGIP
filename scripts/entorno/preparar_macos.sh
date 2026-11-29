#!/usr/bin/env bash
set -euo pipefail

# Prepara el entorno local de SGIP en macOS (Apple Silicon / Homebrew)
# sin alterar bases de datos existentes ni instalar Docker.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
NODE24_BIN="/opt/homebrew/opt/node@24/bin"
PYTHON313_BIN="/opt/homebrew/bin/python3.13"

if [[ -d "$NODE24_BIN" ]]; then
  export PATH="$NODE24_BIN:$PATH"
fi

echo "==> Verificando herramientas base..."
for cmd in brew git psql createdb "$PYTHON313_BIN" node npm; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Falta '$cmd'. Instala los paquetes requeridos con Homebrew:"
    echo "  brew install python@3.13 node@24 postgresql@16"
    exit 1
  fi
done

echo "==> Verificando servicio PostgreSQL 16..."
if ! pg_isready >/dev/null 2>&1; then
  brew services start postgresql@16
  sleep 2
fi
pg_isready

echo "==> Preparando bases de datos locales (sgip_dev y sgip_pruebas)..."
for db in sgip_dev sgip_pruebas; do
  if ! psql -lqt postgres | cut -d \| -f 1 | grep -qw "$db"; then
    createdb "$db"
    echo "Base '$db' creada."
  else
    echo "Base '$db' ya existe; se conserva."
  fi
done

echo "==> Aplicando migraciones 001, 002 y 003 en sgip_dev (si no están aplicadas)..."
if ! psql -d sgip_dev -tAc "SELECT to_regclass('public.ciudadanos')" | grep -q "ciudadanos"; then
  psql -d sgip_dev -X -v ON_ERROR_STOP=1 -f "$ROOT_DIR/backend/migrations/001_ciudadanos.up.sql"
  psql -d sgip_dev -X -v ON_ERROR_STOP=1 -f "$ROOT_DIR/backend/migrations/002_sesiones_usuario.up.sql"
  psql -d sgip_dev -X -v ON_ERROR_STOP=1 -f "$ROOT_DIR/backend/migrations/003_gestion_cuentas.up.sql"
else
  echo "Esquema ya presente en sgip_dev; se conservan tablas y datos."
fi

echo "==> Creando entorno virtual del backend con Python 3.13..."
if [[ ! -d "$ROOT_DIR/backend/.venv" ]]; then
  "$PYTHON313_BIN" -m venv "$ROOT_DIR/backend/.venv"
fi
"$ROOT_DIR/backend/.venv/bin/python" -m pip install --upgrade pip >/dev/null
"$ROOT_DIR/backend/.venv/bin/python" -m pip install -r "$ROOT_DIR/backend/requirements.txt"

echo "==> Instalando dependencias web y móvil con npm ci..."
npm --prefix "$ROOT_DIR/web" ci
npm --prefix "$ROOT_DIR/mobile" ci

echo "==> Entorno macOS preparado correctamente."
