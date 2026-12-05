"""Queries and audit for accounts inside the actor's session transaction."""

from uuid import UUID, uuid4

import psycopg

from app.repositories.citizens import DuplicateEmail

MANAGED_ROLES = ("ciudadano", "funcionario", "cuadrilla")


class AccountNotFound(Exception):
    """The target does not exist in the set of managed accounts."""


class AccountsRepository:
    def list(self, cursor, limit: int, offset: int) -> list[dict]:
        return cursor.execute(
            """SELECT id, nombre, correo, rol, estado, fecha_registro
               FROM ciudadanos
               WHERE rol = ANY(%s)
               ORDER BY fecha_registro DESC, id DESC
               LIMIT %s OFFSET %s""",
            (list(MANAGED_ROLES), limit + 1, offset),
        ).fetchall()

    def create(self, cursor, actor_id: UUID, name: str, email: str, digest: str, role: str) -> dict:
        account = self._write(
            cursor,
            """INSERT INTO ciudadanos (id, nombre, correo, password_hash, rol)
               VALUES (%s, %s, %s, %s, %s)
               RETURNING id, nombre, correo, rol, estado, fecha_registro""",
            (uuid4(), name, email, digest, role),
        )
        self._audit(cursor, account["id"], actor_id, "alta")
        return account

    def edit(self, cursor, actor_id: UUID, target_id: UUID, changes: dict) -> dict:
        initial = self._lock_managed_account(cursor, target_id)
        name = changes.get("nombre", initial["nombre"])
        email = changes.get("correo", initial["correo"])
        if (name, email) == (initial["nombre"], initial["correo"]):
            return initial

        account = self._write(
            cursor,
            """UPDATE ciudadanos SET nombre = %s, correo = %s WHERE id = %s
               RETURNING id, nombre, correo, rol, estado, fecha_registro""",
            (name, email, target_id),
        )
        self._audit(cursor, target_id, actor_id, "edicion")
        return account

    def change_state(self, cursor, actor_id: UUID, target_id: UUID, state: str) -> dict:
        initial = self._lock_managed_account(cursor, target_id)
        if state == initial["estado"]:
            return initial

        account = cursor.execute(
            """UPDATE ciudadanos SET estado = %s WHERE id = %s
               RETURNING id, nombre, correo, rol, estado, fecha_registro""",
            (state, target_id),
        ).fetchone()
        if state == "inactivo":
            cursor.execute(
                """UPDATE sesiones_usuario
                   SET revocada_en = GREATEST(clock_timestamp(), ultima_actividad_en),
                       motivo_revocacion = 'desactivada'
                   WHERE ciudadano_id = %s AND revocada_en IS NULL""",
                (target_id,),
            )

        operation = "activacion" if state == "activo" else "desactivacion"
        self._audit(cursor, target_id, actor_id, operation)
        return account

    @staticmethod
    def _lock_managed_account(cursor, target_id: UUID) -> dict:
        account = cursor.execute(
            """SELECT id, nombre, correo, rol, estado, fecha_registro
               FROM ciudadanos WHERE id = %s AND rol = ANY(%s) FOR UPDATE""",
            (target_id, list(MANAGED_ROLES)),
        ).fetchone()
        if account is None:
            raise AccountNotFound
        return account

    @staticmethod
    def _write(cursor, query: str, params: tuple) -> dict:
        try:
            return cursor.execute(query, params).fetchone()
        except psycopg.errors.UniqueViolation as error:
            if error.diag.constraint_name == "ciudadanos_correo_key":
                raise DuplicateEmail("El correo ya está registrado.") from None
            raise

    @staticmethod
    def _audit(cursor, target_id: UUID, actor_id: UUID, operation: str) -> None:
        cursor.execute(
            """INSERT INTO auditoria_cuentas (id, cuenta_id, actor_id, operacion)
               VALUES (%s, %s, %s, %s)""",
            (uuid4(), target_id, actor_id, operation),
        )
