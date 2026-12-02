"""Persistence for requests to reopen a closed report."""

from uuid import UUID

from app.schemas.reaperturas import ReaperturaDecision


class ReaperturaNotFound(Exception):
    """The request does not exist for the indicated report."""


class ReaperturaConflict(Exception):
    """The report or request no longer accepts this operation."""


class ReaperturasRepository:
    _DETAIL = """
        id, reporte_id, solicitada_por_id, motivo, solicitada_en, estado,
        decidida_por_id, motivo_decision, decidida_en
    """
    _PUBLIC = """
        id, reporte_id, motivo, solicitada_en, estado, motivo_decision, decidida_en
    """

    def list_requests(self, cursor, reporte_id: UUID) -> list[dict]:
        return cursor.execute(
            f"""
            SELECT {self._PUBLIC}
            FROM solicitudes_reapertura
            WHERE reporte_id = %s
            ORDER BY solicitada_en DESC, id DESC
            """,
            (reporte_id,),
        ).fetchall()

    def get_pending(self, cursor, reporte_id: UUID) -> dict | None:
        return cursor.execute(
            f"""
            SELECT {self._PUBLIC}
            FROM solicitudes_reapertura
            WHERE reporte_id = %s AND estado = 'PENDIENTE'
            """,
            (reporte_id,),
        ).fetchone()

    def lock_request(self, cursor, reporte_id: UUID, solicitud_id: UUID) -> dict:
        request = cursor.execute(
            f"""
            SELECT {self._DETAIL}
            FROM solicitudes_reapertura
            WHERE reporte_id = %s AND id = %s
            FOR UPDATE
            """,
            (reporte_id, solicitud_id),
        ).fetchone()
        if request is None:
            raise ReaperturaNotFound
        return request

    def create_request(self, cursor, reporte_id: UUID, ciudadano_id: UUID, motivo: str) -> dict:
        return cursor.execute(
            f"""
            INSERT INTO solicitudes_reapertura (reporte_id, solicitada_por_id, motivo)
            VALUES (%s, %s, %s)
            RETURNING {self._PUBLIC}
            """,
            (reporte_id, ciudadano_id, motivo),
        ).fetchone()

    def resolve_request(
        self, cursor, solicitud_id: UUID, actor_id: UUID, decision: ReaperturaDecision, motivo: str,
    ) -> dict:
        return cursor.execute(
            f"""
            UPDATE solicitudes_reapertura
            SET estado = %s, decidida_por_id = %s, motivo_decision = %s,
                decidida_en = GREATEST(solicitada_en, clock_timestamp())
            WHERE id = %s
            RETURNING {self._PUBLIC}
            """,
            (decision, actor_id, motivo, solicitud_id),
        ).fetchone()

    def reopen_report(self, cursor, reporte_id: UUID) -> None:
        result = cursor.execute(
            """
            UPDATE reportes
            SET estado_codigo = 'clasificado', actualizado_en = clock_timestamp()
            WHERE id = %s AND estado_codigo = 'cerrado'
            """,
            (reporte_id,),
        )
        if result.rowcount != 1:
            raise ReaperturaConflict
