BEGIN;

CREATE SEQUENCE seq_reportes_codigo START 1;

CREATE TABLE reportes (
    id UUID PRIMARY KEY,
    codigo TEXT NOT NULL UNIQUE,
    ciudadano_id UUID NOT NULL REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    ubicacion_texto TEXT NOT NULL CHECK (char_length(btrim(ubicacion_texto)) >= 3),
    latitud DOUBLE PRECISION,
    longitud DOUBLE PRECISION,
    descripcion TEXT NOT NULL DEFAULT '',
    categoria_id UUID REFERENCES categorias(id) ON DELETE RESTRICT,
    prioridad_id UUID REFERENCES prioridades(id) ON DELETE RESTRICT,
    zona_id UUID REFERENCES zonas(id) ON DELETE RESTRICT,
    estado_codigo TEXT NOT NULL DEFAULT 'recibido',
    clasificado_por UUID REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    clasificado_en TIMESTAMPTZ,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX idx_reportes_ciudadano_fecha ON reportes (ciudadano_id, creado_en DESC);
CREATE INDEX idx_reportes_estado_fecha ON reportes (estado_codigo, creado_en DESC);

CREATE TABLE evidencias (
    id UUID PRIMARY KEY,
    reporte_id UUID NOT NULL REFERENCES reportes(id) ON DELETE RESTRICT,
    tipo_evidencia_id UUID REFERENCES tipos_evidencia(id) ON DELETE RESTRICT,
    subido_por UUID NOT NULL REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    bucket TEXT NOT NULL,
    object_path TEXT NOT NULL UNIQUE,
    nombre_archivo TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    tamano_bytes INTEGER NOT NULL CHECK (tamano_bytes > 0),
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX idx_evidencias_reporte ON evidencias (reporte_id, creado_en ASC);

CREATE TABLE reporte_comentarios (
    id UUID PRIMARY KEY,
    reporte_id UUID NOT NULL REFERENCES reportes(id) ON DELETE RESTRICT,
    autor_id UUID NOT NULL REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    contenido TEXT NOT NULL CHECK (char_length(btrim(contenido)) >= 1),
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX idx_comentarios_reporte ON reporte_comentarios (reporte_id, creado_en ASC);

CREATE TABLE reporte_historial (
    id UUID PRIMARY KEY,
    reporte_id UUID NOT NULL REFERENCES reportes(id) ON DELETE RESTRICT,
    actor_id UUID NOT NULL REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    operacion TEXT NOT NULL CHECK (operacion IN ('registro', 'clasificacion', 'cambio_estado', 'comentario', 'evidencia')),
    estado_anterior TEXT,
    estado_nuevo TEXT,
    detalle JSONB NOT NULL DEFAULT '{}'::jsonb,
    fecha TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX idx_historial_reporte_fecha ON reporte_historial (reporte_id, fecha ASC);

COMMIT;
