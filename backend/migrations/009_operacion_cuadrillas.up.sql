BEGIN;

ALTER TABLE ordenes_trabajo
    ADD COLUMN aceptada_en TIMESTAMPTZ,
    ADD COLUMN aceptada_por_id UUID REFERENCES ciudadanos(id) ON DELETE RESTRICT;

CREATE TABLE pausas_actividad (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    actividad_id UUID NOT NULL REFERENCES actividades_orden(id) ON DELETE RESTRICT,
    pausa_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    reanudacion_en TIMESTAMPTZ,
    motivo TEXT NOT NULL CHECK (char_length(btrim(motivo)) BETWEEN 3 AND 500),
    pausada_por_id UUID NOT NULL REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    reanudada_por_id UUID REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    CHECK (
        (reanudacion_en IS NULL AND reanudada_por_id IS NULL)
        OR (reanudacion_en IS NOT NULL AND reanudada_por_id IS NOT NULL AND reanudacion_en >= pausa_en)
    )
);

CREATE INDEX idx_pausas_actividad ON pausas_actividad (actividad_id, pausa_en ASC);
CREATE UNIQUE INDEX uq_pausa_abierta_actividad ON pausas_actividad (actividad_id) WHERE reanudacion_en IS NULL;

ALTER TABLE evidencias
    ALTER COLUMN reporte_id DROP NOT NULL,
    ADD COLUMN actividad_id UUID REFERENCES actividades_orden(id) ON DELETE RESTRICT,
    ADD COLUMN momento TEXT CHECK (momento IN ('antes', 'durante', 'despues')),
    ADD CONSTRAINT chk_evidencias_padre CHECK (
        (reporte_id IS NOT NULL AND actividad_id IS NULL AND momento IS NULL)
        OR (reporte_id IS NULL AND actividad_id IS NOT NULL AND momento IS NOT NULL)
    );

CREATE INDEX idx_evidencias_actividad ON evidencias (actividad_id, creado_en ASC) WHERE actividad_id IS NOT NULL;

ALTER TABLE historial_orden
    DROP CONSTRAINT historial_orden_operacion_check,
    ADD CONSTRAINT historial_orden_operacion_check CHECK (operacion IN (
        'creacion', 'asignacion', 'reasignacion', 'cambio_estado', 'edicion',
        'aceptacion', 'actividad_iniciada', 'actividad_pausada',
        'actividad_reanudada', 'actividad_finalizada', 'evidencia_campo'
    ));

COMMIT;
