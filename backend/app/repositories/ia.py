"""Persistence for Gemini executions and human-reviewed AI recommendations."""

from __future__ import annotations

import json
from uuid import UUID

from app.repositories.reportes import ReportNotFound


class RecommendationNotFound(Exception):
    """The requested AI recommendation does not exist."""


class RecommendationConflict(Exception):
    """The recommendation was already resolved with a different decision."""


class RecommendationRuleError(Exception):
    """Invalid business input for AI recommendation review."""


class IARepository:
    _REC_SELECT = """
        SELECT rec.id, rec.ejecucion_id, rec.reporte_id,
               r.codigo AS reporte_codigo,
               r.ubicacion_texto AS reporte_ubicacion,
               r.descripcion AS reporte_descripcion,
               r.estado_codigo AS reporte_estado,
               (char_length(btrim(r.descripcion)) = 0) AS solo_fotografia,
               rec.categoria_sugerida_id,
               cs.nombre AS categoria_sugerida_nombre,
               rec.prioridad_sugerida_id,
               ps.nombre AS prioridad_sugerida_nombre,
               rec.confianza::float AS confianza,
               rec.resumen_sugerido,
               rec.justificacion,
               rec.decision,
               rec.revisado_por_id,
               rev.nombre AS revisado_por_nombre,
               rec.revisado_en,
               rec.categoria_confirmada_id,
               cc.nombre AS categoria_confirmada_nombre,
               rec.prioridad_confirmada_id,
               pc.nombre AS prioridad_confirmada_nombre,
               rec.resumen_confirmado,
               rec.observacion_revision,
               rec.creado_en
        FROM recomendaciones_ia rec
        JOIN reportes r ON r.id = rec.reporte_id
        LEFT JOIN categorias cs ON cs.id = rec.categoria_sugerida_id
        LEFT JOIN prioridades ps ON ps.id = rec.prioridad_sugerida_id
        LEFT JOIN ciudadanos rev ON rev.id = rec.revisado_por_id
        LEFT JOIN categorias cc ON cc.id = rec.categoria_confirmada_id
        LEFT JOIN prioridades pc ON pc.id = rec.prioridad_confirmada_id
    """

    def get_report_for_ai(self, cursor, report_id: UUID) -> dict:
        row = cursor.execute(
            """
            SELECT r.id, r.codigo, r.ubicacion_texto, r.descripcion, r.estado_codigo,
                   z.nombre AS zona_nombre
            FROM reportes r
            LEFT JOIN zonas z ON z.id = r.zona_id
            WHERE r.id = %s
            """,
            (report_id,),
        ).fetchone()
        if not row:
            raise ReportNotFound
        evidencias = cursor.execute(
            """
            SELECT id, bucket, object_path, mime_type, nombre_archivo
            FROM evidencias
            WHERE reporte_id = %s
            ORDER BY creado_en ASC
            """,
            (report_id,),
        ).fetchall()
        return {**row, "evidencias": list(evidencias)}

    def active_catalogs(self, cursor) -> tuple[list[dict], list[dict]]:
        categorias = cursor.execute(
            "SELECT id, nombre, descripcion FROM categorias WHERE activo = TRUE ORDER BY nombre ASC"
        ).fetchall()
        prioridades = cursor.execute(
            "SELECT id, nombre, nivel, descripcion FROM prioridades WHERE activo = TRUE ORDER BY nivel DESC, nombre ASC"
        ).fetchall()
        return list(categorias), list(prioridades)

    def create_execution(
        self,
        cursor,
        reporte_id: UUID,
        solicitado_por_id: UUID,
        modelo: str,
        datos_enviados: dict,
        instruccion_principal: str,
    ) -> UUID:
        row = cursor.execute(
            """
            INSERT INTO ejecuciones_ia (
                reporte_id, solicitado_por_id, proveedor, modelo,
                datos_enviados, instruccion_principal, estado
            )
            VALUES (%s, %s, 'gemini', %s, %s::jsonb, %s, 'PENDIENTE')
            RETURNING id
            """,
            (reporte_id, solicitado_por_id, modelo, json.dumps(datos_enviados), instruccion_principal),
        ).fetchone()
        return row["id"]

    def finish_execution_success(self, cursor, execution_id: UUID, respuesta_original: str) -> None:
        cursor.execute(
            """
            UPDATE ejecuciones_ia
            SET estado = 'EXITOSA',
                respuesta_original = %s,
                finalizado_en = clock_timestamp()
            WHERE id = %s
            """,
            (respuesta_original, execution_id),
        )

    def finish_execution_failure(
        self,
        cursor,
        execution_id: UUID,
        error_codigo: str,
        error_detalle: str,
    ) -> None:
        cursor.execute(
            """
            UPDATE ejecuciones_ia
            SET estado = 'FALLIDA',
                error_codigo = %s,
                error_detalle = %s,
                finalizado_en = clock_timestamp()
            WHERE id = %s
            """,
            (error_codigo[:80], error_detalle[:500], execution_id),
        )

    def create_recommendation(
        self,
        cursor,
        ejecucion_id: UUID,
        reporte_id: UUID,
        categoria_sugerida_id: UUID | None,
        prioridad_sugerida_id: UUID | None,
        confianza: float | None,
        resumen_sugerido: str | None,
        justificacion: str,
    ) -> UUID:
        row = cursor.execute(
            """
            INSERT INTO recomendaciones_ia (
                ejecucion_id, reporte_id, categoria_sugerida_id, prioridad_sugerida_id,
                confianza, resumen_sugerido, justificacion
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                ejecucion_id,
                reporte_id,
                categoria_sugerida_id,
                prioridad_sugerida_id,
                confianza,
                resumen_sugerido,
                justificacion,
            ),
        ).fetchone()
        return row["id"]

    def get_recommendation_detail(self, cursor, recommendation_id: UUID) -> dict:
        row = cursor.execute(
            f"{self._REC_SELECT} WHERE rec.id = %s",
            (recommendation_id,),
        ).fetchone()
        if not row:
            raise RecommendationNotFound
        return row

    def list_recommendations(self, cursor, decision: str | None = None) -> list[dict]:
        if decision:
            rows = cursor.execute(
                f"{self._REC_SELECT} WHERE rec.decision = %s ORDER BY rec.creado_en DESC, rec.id DESC LIMIT 100",
                (decision,),
            ).fetchall()
        else:
            rows = cursor.execute(
                f"{self._REC_SELECT} ORDER BY rec.creado_en DESC, rec.id DESC LIMIT 100"
            ).fetchall()
        return list(rows)

    def get_report_ai_state(self, cursor, report_id: UUID) -> dict:
        exists = cursor.execute("SELECT 1 FROM reportes WHERE id = %s", (report_id,)).fetchone()
        if not exists:
            raise ReportNotFound
        executions = cursor.execute(
            """
            SELECT id, reporte_id, proveedor, modelo, estado,
                   error_codigo, error_detalle, solicitado_en, finalizado_en
            FROM ejecuciones_ia
            WHERE reporte_id = %s
            ORDER BY solicitado_en DESC, id DESC
            LIMIT 20
            """,
            (report_id,),
        ).fetchall()
        latest_rec = cursor.execute(
            f"{self._REC_SELECT} WHERE rec.reporte_id = %s ORDER BY rec.creado_en DESC, rec.id DESC LIMIT 1",
            (report_id,),
        ).fetchone()
        return {
            "reporte_id": report_id,
            "ultima_ejecucion": executions[0] if executions else None,
            "recomendacion_actual": latest_rec,
            "historial_ejecuciones": list(executions),
        }

    def lock_recommendation(self, cursor, recommendation_id: UUID) -> dict:
        row = cursor.execute(
            """
            SELECT id, ejecucion_id, reporte_id, categoria_sugerida_id, prioridad_sugerida_id,
                   resumen_sugerido, decision, revisado_por_id, revisado_en,
                   categoria_confirmada_id, prioridad_confirmada_id,
                   resumen_confirmado, observacion_revision
            FROM recomendaciones_ia
            WHERE id = %s
            FOR UPDATE
            """,
            (recommendation_id,),
        ).fetchone()
        if not row:
            raise RecommendationNotFound
        return row

    def record_decision(
        self,
        cursor,
        recommendation_id: UUID,
        actor_id: UUID,
        reporte_id: UUID,
        ejecucion_id: UUID,
        decision: str,
        categoria_confirmada_id: UUID | None,
        prioridad_confirmada_id: UUID | None,
        resumen_confirmado: str | None,
        observacion_revision: str | None,
        estado_reporte: str,
    ) -> None:
        cursor.execute(
            """
            UPDATE recomendaciones_ia
            SET decision = %s,
                revisado_por_id = %s,
                revisado_en = clock_timestamp(),
                categoria_confirmada_id = %s,
                prioridad_confirmada_id = %s,
                resumen_confirmado = %s,
                observacion_revision = %s
            WHERE id = %s
            """,
            (
                decision,
                actor_id,
                categoria_confirmada_id,
                prioridad_confirmada_id,
                resumen_confirmado,
                observacion_revision,
                recommendation_id,
            ),
        )
        operacion = {
            "ACEPTADA": "ia_aceptada",
            "MODIFICADA": "ia_modificada",
            "RECHAZADA": "ia_rechazada",
        }[decision]
        detalle = {
            "recomendacion_id": str(recommendation_id),
            "ejecucion_id": str(ejecucion_id),
            "decision": decision,
            **({"observacion": observacion_revision} if observacion_revision else {}),
        }
        cursor.execute(
            """
            INSERT INTO reporte_historial (
                id, reporte_id, actor_id, operacion, estado_anterior, estado_nuevo, detalle
            )
            VALUES (gen_random_uuid(), %s, %s, %s, %s, %s, %s::jsonb)
            """,
            (
                reporte_id,
                actor_id,
                operacion,
                estado_reporte,
                "clasificado" if decision in ("ACEPTADA", "MODIFICADA") else estado_reporte,
                json.dumps(detalle),
            ),
        )
