# Instrucción 13.1 · Infraestructura y seguridad de producción

02/12/2026. Rama `entrega/despliegue` desde `develop` (`8891bc6750b5420bf644d02c8f02a82e20f4faa9`, PR #21 integrado).
[Guía de despliegue y decisiones](file:///C:/Users/sebas/Documents/ChatGPT/Sebas/SGIP-entorno-windows-051/docs/despliegue-produccion.md) ·
[D15 canal operativo](file:///C:/Users/sebas/Documents/ChatGPT/Sebas/SGIP-entorno-windows-051/docs/d15-canal-operativo.md) ·
[Matriz de trazabilidad](file:///C:/Users/sebas/Documents/ChatGPT/Sebas/SGIP-entorno-windows-051/docs/matriz-trazabilidad-sgip.md)

> **Estado:** **Instrucción 13.1** publicada (`9704b42b8a2ddbbba9d2b09e9e3e3f8050cfb740`) y **Instrucción 13.2.1** (Android Keystore hardware-backed Key Attestation + PoP + APK firmado `com.sgip.pereira.movil`) implementada y verificada físicamente en **Moto Edge 60 Fusion** (Android 17, `TEE` nivel 1) con `APP_ENV=production`. **Alcance definitivo ratificado:** únicamente **Web** y **Android (APK propio firmado)**; **iOS queda excluido de `v1.0.0`**. Pendiente aprobación de huella y siguientes etapas: **13.2.2** (despliegue definitivo web + Android y verificación del BFF web desplegado), **13.3** (documentación y entrega final) y publicación estable **v1.0.0** en `main`, además de `RNF-08` (99 %) y rotación coordinada de credenciales.

## Artefactos preparados

- `web/server.mjs` + `web/api/bff.mjs` + `web/src/api.ts` + `web/tests/bff.test.mjs` + `render.yaml`: servidor mismo-origen en Render (`web/dist` + BFF HMAC sobre loopback hasta `50 MB` sin tope de `4.5 MB` de Vercel), vinculación `method + path + query`, saneamiento de cabeceras externas, protección CSRF/Origin y paso de `__Host-sgip_session`.
- `backend/app/controllers/sessions.py`: vinculación HMAC a ruta y cadena de consulta (`path?query`).
- `backend/app/core/database.py` + `backend/app/main.py`: exigencia TLS (`verify-full` con `PGSSLROOTCERT` o `require`) en hosts remotos con `APP_ENV=production` y `/api/v1/salud`.
- `scripts/migrar_bd.py` + `scripts/tests/test_migrar_bd.py`: ejecutor reproducible `001`–`013` con `pg_advisory_lock`, recuperación `ROLLBACK` y verificación TLS.
- `.github/workflows/evaluar-vencimientos.yml`: periodicidad ratificada de `300 s` (`*/5 * * * *`) en repo público gratuito con `PROD_DATABASE_URL` de privilegios mínimos.
- **13.2.1 (Android Key Attestation + D15):** `backend/migrations/013_atestacion_movil.*`, `backend/app/core/android_attestation.py`, endpoints `/api/v1/sesiones/movil/{desafio,registrar-dispositivo,dispositivos/{id}/revocar}`, módulo nativo `mobile/modules/sgip-key-attestation` (`com.sgip.pereira.movil`), `mobile/src/services/attestation.ts`, APK `release` independiente `sgip-pereira-v1.0.0-release.apk` (`assets/index.android.bundle` + `libhermesvm.so`, sin Metro ni Expo Go) firmado con keystore privado fuera de Git (`SHA-256: 540a6faca4e04ee2f1dd88a2be3def9d1d8dd918cb296d9efea594f9e1fd1ac8`).
- **Auditoría de vulnerabilidades post-13.2.1:** Python `backend/.venv` (incluyendo `cryptography==51.0.0`) con `0` vulnerabilidades OSV; `web` (`npm audit --omit=dev`) con `0` vulnerabilidades; `mobile` (`npm audit --omit=dev`) con `0` críticas/altas y `3` moderadas transitivas en `minimatch` (`@expo/fingerprint` → `expo`).
- **Regresiones post-implementación:** `103` backend (`pytest -q`, cubriendo certificados no autorizados, desafíos reutilizados, solicitudes repetidas, dispositivos revocados y reversión/reaplicación `013`), `14` scripts (`unittest`, incluyendo `migrar_bd.py` `001`–`013`), `2` web BFF + `oxlint` (`0` errores/advertencias) + `vite build`, `16` móvil + `expo lint` + `tsc --noEmit` + antecedente histórico de exportación iOS (`1541` módulos, previo a exclusión de iOS).
