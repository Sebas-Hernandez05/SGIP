# Instrucción 13.1 · Infraestructura y seguridad de producción

02/12/2026. Rama `entrega/despliegue` desde `develop` (`8891bc6750b5420bf644d02c8f02a82e20f4faa9`, PR #21 integrado).
[Guía de despliegue y decisiones](file:///C:/Users/sebas/Documents/ChatGPT/Sebas/SGIP-entorno-windows-051/docs/despliegue-produccion.md) ·
[D15 canal operativo](file:///C:/Users/sebas/Documents/ChatGPT/Sebas/SGIP-entorno-windows-051/docs/d15-canal-operativo.md) ·
[Matriz de trazabilidad](file:///C:/Users/sebas/Documents/ChatGPT/Sebas/SGIP-entorno-windows-051/docs/matriz-trazabilidad-sgip.md)

> **Estado:** preparación técnica completada y verificada con regresiones completas sin contratar servicios ni desplegar en plataformas externas. Pendiente ratificación de decisiones (arquitectura mismo-origen Render vs Vercel, cron 5 min en GitHub Actions con jitter vs alternativa, estrategia Android Key Attestation `$0` vs Play Integrity `USD 25`) y aprobación de huella.

## Artefactos preparados

- `web/server.mjs` + `web/api/bff.mjs` + `web/src/api.ts` + `web/tests/bff.test.mjs` + `render.yaml`: servidor mismo-origen en Render (`web/dist` + BFF HMAC sobre loopback hasta `50 MB` sin tope de `4.5 MB` de Vercel), vinculación `method + path + query`, saneamiento de cabeceras externas, protección CSRF/Origin y paso de `__Host-sgip_session`.
- `backend/app/controllers/sessions.py`: vinculación HMAC a ruta y cadena de consulta (`path?query`).
- `backend/app/core/database.py` + `backend/app/main.py`: exigencia TLS (`verify-full` con `PGSSLROOTCERT` o `require`) en hosts remotos con `APP_ENV=production` y `/api/v1/salud`.
- `scripts/migrar_bd.py` + `scripts/tests/test_migrar_bd.py`: ejecutor reproducible `001`–`012` con `pg_advisory_lock`, recuperación `ROLLBACK` y verificación TLS.
- `.github/workflows/evaluar-vencimientos.yml`: periodicidad ratificada de `300 s` (`*/5 * * * *`) en repo público gratuito con `PROD_DATABASE_URL` de privilegios mínimos.
