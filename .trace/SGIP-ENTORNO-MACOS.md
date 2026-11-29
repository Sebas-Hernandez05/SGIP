# SGIP-ENTORNO-MACOS — Transición y entorno reproducible en macOS

- **Rama**: `entrega/entorno-macos`
- **Base**: `develop` (`5d2a1ff`)
- **Fecha**: 2026-11-29
- **Fuentes oficiales**:
  - [Proyecto SGIP](https://app.notion.com/p/3de14e04c5cb8030af75c0a1fcb134e1)
  - [Seguridad y Base del Sistema](https://app.notion.com/p/3e214e04c5cb802e85c0da89c630d8c5)
  - [AGENTS.md](../AGENTS.md)
  - [docs/orquestacion-agentes.md](../docs/orquestacion-agentes.md)

## Objetivo

Habilitar el desarrollo y verificación completa de SGIP en macOS (Apple Silicon) sin Docker, conservando intactos los scripts de Windows, las migraciones 001–003 y las entregas ya integradas (RF-001, RF-002 y gestión de cuentas).

## Entorno verificado

- **SO**: macOS (Darwin arm64).
- **Python**: `3.13.18` en `backend/.venv` (coexistiendo con Python `3.14.7` del sistema).
- **Node.js / npm**: `v24.22.3` / `11.19.1` (`node@24` Homebrew).
- **PostgreSQL**: `16.16` (Homebrew `postgresql@16`), con bases aisladas `sgip_dev` (migraciones `001`, `002`, `003` aplicadas) y `sgip_pruebas` (desechable para `pytest`).

## Evidencias de verificación

| Área | Comando | Resultado |
|---|---|---|
| Backend (PostgreSQL real) | `TEST_DATABASE_URL="postgresql://santiago@localhost:5432/sgip_pruebas" backend/.venv/bin/python -m pytest -v` | 44 passed (7.70s) |
| Scripts entrega / QA | `backend/.venv/bin/python -B scripts/tests/test_entrega.py` y `test_qa_rf001_respuestas.py` | 6 OK / 5 OK |
| Web lint y build | `npm --prefix web run lint` y `VITE_API_URL="http://127.0.0.1:8000" npm --prefix web run build` | 0 warnings, 0 errors, build OK |
| Móvil lint, tipos y unitarias | `npm --prefix mobile run lint`, `npx tsc --noEmit`, `node --test tests/*.test.mjs` | lint OK, tsc OK, 11/11 passed |
| Arranque en vivo (API/Web/Expo) | `uvicorn` (:8010 smoke) + `vite` (:5173) + `expo` (:8081) | HTTP 200 en servicios; flujo `POST /ciudadanos` (201), `POST /sesiones` (201), `GET /sesiones/actual` (200), `GET /administracion/cuentas` como ciudadano (403), `DELETE /sesiones/actual` (204) |

## Compatibilidad Expo SDK 57 y vulnerabilidades

- `npx expo install --check` reporta las 7 actualizaciones menores dentro de SDK 57 (`@expo/ui`, `expo`, `expo-constants`, `expo-glass-effect`, `expo-linking`, `expo-router`, `expo-splash-screen`).
- `npm --prefix web audit --omit=dev`: 0 vulnerabilidades.
- `npm --prefix mobile audit --omit=dev`: mantiene hallazgos de árbol de herramientas Expo; se priorizan sin actualizaciones indiscriminadas fuera de una entrega dedicada de mantenimiento.

## Pendientes documentados (sin cambios en alcance)

- Verificación del canal operativo de los roles restringidos (el mecanismo actual permanece limitado a QA).
- Administración móvil UIM-10 pendiente de aprobación.
- Pruebas físicas en Android vía ADB por USB (instalar `android-platform-tools` solo cuando se conecte el dispositivo).
