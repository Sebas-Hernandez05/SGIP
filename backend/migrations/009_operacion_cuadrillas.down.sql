BEGIN;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pausas_actividad) THEN
        RAISE EXCEPTION 'No se puede revertir 009_operacion_cuadrillas porque existen pausas registradas.'
            USING ERRCODE = '55000';
    END IF;
    IF EXISTS (SELECT 1 FROM evidencias WHERE actividad_id IS NOT NULL) THEN
        RAISE EXCEPTION 'No se puede revertir 009_operacion_cuadrillas porque existen evidencias de campo registradas.'
            USING ERRCODE = '55000';
    END IF;
    IF EXISTS (
        SELECT 1 FROM historial_orden
        WHERE operacion IN (
            'aceptacion', 'actividad_iniciada', 'actividad_pausada',
            'actividad_reanudada', 'actividad_finalizada', 'evidencia_campo'
        )
    ) THEN
        RAISE EXCEPTION 'No se puede revertir 009_operacion_cuadrillas porque existen eventos de operación en historial_orden.'
            USING ERRCODE = '55000';
    END IF;
END $$;

ALTER TABLE historial_orden
    DROP CONSTRAINT historial_orden_operacion_check,
    ADD CONSTRAINT historial_orden_operacion_check CHECK (
        operacion IN ('creacion', 'asignacion', 'reasignacion', 'cambio_estado', 'edicion')
    );

DROP INDEX IF EXISTS idx_evidencias_actividad;
ALTER TABLE evidencias
    DROP CONSTRAINT chk_evidencias_padre,
    DROP COLUMN momento,
    DROP COLUMN actividad_id,
    ALTER COLUMN reporte_id SET NOT NULL;

DROP INDEX IF EXISTS uq_pausa_abierta_actividad;
DROP INDEX IF EXISTS idx_pausas_actividad;
DROP TABLE pausas_actividad;

ALTER TABLE ordenes_trabajo
    DROP COLUMN aceptada_por_id,
    DROP COLUMN aceptada_en;

COMMIT;
