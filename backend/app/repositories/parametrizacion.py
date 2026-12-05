"""PostgreSQL repository for parametrization catalogs, operational squads, and audit."""

import json
from dataclasses import dataclass
from uuid import UUID, uuid4

import psycopg


class ParamConflict(Exception):
    """Unique constraint violation on parametrization catalog."""


class ParamNotFound(Exception):
    """Target record or referenced catalog entry does not exist."""


class ParamRuleError(Exception):
    """Domain or referential rule violated (e.g. invalid member role/state)."""


@dataclass(frozen=True)
class SimpleCatalogSpec:
    table: str
    audit_entity: str
    fields: tuple[str, ...]
    order_by: str = "nombre ASC, id ASC"


CATALOG_SPECS: dict[str, SimpleCatalogSpec] = {
    "categorias": SimpleCatalogSpec("categorias", "categoria", ("nombre", "descripcion")),
    "prioridades": SimpleCatalogSpec("prioridades", "prioridad", ("nombre", "nivel", "descripcion"), "nivel ASC, id ASC"),
    "zonas": SimpleCatalogSpec("zonas", "zona", ("nombre", "cobertura")),
    "estados": SimpleCatalogSpec(
        "estados_sistema", "estado", ("entidad", "codigo", "nombre", "descripcion", "es_inicial", "es_final"),
        "entidad ASC, es_inicial DESC, es_final ASC, nombre ASC",
    ),
    "tipos-evidencia": SimpleCatalogSpec(
        "tipos_evidencia", "tipo_evidencia", ("nombre", "descripcion", "mime_permitidos", "tamano_max_mb")
    ),
    "areas-responsables": SimpleCatalogSpec("areas_responsables", "area_responsable", ("nombre", "descripcion")),
    "capacidades": SimpleCatalogSpec("capacidades", "capacidad", ("nombre", "especialidad")),
}


