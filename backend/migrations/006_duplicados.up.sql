BEGIN;

CREATE TABLE reglas_duplicado (
    id UUID PRIMARY KEY,
    codigo TEXT NOT NULL UNIQUE CHECK (codigo = 'RN-01'),
    nombre TEXT NOT NULL CHECK (char_length(btrim(nombre)) > 0),
    tipo TEXT NOT NULL CHECK (tipo = 'combinada'),
    ventana_segundos INTEGER NOT NULL CHECK (ventana_segundos = 60),
    exige_mismo_usuario BOOLEAN NOT NULL CHECK (exige_mismo_usuario),
    exige_misma_categoria BOOLEAN NOT NULL CHECK (exige_misma_categoria),
    exige_misma_zona BOOLEAN NOT NULL CHECK (exige_misma_zona),
    compara_fotografia BOOLEAN NOT NULL CHECK (NOT compara_fotografia),
    activa BOOLEAN NOT NULL DEFAULT TRUE
);

INSERT INTO reglas_duplicado (
    id, codigo, nombre, tipo, ventana_segundos, exige_mismo_usuario,
    exige_misma_categoria, exige_misma_zona, compara_fotografia
) VALUES (
    '4a00796d-7b9a-4244-be9f-1a66ceccfb74', 'RN-01',
    'Mismo ciudadano, categoría y zona en menos de un minuto',
    'combinada', 60, TRUE, TRUE, TRUE, FALSE
);

CREATE TABLE detecciones_duplicado (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    reporte_id UUID NOT NULL REFERENCES reportes(id) ON DELETE RESTRICT,
    reporte_original_id UUID NOT NULL REFERENCES reportes(id) ON DELETE RESTRICT,
    regla_id UUID NOT NULL REFERENCES reglas_duplicado(id) ON DELETE RESTRICT,
    diferencia_segundos NUMERIC(8, 6) NOT NULL CHECK (
        diferencia_segundos >= 0 AND diferencia_segundos < 60
    ),
    regla_aplicada JSONB NOT NULL CHECK (jsonb_typeof(regla_aplicada) = 'object'),
    criterio TEXT NOT NULL DEFAULT 'ventana_mismo_usuario' CHECK (criterio = 'ventana_mismo_usuario'),
    coincide_usuario BOOLEAN NOT NULL DEFAULT TRUE CHECK (coincide_usuario),
    coincide_categoria BOOLEAN NOT NULL DEFAULT TRUE CHECK (coincide_categoria),
    coincide_zona BOOLEAN NOT NULL DEFAULT TRUE CHECK (coincide_zona),
    detectado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    estado_revision TEXT NOT NULL DEFAULT 'pendiente' CHECK (
        estado_revision IN ('pendiente', 'confirmada', 'descartada')
    ),
    vigente BOOLEAN NOT NULL DEFAULT TRUE,
    revisado_por_id UUID REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    revisado_en TIMESTAMPTZ,
    observacion_revision TEXT,
    UNIQUE (reporte_id, reporte_original_id),
    CHECK (reporte_id <> reporte_original_id),
    CHECK (
        (estado_revision = 'pendiente' AND revisado_por_id IS NULL AND revisado_en IS NULL
            AND observacion_revision IS NULL)
        OR (estado_revision IN ('confirmada', 'descartada') AND vigente
            AND revisado_por_id IS NOT NULL AND revisado_en IS NOT NULL
            AND revisado_en >= detectado_en AND observacion_revision IS NOT NULL
            AND char_length(btrim(observacion_revision)) BETWEEN 1 AND 1000)
    )
);

CREATE UNIQUE INDEX uq_detecciones_duplicado_par ON detecciones_duplicado (
    LEAST(reporte_id, reporte_original_id), GREATEST(reporte_id, reporte_original_id)
);
CREATE INDEX idx_detecciones_duplicado_original ON detecciones_duplicado (reporte_original_id);
CREATE INDEX idx_detecciones_duplicado_bandeja ON detecciones_duplicado (
    estado_revision, vigente, detectado_en DESC, id DESC
);

ALTER TABLE reporte_historial
    DROP CONSTRAINT reporte_historial_operacion_check,
    ADD CONSTRAINT reporte_historial_operacion_check CHECK (operacion IN (
        'registro', 'clasificacion', 'cambio_estado', 'comentario', 'evidencia',
        'duplicidad_confirmada', 'duplicidad_descartada'
    ));

CREATE INDEX idx_reportes_rn01_clasificados ON reportes (
    ciudadano_id, categoria_id, zona_id, creado_en, id
) WHERE categoria_id IS NOT NULL AND zona_id IS NOT NULL;

CREATE VIEW coincidencias_duplicados_rn01 AS
SELECT evaluado.id AS reporte_id, original.id AS reporte_original_id,
       regla.id AS regla_id,
       EXTRACT(EPOCH FROM (evaluado.creado_en - original.creado_en))::NUMERIC(8, 6) AS diferencia_segundos,
       jsonb_build_object(
           'regla_id', regla.id,
           'codigo', regla.codigo,
           'criterio', 'ventana_mismo_usuario',
           'ventana_segundos', regla.ventana_segundos,
           'exige_mismo_usuario', regla.exige_mismo_usuario,
           'exige_misma_categoria', regla.exige_misma_categoria,
           'exige_misma_zona', regla.exige_misma_zona,
           'compara_fotografia', regla.compara_fotografia,
           'categoria_id', evaluado.categoria_id,
           'zona_id', evaluado.zona_id
       ) AS regla_aplicada
FROM reglas_duplicado AS regla
CROSS JOIN reportes AS evaluado
JOIN reportes AS original ON original.ciudadano_id = evaluado.ciudadano_id
    AND original.categoria_id = evaluado.categoria_id
    AND original.zona_id = evaluado.zona_id
    AND (original.creado_en, original.id) < (evaluado.creado_en, evaluado.id)
    -- Las dos expresiones permiten restringir la búsqueda desde cualquiera de los reportes.
    AND original.creado_en > evaluado.creado_en - make_interval(secs => regla.ventana_segundos)
    AND evaluado.creado_en < original.creado_en + make_interval(secs => regla.ventana_segundos)
WHERE regla.codigo = 'RN-01' AND regla.activa
    AND evaluado.categoria_id IS NOT NULL AND evaluado.zona_id IS NOT NULL
    AND original.categoria_id IS NOT NULL AND original.zona_id IS NOT NULL
    AND isfinite(evaluado.creado_en) AND isfinite(original.creado_en);

INSERT INTO detecciones_duplicado (
    reporte_id, reporte_original_id, regla_id, diferencia_segundos, regla_aplicada
)
SELECT reporte_id, reporte_original_id, regla_id, diferencia_segundos, regla_aplicada
FROM coincidencias_duplicados_rn01;

COMMIT;
