# Instrucción 08 · Creación y asignación de órdenes de trabajo

30/11/2026. Rama `entrega/ordenes-trabajo` desde `develop`
`36c9f680dd2100541785fb1e1f21e26d798e0d38`.
[Contrato órdenes](../docs/contrato-ordenes-trabajo.md) ·
[Modelo corregido](../ref/SGIP_Diagrama_ER_Corregido.html) ·
[Atlas UIW-09](../ref/SGIP-Mockups.html)

## Fuentes y alcance

- RF-037 a RF-041, RF-046 (creación/asignación), RR-06 y RR-07. [Requerimientos específicos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e)
- CU-09 (crear orden de trabajo) y CU-10 (asignar orden de trabajo a una cuadrilla). [Casos de uso](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8)
- Entidades `ORDEN_TRABAJO`, `ACTIVIDAD_ORDEN`, `HISTORIAL_ORDEN` y pantalla `UIW-09`. [Modelo y pantallas](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a)

## Implementación

- **Base de datos (`backend/migrations/008_ordenes_trabajo.up.sql` / `.down.sql`):** secuencia `seq_ordenes_codigo`, tablas `ordenes_trabajo`, `orden_capacidades`, `actividades_orden` y `historial_orden`, ampliación de `reporte_historial_operacion_check` (`orden_creada`, `orden_asignada`) y protección de reversión (`SQLSTATE 55000`).
- **Backend (`schemas/ordenes.py`, `repositories/ordenes.py`, `services/ordenes.py`, `controllers/ordenes.py`):**
  - Derivación automática de `prioridad_id` desde el reporte (`RF-038`), validación de `fecha_objetivo` y `recursos_requeridos`, evaluación de compatibilidad (`area_responsable`, `capacidades`, cuadrilla activa) y asignación transaccional con `FOR UPDATE` y trazabilidad en `historial_orden` + `reporte_historial`.
  - Contrato de lectura móvil (`GET /api/v1/ordenes/mias` y `GET /api/v1/ordenes/mias/{orden_id}`) restringido a miembros de la cuadrilla asignada (`cuadrilla` en canal `movil`) en preparación para la instrucción 09.
- **Frontend web (`web/src/ordenesApi.ts`, `Ordenes.tsx`, `Reportes.tsx`, `App.tsx`, `ClasificacionIA.tsx`, `Duplicados.tsx`):**
  - Vista UIW-09 (`?vista=ordenes`) integrada desde el detalle de reporte en UIW-06 (`?vista=gestion-reportes`), mostrando prioridad derivada, incompatibilidades explicadas por cuadrilla y línea de tiempo de la orden.

## Evidencias en Windows

| Comprobación | Resultado |
| --- | --- |
| Backend (`pytest` en PostgreSQL 16.16 desechable) | `python -B -m pytest -q -p no:cacheprovider` (incluye `tests/test_ordenes.py`). 80 aprobadas, 0 omitidas (76 de regresión + 4 de órdenes: creación con prioridad derivada, rechazo sin reporte/fecha inválida/recursos/cuadrilla incompatible o inactiva, permisos `401`/`403` y contrato móvil `/mias`, concurrencia de asignación y reversión/protección de migración `008`). |
| Demostración funcional en Microsoft Edge | FastAPI HTTPS (`18443`), Vite HTTPS (`15443`) y PostgreSQL 16.16 desechable. Desde UIW-06 en un reporte clasificado (`Alumbrado`, `Alta`) se navegó a UIW-09, se creó `ORD-000001` con prioridad derivada `Alta`, se verificó el bloqueo explicativo de `Cuadrilla Vías 1` y se asignó `Cuadrilla Luz 1`. En PostgreSQL se confirmó estado `asignada`, `responsable_id`, reporte aún en `clasificado` y eventos `creacion` + `asignacion`. |
| Web (`oxlint`, `tsc -b && vite build`) | Código 0; 0 advertencias, 0 errores. |
| Scripts y Móvil | `test_entrega.py` (6), `test_qa_rf001_respuestas.py` (5), `expo lint`, `tsc --noEmit`, 14 pruebas móviles y `expo install --check`: todos código 0. |

## Pendientes

- Ejecución móvil de actividades (`UIM-05`/`UIM-06`: aceptación, inicio, pausas, reanudaciones, finalización y evidencias de campo) reservada para la instrucción 09.
- La migración `008_ordenes_trabajo.up.sql` fue verificada en bases desechables de QA; su aplicación en `sgip_dev` se realizará con respaldo previo tras aprobar la entrega.
