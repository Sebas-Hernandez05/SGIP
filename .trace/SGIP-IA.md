# Instrucción 07 · Clasificación asistida mediante Gemini API

30/11/2026. Rama `entrega/clasificacion-ia` desde `develop`
`5690d8bbc3ab368588609dbbbf9513f0c3bc3903`.
[Contrato IA](../docs/contrato-clasificacion-ia.md) ·
[Contrato duplicados](../docs/contrato-duplicados.md) ·
[Modelo corregido](../ref/SGIP_Diagrama_ER_Corregido.html) ·
[Atlas UIW-07](../ref/SGIP-Mockups.html)

## Fuentes y alcance

- RF-030 a RF-036, RR-01, RR-02, RNF-015 y RNF-016. [Requerimientos específicos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e)
- CU-06 (revisar y resolver recomendaciones de clasificación de IA). [Casos de uso](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8)
- Entidades `EJECUCION_IA` y `RECOMENDACION_IA` y pantalla `UIW-07`. [Modelo y pantallas](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a)

## Implementación

- **Base de datos (`backend/migrations/007_clasificacion_ia.up.sql` / `.down.sql`):** tablas `ejecuciones_ia` y `recomendaciones_ia` con restricciones de integridad y relación `1:0..1`, más ampliación de `reporte_historial_operacion_check` (`ia_aceptada`, `ia_modificada`, `ia_rechazada`) y protección de reversión (`SQLSTATE 55000`).
- **Backend (`backend/app/core/gemini.py`, `schemas/ia.py`, `repositories/ia.py`, `services/ia.py`, `controllers/ia.py`):**
  - Cliente `GeminiClassifierClient` con modelo configurable `GEMINI_MODEL=gemini-3.5-flash-lite`, `responseSchema` estructurado con `enum` de catálogos activos, manejo acotado de `404`, `429`, `503` (máximo 1 reintento), timeout y JSON inválido.
  - Carga privada de imágenes desde Supabase Storage (`sgip-evidencias`) y envío exclusivo de datos anonimizados sin PII ni coordenadas exactas.
  - Decisión humana atómica (`ACEPTADA`, `MODIFICADA`, `RECHAZADA`) con bloqueo por fila y por ciudadano (`DuplicadosRepository.lock_report_owner`), reintento idempotente (`200`), conflicto (`409`), clasificación (`ReportesRepository.classify`) y reevaluación (`DuplicadosRepository.reconcile_report`) únicamente al aceptar o modificar.
- **Frontend web (`web/src/iaApi.ts`, `ReportAIPanel.tsx`, `ClasificacionIA.tsx`, `Reportes.tsx`, `App.tsx`, `Duplicados.tsx`):**
  - Panel UIW-07 integrado en el detalle de UIW-06 (`?vista=gestion-reportes`) y bandeja dedicada `?vista=ia` para aceptar, modificar o rechazar recomendaciones manteniendo disponible la clasificación manual.

## Evidencias en Windows

| Comprobación | Resultado |
| --- | --- |
| Backend (`pytest` en PostgreSQL 16.16 desechable) | `python -B -m pytest -q -p no:cacheprovider` (incluye `tests/test_ia.py`). 76 aprobadas, 0 omitidas (66 de regresión + 10 de IA: descripción, solo fotografía, anonimización, catálogo inválido, errores 404/429/503 con reintento acotado, permisos 401/403, aceptar con reevaluación de duplicados, modificar, rechazar, idempotencia, concurrencia 200/409 y reversión/protección de migración 007). |
| Prueba real Gemini + Supabase + Microsoft Edge | Base desechable `sgip_qa_e2e_ia_*` con migraciones `001`–`007`, FastAPI HTTPS (`18443`), Vite HTTPS (`15443`), Supabase Storage real (`sgip-evidencias`) y `gemini-3.5-flash-lite`. Reporte con texto (`Alumbrado · Alta`, aceptado en UIW-06) y reporte únicamente fotográfico desde Storage (`Alumbrado · Media`, modificado en UIW-07). Dos filas `EXITOSA` verificadas en `ejecuciones_ia`/`recomendaciones_ia`; objeto temporal retirado de Supabase y base desechable eliminada. |
| Web (`oxlint`, `tsc -b && vite build`) | Código 0; 0 advertencias, 0 errores. |
| Scripts y Móvil | `test_entrega.py` (6), `test_qa_rf001_respuestas.py` (5), `expo lint`, `tsc --noEmit`, 14 pruebas móviles y `expo install --check`: todos código 0. |

## Limitaciones y pendientes

- La integración usa el nivel gratuito de `gemini-3.5-flash-lite`, sujeto a cuotas y disponibilidad temporal del proveedor externo.
- No se implementa identificación fotográfica automatizada de duplicados (pendiente de ratificación de RN-02).
- La migración `007_clasificacion_ia.up.sql` fue verificada en bases desechables de QA; su aplicación en `sgip_dev` se realizará con respaldo previo cuando corresponda.
