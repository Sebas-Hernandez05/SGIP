BEGIN;

LOCK TABLE detecciones_duplicado, reporte_historial IN ACCESS EXCLUSIVE MODE;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM detecciones_duplicado WHERE estado_revision <> 'pendiente')
        OR EXISTS (SELECT 1 FROM reporte_historial WHERE operacion IN (
            'duplicidad_confirmada', 'duplicidad_descartada'
        ))
    THEN
        RAISE EXCEPTION USING
            ERRCODE = '55000',
            MESSAGE = 'La reversión de 006 requiere un respaldo y un plan de recuperación para las decisiones de duplicidad.';
    END IF;
END
$$;

ALTER TABLE reporte_historial
    DROP CONSTRAINT reporte_historial_operacion_check,
    ADD CONSTRAINT reporte_historial_operacion_check CHECK (operacion IN (
        'registro', 'clasificacion', 'cambio_estado', 'comentario', 'evidencia'
    ));

DROP VIEW coincidencias_duplicados_rn01;
DROP INDEX idx_reportes_rn01_clasificados;
DROP TABLE detecciones_duplicado;
DROP TABLE reglas_duplicado;

COMMIT;
