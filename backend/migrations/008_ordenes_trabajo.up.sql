BEGIN;

CREATE SEQUENCE seq_ordenes_codigo START 1;

CREATE TABLE ordenes_trabajo (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    codigo TEXT NOT NULL UNIQUE,
    reporte_id UUID NOT NULL REFERENCES reportes(id) ON DELETE RESTRICT,
    prioridad_id UUID NOT NULL REFERENCES prioridades(id) ON DELETE RESTRICT,
    area_responsable_id UUID REFERENCES areas_responsables(id) ON DELETE RESTRICT,
    cuadrilla_id UUID REFERENCES cuadrillas(id) ON DELETE RESTRICT,
    responsable_id UUID REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    estado_codigo TEXT NOT NULL DEFAULT 'creada' CHECK (
        estado_codigo IN ('creada', 'asignada', 'aceptada', 'en_proceso', 'pausada', 'finalizada', 'cancelada')
    ),
    creada_por_id UUID NOT NULL REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    fecha_objetivo TIMESTAMPTZ NOT NULL,
    recursos_requeridos TEXT NOT NULL CHECK (char_length(btrim(recursos_requeridos)) BETWEEN 3 AND 2000),
    creada_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizada_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CHECK (
        (cuadrilla_id IS NULL AND estado_codigo = 'creada')
        OR (cuadrilla_id IS NOT NULL AND estado_codigo <> 'creada')
    )
);

CREATE INDEX idx_ordenes_reporte ON ordenes_trabajo (reporte_id, creada_en DESC);
CREATE INDEX idx_ordenes_cuadrilla ON ordenes_trabajo (cuadrilla_id, creada_en DESC);
CREATE INDEX idx_ordenes_estado_fecha ON ordenes_trabajo (estado_codigo, creada_en DESC);

CREATE TABLE orden_capacidades (
    orden_id UUID NOT NULL REFERENCES ordenes_trabajo(id) ON DELETE RESTRICT,
    capacidad_id UUID NOT NULL REFERENCES capacidades(id) ON DELETE RESTRICT,
    PRIMARY KEY (orden_id, capacidad_id)
);

CREATE TABLE actividades_orden (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    orden_id UUID NOT NULL REFERENCES ordenes_trabajo(id) ON DELETE RESTRICT,
    estado_codigo TEXT NOT NULL DEFAULT 'pendiente' CHECK (
        estado_codigo IN ('pendiente', 'en_proceso', 'pausada', 'finalizada', 'cancelada')
    ),
    actualizada_por_id UUID REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    titulo TEXT NOT NULL CHECK (char_length(btrim(titulo)) BETWEEN 2 AND 200),
    descripcion TEXT NOT NULL DEFAULT '',
    inicio_en TIMESTAMPTZ,
    cierre_en TIMESTAMPTZ,
    observacion TEXT,
    creada_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX idx_actividades_orden ON actividades_orden (orden_id, creada_en ASC);

CREATE TABLE historial_orden (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    orden_id UUID NOT NULL REFERENCES ordenes_trabajo(id) ON DELETE RESTRICT,
    usuario_id UUID NOT NULL REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    operacion TEXT NOT NULL CHECK (
        operacion IN ('creacion', 'asignacion', 'reasignacion', 'cambio_estado', 'edicion')
    ),
    estado_anterior TEXT,
    estado_nuevo TEXT,
    observacion TEXT,
    detalle JSONB NOT NULL DEFAULT '{}'::jsonb,
    fecha TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX idx_historial_orden_fecha ON historial_orden (orden_id, fecha ASC);

ALTER TABLE reporte_historial
    DROP CONSTRAINT reporte_historial_operacion_check,
    ADD CONSTRAINT reporte_historial_operacion_check CHECK (operacion IN (
        'registro', 'clasificacion', 'cambio_estado', 'comentario', 'evidencia',
        'duplicidad_confirmada', 'duplicidad_descartada',
        'ia_aceptada', 'ia_modificada', 'ia_rechazada',
        'orden_creada', 'orden_asignada'
    ));

COMMIT;
