BEGIN;

CREATE TABLE categorias (
    id UUID PRIMARY KEY,
    nombre TEXT NOT NULL,
    descripcion TEXT NOT NULL DEFAULT '',
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE UNIQUE INDEX uq_categorias_nombre_norm ON categorias (lower(btrim(nombre)));

CREATE TABLE prioridades (
    id UUID PRIMARY KEY,
    nombre TEXT NOT NULL,
    nivel INTEGER NOT NULL CHECK (nivel > 0 AND nivel <= 100),
    descripcion TEXT NOT NULL DEFAULT '',
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE UNIQUE INDEX uq_prioridades_nombre_norm ON prioridades (lower(btrim(nombre)));
CREATE UNIQUE INDEX uq_prioridades_nivel ON prioridades (nivel);

CREATE TABLE zonas (
    id UUID PRIMARY KEY,
    nombre TEXT NOT NULL,
    cobertura TEXT NOT NULL DEFAULT '',
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE UNIQUE INDEX uq_zonas_nombre_norm ON zonas (lower(btrim(nombre)));

CREATE TABLE estados_sistema (
    id UUID PRIMARY KEY,
    entidad TEXT NOT NULL CHECK (entidad IN ('reporte', 'orden', 'actividad')),
    codigo TEXT NOT NULL,
    nombre TEXT NOT NULL,
    descripcion TEXT NOT NULL DEFAULT '',
    es_inicial BOOLEAN NOT NULL DEFAULT FALSE,
    es_final BOOLEAN NOT NULL DEFAULT FALSE,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CHECK (NOT (es_inicial AND es_final))
);

CREATE UNIQUE INDEX uq_estados_entidad_codigo ON estados_sistema (entidad, lower(btrim(codigo)));
CREATE UNIQUE INDEX uq_estados_entidad_nombre ON estados_sistema (entidad, lower(btrim(nombre)));

CREATE TABLE acuerdos_atencion (
    id UUID PRIMARY KEY,
    nombre TEXT NOT NULL,
    categoria_id UUID REFERENCES categorias(id) ON DELETE RESTRICT,
    prioridad_id UUID NOT NULL REFERENCES prioridades(id) ON DELETE RESTRICT,
    tiempo_respuesta_horas INTEGER NOT NULL CHECK (tiempo_respuesta_horas > 0),
    tiempo_resolucion_horas INTEGER NOT NULL CHECK (tiempo_resolucion_horas >= tiempo_respuesta_horas),
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE UNIQUE INDEX uq_acuerdos_nombre_norm ON acuerdos_atencion (lower(btrim(nombre)));
CREATE UNIQUE INDEX uq_acuerdos_cat_prio ON acuerdos_atencion (
    COALESCE(categoria_id, '00000000-0000-0000-0000-000000000000'::uuid),
    prioridad_id
);

CREATE TABLE tipos_evidencia (
    id UUID PRIMARY KEY,
    nombre TEXT NOT NULL,
    descripcion TEXT NOT NULL DEFAULT '',
    mime_permitidos TEXT NOT NULL DEFAULT 'image/jpeg,image/png',
    tamano_max_mb INTEGER NOT NULL DEFAULT 10 CHECK (tamano_max_mb >= 1 AND tamano_max_mb <= 50),
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE UNIQUE INDEX uq_tipos_evidencia_nombre_norm ON tipos_evidencia (lower(btrim(nombre)));

CREATE TABLE areas_responsables (
    id UUID PRIMARY KEY,
    nombre TEXT NOT NULL,
    descripcion TEXT NOT NULL DEFAULT '',
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE UNIQUE INDEX uq_areas_nombre_norm ON areas_responsables (lower(btrim(nombre)));

CREATE TABLE capacidades (
    id UUID PRIMARY KEY,
    nombre TEXT NOT NULL,
    especialidad TEXT NOT NULL DEFAULT '',
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE UNIQUE INDEX uq_capacidades_nombre_norm ON capacidades (lower(btrim(nombre)));

CREATE TABLE cuadrillas (
    id UUID PRIMARY KEY,
    nombre TEXT NOT NULL,
    area_responsable_id UUID NOT NULL REFERENCES areas_responsables(id) ON DELETE RESTRICT,
    zona_id UUID NOT NULL REFERENCES zonas(id) ON DELETE RESTRICT,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE UNIQUE INDEX uq_cuadrillas_nombre_norm ON cuadrillas (lower(btrim(nombre)));

CREATE TABLE cuadrilla_capacidades (
    cuadrilla_id UUID NOT NULL REFERENCES cuadrillas(id) ON DELETE RESTRICT,
    capacidad_id UUID NOT NULL REFERENCES capacidades(id) ON DELETE RESTRICT,
    PRIMARY KEY (cuadrilla_id, capacidad_id)
);

CREATE TABLE cuadrilla_miembros (
    cuadrilla_id UUID NOT NULL REFERENCES cuadrillas(id) ON DELETE RESTRICT,
    usuario_id UUID NOT NULL REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    es_lider BOOLEAN NOT NULL DEFAULT FALSE,
    asignado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (cuadrilla_id, usuario_id)
);

CREATE TABLE auditoria_parametrizacion (
    id UUID PRIMARY KEY,
    entidad TEXT NOT NULL CHECK (
        entidad IN (
            'categoria',
            'prioridad',
            'zona',
            'estado',
            'acuerdo_atencion',
            'tipo_evidencia',
            'area_responsable',
            'capacidad',
            'cuadrilla'
        )
    ),
    registro_id UUID NOT NULL,
    actor_id UUID NOT NULL REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    operacion TEXT NOT NULL CHECK (operacion IN ('alta', 'edicion', 'activacion', 'desactivacion', 'asociacion')),
    detalle JSONB NOT NULL DEFAULT '{}'::jsonb,
    fecha TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX idx_auditoria_param_entidad_fecha ON auditoria_parametrizacion (entidad, fecha DESC);

COMMIT;
