"""PostgreSQL repository for citizen reports, evidences, comments, and history."""

import json
from datetime import datetime, timezone
from uuid import UUID, uuid4


class ReportNotFound(Exception):
    """Report or referenced evidence does not exist."""


class ReportForbidden(Exception):
    """Actor cannot access or modify this report."""


class ReportRuleError(Exception):
    """Domain validation failed (e.g. inactive category or invalid evidence)."""


class ReportesRepository:
    def add_history(
        self, cursor, report_id: UUID, actor_id: UUID, operation: str,
        prev_state: str | None, new_state: str | None, detail: dict | None = None,
    ):
        cursor.execute(
            """INSERT INTO reporte_historial
               (id, reporte_id, actor_id, operacion, estado_anterior, estado_nuevo, detalle)
               VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb)""",
            (uuid4(), report_id, actor_id, operation, prev_state, new_state, json.dumps(detail or {})),
        )

    def lock_report(self, cursor, reporte_id: UUID, *, write: bool) -> dict:
        lock = "FOR UPDATE" if write else "FOR SHARE"
        report = cursor.execute(
            "SELECT ciudadano_id, codigo, estado_codigo FROM reportes WHERE id = %s " + lock,
            (reporte_id,),
        ).fetchone()
        if report is None:
            raise ReportNotFound
        return report

    def add_duplicate_history(
        self, cursor, report_id: UUID, original_id: UUID, actor_id: UUID, candidate_id: UUID,
        decision: str, justification: str,
    ) -> None:
        operation = f"duplicidad_{decision}"
        for current_id, related_id in ((report_id, original_id), (original_id, report_id)):
            self.add_history(
                cursor, current_id, actor_id, operation, None, None,
                {
                    "deteccion_id": str(candidate_id),
                    "reporte_relacionado_id": str(related_id),
                    "justificacion": justification,
                },
            )

    def active_evidence_policy(self, cursor) -> tuple[UUID | None, set[str], int]:
        rows = cursor.execute(
            """SELECT id, mime_permitidos, tamano_max_mb
               FROM tipos_evidencia
               WHERE activo = TRUE
               ORDER BY creado_en ASC""",
        ).fetchall()
        if not rows:
            return None, {"image/jpeg", "image/png"}, 10 * 1024 * 1024
        allowed_mimes: set[str] = set()
        max_mb = 0
        for row in rows:
            for m in str(row["mime_permitidos"]).split(","):
                if m.strip():
                    allowed_mimes.add(m.strip().lower())
            max_mb = max(max_mb, int(row["tamano_max_mb"]))
        return rows[0]["id"], allowed_mimes, max_mb * 1024 * 1024

    def create_report(
        self, cursor, actor_id: UUID, report_id: UUID, ubicacion_texto: str,
        latitud: float | None, longitud: float | None, descripcion: str,
        evidence: dict | None = None,
    ) -> dict:
        seq = cursor.execute("SELECT nextval('seq_reportes_codigo') AS n").fetchone()["n"]
        year = datetime.now(timezone.utc).year
        codigo = f"REP-{year}-{seq:06d}"

        cursor.execute(
            """INSERT INTO reportes (id, codigo, ciudadano_id, ubicacion_texto, latitud, longitud, descripcion)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (report_id, codigo, actor_id, ubicacion_texto, latitud, longitud, descripcion),
        )
        self.add_history(
            cursor, report_id, actor_id, "registro", None, "recibido",
            {"con_fotografia": bool(evidence), "ubicacion": ubicacion_texto},
        )
        if evidence:
            ev_id = uuid4()
            cursor.execute(
                """INSERT INTO evidencias
                   (id, reporte_id, tipo_evidencia_id, subido_por, bucket, object_path, nombre_archivo, mime_type, tamano_bytes)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (
                    ev_id, report_id, evidence["tipo_evidencia_id"], actor_id,
                    evidence["bucket"], evidence["object_path"], evidence["nombre_archivo"],
                    evidence["mime_type"], evidence["tamano_bytes"],
                ),
            )
            self.add_history(
                cursor, report_id, actor_id, "evidencia", "recibido", "recibido",
                {"evidencia_id": str(ev_id), "nombre": evidence["nombre_archivo"]},
            )
        return self.get_detail(cursor, report_id)

    def _base_select(self) -> str:
        return """
            SELECT r.id, r.codigo, r.ciudadano_id, u.nombre AS ciudadano_nombre,
                   r.ubicacion_texto, r.latitud, r.longitud, r.descripcion,
                   r.categoria_id, c.nombre AS categoria_nombre,
                   r.prioridad_id, p.nombre AS prioridad_nombre,
                   r.zona_id, z.nombre AS zona_nombre,
                   r.estado_codigo, (r.categoria_id IS NULL) AS clasificacion_pendiente,
                   r.clasificado_en, r.creado_en, r.actualizado_en,
                   (SELECT count(*) FROM evidencias e WHERE e.reporte_id = r.id) AS total_evidencias
            FROM reportes r
            JOIN ciudadanos u ON u.id = r.ciudadano_id
            LEFT JOIN categorias c ON c.id = r.categoria_id
            LEFT JOIN prioridades p ON p.id = r.prioridad_id
            LEFT JOIN zonas z ON z.id = r.zona_id
        """

    def list_mine(self, cursor, citizen_id: UUID) -> list[dict]:
        return cursor.execute(
            self._base_select() + " WHERE r.ciudadano_id = %s ORDER BY r.creado_en DESC, r.id DESC",
            (citizen_id,),
        ).fetchall()

    def list_all(self, cursor, estado: str | None = None, only_pending: bool = False) -> list[dict]:
        clauses = []
        params: list = []
        if estado:
            clauses.append("r.estado_codigo = %s")
            params.append(estado)
        if only_pending:
            clauses.append("r.categoria_id IS NULL")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        return cursor.execute(
            self._base_select() + f" {where} ORDER BY r.creado_en DESC, r.id DESC",
            tuple(params),
        ).fetchall()

    def get_summary(self, cursor, report_id: UUID) -> dict:
        row = cursor.execute(self._base_select() + " WHERE r.id = %s", (report_id,)).fetchone()
        if not row:
            raise ReportNotFound
        return row

    def get_detail(self, cursor, report_id: UUID) -> dict:
        report = self.get_summary(cursor, report_id)
        report["evidencias"] = cursor.execute(
            """SELECT id, nombre_archivo, mime_type, tamano_bytes, creado_en
               FROM evidencias
               WHERE reporte_id = %s
               ORDER BY creado_en ASC""",
            (report_id,),
        ).fetchall()
        report["comentarios"] = cursor.execute(
            """SELECT c.id, c.autor_id, u.nombre AS autor_nombre, u.rol AS autor_rol,
                      c.contenido, c.creado_en
               FROM reporte_comentarios c
               JOIN ciudadanos u ON u.id = c.autor_id
               WHERE c.reporte_id = %s
               ORDER BY c.creado_en ASC""",
            (report_id,),
        ).fetchall()
        report["historial"] = cursor.execute(
            """SELECT h.id, h.actor_id, u.nombre AS actor_nombre, u.rol AS actor_rol,
                      h.operacion, h.estado_anterior, h.estado_nuevo, h.detalle, h.fecha
               FROM reporte_historial h
               JOIN ciudadanos u ON u.id = h.actor_id
               WHERE h.reporte_id = %s
               ORDER BY h.fecha ASC""",
            (report_id,),
        ).fetchall()
        return report

    def add_comment(self, cursor, report_id: UUID, actor_id: UUID, content: str) -> dict:
        current = self.get_summary(cursor, report_id)
        cid = uuid4()
        row = cursor.execute(
            """INSERT INTO reporte_comentarios (id, reporte_id, autor_id, contenido)
               VALUES (%s, %s, %s, %s)
               RETURNING id, autor_id, contenido, creado_en""",
            (cid, report_id, actor_id, content),
        ).fetchone()
        actor = cursor.execute("SELECT nombre, rol FROM ciudadanos WHERE id = %s", (actor_id,)).fetchone()
        row["autor_nombre"] = actor["nombre"]
        row["autor_rol"] = actor["rol"]
        self.add_history(
            cursor, report_id, actor_id, "comentario",
            current["estado_codigo"], current["estado_codigo"], {"comentario_id": str(cid)},
        )
        return row

    def list_catalogs_for_staff(self, cursor) -> dict:
        return {
            "categorias": cursor.execute("SELECT id, nombre FROM categorias WHERE activo = TRUE ORDER BY nombre ASC").fetchall(),
            "prioridades": cursor.execute("SELECT id, nombre, nivel FROM prioridades WHERE activo = TRUE ORDER BY nivel ASC").fetchall(),
            "zonas": cursor.execute("SELECT id, nombre FROM zonas WHERE activo = TRUE ORDER BY nombre ASC").fetchall(),
            "estados": cursor.execute(
                "SELECT id, codigo, nombre FROM estados_sistema WHERE entidad = 'reporte' AND activo = TRUE ORDER BY es_inicial DESC, nombre ASC"
            ).fetchall(),
        }

    def classify(
        self, cursor, report_id: UUID, actor_id: UUID, categoria_id: UUID,
        prioridad_id: UUID | None, zona_id: UUID | None, estado_codigo: str | None, nota: str | None,
    ) -> dict:
        current = cursor.execute(
            "SELECT id, estado_codigo, prioridad_id, zona_id FROM reportes WHERE id = %s FOR UPDATE",
            (report_id,),
        ).fetchone()
        if not current:
            raise ReportNotFound

        previous_state = current["estado_codigo"]
        next_state = estado_codigo or ("clasificado" if previous_state == "recibido" else previous_state)
        if next_state != previous_state and {"resuelto", "cerrado"}.intersection((previous_state, next_state)):
            raise ReportRuleError("La clasificación no permite resolver, cerrar ni reabrir un reporte.")

        cat = cursor.execute("SELECT id, nombre, activo FROM categorias WHERE id = %s", (categoria_id,)).fetchone()
        if not cat:
            raise ReportNotFound
        if not cat["activo"]:
            raise ReportRuleError("La categoría seleccionada está inactiva.")

        prio_id = prioridad_id if prioridad_id is not None else current["prioridad_id"]
        if prio_id is not None:
            prio = cursor.execute("SELECT id, activo FROM prioridades WHERE id = %s", (prio_id,)).fetchone()
            if not prio:
                raise ReportNotFound
            if not prio["activo"]:
                raise ReportRuleError("La prioridad seleccionada está inactiva.")

        z_id = zona_id if zona_id is not None else current["zona_id"]
        if z_id is not None:
            zona = cursor.execute("SELECT id, activo FROM zonas WHERE id = %s", (z_id,)).fetchone()
            if not zona:
                raise ReportNotFound
            if not zona["activo"]:
                raise ReportRuleError("La zona seleccionada está inactiva.")

        cursor.execute(
            """UPDATE reportes
               SET categoria_id = %s, prioridad_id = %s, zona_id = %s, estado_codigo = %s,
                   clasificado_por = %s, clasificado_en = clock_timestamp(), actualizado_en = clock_timestamp()
               WHERE id = %s""",
            (categoria_id, prio_id, z_id, next_state, actor_id, report_id),
        )
        self.add_history(
            cursor, report_id, actor_id, "clasificacion",
            previous_state, next_state,
            {"categoria": cat["nombre"], **({"nota": nota} if nota else {})},
        )
        return self.get_detail(cursor, report_id)

    def get_evidence(self, cursor, report_id: UUID, evidence_id: UUID) -> dict:
        row = cursor.execute(
            """SELECT id, reporte_id, bucket, object_path, nombre_archivo, mime_type, tamano_bytes
               FROM evidencias
               WHERE id = %s AND reporte_id = %s""",
            (evidence_id, report_id),
        ).fetchone()
        if not row:
            raise ReportNotFound
        return row
