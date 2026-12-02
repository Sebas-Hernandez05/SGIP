"""Persistence for report follow-up actions and their ordered transitions."""

from uuid import UUID


class SeguimientoConflict(Exception):
    """The requested change conflicts with recorded follow-up or report state."""


class SolicitudInformacionNotFound(Exception):
    """The requested information exchange does not exist for the report."""


class SeguimientoRepository:
    _REQUEST_FIELDS = "id, texto, solicitada_en, respuesta, respondida_en"
    _VALIDATION_FIELDS = "id, satisfactoria, comentario, creada_en"

    def list_requests(self, cursor, reporte_id: UUID) -> list[dict]:
        return cursor.execute(
            f"""
            SELECT {self._REQUEST_FIELDS}
            FROM solicitudes_informacion
            WHERE reporte_id = %s
            ORDER BY solicitada_en DESC, id DESC
            """,
            (reporte_id,),
        ).fetchall()

    def find_request(self, cursor, reporte_id: UUID, solicitud_id: UUID) -> dict | None:
        return cursor.execute(
            f"""
            SELECT {self._REQUEST_FIELDS}, solicitada_por_id
            FROM solicitudes_informacion
            WHERE reporte_id = %s AND id = %s
            """,
            (reporte_id, solicitud_id),
        ).fetchone()

    def create_request(
        self, cursor, reporte_id: UUID, solicitud_id: UUID, actor_id: UUID, texto: str,
    ) -> dict:
        row = cursor.execute(
            f"""
            INSERT INTO solicitudes_informacion (id, reporte_id, solicitada_por_id, texto)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (id) DO NOTHING
            RETURNING {self._REQUEST_FIELDS}
            """,
            (solicitud_id, reporte_id, actor_id, texto),
        ).fetchone()
        if row is None:
            raise SeguimientoConflict("El identificador de la solicitud ya está en uso.")
        return row

    def respond(self, cursor, reporte_id: UUID, solicitud_id: UUID, actor_id: UUID, texto: str) -> dict:
        row = cursor.execute(
            f"""
            UPDATE solicitudes_informacion
            SET respuesta = %s, respondida_por_id = %s,
                respondida_en = GREATEST(solicitada_en, clock_timestamp())
            WHERE reporte_id = %s AND id = %s AND respuesta IS NULL
            RETURNING {self._REQUEST_FIELDS}
            """,
            (texto, actor_id, reporte_id, solicitud_id),
        ).fetchone()
        if row is None:
            raise SeguimientoConflict("La solicitud ya tiene una respuesta.")
        return row

    def publish_request(
        self, cursor, reporte_id: UUID, solicitud_id: UUID, ciudadano_id: UUID, mensaje: str,
    ) -> None:
        cursor.execute(
            """
            SELECT crear_notificacion_interna(
                %s, 'SOLICITUD_INFORMACION', %s, %s, NULL, ARRAY[%s]::uuid[]
            )
            """,
            (f"solicitud-informacion:{solicitud_id}", mensaje, reporte_id, ciudadano_id),
        )

    def get_validation(self, cursor, reporte_id: UUID, ciudadano_id: UUID) -> dict | None:
        return cursor.execute(
            f"""
            SELECT {self._VALIDATION_FIELDS}
            FROM validaciones_ciudadanas
            WHERE reporte_id = %s AND ciudadano_id = %s
            """,
            (reporte_id, ciudadano_id),
        ).fetchone()

    def create_validation(
        self, cursor, reporte_id: UUID, ciudadano_id: UUID, satisfactoria: bool, comentario: str | None,
    ) -> dict:
        return cursor.execute(
            f"""
            INSERT INTO validaciones_ciudadanas (reporte_id, ciudadano_id, satisfactoria, comentario)
            VALUES (%s, %s, %s, %s)
            RETURNING {self._VALIDATION_FIELDS}
            """,
            (reporte_id, ciudadano_id, satisfactoria, comentario),
        ).fetchone()

    def count_unfinished_orders(self, cursor, reporte_id: UUID) -> int:
        row = cursor.execute(
            """
            SELECT count(*) AS pendientes
            FROM ordenes_trabajo
            WHERE reporte_id = %s AND estado_codigo NOT IN ('finalizada', 'cancelada')
            """,
            (reporte_id,),
        ).fetchone()
        return row["pendientes"]

    def latest_transition(self, cursor, reporte_id: UUID) -> dict | None:
        return cursor.execute(
            """
            SELECT operacion, estado_nuevo
            FROM reporte_historial
            WHERE reporte_id = %s AND estado_anterior IS NOT NULL AND estado_nuevo IS NOT NULL
              AND estado_anterior <> estado_nuevo
            ORDER BY fecha DESC, id DESC
            LIMIT 1
            """,
            (reporte_id,),
        ).fetchone()

    def transition(self, cursor, reporte_id: UUID, origen: str, destino: str) -> None:
        result = cursor.execute(
            """
            UPDATE reportes
            SET estado_codigo = %s, actualizado_en = clock_timestamp()
            WHERE id = %s AND estado_codigo = %s
            """,
            (destino, reporte_id, origen),
        )
        if result.rowcount != 1:
            raise SeguimientoConflict("El estado del reporte cambió antes de completar la operación.")
