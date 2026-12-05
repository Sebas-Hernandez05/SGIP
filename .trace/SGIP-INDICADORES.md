# Instrucción 11 · Indicadores, estadísticas y vencimientos

02/12/2026. Rama `entrega/indicadores` desde `develop`
`ff7bc827572f32bc801222e5684cec63a49c9a9b` (PR #19).
[Contrato indicadores](../docs/contrato-indicadores.md) ·
[Modelo y UIW-11](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a) ·
[Atlas UIW-11](../ref/SGIP-Mockups.html)

## Fuentes y alcance

- RF-054 a RF-059. [Requerimientos específicos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e)
- CU-19 y referencia a CU-26. [Casos de uso](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8)
- Pantalla `UIW-11` y reutilización de `NOTIFICACION` / `NOTIFICACION_DESTINATARIO` (`010_seguimiento_comunicaciones`).

## Reglas ratificadas e implementación

- **Base de datos (`backend/migrations/011_indicadores_vencimientos.up.sql` / `.down.sql`):** índices `idx_ordenes_vencimiento` (parcial sobre órdenes no terminales) e `idx_reporte_historial_operacion_fecha` para acelerar consultas agregadas y detección de vencimientos sin duplicar tablas.
- **Backend (`schemas/indicadores.py`, `repositories/indicadores.py`, `services/indicadores.py`, `controllers/indicadores.py`, `main.py`):**
  - Consultas CTE en PostgreSQL para totales, estados, categoría, zona, filtro por rango de fechas (`fecha_desde`, `fecha_hasta`, `422` si el rango es invertido), tiempos de atención acumulados desde creación (descontando pausas e informando `incluidos`/`excluidos`) y casos vencidos sin duplicar reportes con múltiples órdenes.
  - Evaluador automático en `FastAPI lifespan` (`SGIP_VENCIMIENTOS_INTERVALO_SEGUNDOS`, defecto `300`) + `POST /api/v1/indicadores/vencimientos/evaluar`, usando `pg_try_advisory_xact_lock` y `crear_notificacion_interna` (`tipo='VENCIMIENTO'`, clave `vencimiento-orden:{orden_id}:{fecha_objetivo}`) dirigido exclusivamente a `funcionario` activos (`RF-059`), manteniendo acceso del `administrador` al panel (`RF-054`).
- **Frontend web (`web/src/indicadoresApi.ts`, `Indicadores.tsx`, `Notificaciones.tsx`, `App.tsx`, navbars):**
  - Vista `UIW-11` (`?vista=indicadores`) con tarjetas KPI, gráficos con patrones/etiquetas y tablas textuales, filtros incluyendo rango de fechas (`Desde` / `Hasta`), casos vencidos y evaluación manual; integración de alertas `VENCIMIENTO` en `Notificaciones.tsx`.

## Evidencias en Windows

| Comprobación | Resultado |
| --- | --- |
| Backend (`tests/test_indicadores.py` + regresión completa en PostgreSQL 16.16 desechable) | Verificados totales, agrupaciones, filtros (incluyendo rango de fechas y `422`), tiempos con pausas y reaperturas, múltiples órdenes sin duplicación, permisos `401`/`403` en panel y evaluación manual, destinatarios exclusivamente `funcionario`, acceso autorizado a recursos desde avisos, concurrencia (`Barrier(2)`), idempotencia, evaluador `lifespan` sin abrir panel y reversión/reaplicación de `011`. |
| Demostración funcional en Microsoft Edge | FastAPI HTTPS (`18443`), Vite HTTPS (`15443`) y PostgreSQL 16.16 desechable (`sgip_qa_edge_11`). Verificado filtro por rango de fechas (`#f-desde`/`#f-hasta`), `SGIP-IND-01` / `ORD-EDGE-01`, tiempo efectivo `2.00 h`, evaluación manual (`200 OK`) y `Alerta de caso vencido` en `?vista=notificaciones`. |
| Web (`oxlint`, `tsc -b && vite build`) | Código 0; 0 advertencias, 0 errores. |
| Móvil (`expo lint`, `tsc --noEmit`, `expo install --check`, `node --test`, `expo export`) | Exportaciones Android (`1642` módulos) e iOS (`1537` módulos) exitosas; `14 pass, 0 fail`. |

## Limitaciones y consideración de despliegue

- **Evaluador periódico en proceso FastAPI:** depende de que el proceso FastAPI permanezca activo (`lifespan`); en un despliegue *serverless* o con escalado a cero en producción deberá complementarse con un cron externo.
- **Pendientes:** `D15` operativo y aplicación de migración `011` en `sgip_dev` (con respaldo previo tras aprobar e integrar la entrega).
