BEGIN;

ALTER TABLE ciudadanos
    DROP CONSTRAINT ciudadanos_rol_check,
    ADD CONSTRAINT ciudadanos_rol_check
        CHECK (rol IN ('ciudadano', 'funcionario', 'cuadrilla', 'administrador'));

CREATE TABLE sesiones_usuario (
    id UUID PRIMARY KEY,
    ciudadano_id UUID NOT NULL REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    token_hash BYTEA NOT NULL UNIQUE CHECK (octet_length(token_hash) = 32),
    canal TEXT NOT NULL CHECK (canal IN ('web', 'movil')),
    creada_en TIMESTAMPTZ NOT NULL,
    ultima_actividad_en TIMESTAMPTZ NOT NULL,
    expira_en TIMESTAMPTZ NOT NULL,
    revocada_en TIMESTAMPTZ,
    motivo_revocacion TEXT,
    CHECK (creada_en <= ultima_actividad_en AND ultima_actividad_en < expira_en),
    CHECK ((revocada_en IS NULL) = (motivo_revocacion IS NULL)),
    CHECK (motivo_revocacion IN ('reemplazada', 'cerrada'))
);

CREATE UNIQUE INDEX sesiones_usuario_abierta_idx
    ON sesiones_usuario (ciudadano_id) WHERE revocada_en IS NULL;

COMMIT;
