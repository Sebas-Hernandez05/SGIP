BEGIN;

CREATE TABLE notificaciones (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    evento_clave TEXT NOT NULL UNIQUE CHECK (char_length(btrim(evento_clave)) > 0),
    tipo TEXT NOT NULL CHECK (char_length(btrim(tipo)) > 0),
    canal TEXT NOT NULL CHECK (canal = 'INTERNA'),
    mensaje TEXT NOT NULL CHECK (char_length(btrim(mensaje)) > 0),
    reporte_id UUID REFERENCES reportes(id) ON DELETE RESTRICT,
    orden_id UUID REFERENCES ordenes_trabajo(id) ON DELETE RESTRICT,
    creada_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT notificaciones_contexto_check CHECK ((reporte_id IS NOT NULL) <> (orden_id IS NOT NULL))
);

CREATE INDEX idx_notificaciones_reporte ON notificaciones (reporte_id) WHERE reporte_id IS NOT NULL;
CREATE INDEX idx_notificaciones_orden ON notificaciones (orden_id) WHERE orden_id IS NOT NULL;

CREATE TABLE notificacion_destinatarios (
    notificacion_id UUID NOT NULL REFERENCES notificaciones(id) ON DELETE RESTRICT,
    usuario_id UUID NOT NULL REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    estado TEXT NOT NULL DEFAULT 'PENDIENTE' CHECK (estado IN ('PENDIENTE', 'ENVIADA', 'FALLIDA')),
    intentos INTEGER NOT NULL DEFAULT 0 CHECK (intentos >= 0),
    ultimo_intento_en TIMESTAMPTZ,
    enviada_en TIMESTAMPTZ,
    error TEXT,
    leida_en TIMESTAMPTZ,
    PRIMARY KEY (notificacion_id, usuario_id),
    CONSTRAINT notificacion_destinatarios_fecha_intento_check CHECK ((intentos = 0) = (ultimo_intento_en IS NULL)),
    CONSTRAINT notificacion_destinatarios_resultado_check CHECK (
        (estado = 'PENDIENTE' AND enviada_en IS NULL AND error IS NULL AND leida_en IS NULL)
        OR (estado = 'ENVIADA' AND intentos > 0 AND enviada_en IS NOT NULL AND error IS NULL
            AND enviada_en >= ultimo_intento_en AND (leida_en IS NULL OR leida_en >= enviada_en))
        OR (estado = 'FALLIDA' AND intentos > 0 AND enviada_en IS NULL
            AND error IS NOT NULL AND char_length(btrim(error)) > 0 AND leida_en IS NULL)
    )
);

CREATE INDEX idx_notificacion_destinatarios_usuario ON notificacion_destinatarios (usuario_id, notificacion_id);
CREATE INDEX idx_notificacion_destinatarios_no_leidas ON notificacion_destinatarios (usuario_id)
    WHERE estado = 'ENVIADA' AND leida_en IS NULL;

CREATE TABLE solicitudes_reapertura (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    reporte_id UUID NOT NULL REFERENCES reportes(id) ON DELETE RESTRICT,
    solicitada_por_id UUID NOT NULL REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    motivo TEXT NOT NULL CHECK (motivo = btrim(motivo) AND char_length(motivo) BETWEEN 1 AND 1000),
    solicitada_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    estado TEXT NOT NULL DEFAULT 'PENDIENTE' CHECK (estado IN ('PENDIENTE', 'APROBADA', 'RECHAZADA')),
    decidida_por_id UUID REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    motivo_decision TEXT CHECK (motivo_decision = btrim(motivo_decision) AND char_length(motivo_decision) BETWEEN 1 AND 1000),
    decidida_en TIMESTAMPTZ,
    CONSTRAINT solicitudes_reapertura_decision_check CHECK (
        (estado = 'PENDIENTE' AND decidida_por_id IS NULL AND motivo_decision IS NULL AND decidida_en IS NULL)
        OR (estado IN ('APROBADA', 'RECHAZADA') AND decidida_por_id IS NOT NULL AND motivo_decision IS NOT NULL
            AND decidida_en IS NOT NULL AND decidida_en >= solicitada_en)
    )
);

CREATE INDEX idx_solicitudes_reapertura_reporte ON solicitudes_reapertura (reporte_id, solicitada_en DESC, id DESC);
CREATE INDEX idx_solicitudes_reapertura_solicitante ON solicitudes_reapertura (solicitada_por_id);
CREATE INDEX idx_solicitudes_reapertura_decisor ON solicitudes_reapertura (decidida_por_id) WHERE decidida_por_id IS NOT NULL;
CREATE UNIQUE INDEX uq_solicitud_reapertura_pendiente ON solicitudes_reapertura (reporte_id) WHERE estado = 'PENDIENTE';

ALTER TABLE reportes
    ADD CONSTRAINT reportes_id_ciudadano_key UNIQUE (id, ciudadano_id);

