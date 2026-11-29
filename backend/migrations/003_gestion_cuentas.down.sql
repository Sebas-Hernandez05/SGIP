BEGIN;

LOCK TABLE sesiones_usuario, auditoria_cuentas IN ACCESS EXCLUSIVE MODE;

DO $$
BEGIN
    IF EXISTS (SELECT FROM auditoria_cuentas)
        OR EXISTS (SELECT FROM sesiones_usuario WHERE motivo_revocacion = 'desactivada')
    THEN
        RAISE EXCEPTION USING
            ERRCODE = '55000',
            MESSAGE = 'La reversión de 003 requiere un respaldo y un plan de recuperación para el historial de cuentas.';
    END IF;
END
$$;

ALTER TABLE sesiones_usuario
    DROP CONSTRAINT sesiones_usuario_motivo_revocacion_check,
    ADD CONSTRAINT sesiones_usuario_motivo_revocacion_check
        CHECK (motivo_revocacion IN ('reemplazada', 'cerrada'));

DROP TABLE auditoria_cuentas;

COMMIT;
