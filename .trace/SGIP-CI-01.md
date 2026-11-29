# SGIP-CI-01 — Integración continua básica en GitHub Actions

- **Rama**: `entrega/ci-basica`
- **Base**: `develop` (`5d2a1ff`)
- **Fecha**: 2026-11-29
- **Fuentes oficiales**:
  - [AGENTS.md](../AGENTS.md)
  - [docs/orquestacion-agentes.md](../docs/orquestacion-agentes.md)

## Objetivo

Configurar un workflow básico de GitHub Actions (`.github/workflows/ci.yml`) para validar automáticamente en cada `push` a `develop` y cada `pull_request` hacia `develop`/`main`:
- `backend`: PostgreSQL 16 real, Python 3.13, `pytest -v backend/tests` y pruebas de `scripts/tests/`.
- `web`: Node 24, `npm ci`, `npm run lint` y `npm run build`.
- `mobile`: Node 24, `npm ci`, `npm run lint`, `npx tsc --noEmit` y `node --test tests/*.test.mjs`.

## Notas

- Se utilizan únicamente credenciales ficticias locales al contenedor de servicio CI.
- Pendiente de ejecución en GitHub Actions tras publicar la rama y abrir el PR correspondiente.
