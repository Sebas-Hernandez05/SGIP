BEGIN;

ALTER TABLE ciudadanos
    DROP CONSTRAINT ciudadanos_rol_check,
    ADD CONSTRAINT ciudadanos_rol_check CHECK (rol = 'ciudadano');

DROP TABLE sesiones_usuario;

COMMIT;
