BEGIN;

ALTER TABLE sesiones_usuario
    DROP CONSTRAINT sesiones_usuario_motivo_revocacion_check,
    ADD CONSTRAINT sesiones_usuario_motivo_revocacion_check
        CHECK (motivo_revocacion IN ('reemplazada', 'cerrada', 'desactivada'));

CREATE TABLE auditoria_cuentas (
    id UUID PRIMARY KEY,
    cuenta_id UUID NOT NULL REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    actor_id UUID NOT NULL REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    operacion TEXT NOT NULL CHECK (operacion IN ('alta', 'edicion', 'activacion', 'desactivacion')),
    fecha TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

COMMIT;
