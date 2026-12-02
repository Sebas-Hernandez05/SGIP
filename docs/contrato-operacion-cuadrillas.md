# Operación de cuadrillas y evidencias de campo · contrato de implementación

Cubre **RF-042 a RF-047**, **RR-08**, **RR-10** y **CU-11 a CU-14**
([Requerimientos específicos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e),
[Casos de uso](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8),
[Modelo 5.3 y UIM-05/06/07](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a)).

## Reglas de negocio

- **Autenticación y pertenencia (RF-042, RR-08):** todas las operaciones móviles exigen sesión activa con rol `cuadrilla` en canal `movil` y pertenencia verificada a `ordenes_trabajo.cuadrilla_id` (`403` si pertenece a otra cuadrilla).
- **Aceptación de orden (`POST /api/v1/ordenes/mias/{orden_id}/aceptar`):** solo órdenes en estado `asignada` (`409` en otro estado; idempotente si la orden ya fue aceptada por la misma cuadrilla o rechazada según transición). Registra `aceptada_en`, `aceptada_por_id` y fila `aceptacion` en `historial_orden`.
- **Ciclo de vida de actividades (RF-043, RF-044, CU-11 a CU-13):**
  - **Iniciar:** `pendiente` → `en_proceso` (la orden debe estar `aceptada` o `en_proceso`; al iniciar la primera actividad, la orden pasa a `en_proceso`). Registra `inicio_en` y evento `actividad_iniciada`.
  - **Pausar:** `en_proceso` → `pausada`, exigiendo `motivo` (3–500 caracteres). Crea fila en `pausas_actividad` con `pausa_en` y `pausada_por_id`, y evento `actividad_pausada`.
  - **Reanudar:** `pausada` → `en_proceso`. Cierra la pausa abierta en `pausas_actividad` (`reanudacion_en`, `reanudada_por_id`) y registra `actividad_reanudada`.
  - **Finalizar:** `en_proceso` → `finalizada` (opcionalmente `observacion`). Registra `cierre_en` y `actividad_finalizada`. Cuando todas las actividades de la orden están `finalizada`, la orden pasa a `finalizada` (`cambio_estado` con `reporte_conservado: true`), **sin cerrar automáticamente el reporte ciudadano** (`RR-10`).
  - **Protección:** las actividades `finalizada` no admiten nuevas pausas, reanudaciones, inicios ni modificaciones (`409`).
- **Evidencias de campo (`antes`, `durante`, `despues`) (RF-045, CU-14):**
  - Carga multiparte (`FormData`) validando extensión, MIME y firma binaria real (`JPEG`, `PNG`, `WEBP`, hasta 5 MiB) y almacenamiento en bucket privado `sgip-evidencias` bajo `ordenes/{orden_id}/actividades/{actividad_id}/{uuid}.{ext}`.
  - **Idempotencia en reintentos (migración `012`):** admite cabecera `Idempotency-Key` (UUID generado en cliente móvil por operación lógica de subida). En PostgreSQL se persiste `(actividad_id, subido_por, idempotencia_clave)` con índice único parcial `uq_evidencias_actividad_idempotencia` y `idempotencia_hash` (SHA-256). Una repetición válida con el mismo contenido y `momento` devuelve la evidencia existente (`201`) sin subir otro objeto ni duplicar filas o historial; si se reutiliza la clave con contenido o `momento` distinto, responde `409`. Una nueva subida intencionada genera una clave UUID distinta y se registra independientemente.
  - Si falla la escritura en PostgreSQL tras subir el objeto, se elimina el objeto huérfano en Supabase Storage (`delete_object`).
  - Consulta de imágenes autenticada exclusivamente mediante `GET /api/v1/ordenes/{orden_id}/evidencias/{evidencia_id}` (web funcionario y cuadrilla asignada).
- **Consistencia y concurrencia:** bloqueo pesimista (`FOR UPDATE`) sobre la fila de `ordenes_trabajo` y `actividades_orden` en cada transición.

## Endpoints REST (`/api/v1/ordenes`)

| Método y ruta | Actor / Canal | Descripción |
| --- | --- | --- |
| `GET /mias` | `cuadrilla` (`movil`) | Órdenes asignadas a cuadrillas del usuario autenticado. |
| `GET /mias/{orden_id}` | `cuadrilla` (`movil`) | Detalle de orden con reporte, capacidades, actividades, pausas, evidencias e historial. |
| `POST /mias/{orden_id}/aceptar` | `cuadrilla` (`movil`) | Acepta la orden asignada (`asignada` → `aceptada`). |
| `POST /mias/{orden_id}/actividades/{actividad_id}/iniciar` | `cuadrilla` (`movil`) | Inicia una actividad (`pendiente` → `en_proceso`). |
| `POST /mias/{orden_id}/actividades/{actividad_id}/pausar` | `cuadrilla` (`movil`) | Pausa una actividad (`en_proceso` → `pausada`) con `motivo`. |
| `POST /mias/{orden_id}/actividades/{actividad_id}/reanudar` | `cuadrilla` (`movil`) | Reanuda una actividad pausada (`pausada` → `en_proceso`). |
| `POST /mias/{orden_id}/actividades/{actividad_id}/finalizar` | `cuadrilla` (`movil`) | Finaliza una actividad (`en_proceso` → `finalizada`). |
| `POST /mias/{orden_id}/actividades/{actividad_id}/evidencias` | `cuadrilla` (`movil`) | Sube evidencia de campo (`momento`: `antes` \| `durante` \| `despues`). |
| `GET /{orden_id}/evidencias/{evidencia_id}` | `funcionario`/`administrador` (`web`) o `cuadrilla` asignada (`movil`) | Descarga autenticada de la fotografía desde `sgip-evidencias`. |
