BEGIN;

CREATE TABLE desafios_atestacion_movil (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    desafio_hash TEXT NOT NULL UNIQUE CHECK (desafio_hash ~ '^[0-9a-f]{64}$'),
    expira_en TIMESTAMPTZ NOT NULL,
    usado_en TIMESTAMPTZ,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CHECK (usado_en IS NULL OR usado_en >= creado_en)
);

CREATE INDEX idx_desafios_atestacion_expira ON desafios_atestacion_movil (expira_en);

CREATE TABLE dispositivos_moviles_atestados (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    clave_publica_spki_sha256 TEXT NOT NULL UNIQUE CHECK (clave_publica_spki_sha256 ~ '^[0-9a-f]{64}$'),
    clave_publica_pem TEXT NOT NULL,
    paquete_android TEXT NOT NULL CHECK (char_length(btrim(paquete_android)) BETWEEN 3 AND 120),
    certificado_firma_sha256 TEXT NOT NULL CHECK (certificado_firma_sha256 ~ '^[0-9a-f]{64}$'),
    nivel_seguridad INTEGER NOT NULL CHECK (nivel_seguridad IN (1, 2)),
    estado_arranque TEXT NOT NULL CHECK (estado_arranque = 'VERIFIED'),
    dispositivo_bloqueado BOOLEAN NOT NULL CHECK (dispositivo_bloqueado = TRUE),
    cadena_raiz_sha256 TEXT NOT NULL CHECK (cadena_raiz_sha256 ~ '^[0-9a-f]{64}$'),
    ciudadano_id UUID REFERENCES ciudadanos(id) ON DELETE RESTRICT,
    revocado_en TIMESTAMPTZ,
    motivo_revocacion TEXT,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

ALTER TABLE sesiones_usuario
    ADD COLUMN dispositivo_atestado_id UUID REFERENCES dispositivos_moviles_atestados(id) ON DELETE RESTRICT;

CREATE TABLE solicitudes_movil_no_repeticion (
    dispositivo_id UUID NOT NULL REFERENCES dispositivos_moviles_atestados(id) ON DELETE CASCADE,
    nonce_hash TEXT NOT NULL CHECK (nonce_hash ~ '^[0-9a-f]{64}$'),
    expira_en TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (dispositivo_id, nonce_hash)
);

CREATE INDEX idx_solicitudes_movil_expira ON solicitudes_movil_no_repeticion (expira_en);

COMMIT;
