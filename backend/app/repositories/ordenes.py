"""Persistence for work orders, compatibility validation, activities, and order history."""

from __future__ import annotations

import json
from datetime import datetime
from uuid import UUID

from app.repositories.reportes import ReportNotFound


class OrderNotFound(Exception):
    """The requested work order does not exist."""


class OrderRuleError(Exception):
    """Business or compatibility validation error on work order."""


class OrderConflict(Exception):
    """The work order state does not allow the requested operation."""


class OrderForbidden(Exception):
    """The authenticated squad member is not assigned to this work order."""


class OrdenesRepository:
    _SUMMARY_SELECT = """
        SELECT o.id, o.codigo, o.reporte_id,
               r.codigo AS reporte_codigo,
               r.ubicacion_texto AS reporte_ubicacion,
               o.prioridad_id,
               p.nombre AS prioridad_nombre,
               p.nivel AS prioridad_nivel,
               o.area_responsable_id,
               ar.nombre AS area_responsable_nombre,
               o.cuadrilla_id,
               c.nombre AS cuadrilla_nombre,
               o.responsable_id,
               resp.nombre AS responsable_nombre,
               o.estado_codigo,
               o.fecha_objetivo,
               o.recursos_requeridos,
               o.creada_en,
               o.actualizada_en
        FROM ordenes_trabajo o
        JOIN reportes r ON r.id = o.reporte_id
        JOIN prioridades p ON p.id = o.prioridad_id
        LEFT JOIN areas_responsables ar ON ar.id = o.area_responsable_id
        LEFT JOIN cuadrillas c ON c.id = o.cuadrilla_id
        LEFT JOIN ciudadanos resp ON resp.id = o.responsable_id
    """

    def list_catalogs(self, cursor) -> dict:
        areas = cursor.execute(
            "SELECT id, nombre, descripcion FROM areas_responsables WHERE activo = TRUE ORDER BY nombre ASC"
        ).fetchall()
        capacidades = cursor.execute(
            "SELECT id, nombre, especialidad FROM capacidades WHERE activo = TRUE ORDER BY nombre ASC"
        ).fetchall()
        cuadrillas = cursor.execute(
            """
            SELECT c.id, c.nombre, c.activo, c.area_responsable_id, ar.nombre AS area_responsable_nombre,
                   c.zona_id, z.nombre AS zona_nombre,
                   COALESCE(
                       (SELECT json_agg(json_build_object('id', cap.id, 'nombre', cap.nombre) ORDER BY cap.nombre)
                        FROM cuadrilla_capacidades cc
                        JOIN capacidades cap ON cap.id = cc.capacidad_id
                        WHERE cc.cuadrilla_id = c.id AND cap.activo = TRUE),
                       '[]'::json
                   ) AS capacidades,
                   (SELECT count(*)::int FROM cuadrilla_miembros cm WHERE cm.cuadrilla_id = c.id) AS miembros_count
            FROM cuadrillas c
            JOIN areas_responsables ar ON ar.id = c.area_responsable_id
            JOIN zonas z ON z.id = c.zona_id
            WHERE c.activo = TRUE
            ORDER BY c.nombre ASC
            """
        ).fetchall()
        return {
            "areas_responsables": list(areas),
            "capacidades": list(capacidades),
            "cuadrillas": list(cuadrillas),
        }

    def get_report_for_order(self, cursor, reporte_id: UUID) -> dict:
        row = cursor.execute(
            """
            SELECT r.id, r.codigo, r.prioridad_id, r.categoria_id, r.zona_id,
                   r.ubicacion_texto, r.descripcion, r.estado_codigo
            FROM reportes r
            WHERE r.id = %s
            FOR UPDATE OF r
            """,
            (reporte_id,),
        ).fetchone()
        if not row:
            raise ReportNotFound
        return row

    def validate_area(self, cursor, area_id: UUID) -> dict:
        row = cursor.execute(
            "SELECT id, nombre, activo FROM areas_responsables WHERE id = %s",
            (area_id,),
        ).fetchone()
        if not row:
            raise OrderRuleError("El área responsable seleccionada no existe.")
        if not row["activo"]:
            raise OrderRuleError("El área responsable seleccionada está inactiva.")
        return row

    def validate_capacities(self, cursor, capacity_ids: list[UUID]) -> list[dict]:
        if not capacity_ids:
            return []
        rows = cursor.execute(
            "SELECT id, nombre, activo FROM capacidades WHERE id = ANY(%s)",
            (capacity_ids,),
        ).fetchall()
        by_id = {r["id"]: r for r in rows}
        result = []
        for cid in capacity_ids:
            cap = by_id.get(cid)
            if not cap:
                raise OrderRuleError("Una o más capacidades requeridas no existen.")
            if not cap["activo"]:
                raise OrderRuleError(f"La capacidad '{cap['nombre']}' está inactiva.")
            result.append(cap)
        return result

    def create_order(
        self,
        cursor,
        *,
        actor_id: UUID,
        reporte_id: UUID,
        prioridad_id: UUID,
        area_responsable_id: UUID | None,
        fecha_objetivo: datetime,
        recursos_requeridos: str,
        capacity_ids: list[UUID],
        actividades: list[dict],
        observacion: str | None,
        reporte_estado: str,
    ) -> UUID:
        seq = cursor.execute("SELECT nextval('seq_ordenes_codigo') AS n").fetchone()["n"]
        codigo = f"ORD-{seq:06d}"
        row = cursor.execute(
            """
            INSERT INTO ordenes_trabajo (
                codigo, reporte_id, prioridad_id, area_responsable_id,
                estado_codigo, creada_por_id, fecha_objetivo, recursos_requeridos
            )
            VALUES (%s, %s, %s, %s, 'creada', %s, %s, %s)
            RETURNING id
            """,
            (codigo, reporte_id, prioridad_id, area_responsable_id, actor_id, fecha_objetivo, recursos_requeridos),
        ).fetchone()
        orden_id = row["id"]

        for cid in capacity_ids:
            cursor.execute(
                "INSERT INTO orden_capacidades (orden_id, capacidad_id) VALUES (%s, %s)",
                (orden_id, cid),
            )

        for act in actividades:
            cursor.execute(
                """
                INSERT INTO actividades_orden (orden_id, titulo, descripcion)
                VALUES (%s, %s, %s)
                """,
                (orden_id, act["titulo"], act["descripcion"]),
            )

        self._add_history(
            cursor,
            orden_id,
            actor_id,
            "creacion",
            None,
            "creada",
            observacion,
            {"codigo": codigo, "reporte_id": str(reporte_id), "prioridad_id": str(prioridad_id)},
        )
        cursor.execute(
            """
            INSERT INTO reporte_historial (
                id, reporte_id, actor_id, operacion, estado_anterior, estado_nuevo, detalle
            )
            VALUES (gen_random_uuid(), %s, %s, 'orden_creada', %s, %s, %s::jsonb)
            """,
            (
                reporte_id,
                actor_id,
                reporte_estado,
                reporte_estado,
                json.dumps({"orden_id": str(orden_id), "orden_codigo": codigo}),
            ),
        )
        return orden_id

    def lock_order(self, cursor, orden_id: UUID) -> dict:
        row = cursor.execute(
            """
            SELECT o.id, o.codigo, o.reporte_id, o.area_responsable_id, o.cuadrilla_id,
                   o.estado_codigo, o.aceptada_por_id, r.zona_id AS reporte_zona_id,
                   r.estado_codigo AS reporte_estado
            FROM ordenes_trabajo o
            JOIN reportes r ON r.id = o.reporte_id
            WHERE o.id = %s
            FOR UPDATE
            """,
            (orden_id,),
        ).fetchone()
        if not row:
            raise OrderNotFound
        return row

    def get_order_required_capacities(self, cursor, orden_id: UUID) -> list[dict]:
        return list(
            cursor.execute(
                """
                SELECT cap.id, cap.nombre
                FROM orden_capacidades oc
                JOIN capacidades cap ON cap.id = oc.capacidad_id
                WHERE oc.orden_id = %s
                ORDER BY cap.nombre ASC
                """,
                (orden_id,),
            ).fetchall()
        )

    def evaluate_squads(
        self,
        cursor,
        *,
        area_responsable_id: UUID | None,
        required_caps: list[dict],
        reporte_zona_id: UUID | None,
    ) -> list[dict]:
        squads = cursor.execute(
            """
            SELECT c.id, c.nombre, c.activo, c.area_responsable_id, ar.nombre AS area_responsable_nombre,
                   c.zona_id, z.nombre AS zona_nombre,
                   COALESCE(
                       (SELECT json_agg(json_build_object('id', cap.id, 'nombre', cap.nombre) ORDER BY cap.nombre)
                        FROM cuadrilla_capacidades cc
                        JOIN capacidades cap ON cap.id = cc.capacidad_id
                        WHERE cc.cuadrilla_id = c.id),
                       '[]'::json
                   ) AS capacidades,
                   (SELECT count(*)::int FROM cuadrilla_miembros cm WHERE cm.cuadrilla_id = c.id) AS miembros_count
            FROM cuadrillas c
            JOIN areas_responsables ar ON ar.id = c.area_responsable_id
            JOIN zonas z ON z.id = c.zona_id
            ORDER BY c.activo DESC, c.nombre ASC
            """
        ).fetchall()

        req_cap_ids = {str(c["id"]): c["nombre"] for c in required_caps}
        evaluated = []
        for sq in squads:
            reasons: list[str] = []
            if not sq["activo"]:
                reasons.append("La cuadrilla está inactiva.")
            if area_responsable_id is None:
                reasons.append("La orden aún no define un área responsable.")
            elif sq["area_responsable_id"] != area_responsable_id:
                reasons.append(f"Área responsable incompatible ({sq['area_responsable_nombre']}).")
            sq_cap_ids = {str(c["id"]) for c in sq["capacidades"]}
            missing = [name for cid, name in req_cap_ids.items() if cid not in sq_cap_ids]
            if missing:
                reasons.append(f"Faltan capacidades requeridas: {', '.join(missing)}.")
            evaluated.append(
                {
                    **sq,
                    "compatible": len(reasons) == 0,
                    "motivos_incompatibilidad": reasons,
                    "zona_coincide": (sq["zona_id"] == reporte_zona_id) if reporte_zona_id else None,
                }
            )
        return evaluated

    def assign_squad(
        self,
        cursor,
        *,
        orden: dict,
        cuadrilla_id: UUID,
        area_responsable_id: UUID | None,
        actor_id: UUID,
        observacion: str | None,
    ) -> None:
        if orden["estado_codigo"] in {"finalizada", "cancelada"}:
            raise OrderConflict("No se puede asignar una orden en estado final.")

        effective_area = area_responsable_id or orden["area_responsable_id"]
        if effective_area is None:
            raise OrderRuleError("Debes definir el área responsable de la orden antes de asignar una cuadrilla.")

        squad = cursor.execute(
            """
            SELECT c.id, c.nombre, c.activo, c.area_responsable_id, ar.nombre AS area_responsable_nombre
            FROM cuadrillas c
            JOIN areas_responsables ar ON ar.id = c.area_responsable_id
            WHERE c.id = %s
            """,
            (cuadrilla_id,),
        ).fetchone()
        if not squad:
            raise OrderRuleError("La cuadrilla seleccionada no existe.")
        if not squad["activo"]:
            raise OrderRuleError("No se puede asignar una orden a una cuadrilla inactiva.")
        if squad["area_responsable_id"] != effective_area:
            raise OrderRuleError(
                f"El área responsable de la cuadrilla ({squad['area_responsable_nombre']}) no corresponde con la atención requerida."
            )

        req_caps = self.get_order_required_capacities(cursor, orden["id"])
        if req_caps:
            sq_caps = {
                r["capacidad_id"]
                for r in cursor.execute(
                    "SELECT capacidad_id FROM cuadrilla_capacidades WHERE cuadrilla_id = %s",
                    (cuadrilla_id,),
                ).fetchall()
            }
            missing = [c["nombre"] for c in req_caps if c["id"] not in sq_caps]
            if missing:
                raise OrderRuleError(
                    f"La cuadrilla no cuenta con las capacidades requeridas: {', '.join(missing)}."
                )

        leader = cursor.execute(
            """
            SELECT usuario_id FROM cuadrilla_miembros
            WHERE cuadrilla_id = %s AND es_lider = TRUE
            ORDER BY asignado_en ASC LIMIT 1
            """,
            (cuadrilla_id,),
        ).fetchone()
        responsable_id = leader["usuario_id"] if leader else None

        prev_state = orden["estado_codigo"]
        next_state = "asignada" if prev_state == "creada" else prev_state
        operacion = "asignacion" if orden["cuadrilla_id"] is None else "reasignacion"

        cursor.execute(
            """
            UPDATE ordenes_trabajo
            SET area_responsable_id = %s,
                cuadrilla_id = %s,
                responsable_id = %s,
                estado_codigo = %s,
                actualizada_en = clock_timestamp()
            WHERE id = %s
            """,
            (effective_area, cuadrilla_id, responsable_id, next_state, orden["id"]),
        )

        self._add_history(
            cursor,
            orden["id"],
            actor_id,
            operacion,
            prev_state,
            next_state,
            observacion,
            {
                "cuadrilla_id": str(cuadrilla_id),
                "cuadrilla_nombre": squad["nombre"],
                "area_responsable_id": str(effective_area),
            },
        )
        cursor.execute(
            """
            INSERT INTO reporte_historial (
                id, reporte_id, actor_id, operacion, estado_anterior, estado_nuevo, detalle
            )
            VALUES (gen_random_uuid(), %s, %s, 'orden_asignada', %s, %s, %s::jsonb)
            """,
            (
                orden["reporte_id"],
                actor_id,
                orden["reporte_estado"],
                orden["reporte_estado"],
                json.dumps({
                    "orden_id": str(orden["id"]),
                    "orden_codigo": orden["codigo"],
                    "cuadrilla_nombre": squad["nombre"],
                }),
            ),
        )

    def list_orders(self, cursor, reporte_id: UUID | None = None, estado: str | None = None) -> list[dict]:
        clauses = []
        params: list = []
        if reporte_id is not None:
            clauses.append("o.reporte_id = %s")
            params.append(reporte_id)
        if estado is not None:
            clauses.append("o.estado_codigo = %s")
            params.append(estado)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        return list(
            cursor.execute(
                f"{self._SUMMARY_SELECT} {where} ORDER BY o.creada_en DESC, o.id DESC LIMIT 100",
                params,
            ).fetchall()
        )

    def list_orders_for_squad_member(self, cursor, usuario_id: UUID) -> list[dict]:
        return list(
            cursor.execute(
                f"""
                {self._SUMMARY_SELECT}
                JOIN cuadrilla_miembros cm ON cm.cuadrilla_id = o.cuadrilla_id
                WHERE cm.usuario_id = %s AND o.cuadrilla_id IS NOT NULL
                ORDER BY o.fecha_objetivo ASC, o.creada_en DESC
                LIMIT 100
                """,
                (usuario_id,),
            ).fetchall()
        )

    def get_order_detail(self, cursor, orden_id: UUID) -> dict:
        row = cursor.execute(
            f"""
            SELECT o.*, r.descripcion AS reporte_descripcion,
                   rep.aceptada_en,
                   ac.nombre AS aceptada_por_nombre,
                   cat.nombre AS reporte_categoria_nombre,
                   z.nombre AS reporte_zona_nombre
            FROM ({self._SUMMARY_SELECT}) o
            JOIN ordenes_trabajo rep ON rep.id = o.id
            LEFT JOIN ciudadanos ac ON ac.id = rep.aceptada_por_id
            JOIN reportes r ON r.id = o.reporte_id
            LEFT JOIN categorias cat ON cat.id = r.categoria_id
            LEFT JOIN zonas z ON z.id = r.zona_id
            WHERE o.id = %s
            """,
            (orden_id,),
        ).fetchone()
        if not row:
            raise OrderNotFound
        capacidades = self.get_order_required_capacities(cursor, orden_id)
        actividades = list(
            cursor.execute(
                """
                SELECT id, orden_id, estado_codigo, titulo, descripcion, inicio_en, cierre_en, observacion, creada_en
                FROM actividades_orden
                WHERE orden_id = %s
                ORDER BY creada_en ASC, id ASC
                """,
                (orden_id,),
            ).fetchall()
        )
        act_ids = [a["id"] for a in actividades]
        pauses_by_act: dict[UUID, list[dict]] = {aid: [] for aid in act_ids}
        evids_by_act: dict[UUID, list[dict]] = {aid: [] for aid in act_ids}
        if act_ids:
            for p in cursor.execute(
                """
                SELECT p.id, p.actividad_id, p.pausa_en, p.reanudacion_en, p.motivo,
                       u1.nombre AS pausada_por_nombre, u2.nombre AS reanudada_por_nombre
                FROM pausas_actividad p
                JOIN ciudadanos u1 ON u1.id = p.pausada_por_id
                LEFT JOIN ciudadanos u2 ON u2.id = p.reanudada_por_id
                WHERE p.actividad_id = ANY(%s)
                ORDER BY p.pausa_en ASC, p.id ASC
                """,
                (act_ids,),
            ).fetchall():
                pauses_by_act[p["actividad_id"]].append(p)
            for ev in cursor.execute(
                """
                SELECT id, actividad_id, momento, nombre_archivo, mime_type, tamano_bytes, creado_en
                FROM evidencias
                WHERE actividad_id = ANY(%s)
                ORDER BY creado_en ASC, id ASC
                """,
                (act_ids,),
            ).fetchall():
                evids_by_act[ev["actividad_id"]].append(ev)

        enriched_acts = [
            {**a, "pausas": pauses_by_act[a["id"]], "evidencias": evids_by_act[a["id"]]}
            for a in actividades
        ]
        historial = list(
            cursor.execute(
                """
                SELECT h.id, h.usuario_id, u.nombre AS usuario_nombre, h.operacion,
                       h.estado_anterior, h.estado_nuevo, h.observacion, h.detalle, h.fecha
                FROM historial_orden h
                JOIN ciudadanos u ON u.id = h.usuario_id
                WHERE h.orden_id = %s
                ORDER BY h.fecha ASC, h.id ASC
                """,
                (orden_id,),
            ).fetchall()
        )
        return {**row, "capacidades": capacidades, "actividades": enriched_acts, "historial": historial}

    def accept_order(self, cursor, orden: dict, actor_id: UUID) -> None:
        state = orden["estado_codigo"]
        if state == "aceptada" and orden["aceptada_por_id"] == actor_id:
            return
        if state != "asignada":
            raise OrderConflict("La orden solo puede aceptarse cuando se encuentra en estado asignada.")
        cursor.execute(
            """
            UPDATE ordenes_trabajo
            SET estado_codigo = 'aceptada',
                aceptada_en = clock_timestamp(),
                aceptada_por_id = %s,
                actualizada_en = clock_timestamp()
            WHERE id = %s
            """,
            (actor_id, orden["id"]),
        )
        self._add_history(
            cursor, orden["id"], actor_id, "aceptacion", "asignada", "aceptada", None,
            {"cuadrilla_id": str(orden["cuadrilla_id"])},
        )

    def lock_activity(self, cursor, orden_id: UUID, actividad_id: UUID) -> dict:
        row = cursor.execute(
            """
            SELECT id, orden_id, estado_codigo, actualizada_por_id, titulo, inicio_en, cierre_en
            FROM actividades_orden
            WHERE id = %s AND orden_id = %s
            FOR UPDATE
            """,
            (actividad_id, orden_id),
        ).fetchone()
        if not row:
            raise OrderNotFound
        return row

    def start_activity(self, cursor, orden: dict, act: dict, actor_id: UUID) -> None:
        if orden["estado_codigo"] not in {"aceptada", "en_proceso", "pausada"}:
            raise OrderConflict("Debes aceptar la orden antes de iniciar sus actividades.")
        if act["estado_codigo"] == "en_proceso" and act["actualizada_por_id"] == actor_id:
            return
        if act["estado_codigo"] != "pendiente":
            raise OrderConflict("Solo se puede iniciar una actividad en estado pendiente.")
        cursor.execute(
            """
            UPDATE actividades_orden
            SET estado_codigo = 'en_proceso',
                inicio_en = clock_timestamp(),
                actualizada_por_id = %s
            WHERE id = %s
            """,
            (actor_id, act["id"]),
        )
        if orden["estado_codigo"] == "aceptada":
            cursor.execute(
                "UPDATE ordenes_trabajo SET estado_codigo = 'en_proceso', actualizada_en = clock_timestamp() WHERE id = %s",
                (orden["id"],),
            )
        self._add_history(
            cursor, orden["id"], actor_id, "actividad_iniciada", "pendiente", "en_proceso", None,
            {"actividad_id": str(act["id"]), "titulo": act["titulo"]},
        )

    def pause_activity(self, cursor, orden: dict, act: dict, actor_id: UUID, motivo: str) -> None:
        if act["estado_codigo"] != "en_proceso":
            raise OrderConflict("Solo se puede pausar una actividad que esté en proceso.")
        cursor.execute(
            """
            INSERT INTO pausas_actividad (actividad_id, motivo, pausada_por_id)
            VALUES (%s, %s, %s)
            """,
            (act["id"], motivo, actor_id),
        )
        cursor.execute(
            "UPDATE actividades_orden SET estado_codigo = 'pausada', actualizada_por_id = %s WHERE id = %s",
            (actor_id, act["id"]),
        )
        other_active = cursor.execute(
            "SELECT 1 FROM actividades_orden WHERE orden_id = %s AND id <> %s AND estado_codigo = 'en_proceso'",
            (orden["id"], act["id"]),
        ).fetchone()
        if not other_active and orden["estado_codigo"] == "en_proceso":
            cursor.execute(
                "UPDATE ordenes_trabajo SET estado_codigo = 'pausada', actualizada_en = clock_timestamp() WHERE id = %s",
                (orden["id"],),
            )
        self._add_history(
            cursor, orden["id"], actor_id, "actividad_pausada", "en_proceso", "pausada", motivo,
            {"actividad_id": str(act["id"]), "titulo": act["titulo"]},
        )

    def resume_activity(self, cursor, orden: dict, act: dict, actor_id: UUID) -> None:
        if act["estado_codigo"] != "pausada":
            raise OrderConflict("Solo se puede reanudar una actividad que esté pausada.")
        updated = cursor.execute(
            """
            UPDATE pausas_actividad
            SET reanudacion_en = clock_timestamp(),
                reanudada_por_id = %s
            WHERE actividad_id = %s AND reanudacion_en IS NULL
            RETURNING id
            """,
            (actor_id, act["id"]),
        ).fetchone()
        if not updated:
            raise OrderConflict("No existe una pausa abierta para reanudar.")
        cursor.execute(
            "UPDATE actividades_orden SET estado_codigo = 'en_proceso', actualizada_por_id = %s WHERE id = %s",
            (actor_id, act["id"]),
        )
        if orden["estado_codigo"] in {"pausada", "aceptada"}:
            cursor.execute(
                "UPDATE ordenes_trabajo SET estado_codigo = 'en_proceso', actualizada_en = clock_timestamp() WHERE id = %s",
                (orden["id"],),
            )
        self._add_history(
            cursor, orden["id"], actor_id, "actividad_reanudada", "pausada", "en_proceso", None,
            {"actividad_id": str(act["id"]), "titulo": act["titulo"]},
        )

    def finish_activity(self, cursor, orden: dict, act: dict, actor_id: UUID, observacion: str | None) -> None:
        if act["estado_codigo"] == "finalizada" and act["actualizada_por_id"] == actor_id:
            return
        if act["estado_codigo"] != "en_proceso":
            raise OrderConflict("Solo se puede finalizar una actividad que esté en proceso.")
        cursor.execute(
            """
            UPDATE actividades_orden
            SET estado_codigo = 'finalizada',
                cierre_en = clock_timestamp(),
                observacion = %s,
                actualizada_por_id = %s
            WHERE id = %s
            """,
            (observacion, actor_id, act["id"]),
        )
        self._add_history(
            cursor, orden["id"], actor_id, "actividad_finalizada", "en_proceso", "finalizada", observacion,
            {"actividad_id": str(act["id"]), "titulo": act["titulo"]},
        )
        pending_other = cursor.execute(
            "SELECT 1 FROM actividades_orden WHERE orden_id = %s AND estado_codigo <> 'finalizada'",
            (orden["id"],),
        ).fetchone()
        if not pending_other and orden["estado_codigo"] != "finalizada":
            prev_ord_state = orden["estado_codigo"]
            cursor.execute(
                "UPDATE ordenes_trabajo SET estado_codigo = 'finalizada', actualizada_en = clock_timestamp() WHERE id = %s",
                (orden["id"],),
            )
            self._add_history(
                cursor, orden["id"], actor_id, "cambio_estado", prev_ord_state, "finalizada",
                "Todas las actividades de la orden fueron finalizadas.",
                {"reporte_conservado": True},
            )

    def find_activity_evidence_by_idempotency(
        self, cursor, actividad_id: UUID, actor_id: UUID, idempotency_key: UUID
    ) -> dict | None:
        return cursor.execute(
            """
            SELECT id, actividad_id, momento, nombre_archivo, mime_type, tamano_bytes,
                   creado_en, idempotencia_hash
            FROM evidencias
            WHERE actividad_id = %s
              AND subido_por = %s
              AND idempotencia_clave = %s
            """,
            (actividad_id, actor_id, idempotency_key),
        ).fetchone()

    def add_activity_evidence(
        self,
        cursor,
        orden_id: UUID,
        actividad_id: UUID,
        actor_id: UUID,
        momento: str,
        evidence_data: dict,
        titulo: str,
    ) -> dict:
        row = cursor.execute(
            """
            INSERT INTO evidencias (
                id, reporte_id, actividad_id, momento, tipo_evidencia_id, subido_por,
                bucket, object_path, nombre_archivo, mime_type, tamano_bytes,
                idempotencia_clave, idempotencia_hash
            )
            VALUES (gen_random_uuid(), NULL, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id, actividad_id, momento, nombre_archivo, mime_type, tamano_bytes, creado_en
            """,
            (
                actividad_id,
                momento,
                evidence_data["tipo_evidencia_id"],
                actor_id,
                evidence_data["bucket"],
                evidence_data["object_path"],
                evidence_data["nombre_archivo"],
                evidence_data["mime_type"],
                evidence_data["tamano_bytes"],
                evidence_data.get("idempotencia_clave"),
                evidence_data.get("idempotencia_hash"),
            ),
        ).fetchone()
        self._add_history(
            cursor, orden_id, actor_id, "evidencia_campo", None, None, None,
            {
                "actividad_id": str(actividad_id),
                "titulo": titulo,
                "momento": momento,
                "evidencia_id": str(row["id"]),
                "nombre_archivo": row["nombre_archivo"],
            },
        )
        return row

    def get_activity_evidence(self, cursor, orden_id: UUID, evidencia_id: UUID) -> dict:
        row = cursor.execute(
            """
            SELECT e.id, e.bucket, e.object_path, e.mime_type, e.nombre_archivo
            FROM evidencias e
            JOIN actividades_orden a ON a.id = e.actividad_id
            WHERE e.id = %s AND a.orden_id = %s
            """,
            (evidencia_id, orden_id),
        ).fetchone()
        if not row:
            raise OrderNotFound
        return row

    def is_squad_member(self, cursor, cuadrilla_id: UUID | None, usuario_id: UUID) -> bool:
        if cuadrilla_id is None:
            return False
        row = cursor.execute(
            "SELECT 1 FROM cuadrilla_miembros WHERE cuadrilla_id = %s AND usuario_id = %s",
            (cuadrilla_id, usuario_id),
        ).fetchone()
        return row is not None

    def _add_history(
        self,
        cursor,
        orden_id: UUID,
        usuario_id: UUID,
        operacion: str,
        estado_anterior: str | None,
        estado_nuevo: str | None,
        observacion: str | None,
        detalle: dict,
    ) -> None:
        cursor.execute(
            """
            INSERT INTO historial_orden (
                orden_id, usuario_id, operacion, estado_anterior, estado_nuevo, observacion, detalle
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb)
            """,
            (orden_id, usuario_id, operacion, estado_anterior, estado_nuevo, observacion, json.dumps(detalle)),
        )
