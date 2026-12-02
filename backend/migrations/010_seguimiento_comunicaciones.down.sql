BEGIN;

LOCK TABLE reporte_historial, notificaciones, notificacion_destinatarios,
    solicitudes_reapertura, solicitudes_informacion, validaciones_ciudadanas IN ACCESS EXCLUSIVE MODE;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM solicitudes_reapertura)
        OR EXISTS (SELECT 1 FROM solicitudes_informacion)
        OR EXISTS (SELECT 1 FROM validaciones_ciudadanas)
        OR EXISTS (
            SELECT 1 FROM reporte_historial
            WHERE operacion IN (
                'reapertura_solicitada', 'reapertura_aprobada', 'reapertura_rechazada',
                'informacion_solicitada', 'informacion_respondida', 'resolucion_confirmada',
                'reporte_cerrado', 'validacion_ciudadana'
            )
        ) THEN
        RAISE EXCEPTION 'No se puede revertir 010_seguimiento_comunicaciones porque existen datos o historial de seguimiento.'
            USING ERRCODE = '55000';
    END IF;
    IF EXISTS (SELECT 1 FROM notificaciones) THEN
        RAISE EXCEPTION 'No se puede revertir 010_seguimiento_comunicaciones porque existen notificaciones registradas.'
            USING ERRCODE = '55000';
    END IF;
END;
$$;

DROP TRIGGER reporte_historial_notificar_transicion ON reporte_historial;
DROP FUNCTION notificar_transicion_reporte();
DROP FUNCTION crear_notificacion_interna(TEXT, TEXT, TEXT, UUID, UUID, UUID[]);
ALTER TABLE reporte_historial
    DROP CONSTRAINT reporte_historial_operacion_check,
    ADD CONSTRAINT reporte_historial_operacion_check CHECK (operacion IN (
        'registro', 'clasificacion', 'cambio_estado', 'comentario', 'evidencia',
        'duplicidad_confirmada', 'duplicidad_descartada',
        'ia_aceptada', 'ia_modificada', 'ia_rechazada',
        'orden_creada', 'orden_asignada'
    ));

DROP TABLE validaciones_ciudadanas;
DROP TABLE solicitudes_informacion;
ALTER TABLE reportes DROP CONSTRAINT reportes_id_ciudadano_key;
DROP TABLE solicitudes_reapertura;
DROP TABLE notificacion_destinatarios;
DROP TABLE notificaciones;

COMMIT;
