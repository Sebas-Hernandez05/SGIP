# SGIP-MANTENIMIENTO-01 — Alineación Expo SDK 57 y corrección selectiva de vulnerabilidades

- **Rama**: `entrega/mantenimiento-dependencias`
- **Base**: `develop` (`f07cd00`)
- **Fecha**: 2026-11-29
- **Referencias**:
  - [docs/compatibilidad-entorno-local.md](../docs/compatibilidad-entorno-local.md)
  - [AGENTS.md](../AGENTS.md)

## Cambios aplicados (sin cambio de SDK)

1. **Web (`web/package-lock.json`)**:
   - `npm audit fix` dentro de los rangos declarados (`vite` y `source-map-js`): **0 vulnerabilidades** (antes: 2 altas).
2. **Móvil (`mobile/package.json`, `mobile/package-lock.json`)**:
   - Alineación de los 7 paquetes dentro de **Expo SDK 57** (`npx expo install --fix`): `@expo/ui`, `expo`, `expo-constants`, `expo-glass-effect`, `expo-linking`, `expo-router`, `expo-splash-screen`.
   - `npx expo install --check`: `Dependencies are up to date`.
   - `npm audit fix` (sin `--force`): eliminadas la vulnerabilidad **crítica** (`shell-quote`), 4 vulnerabilidades **altas** (`@expo/cli`, `node-forge`, `source-map-js`, `zod`) y 11 moderadas, bajando de **22 (1 crítica, 7 altas, 14 moderadas)** a **6 (0 críticas, 3 altas, 3 moderadas)**.

## Pendientes no bloqueantes documentados

- `decode-uri-component` / `query-string` / `expo-router` (3 altas): requieren salto mayor a `expo-router@58.0.33` (SDK 58); no se aplica para conservar compatibilidad con Expo SDK 57 / Expo Go 57.
- `minimatch` vía `@expo/fingerprint` (3 moderadas): requiere cambio mayor fuera de rango (`expo@52.0.49`); no bloquea compilación ni ejecución.

## Verificación

- `ejecutar_macos.sh qa`: `pytest` backend (44/44 passed), `scripts/tests` (6/6 y 5/5 OK), web `lint` + `build` OK, móvil `lint` + `tsc --noEmit` + 11/11 unitarias OK.
