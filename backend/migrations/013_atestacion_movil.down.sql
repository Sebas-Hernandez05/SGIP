BEGIN;

DROP TABLE IF EXISTS solicitudes_movil_no_repeticion;

ALTER TABLE sesiones_usuario
    DROP COLUMN IF EXISTS dispositivo_atestado_id;

DROP TABLE IF EXISTS dispositivos_moviles_atestados;
DROP TABLE IF EXISTS desafios_atestacion_movil;

COMMIT;