CREATE TABLE solicitudes_informacion (
    id UUID PRIMARY KEY,
    reporte_id UUID NOT NULL REFERENCES reportes(id) ON DELETE RESTRICT,
    solicitada_por_id UUID NOT NULL REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    texto TEXT NOT NULL CHECK (texto = btrim(texto) AND char_length(texto) BETWEEN 1 AND 1000),
    solicitada_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    respuesta TEXT CHECK (respuesta = btrim(respuesta) AND char_length(respuesta) BETWEEN 1 AND 1000),
    respondida_por_id UUID,
    respondida_en TIMESTAMPTZ,
    CONSTRAINT solicitudes_informacion_respuesta_integridad_check CHECK (
        (respuesta IS NULL AND respondida_por_id IS NULL AND respondida_en IS NULL)
        OR (respuesta IS NOT NULL AND respondida_por_id IS NOT NULL
            AND respondida_en IS NOT NULL AND respondida_en >= solicitada_en)
    ),
    CONSTRAINT solicitudes_informacion_propietario_fk FOREIGN KEY (reporte_id, respondida_por_id)
        REFERENCES reportes (id, ciudadano_id) ON DELETE RESTRICT
);

CREATE INDEX idx_solicitudes_informacion_reporte ON solicitudes_informacion (reporte_id, solicitada_en DESC, id DESC);
CREATE INDEX idx_solicitudes_informacion_solicitante ON solicitudes_informacion (solicitada_por_id);

CREATE TABLE validaciones_ciudadanas (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    reporte_id UUID NOT NULL,
    ciudadano_id UUID NOT NULL,
    satisfactoria BOOLEAN NOT NULL,
    comentario TEXT CHECK (comentario = btrim(comentario) AND char_length(comentario) BETWEEN 1 AND 1000),
    creada_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (reporte_id, ciudadano_id),
    CONSTRAINT validaciones_ciudadanas_propietario_fk FOREIGN KEY (reporte_id, ciudadano_id)
        REFERENCES reportes (id, ciudadano_id) ON DELETE RESTRICT
);

ALTER TABLE reporte_historial
    DROP CONSTRAINT reporte_historial_operacion_check,
    ADD CONSTRAINT reporte_historial_operacion_check CHECK (operacion IN (
        'registro', 'clasificacion', 'cambio_estado', 'comentario', 'evidencia',
        'duplicidad_confirmada', 'duplicidad_descartada',
        'ia_aceptada', 'ia_modificada', 'ia_rechazada',
        'orden_creada', 'orden_asignada',
        'reapertura_solicitada', 'reapertura_aprobada', 'reapertura_rechazada',
        'informacion_solicitada', 'informacion_respondida', 'resolucion_confirmada',
        'reporte_cerrado', 'validacion_ciudadana'
    ));

CREATE FUNCTION crear_notificacion_interna(
    evento_clave TEXT, tipo TEXT, mensaje TEXT, reporte_id UUID, orden_id UUID, destinatarios UUID[]
)
RETURNS UUID
LANGUAGE plpgsql
AS $$
DECLARE
    aviso_id UUID;
    instante TIMESTAMPTZ := clock_timestamp();
BEGIN
    IF COALESCE(cardinality(destinatarios), 0) = 0 OR EXISTS (
        SELECT 1 FROM unnest(destinatarios) AS destinatario(usuario_id) WHERE usuario_id IS NULL
    ) THEN
        RAISE EXCEPTION 'La notificación necesita destinatarios válidos.' USING ERRCODE = '22023';
    END IF;

    INSERT INTO notificaciones (evento_clave, tipo, canal, mensaje, reporte_id, orden_id, creada_en)
    VALUES ($1, $2, 'INTERNA', $3, $4, $5, instante)
    ON CONFLICT ON CONSTRAINT notificaciones_evento_clave_key DO NOTHING
    RETURNING id INTO aviso_id;

    IF aviso_id IS NULL THEN
        SELECT n.id INTO STRICT aviso_id FROM notificaciones n WHERE n.evento_clave = $1;
        RETURN aviso_id;
    END IF;

    INSERT INTO notificacion_destinatarios (notificacion_id, usuario_id, estado, intentos, ultimo_intento_en, enviada_en)
    SELECT DISTINCT aviso_id, usuario_id, 'ENVIADA', 1, instante, instante
    FROM unnest(destinatarios) AS destinatario(usuario_id);

    RETURN aviso_id;
END;
$$;

CREATE FUNCTION notificar_transicion_reporte()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    codigo_reporte TEXT;
    propietario UUID;
BEGIN
    SELECT r.codigo, r.ciudadano_id INTO STRICT codigo_reporte, propietario FROM reportes r WHERE r.id = NEW.reporte_id;
    PERFORM crear_notificacion_interna(
        'historial-reporte:' || NEW.id,
        CASE WHEN NEW.operacion = 'reporte_cerrado' THEN 'CIERRE' ELSE 'CAMBIO_ESTADO' END,
        CASE WHEN NEW.operacion = 'reporte_cerrado' THEN format('Se cerró tu reporte %s.', codigo_reporte)
             ELSE format(
                 'Tu reporte %s cambió de estado de «%s» a «%s».',
                 codigo_reporte, replace(NEW.estado_anterior, '_', ' '), replace(NEW.estado_nuevo, '_', ' ')
             )
        END,
        NEW.reporte_id,
        NULL,
        ARRAY[propietario]
    );
    RETURN NEW;
END;
$$;

CREATE TRIGGER reporte_historial_notificar_transicion
AFTER INSERT ON reporte_historial
FOR EACH ROW WHEN (
    NEW.estado_anterior IS NOT NULL AND NEW.estado_nuevo IS NOT NULL
    AND NEW.estado_anterior <> NEW.estado_nuevo
)
EXECUTE FUNCTION notificar_transicion_reporte();

COMMIT;
