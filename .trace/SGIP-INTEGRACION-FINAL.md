# Instrucción 12.1 y 12.2 · Auditoría integral, integración, seguridad y aceptación física

02/12/2026. Rama `entrega/integracion-final` desde `develop`
`1a5c99c3adecd463f0f2b667c0075fd647b99645` (PR #20). Commit intermedio previo: `cd37c4de4bd5a5f25407b1616f0eb55094eaa39e`.
[Matriz de trazabilidad integral](../docs/matriz-trazabilidad-sgip.md) ·
[D15 canal operativo](../docs/d15-canal-operativo.md) ·
[Contrato indicadores](../docs/contrato-indicadores.md)

> **Estado:** **instrucciones 12.1 y 12.2 completadas** con decisiones `UIM-10`, `RN-02`, `D04`, `D07`, `D09` ratificadas, actualización controlada de dependencias Python (`0` vulnerabilidades OSV), soporte BFF HMAC método+ruta para `D15` web y aceptación física integral en **Moto Edge 60 Fusion** (Android 17, Expo Go SDK 58) + Microsoft Edge; pendiente únicamente despliegue en producción de `D15` (`RR-09`/`RR-10`) y SLA `RNF-08`.

## 1. Conteos definitivos de la matriz (contrastada con Notion)

- **Requerimientos funcionales (`RF-001`–`RF-059`, 59):** `58` aprobados, `1` parcial (`RF-002` por D15 prod), `0` fallidos.
- **Requerimientos no funcionales (`RNF-01`–`RNF-18`, 18):** `16` aprobados, `1` parcial (`RNF-03` HTTPS/D15 prod), `1` pendiente (`RNF-08` disponibilidad 99 % no comprobable localmente), `0` fallidos.
- **Restricciones y reglas (`RR-01`–`RR-10`, `RN-01`–`RN-02`, 12):** `10` aprobadas, `2` parciales (`RR-09`, `RR-10` por D15 prod), `0` fallidas.

## 2. Decisiones ratificadas y cambios aplicados

- **D15 (canal operativo):** implementado `_production_channel_verified` en `backend/app/controllers/sessions.py` para `web` (firma HMAC-SHA256 `X-SGIP-Canal-Firma`/`X-SGIP-Canal-Ts` ±60 s desde proxy BFF + `Origin` + cookie `__Host-sgip_session`); en `movil` permanece bloqueado (`403`) en `APP_ENV=production` hasta contar con compilación nativa y Play Integrity / App Attest ([d15-canal-operativo.md](../docs/d15-canal-operativo.md)).
- **UIM-10:** administración excluida del alcance móvil MVP; se mantiene completa en Web (`RF-005`).
- **RN-02:** comparación visual humana asistida en `Duplicados.tsx`; visión por computador / hashing aplazados.
- **D04:** descripción `10–2000` caracteres sin foto, o `0–2000` caracteres con fotografía válida (`services/reportes.py`).
- **D07:** topes de `tipos_evidencia` parametrizables entre `1` y `50 MB` para reportes ciudadanos (defecto `10 MB`) y tope explícito de `5 MiB` en evidencias de campo de cuadrillas (`services/ordenes.py`).
- **D09:** única valoración por ciudadano y reporte (`validaciones_ciudadanas`); ciclos múltiples aplazados.
- **Validaciones de imagen:** actualizado `web/src/Reportes.tsx` (`accept="image/jpeg,image/png,image/webp"`) alineado con móvil y backend.

## 3. Dependencias actualizadas y auditoría posterior

- **Python (`backend/requirements.txt` y `backend/.venv`):** actualizados `fastapi==0.165.0`, `starlette==1.10.0`, `python-multipart==0.0.34`, `pytest==9.2.0`. Re-ejecutado `pip check` (`No broken requirements found`) y consulta OSV (`api.osv.dev`) sobre los `30` paquetes instalados: **`VULNERABLE=0`**.
- **Web (`npm audit`):** `0` vulnerabilidades.
- **Móvil (`npm audit` y Expo SDK 58):** `3` moderadas en `minimatch` dentro de `@expo/fingerprint` (herramienta CLI/build, no incluida en runtime móvil; sin `npm audit fix --force`). Parches menores disponibles en Expo SDK 58 (`@expo/ui@~58.1.0`, `expo@~58.1.1`, `expo-location@~58.0.24`, `expo-router@~58.0.34`) documentados sin modificar lockfiles.

## 4. Verificaciones representativas externas y rendimiento

- **Supabase Storage (`sgip-evidencias`):** subida, descarga (`25` bytes) y eliminación verificada de objeto PNG ficticio (`cleaned=True`).
- **Gemini API (`gemini-3.5-flash-lite`):** clasificación real de 1 reporte ficticio anonimizado (`Alumbrado Público`, `Media`).
- **Rendimiento `RNF-09` (`sgip_qa_perf_12`, `N=20`):** simples `38.6–183.9 ms` avg (`max 279.5 ms`), complejas `51.9–63.7 ms` avg (`max 150.4 ms`, 5x conc. `197.7 ms`) y cron CLI `app.jobs.evaluar_vencimientos` (`exit 0`).

## 5. Aceptación física integral 12.2 (Moto Edge 60 Fusion + Edge)

- **Entorno QA desechable (`sgip_qa_12_2`, PostgreSQL 16.16, TLS QA + USB `adb reverse`, cuentas ficticias):** verificado de extremo a extremo en los cuatro roles (`ciudadano`, `funcionario`, `cuadrilla`, `administrador`).
- **Hallazgos corregidos durante la prueba física:**
  - `mobile/src/app/reportes.tsx` + `mobile/src/services/api.ts` + `mobile/src/services/reportes.ts`: subida multipart nativa (`{ uri, name, type }` vía `XMLHttpRequest` compartido con `ordenes.ts`) y autocompletado de `ubicacion_texto` al usar GPS para habilitar reportes solo con fotografía en Android.
  - `web/src/Ordenes.tsx`: alerta visible junto al botón de envío cuando faltan campos obligatorios al crear órdenes.
  - `backend/app/controllers/sessions.py`: enlace de firma HMAC BFF web a método + ruta (`web:{ts}:{origin}:{method}:{path}`) verificado en `test_sessions.py`.
- **Flujos validados físicamente:** reporte con descripción (`REP-2026-000001`), reporte solo con fotografía (`REP-2026-000002` en bucket privado `sgip-evidencias`), clasificación manual e IA (`gemini-3.5-flash-lite`), orden `ORD-000001`, evidencias `antes`/`durante`/`despues`, pausa/reanudación, fallo de red controlado en subida (`adb reverse --remove tcp:18000`) y reintento sin duplicados ni huérfanos, solicitud/respuesta de información, confirmación de resolución, cierre, notificación, valoración, reapertura aprobada, administración web (`Cuentas`, `Parametrizacion`), `UIW-11` (`?vista=indicadores`) y alerta de vencimiento con `app.jobs.evaluar_vencimientos` (`ORD-000002`).
- **Limpieza:** eliminados los 4 objetos de prueba de `sgip-evidencias`, base temporal `sgip_qa_12_2`, túneles `adb reverse` y procesos QA; conservada `sgip_dev` con migraciones `001`–`011`.

## 6. Instrucción 12.3 · Idempotencia de evidencias de campo y cierre de bloqueos PR #21

- **Migración reversible `012_evidencias_idempotencia` (`up`/`down`):** añade `idempotencia_clave` (`UUID`), `idempotencia_hash` (SHA-256) e índice único parcial `uq_evidencias_actividad_idempotencia (actividad_id, subido_por, idempotencia_clave)`.
- **Backend (`controllers/ordenes.py`, `services/ordenes.py`, `repositories/ordenes.py`):** acepta cabecera `Idempotency-Key`, serializa con `FOR UPDATE` (`lock_activity`), devuelve la evidencia existente (`201`) ante repetición válida tras pérdida de respuesta sin duplicar objetos ni historial, rechaza con `409` la reutilización con contenido o `momento` distinto, conserva cargas intencionadas con distinta clave y mantiene limpieza compensatoria en Supabase.
- **Móvil (`mobile/src/services/ordenes.ts`, `mobile/src/app/ordenes.tsx`):** genera una clave UUID v4 por operación lógica (`generateIdempotencyKey`), la conserva intacta ante fallos para el botón **Reintentar subida** y genera una nueva al iniciar otra carga.
- **Pruebas específicas y regresiones:** `test_operacion_cuadrillas.py` (`5/5` incluyendo pérdida de respuesta post-persistencia, concurrencia, fallo de almacenamiento/DB y reversión `012`), suite backend (`100 passed`), móvil (`expo lint`, `tsc --noEmit`, `16/16` unitarias con `ordenes.test.mjs`).
- **GitHub Actions (PR #21):** verificado que `SGIP CI` (`435036114`) está `active`, `permissions.enabled=true` y `develop` sin reglas de bloqueo; el nuevo commit sobre `entrega/integracion-final` disparará el evento `synchronize` en el PR #21 existente.
