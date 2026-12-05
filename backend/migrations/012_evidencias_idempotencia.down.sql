BEGIN;

DROP INDEX IF EXISTS uq_evidencias_actividad_idempotencia;

ALTER TABLE evidencias
    DROP CONSTRAINT IF EXISTS chk_evidencias_idempotencia,
    DROP COLUMN IF EXISTS idempotencia_hash,
    DROP COLUMN IF EXISTS idempotencia_clave;

COMMIT;
