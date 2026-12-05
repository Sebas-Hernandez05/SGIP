# Indicadores, estadísticas y vencimientos · contrato de implementación

Cubre **RF-054 a RF-059**, **CU-19**, **CU-26** y **UIW-11**
([Requerimientos específicos](https://app.notion.com/p/3de14e04c5cb803babfaefe03b6fbf3e),
[Casos de uso](https://app.notion.com/p/3df14e04c5cb80bd8e49e1dc752421a8),
[Modelo 5.3 y UIW-11](https://app.notion.com/p/3de14e04c5cb809e9250e58428b4e44a)).

## Endpoints REST (`/api/v1/indicadores`)

| Método y ruta | Actor / Canal | Descripción |
| --- | --- | --- |
| `GET /api/v1/indicadores` | `funcionario` / `administrador` (`web`, `RF-054`) | Totales, distribución por estado, agrupación por categoría y zona, tiempos de atención y listado de casos vencidos (filtros: `categoria_id`, `zona_id`, `estado_codigo`, `prioridad_id`, `fecha_desde`, `fecha_hasta`, `solo_vencidos`; `422` si `fecha_desde > fecha_hasta`). |
| `POST /api/v1/indicadores/vencimientos/evaluar` | `funcionario` / `administrador` (`web`) | Evalúa órdenes activas vencidas y emite alertas internas (`tipo='VENCIMIENTO'`) a funcionarios activos sin duplicar episodios vigentes. |

## Reglas de negocio ratificadas

1. **Tiempos de atención (`RF-057`):**
   - **Primera atención:** `MIN(actividades_orden.inicio_en) - reportes.creado_en` (en horas).
   - **Resolución:** `MAX(reporte_historial.fecha)` donde `operacion = 'resolucion_confirmada'` menos `reportes.creado_en`, únicamente para reportes actualmente en estado `resuelto` o `cerrado`.
   - **Cierre:** `MAX(reporte_historial.fecha)` donde `operacion = 'reporte_cerrado'` menos `reportes.creado_en`, únicamente para reportes actualmente en estado `cerrado`.
   - **Tiempo efectivo de actividad:** `(cierre_en - inicio_en) - SUM(COALESCE(reanudacion_en, cierre_en) - pausa_en)` (truncado a `>= 0`) para actividades finalizadas.
   - **Reaperturas y exclusiones:** tras una reapertura, resolución y cierre miden el **tiempo acumulado desde la creación original** del reporte (no por ciclo). Los registros sin eventos finales se excluyen de cada promedio e informan explícitamente las cantidades `incluidos` y `excluidos`.
2. **Vencimientos (`RF-058`):**
   - **Orden vencida:** orden en estado no terminal (`estado_codigo NOT IN ('finalizada', 'cancelada')`) cuya `fecha_objetivo < clock_timestamp()`.
   - **Caso vencido:** reporte abierto (`estado_codigo NOT IN ('cerrado', 'descartado')`) con al menos una orden activa vencida, contabilizado **una sola vez** por reporte en `casos_vencidos` aunque tenga varias órdenes vencidas (`ordenes_vencidas` contabiliza el total de órdenes vencidas). No se convierte la `fecha_objetivo` de una orden en fecha objetivo del reporte.
   - **Reportes sin órdenes e historial:** los reportes abiertos sin órdenes se informan por separado en `reportes_sin_orden` y no se consideran vencidos; los eventos históricos se conservan tras cambios de prioridad y reaperturas.
3. **Alertas automáticas (`RF-059`, `CU-26`):**
   - **Destinatarios:** exclusivamente usuarios con rol `funcionario` y `estado = 'activo'`. El `administrador` conserva acceso completo al panel (`RF-054`), sin recibir alertas operativas automáticas de vencimiento.
   - **Canal e idempotencia:** reutiliza `notificaciones` (`canal='INTERNA'`, `tipo='VENCIMIENTO'`) y `notificacion_destinatarios`, con clave de episodio `vencimiento-orden:{orden_id}:{fecha_objetivo}`. Emite **una única alerta por orden y fecha objetivo**; si el plazo (`fecha_objetivo`) cambia y vuelve a vencer, se considera un nuevo episodio y se emite un nuevo aviso.
   - **Evaluación automática y dependencia de despliegue:** el ciclo periódico en `FastAPI lifespan` ejecuta la evaluación cada `SGIP_VENCIMIENTOS_INTERVALO_SEGUNDOS` (por defecto `300` s) con bloqueo consultivo (`pg_try_advisory_xact_lock`) sin requerir apertura del panel ni llamadas manuales. **Consideración de despliegue:** al ejecutarse dentro del proceso FastAPI, requiere al menos una instancia web activa en ejecución continua; en despliegues *serverless* o con escalado a cero debe ejecutarse periódicamente el trabajo CLI seguro `python -m app.jobs.evaluar_vencimientos` desde un programador externo (cron/worker) sin exponer un endpoint HTTP sin autenticación.
