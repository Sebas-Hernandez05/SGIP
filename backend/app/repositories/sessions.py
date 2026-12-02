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

    def replace_session(self, snapshot: dict, channel: str, token_hash: bytes) -> tuple[dict, dict]:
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
        self, token_hash: bytes, authorize: Callable[[str, str], None], *, revoke: bool = False,
    ) -> tuple[dict, dict]:
        with self.session_transaction(token_hash, authorize, revoke=revoke) as (_, account, session):
            return account, session

    @contextmanager
    def session_transaction(
        self, token_hash: bytes, authorize: Callable[[str, str], None], *, revoke: bool = False,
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
                session = cursor.execute(
                    """SELECT id, canal, expira_en, ultima_actividad_en, revocada_en, clock_timestamp() AS now
                       FROM sesiones_usuario WHERE token_hash = %s AND ciudadano_id = %s""",
                    (token_hash, owner["ciudadano_id"]),
                ).fetchone()
                if account is None or account["estado"] != "activo" or session is None or session["revocada_en"] is not None:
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

    @staticmethod
    def _lock_account(cursor, account_id) -> dict | None:
        # Every session writer takes the same lock before looking at session state.
        # Foreign keys can still reference the account from concurrent authorized transactions.
        return cursor.execute(
            """SELECT id, nombre, correo, rol, estado, password_hash
               FROM ciudadanos WHERE id = %s FOR NO KEY UPDATE""",
            (account_id,),
        ).fetchone()
