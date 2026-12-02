BEGIN;

ALTER TABLE evidencias
    ADD COLUMN idempotencia_clave UUID,
    ADD COLUMN idempotencia_hash TEXT CHECK (idempotencia_hash IS NULL OR idempotencia_hash ~ '^[0-9a-f]{64}$'),
    ADD CONSTRAINT chk_evidencias_idempotencia CHECK (
        (idempotencia_clave IS NULL AND idempotencia_hash IS NULL)
        OR (idempotencia_clave IS NOT NULL AND idempotencia_hash IS NOT NULL)
    );

CREATE UNIQUE INDEX uq_evidencias_actividad_idempotencia
    ON evidencias (actividad_id, subido_por, idempotencia_clave)
    WHERE actividad_id IS NOT NULL AND idempotencia_clave IS NOT NULL;

COMMIT;
