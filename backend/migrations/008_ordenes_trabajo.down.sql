BEGIN;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM ordenes_trabajo) THEN
        RAISE EXCEPTION 'No se puede revertir 008_ordenes_trabajo porque existen órdenes registradas.'
            USING ERRCODE = '55000';
    END IF;
    IF EXISTS (
        SELECT 1 FROM reporte_historial
        WHERE operacion IN ('orden_creada', 'orden_asignada')
    ) THEN
        RAISE EXCEPTION 'No se puede revertir 008_ordenes_trabajo porque existen eventos de órdenes en reporte_historial.'
            USING ERRCODE = '55000';
    END IF;
END $$;

ALTER TABLE reporte_historial
    DROP CONSTRAINT reporte_historial_operacion_check,
    ADD CONSTRAINT reporte_historial_operacion_check CHECK (operacion IN (
        'registro', 'clasificacion', 'cambio_estado', 'comentario', 'evidencia',
        'duplicidad_confirmada', 'duplicidad_descartada',
        'ia_aceptada', 'ia_modificada', 'ia_rechazada'
    ));

DROP TABLE historial_orden;
DROP TABLE actividades_orden;
DROP TABLE orden_capacidades;
DROP TABLE ordenes_trabajo;
DROP SEQUENCE seq_ordenes_codigo;

COMMIT;
