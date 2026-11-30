BEGIN;

CREATE TABLE ejecuciones_ia (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    reporte_id UUID NOT NULL REFERENCES reportes(id) ON DELETE RESTRICT,
    solicitado_por_id UUID NOT NULL REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    proveedor TEXT NOT NULL DEFAULT 'gemini' CHECK (proveedor = 'gemini'),
    modelo TEXT NOT NULL CHECK (char_length(btrim(modelo)) > 0),
    datos_enviados JSONB NOT NULL CHECK (jsonb_typeof(datos_enviados) = 'object'),
    instruccion_principal TEXT NOT NULL CHECK (char_length(btrim(instruccion_principal)) > 0),
    respuesta_original TEXT,
    estado TEXT NOT NULL CHECK (estado IN ('PENDIENTE', 'EXITOSA', 'FALLIDA')),
    error_codigo TEXT,
    error_detalle TEXT,
    solicitado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    finalizado_en TIMESTAMPTZ,
    CHECK (
        (estado = 'PENDIENTE' AND finalizado_en IS NULL AND error_codigo IS NULL)
        OR (estado = 'EXITOSA' AND finalizado_en IS NOT NULL AND respuesta_original IS NOT NULL AND error_codigo IS NULL)
        OR (estado = 'FALLIDA' AND finalizado_en IS NOT NULL AND error_codigo IS NOT NULL)
    )
);

CREATE INDEX idx_ejecuciones_ia_reporte_fecha ON ejecuciones_ia (reporte_id, solicitado_en DESC);

CREATE TABLE recomendaciones_ia (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ejecucion_id UUID NOT NULL UNIQUE REFERENCES ejecuciones_ia(id) ON DELETE RESTRICT,
    reporte_id UUID NOT NULL REFERENCES reportes(id) ON DELETE RESTRICT,
    categoria_sugerida_id UUID REFERENCES categorias(id) ON DELETE RESTRICT,
    prioridad_sugerida_id UUID REFERENCES prioridades(id) ON DELETE RESTRICT,
    confianza NUMERIC(4, 3) CHECK (confianza IS NULL OR (confianza >= 0 AND confianza <= 1)),
    resumen_sugerido TEXT,
    justificacion TEXT NOT NULL CHECK (char_length(btrim(justificacion)) > 0),
    decision TEXT NOT NULL DEFAULT 'PENDIENTE' CHECK (
        decision IN ('PENDIENTE', 'ACEPTADA', 'MODIFICADA', 'RECHAZADA')
    ),
    revisado_por_id UUID REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    revisado_en TIMESTAMPTZ,
    categoria_confirmada_id UUID REFERENCES categorias(id) ON DELETE RESTRICT,
    prioridad_confirmada_id UUID REFERENCES prioridades(id) ON DELETE RESTRICT,
    resumen_confirmado TEXT,
    observacion_revision TEXT,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CHECK (
        (decision = 'PENDIENTE'
            AND revisado_por_id IS NULL
            AND revisado_en IS NULL
            AND categoria_confirmada_id IS NULL
            AND prioridad_confirmada_id IS NULL
            AND resumen_confirmado IS NULL
            AND observacion_revision IS NULL)
        OR (decision IN ('ACEPTADA', 'MODIFICADA')
            AND revisado_por_id IS NOT NULL
            AND revisado_en IS NOT NULL
            AND categoria_confirmada_id IS NOT NULL)
        OR (decision = 'RECHAZADA'
            AND revisado_por_id IS NOT NULL
            AND revisado_en IS NOT NULL
            AND categoria_confirmada_id IS NULL
            AND prioridad_confirmada_id IS NULL)
    )
);

CREATE INDEX idx_recomendaciones_ia_reporte_fecha ON recomendaciones_ia (reporte_id, creado_en DESC);
CREATE INDEX idx_recomendaciones_ia_bandeja ON recomendaciones_ia (decision, creado_en DESC, id DESC);

ALTER TABLE reporte_historial
    DROP CONSTRAINT reporte_historial_operacion_check,
    ADD CONSTRAINT reporte_historial_operacion_check CHECK (operacion IN (
        'registro', 'clasificacion', 'cambio_estado', 'comentario', 'evidencia',
        'duplicidad_confirmada', 'duplicidad_descartada',
        'ia_aceptada', 'ia_modificada', 'ia_rechazada'
    ));

COMMIT;
