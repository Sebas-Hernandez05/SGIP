"""Persistence for one active session per account in PostgreSQL."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import timedelta
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row

from app.core.database import DatabaseUnavailable, connect

ABSOLUTE_LIFETIME = timedelta(hours=8)
IDLE_LIFETIME = timedelta(minutes=30)


class SessionRejected(Exception):
    """Credentials or the presented session are no longer valid."""


class SessionsRepository:
    def find_account(self, email: str) -> dict | None:
        try:
            with connect() as connection, connection.cursor(row_factory=dict_row) as cursor:
                return cursor.execute(
                    """SELECT id, nombre, correo, rol, estado, password_hash
                       FROM ciudadanos WHERE correo = %s""",
                    (email,),
                ).fetchone()
        except psycopg.Error:
            raise DatabaseUnavailable("No se pudo consultar la cuenta.") from None

    def replace_session(
        self, snapshot: dict, channel: str, token_hash: bytes, *, device_id=None
    ) -> tuple[dict, dict]:
        try:
            with connect() as connection, connection.cursor(row_factory=dict_row) as cursor:
                account = self._lock_account(cursor, snapshot["id"])
                # Recheck after verification outside the transaction. Do not issue a
                # session using credentials, account state or a role that changed.
                if account is None or any(
                    account[key] != snapshot[key] for key in ("correo", "password_hash", "estado", "rol")
                ):
                    raise SessionRejected
                now = cursor.execute("SELECT clock_timestamp() AS now").fetchone()["now"]
                cursor.execute(
                    """UPDATE sesiones_usuario
                       SET revocada_en = GREATEST(%s, ultima_actividad_en), motivo_revocacion = 'reemplazada'
                       WHERE ciudadano_id = %s AND revocada_en IS NULL""",
                    (now, account["id"]),
                )
                if device_id is not None:
                    cursor.execute(
                        "UPDATE dispositivos_moviles_atestados SET ciudadano_id = %s WHERE id = %s AND revocado_en IS NULL",
                        (account["id"], device_id),
                    )
                    session = cursor.execute(
                        """INSERT INTO sesiones_usuario
                            (id, ciudadano_id, token_hash, canal, creada_en, ultima_actividad_en, expira_en, dispositivo_atestado_id)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                           RETURNING expira_en, ultima_actividad_en""",
                        (uuid4(), account["id"], token_hash, channel, now, now, now + ABSOLUTE_LIFETIME, device_id),
                    ).fetchone()
                else:
                    session = cursor.execute(
                        """INSERT INTO sesiones_usuario
                            (id, ciudadano_id, token_hash, canal, creada_en, ultima_actividad_en, expira_en)
                           VALUES (%s, %s, %s, %s, %s, %s, %s)
                           RETURNING expira_en, ultima_actividad_en""",
                        (uuid4(), account["id"], token_hash, channel, now, now, now + ABSOLUTE_LIFETIME),
                    ).fetchone()
                return account, session
        except psycopg.Error:
            raise DatabaseUnavailable("No se pudo crear la sesión.") from None

    def use_session(
        self,
        token_hash: bytes,
        authorize: Callable[[str, str], None],
        *,
        revoke: bool = False,
        expected_device_id=None,
    ) -> tuple[dict, dict]:
        with self.session_transaction(
            token_hash, authorize, revoke=revoke, expected_device_id=expected_device_id
        ) as (_, account, session):
            return account, session

    @contextmanager
    def session_transaction(
        self,
        token_hash: bytes,
        authorize: Callable[[str, str], None],
        *,
        revoke: bool = False,
        expected_device_id=None,
    ) -> Iterator[tuple[psycopg.Cursor, dict, dict]]:
        """Keep the session and account lock until the authorized operation completes."""
        try:
            with connect() as connection, connection.cursor(row_factory=dict_row) as cursor:
                owner = cursor.execute(
                    "SELECT ciudadano_id FROM sesiones_usuario WHERE token_hash = %s", (token_hash,),
                ).fetchone()
                if owner is None:
                    raise SessionRejected
                account = self._lock_account(cursor, owner["ciudadano_id"])
                if expected_device_id is not None:
                    session = cursor.execute(
                        """SELECT id, canal, expira_en, ultima_actividad_en, revocada_en,
                                  dispositivo_atestado_id, clock_timestamp() AS now
                           FROM sesiones_usuario WHERE token_hash = %s AND ciudadano_id = %s""",
                        (token_hash, owner["ciudadano_id"]),
                    ).fetchone()
                else:
                    session = cursor.execute(
                        """SELECT id, canal, expira_en, ultima_actividad_en, revocada_en, clock_timestamp() AS now
                           FROM sesiones_usuario WHERE token_hash = %s AND ciudadano_id = %s""",
                        (token_hash, owner["ciudadano_id"]),
                    ).fetchone()
                if account is None or account["estado"] != "activo" or session is None or session["revocada_en"] is not None:
                    raise SessionRejected
                if expected_device_id is not None and session.get("dispositivo_atestado_id") != expected_device_id:
                    raise SessionRejected
                now = session["now"]
                if now >= session["expira_en"] or now >= session["ultima_actividad_en"] + IDLE_LIFETIME:
                    raise SessionRejected
                authorize(account["rol"], session["canal"])
                last_activity = max(now, session["ultima_actividad_en"])
                if revoke:
                    cursor.execute(
                        """UPDATE sesiones_usuario SET revocada_en = %s, motivo_revocacion = 'cerrada'
                           WHERE id = %s""",
                        (last_activity, session["id"]),
                    )
                else:
                    cursor.execute(
                        "UPDATE sesiones_usuario SET ultima_actividad_en = %s WHERE id = %s",
                        (last_activity, session["id"]),
                    )
                    session["ultima_actividad_en"] = last_activity
                yield cursor, account, session
        except psycopg.Error:
            raise DatabaseUnavailable("No se pudo procesar la operación protegida.") from None

    def create_attestation_challenge(self, challenge_hash: str) -> dict:
        try:
            with connect() as connection, connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute("DELETE FROM desafios_atestacion_movil WHERE expira_en < clock_timestamp() - INTERVAL '1 hour'")
                return cursor.execute(
                    """INSERT INTO desafios_atestacion_movil (desafio_hash, expira_en)
                       VALUES (%s, clock_timestamp() + INTERVAL '60 seconds')
                       RETURNING expira_en""",
                    (challenge_hash,),
                ).fetchone()
        except psycopg.Error:
            raise DatabaseUnavailable("No se pudo emitir el desafío móvil.") from None

    def consume_attestation_challenge(self, challenge_hash: str) -> bool:
        try:
            with connect() as connection, connection.cursor(row_factory=dict_row) as cursor:
                row = cursor.execute(
                    """UPDATE desafios_atestacion_movil
                       SET usado_en = clock_timestamp()
                       WHERE desafio_hash = %s AND usado_en IS NULL AND expira_en > clock_timestamp()
                       RETURNING id""",
                    (challenge_hash,),
                ).fetchone()
                return row is not None
        except psycopg.Error:
            raise DatabaseUnavailable("No se pudo validar el desafío móvil.") from None

    def register_attested_device(
        self,
        *,
        spki_sha256: str,
        public_key_pem: str,
        package_name: str,
        signer_sha256: str,
        security_level: int,
        boot_state: str,
        device_locked: bool,
        root_sha256: str,
    ) -> dict:
        try:
            with connect() as connection, connection.cursor(row_factory=dict_row) as cursor:
                existing = cursor.execute(
                    """SELECT id, nivel_seguridad, revocado_en
                       FROM dispositivos_moviles_atestados
                       WHERE clave_publica_spki_sha256 = %s""",
                    (spki_sha256,),
                ).fetchone()
                if existing is not None:
                    if existing["revocado_en"] is not None:
                        raise SessionRejected
                    return existing
                return cursor.execute(
                    """INSERT INTO dispositivos_moviles_atestados (
                           clave_publica_spki_sha256, clave_publica_pem, paquete_android,
                           certificado_firma_sha256, nivel_seguridad, estado_arranque,
                           dispositivo_bloqueado, cadena_raiz_sha256
                       )
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                       RETURNING id, nivel_seguridad""",
                    (
                        spki_sha256,
                        public_key_pem,
                        package_name,
                        signer_sha256,
                        security_level,
                        boot_state,
                        device_locked,
                        root_sha256,
                    ),
                ).fetchone()
        except psycopg.Error:
            raise DatabaseUnavailable("No se pudo registrar el dispositivo atestado.") from None

    def get_attested_device(self, device_id) -> dict | None:
        try:
            with connect() as connection, connection.cursor(row_factory=dict_row) as cursor:
                return cursor.execute(
                    """SELECT id, clave_publica_pem, paquete_android, certificado_firma_sha256, revocado_en
                       FROM dispositivos_moviles_atestados
                       WHERE id = %s""",
                    (device_id,),
                ).fetchone()
        except psycopg.Error:
            raise DatabaseUnavailable("No se pudo consultar el dispositivo atestado.") from None

    def consume_mobile_nonce(self, device_id, nonce_hash: str) -> bool:
        try:
            with connect() as connection, connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    "DELETE FROM solicitudes_movil_no_repeticion WHERE dispositivo_id = %s AND expira_en < clock_timestamp()",
                    (device_id,),
                )
                row = cursor.execute(
                    """INSERT INTO solicitudes_movil_no_repeticion (dispositivo_id, nonce_hash, expira_en)
                       VALUES (%s, %s, clock_timestamp() + INTERVAL '120 seconds')
                       ON CONFLICT DO NOTHING
                       RETURNING nonce_hash""",
                    (device_id, nonce_hash),
                ).fetchone()
                return row is not None
        except psycopg.Error:
            raise DatabaseUnavailable("No se pudo verificar la unicidad de la solicitud móvil.") from None

    def revoke_attested_device(self, cursor, device_id, motivo: str) -> bool:
        now = cursor.execute("SELECT clock_timestamp() AS now").fetchone()["now"]
        row = cursor.execute(
            """UPDATE dispositivos_moviles_atestados
               SET revocado_en = %s, motivo_revocacion = %s
               WHERE id = %s AND revocado_en IS NULL
               RETURNING id""",
            (now, motivo, device_id),
        ).fetchone()
        if row is None:
            return False
        cursor.execute(
            """UPDATE sesiones_usuario
               SET revocada_en = GREATEST(%s, ultima_actividad_en), motivo_revocacion = 'cerrada'
               WHERE dispositivo_atestado_id = %s AND revocada_en IS NULL""",
            (now, device_id),
        )
        return True

    @staticmethod
    def _lock_account(cursor, account_id) -> dict | None:
        # Every session writer takes the same lock before looking at session state.
        # Foreign keys can still reference the account from concurrent authorized transactions.
        return cursor.execute(
            """SELECT id, nombre, correo, rol, estado, password_hash
               FROM ciudadanos WHERE id = %s FOR NO KEY UPDATE""",
            (account_id,),
        ).fetchone()
