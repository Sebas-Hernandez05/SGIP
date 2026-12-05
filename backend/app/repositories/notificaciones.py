"""Persistence for the recipient's internal inbox."""

from uuid import UUID


class NotificacionNotFound(Exception):
    """The notification is unavailable to this recipient."""


class NotificacionesRepository:
    def list_inbox(
        self, cursor, usuario_id: UUID, solo_no_leidas: bool, limite: int, offset: int,
    ) -> dict:
        rows = cursor.execute(
            """
            SELECT page.*, summary.total_no_leidas
            FROM (
                SELECT count(*) AS total_no_leidas
                FROM notificacion_destinatarios
                WHERE usuario_id = %(usuario)s AND estado = 'ENVIADA' AND leida_en IS NULL
            ) summary
            LEFT JOIN LATERAL (
                SELECT n.id, n.tipo, n.mensaje, n.reporte_id, n.orden_id, n.creada_en, d.leida_en
                FROM notificaciones n
                JOIN notificacion_destinatarios d ON d.notificacion_id = n.id
                WHERE d.usuario_id = %(usuario)s AND d.estado = 'ENVIADA'
                  AND (NOT %(solo_no_leidas)s OR d.leida_en IS NULL)
                ORDER BY n.creada_en DESC, n.id DESC
                LIMIT %(limite)s OFFSET %(offset)s
            ) page ON TRUE
            ORDER BY page.creada_en DESC, page.id DESC
            """,
            {
                "usuario": usuario_id, "solo_no_leidas": solo_no_leidas,
                "limite": limite + 1, "offset": offset,
            },
        ).fetchall()
        total_no_leidas = rows[0]["total_no_leidas"]
        items = []
        if rows[0]["id"] is not None:
            items = [{key: value for key, value in row.items() if key != "total_no_leidas"} for row in rows[:limite]]
        return {
            "items": items,
            "total_no_leidas": total_no_leidas,
            "hay_mas": len(rows) > limite,
        }

    def mark_as_read(self, cursor, usuario_id: UUID, notificacion_id: UUID) -> dict:
        row = cursor.execute(
            """
            UPDATE notificacion_destinatarios d
            SET leida_en = COALESCE(d.leida_en, GREATEST(d.enviada_en, clock_timestamp()))
            FROM notificaciones n
            WHERE d.notificacion_id = n.id AND n.id = %s AND d.usuario_id = %s
              AND d.estado = 'ENVIADA'
            RETURNING n.id, n.tipo, n.mensaje, n.reporte_id, n.orden_id, n.creada_en, d.leida_en
            """,
            (notificacion_id, usuario_id),
        ).fetchone()
        if row is None:
            raise NotificacionNotFound
        return row
