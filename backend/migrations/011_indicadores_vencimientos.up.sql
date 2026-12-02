BEGIN;

CREATE INDEX IF NOT EXISTS idx_ordenes_vencimiento
    ON ordenes_trabajo (fecha_objetivo ASC)
    WHERE estado_codigo NOT IN ('finalizada', 'cancelada');

CREATE INDEX IF NOT EXISTS idx_reporte_historial_operacion_fecha
    ON reporte_historial (reporte_id, operacion, fecha DESC);

COMMIT;