class ParametrizacionRepository:
    def _audit(self, cursor, entity: str, record_id: UUID, actor_id: UUID, operation: str, detail: dict | None = None):
        cursor.execute(
            """INSERT INTO auditoria_parametrizacion (id, entidad, registro_id, actor_id, operacion, detalle)
               VALUES (%s, %s, %s, %s, %s, %s::jsonb)""",
            (uuid4(), entity, record_id, actor_id, operation, json.dumps(detail or {})),
        )

    def _exec_write(self, cursor, query: str, params: tuple):
        try:
            cur = cursor.execute(query, params)
            return cur.fetchone() if cur.description else None
        except psycopg.errors.UniqueViolation as error:
            raise ParamConflict from error
        except psycopg.errors.ForeignKeyViolation as error:
            raise ParamRuleError("Referencia inválida o inexistente.") from error
        except psycopg.errors.CheckViolation as error:
            raise ParamRuleError("Los valores no cumplen las restricciones del catálogo.") from error

    # --- Generic simple catalogs ---
    def list_simple(self, cursor, key: str, only_active: bool = False) -> list[dict]:
        spec = CATALOG_SPECS[key]
        cols = ", ".join(["id", *spec.fields, "activo", "creado_en", "actualizado_en"])
        where = "WHERE activo = TRUE" if only_active else ""
        return cursor.execute(f"SELECT {cols} FROM {spec.table} {where} ORDER BY {spec.order_by}").fetchall()

    def create_simple(self, cursor, key: str, actor_id: UUID, data: dict) -> dict:
        spec = CATALOG_SPECS[key]
        record_id = uuid4()
        cols = ["id", *spec.fields]
        placeholders = ", ".join(["%s"] * len(cols))
        returning = ", ".join(["id", *spec.fields, "activo", "creado_en", "actualizado_en"])
        row = self._exec_write(
            cursor,
            f"INSERT INTO {spec.table} ({', '.join(cols)}) VALUES ({placeholders}) RETURNING {returning}",
            tuple([record_id, *(data[f] for f in spec.fields)]),
        )
        self._audit(cursor, spec.audit_entity, record_id, actor_id, "alta", {"nombre": data.get("nombre")})
        return row

    def edit_simple(self, cursor, key: str, actor_id: UUID, record_id: UUID, changes: dict) -> dict:
        spec = CATALOG_SPECS[key]
        cols = ", ".join(["id", *spec.fields, "activo", "creado_en", "actualizado_en"])
        current = cursor.execute(f"SELECT {cols} FROM {spec.table} WHERE id = %s FOR UPDATE", (record_id,)).fetchone()
        if not current:
            raise ParamNotFound
        if spec.table == "estados_sistema":
            es_ini = changes.get("es_inicial", current["es_inicial"])
            es_fin = changes.get("es_final", current["es_final"])
            if es_ini and es_fin:
                raise ParamRuleError("Un estado no puede ser inicial y final al mismo tiempo.")

        editable = [f for f in spec.fields if f in changes]
        if not editable or all(current[f] == changes[f] for f in editable):
            return current

        sets = ", ".join([f"{f} = %s" for f in editable] + ["actualizado_en = clock_timestamp()"])
        row = self._exec_write(
            cursor,
            f"UPDATE {spec.table} SET {sets} WHERE id = %s RETURNING {cols}",
            tuple([*(changes[f] for f in editable), record_id]),
        )
        self._audit(cursor, spec.audit_entity, record_id, actor_id, "edicion", {"campos": editable})
        return row

    def toggle_simple(self, cursor, key: str, actor_id: UUID, record_id: UUID, activo: bool) -> dict:
        spec = CATALOG_SPECS[key]
        cols = ", ".join(["id", *spec.fields, "activo", "creado_en", "actualizado_en"])
        current = cursor.execute(f"SELECT {cols} FROM {spec.table} WHERE id = %s FOR UPDATE", (record_id,)).fetchone()
        if not current:
            raise ParamNotFound
        if current["activo"] == activo:
            return current
        row = cursor.execute(
            f"UPDATE {spec.table} SET activo = %s, actualizado_en = clock_timestamp() WHERE id = %s RETURNING {cols}",
            (activo, record_id),
        ).fetchone()
        self._audit(cursor, spec.audit_entity, record_id, actor_id, "activacion" if activo else "desactivacion")
        return row

    # --- Acuerdos de atención (SLA) ---
    def list_acuerdos(self, cursor, only_active: bool = False) -> list[dict]:
        where = "WHERE a.activo = TRUE" if only_active else ""
        return cursor.execute(
            f"""SELECT a.id, a.nombre, a.categoria_id, c.nombre AS categoria_nombre,
                       a.prioridad_id, p.nombre AS prioridad_nombre,
                       a.tiempo_respuesta_horas, a.tiempo_resolucion_horas,
                       a.activo, a.creado_en, a.actualizado_en
                FROM acuerdos_atencion a
                LEFT JOIN categorias c ON c.id = a.categoria_id
                JOIN prioridades p ON p.id = a.prioridad_id
                {where}
                ORDER BY p.nivel ASC, a.nombre ASC""",
        ).fetchall()

    def _check_acuerdo_refs(self, cursor, categoria_id: UUID | None, prioridad_id: UUID):
        if categoria_id is not None:
            if not cursor.execute("SELECT 1 FROM categorias WHERE id = %s", (categoria_id,)).fetchone():
                raise ParamNotFound
        if not cursor.execute("SELECT 1 FROM prioridades WHERE id = %s", (prioridad_id,)).fetchone():
            raise ParamNotFound

    def create_acuerdo(self, cursor, actor_id: UUID, data: dict) -> dict:
        self._check_acuerdo_refs(cursor, data.get("categoria_id"), data["prioridad_id"])
        record_id = uuid4()
        self._exec_write(
            cursor,
            """INSERT INTO acuerdos_atencion
               (id, nombre, categoria_id, prioridad_id, tiempo_respuesta_horas, tiempo_resolucion_horas)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (
                record_id, data["nombre"], data.get("categoria_id"), data["prioridad_id"],
                data["tiempo_respuesta_horas"], data["tiempo_resolucion_horas"],
            ),
        )
        self._audit(cursor, "acuerdo_atencion", record_id, actor_id, "alta", {"nombre": data["nombre"]})
        return [r for r in self.list_acuerdos(cursor) if r["id"] == record_id][0]

    def edit_acuerdo(self, cursor, actor_id: UUID, record_id: UUID, changes: dict) -> dict:
        current = cursor.execute("SELECT * FROM acuerdos_atencion WHERE id = %s FOR UPDATE", (record_id,)).fetchone()
        if not current:
            raise ParamNotFound
        cat_id = changes["categoria_id"] if "categoria_id" in changes else current["categoria_id"]
        prio_id = changes["prioridad_id"] if "prioridad_id" in changes else current["prioridad_id"]
        resp_h = changes["tiempo_respuesta_horas"] if "tiempo_respuesta_horas" in changes and changes["tiempo_respuesta_horas"] is not None else current["tiempo_respuesta_horas"]
        res_h = changes["tiempo_resolucion_horas"] if "tiempo_resolucion_horas" in changes and changes["tiempo_resolucion_horas"] is not None else current["tiempo_resolucion_horas"]
        nombre = changes["nombre"] if "nombre" in changes and changes["nombre"] is not None else current["nombre"]
        if res_h < resp_h:
            raise ParamRuleError("El tiempo de resolución debe ser mayor o igual al de respuesta.")
        self._check_acuerdo_refs(cursor, cat_id, prio_id)

        if (nombre, cat_id, prio_id, resp_h, res_h) == (
            current["nombre"], current["categoria_id"], current["prioridad_id"],
            current["tiempo_respuesta_horas"], current["tiempo_resolucion_horas"],
        ):
            return [r for r in self.list_acuerdos(cursor) if r["id"] == record_id][0]

        self._exec_write(
            cursor,
            """UPDATE acuerdos_atencion
               SET nombre = %s, categoria_id = %s, prioridad_id = %s,
                   tiempo_respuesta_horas = %s, tiempo_resolucion_horas = %s,
                   actualizado_en = clock_timestamp()
               WHERE id = %s""",
            (nombre, cat_id, prio_id, resp_h, res_h, record_id),
        )
        self._audit(cursor, "acuerdo_atencion", record_id, actor_id, "edicion")
        return [r for r in self.list_acuerdos(cursor) if r["id"] == record_id][0]

    def toggle_acuerdo(self, cursor, actor_id: UUID, record_id: UUID, activo: bool) -> dict:
        current = cursor.execute("SELECT id, activo FROM acuerdos_atencion WHERE id = %s FOR UPDATE", (record_id,)).fetchone()
        if not current:
            raise ParamNotFound
        if current["activo"] != activo:
            cursor.execute(
                "UPDATE acuerdos_atencion SET activo = %s, actualizado_en = clock_timestamp() WHERE id = %s",
                (activo, record_id),
            )
            self._audit(cursor, "acuerdo_atencion", record_id, actor_id, "activacion" if activo else "desactivacion")
        return [r for r in self.list_acuerdos(cursor) if r["id"] == record_id][0]

    # --- Cuadrillas operativas (RF-019 / CU-08) ---
    def list_available_members(self, cursor) -> list[dict]:
        return cursor.execute(
            """SELECT id, nombre, correo
               FROM ciudadanos
               WHERE rol = 'cuadrilla' AND estado = 'activo'
               ORDER BY nombre ASC, id ASC""",
        ).fetchall()

    def list_cuadrillas(self, cursor, only_active: bool = False) -> list[dict]:
        where = "WHERE q.activo = TRUE" if only_active else ""
        squads = cursor.execute(
            f"""SELECT q.id, q.nombre, q.area_responsable_id, a.nombre AS area_responsable_nombre,
                       q.zona_id, z.nombre AS zona_nombre, q.activo, q.creado_en, q.actualizado_en
                FROM cuadrillas q
                JOIN areas_responsables a ON a.id = q.area_responsable_id
                JOIN zonas z ON z.id = q.zona_id
                {where}
                ORDER BY q.nombre ASC, q.id ASC""",
        ).fetchall()
        if not squads:
            return []
        ids = [s["id"] for s in squads]
        caps = cursor.execute(
            """SELECT cc.cuadrilla_id, c.id, c.nombre
               FROM cuadrilla_capacidades cc
               JOIN capacidades c ON c.id = cc.capacidad_id
               WHERE cc.cuadrilla_id = ANY(%s)
               ORDER BY c.nombre ASC""",
            (ids,),
        ).fetchall()
        members = cursor.execute(
            """SELECT cm.cuadrilla_id, cm.usuario_id, u.nombre, u.correo, cm.es_lider
               FROM cuadrilla_miembros cm
               JOIN ciudadanos u ON u.id = cm.usuario_id
               WHERE cm.cuadrilla_id = ANY(%s)
               ORDER BY cm.es_lider DESC, u.nombre ASC""",
            (ids,),
        ).fetchall()
        cap_map: dict[UUID, list[dict]] = {sid: [] for sid in ids}
        for row in caps:
            cap_map[row["cuadrilla_id"]].append({"id": row["id"], "nombre": row["nombre"]})
        mem_map: dict[UUID, list[dict]] = {sid: [] for sid in ids}
        for row in members:
            mem_map[row["cuadrilla_id"]].append({
                "usuario_id": row["usuario_id"], "nombre": row["nombre"],
                "correo": row["correo"], "es_lider": row["es_lider"],
            })
        for s in squads:
            s["capacidades"] = cap_map[s["id"]]
            s["miembros"] = mem_map[s["id"]]
        return squads

    def _validate_squad_refs(
        self, cursor, area_id: UUID, zona_id: UUID, cap_ids: list[UUID] | None, members: list[dict] | None
    ):
        area = cursor.execute("SELECT id, activo FROM areas_responsables WHERE id = %s", (area_id,)).fetchone()
        if not area:
            raise ParamNotFound
        if not area["activo"]:
            raise ParamRuleError("El área responsable seleccionada está inactiva.")
        zona = cursor.execute("SELECT id, activo FROM zonas WHERE id = %s", (zona_id,)).fetchone()
        if not zona:
            raise ParamNotFound
        if not zona["activo"]:
            raise ParamRuleError("La zona seleccionada está inactiva.")
        if cap_ids is not None:
            unique_caps = list(dict.fromkeys(cap_ids))
            if unique_caps:
                found = cursor.execute(
                    "SELECT id, activo FROM capacidades WHERE id = ANY(%s)", (unique_caps,)
                ).fetchall()
                if len(found) != len(unique_caps):
                    raise ParamNotFound
                if any(not c["activo"] for c in found):
                    raise ParamRuleError("Todas las capacidades asociadas deben estar activas.")
        if members is not None:
            unique_users = list(dict.fromkeys(m["usuario_id"] for m in members))
            if len(unique_users) != len(members):
                raise ParamRuleError("No se puede repetir el mismo miembro en la cuadrilla.")
            if unique_users:
                found_u = cursor.execute(
                    "SELECT id, rol, estado FROM ciudadanos WHERE id = ANY(%s)", (unique_users,)
                ).fetchall()
                if len(found_u) != len(unique_users):
                    raise ParamNotFound
                for u in found_u:
                    if u["rol"] != "cuadrilla" or u["estado"] != "activo":
                        raise ParamRuleError("Solo cuentas activas con rol cuadrilla pueden asociarse como miembros.")

    def _sync_squad_links(self, cursor, squad_id: UUID, cap_ids: list[UUID] | None, members: list[dict] | None):
        if cap_ids is not None:
            cursor.execute("DELETE FROM cuadrilla_capacidades WHERE cuadrilla_id = %s", (squad_id,))
            for cid in dict.fromkeys(cap_ids):
                cursor.execute(
                    "INSERT INTO cuadrilla_capacidades (cuadrilla_id, capacidad_id) VALUES (%s, %s)",
                    (squad_id, cid),
                )
        if members is not None:
            cursor.execute("DELETE FROM cuadrilla_miembros WHERE cuadrilla_id = %s", (squad_id,))
            for m in members:
                cursor.execute(
                    "INSERT INTO cuadrilla_miembros (cuadrilla_id, usuario_id, es_lider) VALUES (%s, %s, %s)",
                    (squad_id, m["usuario_id"], m["es_lider"]),
                )

    def create_cuadrilla(self, cursor, actor_id: UUID, data: dict) -> dict:
        self._validate_squad_refs(
            cursor, data["area_responsable_id"], data["zona_id"], data["capacidad_ids"], data["miembros"]
        )
        squad_id = uuid4()
        self._exec_write(
            cursor,
            """INSERT INTO cuadrillas (id, nombre, area_responsable_id, zona_id)
               VALUES (%s, %s, %s, %s)""",
            (squad_id, data["nombre"], data["area_responsable_id"], data["zona_id"]),
        )
        self._sync_squad_links(cursor, squad_id, data["capacidad_ids"], data["miembros"])
        self._audit(
            cursor, "cuadrilla", squad_id, actor_id, "alta",
            {"capacidades": len(data["capacidad_ids"]), "miembros": len(data["miembros"])},
        )
        return [s for s in self.list_cuadrillas(cursor) if s["id"] == squad_id][0]

    def edit_cuadrilla(self, cursor, actor_id: UUID, squad_id: UUID, changes: dict) -> dict:
        current = cursor.execute("SELECT * FROM cuadrillas WHERE id = %s FOR UPDATE", (squad_id,)).fetchone()
        if not current:
            raise ParamNotFound
        nombre = changes["nombre"] if changes.get("nombre") is not None else current["nombre"]
        area_id = changes["area_responsable_id"] if changes.get("area_responsable_id") is not None else current["area_responsable_id"]
        zona_id = changes["zona_id"] if changes.get("zona_id") is not None else current["zona_id"]
        cap_ids = changes.get("capacidad_ids")
        members = changes.get("miembros")
        self._validate_squad_refs(cursor, area_id, zona_id, cap_ids, members)
        self._exec_write(
            cursor,
            """UPDATE cuadrillas
               SET nombre = %s, area_responsable_id = %s, zona_id = %s, actualizado_en = clock_timestamp()
               WHERE id = %s""",
            (nombre, area_id, zona_id, squad_id),
        )
        self._sync_squad_links(cursor, squad_id, cap_ids, members)
        op = "asociacion" if (cap_ids is not None or members is not None) else "edicion"
        self._audit(cursor, "cuadrilla", squad_id, actor_id, op)
        return [s for s in self.list_cuadrillas(cursor) if s["id"] == squad_id][0]

    def toggle_cuadrilla(self, cursor, actor_id: UUID, squad_id: UUID, activo: bool) -> dict:
        current = cursor.execute("SELECT id, activo FROM cuadrillas WHERE id = %s FOR UPDATE", (squad_id,)).fetchone()
        if not current:
            raise ParamNotFound
        if current["activo"] != activo:
            cursor.execute(
                "UPDATE cuadrillas SET activo = %s, actualizado_en = clock_timestamp() WHERE id = %s",
                (activo, squad_id),
            )
            self._audit(cursor, "cuadrilla", squad_id, actor_id, "activacion" if activo else "desactivacion")
        return [s for s in self.list_cuadrillas(cursor) if s["id"] == squad_id][0]
