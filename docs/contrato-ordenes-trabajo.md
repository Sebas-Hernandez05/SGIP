# Órdenes de trabajo y asignación a cuadrillas · contrato de implementación

Cubre **RF-037 a RF-041**, **RF-046** (trazabilidad de creación y asignación), **RR-06**, **RR-07** y **CU-09 / CU-10**
([Requerimientos específicos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e),
[Casos de uso](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8),
[Modelo 5.3 y UIW-09](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a)).

## Reglas de negocio

- **Asociación obligatoria a reporte (RR-06, RF-037):** ninguna orden puede existir sin `reporte_id` válido (`404` si el reporte no existe). Crear o asignar una orden no cierra el reporte.
- **Prioridad derivada del reporte (RF-038):** `prioridad_id` se toma automáticamente de `reportes.prioridad_id`. Si el reporte aún no tiene prioridad asignada, la creación se rechaza (`422`). El funcionario no puede digitar una prioridad arbitraria independiente.
- **Fecha objetivo y recursos (RF-039, RF-040):** `fecha_objetivo` debe ser un instante válido no anterior a la creación (`422` si está en el pasado); `recursos_requeridos` exige entre 3 y 2000 caracteres.
- **Compatibilidad de cuadrilla (RF-041, RR-07):** solo un funcionario/administrador activo en canal web puede asignar o reasignar una orden (`409` en estados finales `finalizada`/`cancelada`). La cuadrilla debe cumplir:
  1. `cuadrillas.activo = TRUE`.
  2. `cuadrillas.area_responsable_id = orden.area_responsable_id` (área requerida).
  3. Contar con todas las `capacidades` activas requeridas por la orden (`orden_capacidades`).
- **Trazabilidad (RF-046):** cada creación, asignación o reasignación registra fila en `historial_orden` y evento informativo (`orden_creada`, `orden_asignada`) en `reporte_historial`.
- **Control de IA:** Gemini no puede crear ni asignar órdenes autónomamente.

## Endpoints REST (`/api/v1/ordenes`)

| Método y ruta | Actor / Canal | Descripción |
| --- | --- | --- |
| `GET /catalogos` | `funcionario` / `administrador` (web) | Áreas responsables, capacidades y cuadrillas activas. |
| `GET /` | `funcionario` / `administrador` (web) | Listado de órdenes (filtros opcionales `reporte_id`, `estado`). |
| `POST /` | `funcionario` / `administrador` (web) | Crea orden (`reporte_id`, `fecha_objetivo`, `recursos_requeridos`, `area_responsable_id?`, `capacidad_ids?`, `actividades?`, `cuadrilla_id?`). |
| `GET /{orden_id}` | `funcionario` / `administrador` (web) | Detalle completo con reporte, capacidades, actividades e historial. |
| `GET /{orden_id}/cuadrillas-compatibles` | `funcionario` / `administrador` (web) | Evalúa compatibilidad y motivos de incompatibilidad por cuadrilla. |
| `PATCH /{orden_id}/asignacion` | `funcionario` / `administrador` (web) | Asigna o reasigna una cuadrilla compatible (`FOR UPDATE`, `200`, `409`, `422`). |
| `GET /mias` | `cuadrilla` (móvil, prep. Inst. 09) | Lista exclusivamente las órdenes asignadas a cuadrillas a las que pertenece el usuario autenticado. |
| `GET /mias/{orden_id}` | `cuadrilla` (móvil, prep. Inst. 09) | Detalle de una orden asignada a la cuadrilla del usuario (`403` si pertenece a otra cuadrilla o no está asignada). |
