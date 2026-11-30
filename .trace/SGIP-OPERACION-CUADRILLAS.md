# Instrucción 09 · Operación de cuadrillas y evidencias de campo

30/11/2026. Rama `entrega/operacion-cuadrillas` desde `develop`
`318d840f6dab1b22b420ffc095d50f55ecce7eac` (PR #17).
[Contrato operación cuadrillas](../docs/contrato-operacion-cuadrillas.md) ·
[Modelo corregido](../ref/SGIP_Diagrama_ER_Corregido.html) ·
[Atlas UIM-05/06/07](../ref/SGIP-Mockups.html)

## Fuentes y alcance

- RF-042 a RF-047, RR-08 y RR-10. [Requerimientos específicos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e)
- CU-11 (iniciar actividad), CU-12 (pausar/reanudar), CU-13 (finalizar actividad) y CU-14 (evidencias de campo). [Casos de uso](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8)
- Entidades `PAUSA_ACTIVIDAD`, `EVIDENCIA` (`actividad_id`, `momento`) y pantallas `UIM-05`, `UIM-06`, `UIM-07`. [Modelo y pantallas](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a)

## Implementación

- **Base de datos (`backend/migrations/009_operacion_cuadrillas.up.sql` / `.down.sql`):**
  - Columnas `aceptada_en` y `aceptada_por_id` en `ordenes_trabajo`.
  - Tabla `pausas_actividad` (`actividad_id`, `pausa_en`, `reanudacion_en`, `motivo`, `pausada_por_id`, `reanudada_por_id`).
  - Ampliación de `evidencias` (`reporte_id` nullable, `actividad_id` FK, `momento` en `antes` / `durante` / `despues` con restricción XOR entre reporte y actividad).
  - Ampliación de `historial_orden_operacion_check` para `aceptacion`, `actividad_iniciada`, `actividad_pausada`, `actividad_reanudada`, `actividad_finalizada`, `evidencia_campo` y protección de reversión (`SQLSTATE 55000`).
- **Backend (`schemas/ordenes.py`, `repositories/ordenes.py`, `services/ordenes.py`, `controllers/ordenes.py`):**
  - Endpoints `/api/v1/ordenes/mias/{orden_id}/aceptar`, `/actividades/{actividad_id}/{iniciar,pausar,reanudar,finalizar,evidencias}` y `/api/v1/ordenes/{orden_id}/evidencias/{evidencia_id}`.
  - Transacciones con `FOR UPDATE`, validación de firma real de imagen (`JPEG`, `PNG`, `WEBP`) en almacenamiento privado `sgip-evidencias` con limpieza ante fallo de BD, y conservación del reporte ciudadano al finalizar la orden (`RR-10`).
- **Móvil (`mobile/src/services/ordenes.ts`, `mobile/src/app/ordenes.tsx`, `mobile/src/app/ingresar.tsx`):**
  - Pantallas `UIM-05` (bandeja de cuadrilla), `UIM-06` (detalle, aceptación, inicio, pausa con motivo, reanudación y cierre) y `UIM-07` (evidencias `antes` / `durante` / `despues` con cámara y galería).
  - Carga multiparte compatible con Expo SDK 58 / Android mediante `XMLHttpRequest` (`{ uri, name, type }`).
- **Web (`web/src/ordenesApi.ts`, `web/src/Ordenes.tsx`):**
  - Seguimiento en vivo de aceptación, actividades, pausas, historial completo y miniaturas autenticadas de evidencias de campo (`FieldEvidenceThumb`).

## Evidencias en Windows y dispositivo físico

| Comprobación | Resultado |
| --- | --- |
| Backend (`pytest` en PostgreSQL 16.16 desechable) | `tests/test_operacion_cuadrillas.py` + regresión completa (`83 passed` tras cambios de backend). |
| Prueba física integral en Android (`motorola edge 60 fusion`, Android `17`, Expo Go `58.0.5`, USB `adb reverse`) | Flujo completo sin errores: funcionario creó y asignó `ORD-000001` desde Edge; cuadrilla (`cuadrilla@example.com`) inició sesión en Expo Go, aceptó la orden, inició actividad, probó permiso de cámara denegado y carga desde galería (`durante`), pausó (`Lluvia fuerte`) y reanudó, cargó foto desde cámara (`despues`) y finalizó actividad. En Edge (`https://127.0.0.1:15443/?vista=ordenes`) y PostgreSQL desechable se verificaron los 10 eventos de historial, pausa cerrada, 2 evidencias cargadas (`200 image/jpeg`) y reporte `SGIP-AND-01` conservado en `clasificado`. |
| Limpieza de QA | Se eliminaron los 2 objetos temporales de `sgip-evidencias`, se eliminó la base `sgip_qa_android_09`, se retiraron `adb reverse`, el archivo temporal `/sdcard/Download/sgip-qa-ca.crt` y certificados QA locales. |

## Pendientes y decisiones

- **D15:** se conserva pendiente el mecanismo definitivo de verificación de canal en producción.
- **Regla de cierre con evidencia `despues`:** actualmente el backend permite finalizar una actividad sin exigir obligatoriamente al menos una fotografía `despues` (en la prueba física se subieron `durante` y `despues`). Queda a consideración del equipo si en una iteración posterior se exige evidencia `despues` obligatoria para cerrar actividad.
- **Migración `009` en `sgip_dev`:** verificada en bases desechables; pendiente de aplicar con respaldo previo tras aprobar e integrar la entrega.
