"""Persistence for detection and review of report pairs."""

from uuid import UUID

from app.repositories.reportes import ReportNotFound


class DuplicateNotFound(Exception):
    """The requested candidate does not exist."""


class DuplicateConflict(Exception):
    """The candidate is no longer eligible or was resolved differently."""


class DuplicadosRepository:
    _SELECT = """
        SELECT d.id, d.reporte_id, d.reporte_original_id, d.estado_revision,
               d.vigente, d.detectado_en, d.diferencia_segundos, d.revisado_por_id,
               d.revisado_en, d.observacion_revision,
               actual.codigo AS codigo_reporte, original.codigo AS codigo_original,
               revisor.nombre AS nombre_revisor
        FROM detecciones_duplicado d
        JOIN reportes actual ON actual.id = d.reporte_id
        JOIN reportes original ON original.id = d.reporte_original_id
        LEFT JOIN ciudadanos revisor ON revisor.id = d.revisado_por_id
    """

    def _lock_owner(self, cursor, owner_id: UUID) -> None:
        cursor.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            (f"sgip:duplicados:{owner_id}",),
        )

    def lock_report_owner(self, cursor, report_id: UUID) -> None:
        report = cursor.execute(
            "SELECT ciudadano_id FROM reportes WHERE id = %s", (report_id,),
        ).fetchone()
        if report is None:
            raise ReportNotFound
        self._lock_owner(cursor, report["ciudadano_id"])

    def reconcile_report(self, cursor, report_id: UUID) -> None:
        """Reconcile the pairs affected by a classification while holding the owner lock."""
        cursor.execute(
            """
            UPDATE detecciones_duplicado d
            SET vigente = FALSE
            WHERE d.estado_revision = 'pendiente' AND d.vigente
              AND (d.reporte_id = %s OR d.reporte_original_id = %s)
              AND NOT EXISTS (
                  SELECT 1 FROM coincidencias_duplicados_rn01 c
                  WHERE c.reporte_id = d.reporte_id
                    AND c.reporte_original_id = d.reporte_original_id
              )
            """,
            (report_id, report_id),
        )
        cursor.execute(
            """
            INSERT INTO detecciones_duplicado AS d (
                id, reporte_id, reporte_original_id, regla_id, diferencia_segundos, regla_aplicada
            )
            SELECT gen_random_uuid(), c.reporte_id, c.reporte_original_id,
                   c.regla_id, c.diferencia_segundos, c.regla_aplicada
            FROM (
                SELECT * FROM coincidencias_duplicados_rn01 WHERE reporte_id = %s
                UNION ALL
                SELECT * FROM coincidencias_duplicados_rn01 WHERE reporte_original_id = %s
            ) c
            ON CONFLICT (reporte_id, reporte_original_id) DO UPDATE
            SET vigente = TRUE, regla_id = EXCLUDED.regla_id,
                diferencia_segundos = EXCLUDED.diferencia_segundos,
                regla_aplicada = EXCLUDED.regla_aplicada
            WHERE d.estado_revision = 'pendiente' AND (
                NOT d.vigente OR (d.regla_id, d.diferencia_segundos, d.regla_aplicada)
                IS DISTINCT FROM (
                    EXCLUDED.regla_id, EXCLUDED.diferencia_segundos, EXCLUDED.regla_aplicada
                )
            )
            """,
            (report_id, report_id),
        )

    def _public_summary(self, row: dict) -> dict:
        revision = None
        if row["revisado_por_id"] is not None:
            revision = {
                "funcionario_id": row["revisado_por_id"],
                "funcionario_nombre": row["nombre_revisor"],
                "fecha": row["revisado_en"],
                "justificacion": row["observacion_revision"],
            }
        return {
            "id": row["id"],
            "estado_revision": row["estado_revision"],
            "vigente": row["vigente"],
            "detectado_en": row["detectado_en"],
            "diferencia_segundos": row["diferencia_segundos"],
            "reporte": {"id": row["reporte_id"], "codigo": row["codigo_reporte"]},
            "reporte_original": {"id": row["reporte_original_id"], "codigo": row["codigo_original"]},
            "revision": revision,
        }

    def list_candidates(self, cursor, estado: str, limite: int, desplazamiento: int) -> dict:
        rows = cursor.execute(
            self._SELECT + """
            WHERE d.estado_revision = %s AND (d.estado_revision <> 'pendiente' OR d.vigente)
            ORDER BY d.detectado_en DESC, d.id DESC
            LIMIT %s OFFSET %s
            """,
            (estado, limite + 1, desplazamiento),
        ).fetchall()
        return {
            "items": [self._public_summary(row) for row in rows[:limite]],
            "hay_mas": len(rows) > limite,
        }

    def get_detail(self, cursor, candidate_id: UUID) -> dict:
        row = cursor.execute(
            self._SELECT + " WHERE d.id = %s", (candidate_id,),
        ).fetchone()
        if row is None:
            raise DuplicateNotFound

        report_ids = [row["reporte_id"], row["reporte_original_id"]]
        reports = {
            report["id"]: {**report, "evidencias": []}
            for report in cursor.execute(
                """
                SELECT r.id, r.codigo, r.ubicacion_texto, r.latitud, r.longitud,
                       c.nombre AS categoria_nombre, z.nombre AS zona_nombre,
                       r.descripcion, r.creado_en
                FROM reportes r
                LEFT JOIN categorias c ON c.id = r.categoria_id
                LEFT JOIN zonas z ON z.id = r.zona_id
                WHERE r.id = ANY(%s)
                """,
                (report_ids,),
            )
        }
        for evidence in cursor.execute(
            """
            SELECT id, reporte_id, nombre_archivo, mime_type
            FROM evidencias
            WHERE reporte_id = ANY(%s) AND mime_type LIKE 'image/%%'
            ORDER BY creado_en ASC, id ASC
            """,
            (report_ids,),
        ):
            reports[evidence["reporte_id"]]["evidencias"].append(evidence)

        return {
            **self._public_summary(row),
            "reporte": reports[row["reporte_id"]],
            "reporte_original": reports[row["reporte_original_id"]],
        }

    def lock_candidate(self, cursor, candidate_id: UUID) -> dict:
        owner = cursor.execute(
            """
            SELECT r.ciudadano_id FROM detecciones_duplicado d
            JOIN reportes r ON r.id = d.reporte_id
            WHERE d.id = %s
            """,
            (candidate_id,),
        ).fetchone()
        if owner is None:
            raise DuplicateNotFound
        self._lock_owner(cursor, owner["ciudadano_id"])
        candidate = cursor.execute(
            """
            SELECT d.reporte_id, d.reporte_original_id, d.estado_revision, d.vigente,
                   d.revisado_por_id, d.observacion_revision,
                   EXISTS (
                       SELECT 1 FROM coincidencias_duplicados_rn01 c
                       WHERE c.reporte_id = d.reporte_id
                         AND c.reporte_original_id = d.reporte_original_id
                   ) AS coincide
            FROM detecciones_duplicado d
            WHERE d.id = %s
            FOR UPDATE OF d
            """,
            (candidate_id,),
        ).fetchone()
        if candidate is None:
            raise DuplicateNotFound
        return candidate

    def record_review(
        self, cursor, candidate_id: UUID, reviewer: UUID, decision: str, justification: str,
    ) -> None:
        cursor.execute(
            """
            UPDATE detecciones_duplicado
            SET estado_revision = %s, revisado_por_id = %s, revisado_en = clock_timestamp(),
                observacion_revision = %s
            WHERE id = %s
            """,
            (decision, reviewer, justification, candidate_id),
        )
