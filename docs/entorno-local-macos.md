# Entorno local de SGIP en macOS (Apple Silicon)

Esta guía documenta la configuración reproducible de SGIP en macOS sin Docker, conservando la compatibilidad con los scripts de Windows para el resto del equipo.

## Requisitos verificados

- **macOS** (Apple Silicon arm64) con **Homebrew**.
- **Python 3.13** (`brew install python@3.13`, manteniendo cualquier versión del sistema como Python 3.14).
- **Node.js 24** (`brew install node@24`, keg-only en `/opt/homebrew/opt/node@24/bin`).
- **PostgreSQL 16.16** (`brew install postgresql@16`).
- **ADB** (opcional, únicamente para pruebas físicas Android por USB): `brew install --cask android-platform-tools`.

## Preparación

Desde la raíz del repositorio:

```bash
chmod +x scripts/entorno/preparar_macos.sh scripts/entorno/ejecutar_macos.sh
./scripts/entorno/preparar_macos.sh
```

El script:
1. Verifica las herramientas e inicia `postgresql@16` si está detenido.
2. Crea las bases aisladas `sgip_dev` y `sgip_pruebas` sin alterar otras bases existentes.
3. Aplica las migraciones `001_ciudadanos.up.sql`, `002_sesiones_usuario.up.sql` y `003_gestion_cuentas.up.sql` en orden sobre `sgip_dev`.
4. Crea `backend/.venv` con Python 3.13 e instala `backend/requirements.txt`.
5. Instala `web/node_modules` y `mobile/node_modules` mediante `npm ci`.

## Arranque de servicios

En terminales separadas, desde la raíz del repositorio:

```bash
./scripts/entorno/ejecutar_macos.sh api    # http://127.0.0.1:8000
./scripts/entorno/ejecutar_macos.sh web    # http://127.0.0.1:5173
./scripts/entorno/ejecutar_macos.sh movil  # Metro / Expo en :8081
```

## Verificación integral (QA)

```bash
./scripts/entorno/ejecutar_macos.sh qa
```

Ejecuta `pytest` contra `sgip_pruebas`, las pruebas de `scripts/tests/`, `lint` + `build` web y `lint` + `tsc --noEmit` + `node --test` móvil.

## Coexistencia con Windows

Los scripts `.ps1` de Windows permanecen intactos. Ambos entornos consumen los mismos manifiestos, lockfiles, migraciones SQL y contratos de la API central.
