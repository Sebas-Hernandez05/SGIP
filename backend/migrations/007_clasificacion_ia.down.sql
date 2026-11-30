BEGIN;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM reporte_historial
        WHERE operacion IN ('ia_aceptada', 'ia_modificada', 'ia_rechazada')
    ) THEN
        RAISE EXCEPTION 'No se puede revertir 007_clasificacion_ia porque existen decisiones de IA en reporte_historial.'
            USING ERRCODE = '55000';
    END IF;
    IF EXISTS (
        SELECT 1 FROM recomendaciones_ia
        WHERE decision <> 'PENDIENTE'
    ) THEN
        RAISE EXCEPTION 'No se puede revertir 007_clasificacion_ia porque existen recomendaciones revisadas.'
            USING ERRCODE = '55000';
    END IF;
END $$;

ALTER TABLE reporte_historial
    DROP CONSTRAINT reporte_historial_operacion_check,
    ADD CONSTRAINT reporte_historial_operacion_check CHECK (operacion IN (
        'registro', 'clasificacion', 'cambio_estado', 'comentario', 'evidencia',
        'duplicidad_confirmada', 'duplicidad_descartada'
    ));

DROP TABLE recomendaciones_ia;
DROP TABLE ejecuciones_ia;

COMMIT;
