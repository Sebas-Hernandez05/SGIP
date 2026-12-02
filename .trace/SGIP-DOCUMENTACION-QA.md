# Instrucción 13.3.1 · Preparación Paralela de la Entrega Final

02/12/2026. Worktree independiente en rama `entrega/documentacion-qa` desde `origin/entrega/despliegue` (`0c29c95071f05fadc2a94ebee0e36bba59796393`), sin interferir con el despliegue `13.2.2` (`origin/entrega/despliegue-web-api`).

> **Estado:** auditoría final, documentación definitiva (`README.md`, manual técnico, manuales de usuario por rol, arquitectura y diagramas Mermaid, modelo/diccionario de datos `001`–`013`, documentación API, integración Gemini, evidencias y limitaciones), escenario de demostración con datos ficticios, borrador de notas de lanzamiento `v1.0.0` y pruebas locales completados. Pendiente únicamente aprobación de huella para publicar en `origin/entrega/documentacion-qa`, además de los entregables dependientes del despliegue en producción (`13.2.2`).

## Resultados de pruebas locales ejecutadas en el worktree
- `backend` (`pytest -q`, PostgreSQL 16.16 desechable): `103 passed` (`155.80 s`, código `0`).
- `scripts/tests` (`python -m unittest discover -s scripts/tests -v`): `14` pruebas `OK` (`31.75 s`, código `0`).
- `web` (`node --test tests/bff.test.mjs`): `2/2` pruebas `OK` (código `0`).
- `mobile` (`node --test tests\*.test.mjs`): `16/16` pruebas `OK` (código `0`).

## Análisis de integración con `origin/entrega/despliegue-web-api` (sin merge)
- `git merge-tree --write-tree` detectó 3 conflictos potenciales de contenido en `README.md`, `docs/despliegue-produccion.md` y `docs/matriz-trazabilidad-sgip.md` (porque `entrega/despliegue-web-api` partió de `9704b42` antes de `0c29c95`).
- **Propuesta de integración ordenada:** 1) integrar primero `entrega/despliegue` (`0c29c95`) en `develop` o actualizar `entrega/despliegue-web-api` sobre `entrega/despliegue`; 2) integrar `entrega/despliegue-web-api` (`13.2.2`); 3) integrar `entrega/documentacion-qa` (`13.3.1`) resolviendo únicamente el índice de `README.md`; 4) ejecutar `13.3.2` y cerrar `v1.0.0` en `main`.

## Pendientes reales exclusivos de producción (`13.2.2` y cierre `13.3`)
- URL pública HTTPS de SGIP y API en Render + verificación del BFF web desplegado (`D15`, `RF-002`, `RNF-03`, `RR-09`, `RR-10`).
- Aplicación de migraciones `001`–`013`, bucket privado `sgip-evidencias` y rol `sgip_cron` en Supabase producción.
- Compilación de APK `release` definitivo con la URL HTTPS desplegada y verificación por datos móviles.
- Medición de latencias `RNF-09` en producción y monitoreo de disponibilidad (`RNF-08`).
- Integración aprobada hacia `develop` y publicación estable `v1.0.0` en `main`.
