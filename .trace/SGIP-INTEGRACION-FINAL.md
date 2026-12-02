# Instrucción 12.1 · Auditoría integral, integración y seguridad (entrega intermedia)

02/12/2026. Rama `entrega/integracion-final` desde `develop`
`1a5c99c3adecd463f0f2b667c0075fd647b99645` (PR #20).
[Matriz de trazabilidad integral](../docs/matriz-trazabilidad-sgip.md) ·
[Contrato indicadores](../docs/contrato-indicadores.md)

> **Estado de avance intermedio:** la auditoría técnica de la **instrucción 12.1** está completada, pero las **decisiones pendientes** (`D15`, `UIM-10`, `RN-02`, `D04`, `D07`, `D09`) y la **aceptación física integral en Moto Edge 60 Fusion (instrucción 12.2)** todavía no están completas. Esta entrega intermedia conserva el avance en `entrega/integracion-final` sin integrarlo a `develop`.

## 1. Resumen de auditoría de cumplimiento

- **Requerimientos funcionales (`RF-001`–`RF-059`, 59):** `52` aprobados, `7` parciales (`RF-002` por D15 prod, `RF-007` por UIM-10, `RF-020`/`RF-022` por D04, `RF-029` por RN-02, `RF-047` por captura física pendiente de momento `antes`, `RF-051` por D09 ciclos tras reapertura), `0` fallidos.
- **Requerimientos no funcionales (`RNF-01`–`RNF-18`, 18):** `14` aprobados, `3` parciales (`RNF-05`, `RNF-08`, `RNF-12`), `1` pendiente (`RNF-10` disponibilidad 99 % no comprobable localmente).
- **Restricciones y reglas (`RR-01`–`RR-10`, `RN-01`–`RN-02`, 12):** `10` aprobadas, `1` parcial (`RR-08` por D15), `1` pendiente (`RN-02`).

## 2. Seguridad y alternativas técnicas (D15 y cron externo)

- **Controles verificados:** hash `scrypt`, sesión única en `sesiones_usuario` (revocación atómica de sesiones previas al iniciar sesión), `NO_STORE` en respuestas sensibles, RBAC por rol y propietario (`401`/`403`/`404`), validación binaria de imágenes (`JPEG`/`PNG`/`WEBP`) y almacenamiento privado `sgip-evidencias`, `HTTPSRedirectMiddleware` en producción, CORS explícito, auditoría atómica y bloqueos `FOR UPDATE` / `pg_try_advisory_xact_lock`.
- **D15 (mecanismo de canal en producción):** `X-SGIP-Canal` declarado por el cliente no basta en producción. Se propone para ratificación:
  1. **Web (`funcionario`/`administrador`):** validación de `Origin`/`Sec-Fetch-Site` + cookie `__Host-sgip_session` (`HttpOnly; Secure; SameSite=Lax`) + atestación firmada (HMAC/mTLS) inyectada por el proxy inverso/BFF del dominio web oficial (eliminando cabeceras falsificadas del cliente).
  2. **Móvil (`cuadrilla`):** verificación mediante **Play Integrity API** (Android) / **App Attest** (iOS) o aserción firmada de compilación al emitir el token `movil`.
- **Evaluador de vencimientos en producción (`app/jobs/evaluar_vencimientos.py`):** añadido trabajo CLI seguro ejecutable por cron/worker externo (`python -m app.jobs.evaluar_vencimientos`) sin exponer ningún endpoint HTTP sin autenticación.
- **Rotación de credenciales antes de despliegue:** `SUPABASE_SECRET_KEY` y `GEMINI_API_KEY` usados durante pruebas locales en `.env` (fuera de Git) deben rotarse coordinadamente con el equipo antes del despliegue definitivo sin revocar claves compartidas unilateralmente.

## 3. Auditoría de dependencias

- **Web (`npm audit`):** `0` vulnerabilidades.
- **Móvil (`npm audit`):** `3` vulnerabilidades moderadas en `minimatch` (`7.0.0–11.0.7`) dentro de `@expo/fingerprint` (herramienta de compilación/CLI, no incluida en el bundle de ejecución Android/iOS). Se conserva Expo SDK 58 sin ejecutar `npm audit fix --force`.
- **Backend (`pip check`):** `No broken requirements found`. La única advertencia en `pytest` (`starlette/testclient.py:37`, `anyio.abc.BlockingPortal`) proviene únicamente del cliente de pruebas `TestClient` y no afecta a producción.

## 4. Rendimiento reproducible (`RNF-09`)

Medido sobre PostgreSQL 16.16 desechable (`sgip_qa_perf_12`, 50 reportes, 30 órdenes, 30 actividades, 10 pausas) con `TestClient`:
- **Simples (máx. 2000 ms):** `POST /sesiones` avg `197.9 ms`, `GET /sesiones/actual` avg `39.1 ms`, `GET /reportes/mios` avg `60.9 ms`, `GET /reportes` avg `51.9 ms`, `GET /ordenes/mias` avg `53.2 ms`, `GET /notificaciones` avg `40.3 ms`.
- **Complejas (máx. 10000 ms):** `GET /indicadores` avg `67.9 ms`, `POST /indicadores/vencimientos/evaluar` avg `48.5 ms`, ráfaga concurrente 5x `GET /indicadores` total `214.7 ms`.
- **Disponibilidad 99 % (`RNF-10`):** pendiente de medición continua en despliegue real.

## 5. Pruebas físicas pendientes para Instrucción 12.2

- Aceptación física integral en **Moto Edge 60 Fusion** (Android 17, Expo Go SDK 58), incluyendo captura física del momento `antes` y recuperación tras fallo de red en campo.
