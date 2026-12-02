"""PostgreSQL queries for indicators, attention times, and overdue alerts."""

from uuid import UUID


class IndicadoresRepository:
    def fetch_filter_catalogs(self, cursor) -> dict:
        categorias = cursor.execute(
            "SELECT id, nombre FROM categorias WHERE activo = TRUE ORDER BY nombre ASC"
        ).fetchall()
        zonas = cursor.execute(
            "SELECT id, nombre FROM zonas WHERE activo = TRUE ORDER BY nombre ASC"
        ).fetchall()
        prioridades = cursor.execute(
            "SELECT id, nombre FROM prioridades WHERE activo = TRUE ORDER BY nivel ASC, nombre ASC"
        ).fetchall()
        estados = cursor.execute(
            "SELECT codigo, nombre FROM estados_sistema WHERE entidad = 'reporte' AND activo = TRUE ORDER BY es_inicial DESC, es_final ASC, nombre ASC"
        ).fetchall()
        return {
            "categorias": categorias,
            "zonas": zonas,
            "prioridades": prioridades,
            "estados": estados,
        }

    def fetch_summary_and_breakdowns(
        self,
        cursor,
        categoria_id: UUID | None,
        zona_id: UUID | None,
        estado_codigo: str | None,
        prioridad_id: UUID | None,
        solo_vencidos: bool,
        fecha_desde=None,
        fecha_hasta=None,
    ) -> dict:
        params = {
            "categoria_id": categoria_id,
            "zona_id": zona_id,
            "estado_codigo": estado_codigo,
            "prioridad_id": prioridad_id,
            "solo_vencidos": solo_vencidos,
            "fecha_desde": fecha_desde,
            "fecha_hasta": fecha_hasta,
        }
        base_cte = """
        WITH ordenes_activas_vencidas AS (
            SELECT
                o.reporte_id,
                COUNT(*) AS ordenes_vencidas_count,
                MIN(o.fecha_objetivo) AS fecha_objetivo_mas_antigua
            FROM ordenes_trabajo o
            WHERE o.estado_codigo NOT IN ('finalizada', 'cancelada')
              AND o.fecha_objetivo < clock_timestamp()
            GROUP BY o.reporte_id
        ),
        ordenes_por_reporte AS (
            SELECT reporte_id, COUNT(*) AS total_ordenes
            FROM ordenes_trabajo
            GROUP BY reporte_id
        ),
        reportes_filtrados AS (
            SELECT
                r.id,
                r.codigo,
                r.ubicacion_texto,
                r.categoria_id,
                r.zona_id,
                r.prioridad_id,
                r.estado_codigo,
                r.creado_en,
                COALESCE(oav.ordenes_vencidas_count, 0) AS ordenes_vencidas_count,
                oav.fecha_objetivo_mas_antigua,
                COALESCE(opr.total_ordenes, 0) AS total_ordenes,
                (
                    r.estado_codigo NOT IN ('cerrado', 'descartado')
                    AND COALESCE(oav.ordenes_vencidas_count, 0) > 0
                ) AS es_caso_vencido
            FROM reportes r
            LEFT JOIN ordenes_activas_vencidas oav ON oav.reporte_id = r.id
            LEFT JOIN ordenes_por_reporte opr ON opr.reporte_id = r.id
            WHERE (%(categoria_id)s::uuid IS NULL OR r.categoria_id = %(categoria_id)s::uuid)
              AND (%(zona_id)s::uuid IS NULL OR r.zona_id = %(zona_id)s::uuid)
              AND (%(estado_codigo)s::text IS NULL OR r.estado_codigo = %(estado_codigo)s::text)
              AND (%(prioridad_id)s::uuid IS NULL OR r.prioridad_id = %(prioridad_id)s::uuid)
              AND (%(fecha_desde)s::date IS NULL OR (r.creado_en AT TIME ZONE 'America/Bogota')::date >= %(fecha_desde)s::date)
              AND (%(fecha_hasta)s::date IS NULL OR (r.creado_en AT TIME ZONE 'America/Bogota')::date <= %(fecha_hasta)s::date)
              AND (
                  NOT %(solo_vencidos)s
                  OR (
                      r.estado_codigo NOT IN ('cerrado', 'descartado')
                      AND COALESCE(oav.ordenes_vencidas_count, 0) > 0
                  )
              )
        )
        """

        totales = cursor.execute(
            base_cte
            + """
            SELECT
                COUNT(*)::int AS total_reportes,
                COUNT(*) FILTER (WHERE estado_codigo NOT IN ('cerrado', 'descartado'))::int AS reportes_abiertos,
                COUNT(*) FILTER (WHERE estado_codigo = 'resuelto')::int AS reportes_resueltos,
                COUNT(*) FILTER (WHERE estado_codigo = 'cerrado')::int AS reportes_cerrados,
                COUNT(*) FILTER (
                    WHERE estado_codigo NOT IN ('cerrado', 'descartado') AND total_ordenes = 0
                )::int AS reportes_sin_orden,
                COUNT(*) FILTER (WHERE es_caso_vencido)::int AS casos_vencidos,
                COALESCE(SUM(ordenes_vencidas_count) FILTER (WHERE es_caso_vencido), 0)::int AS ordenes_vencidas
            FROM reportes_filtrados
            """,
            params,
        ).fetchone()

        por_estado = cursor.execute(
            base_cte
            + """
            SELECT
                rf.estado_codigo AS codigo,
                COALESCE(es.nombre, rf.estado_codigo) AS nombre,
                COUNT(*)::int AS cantidad
            FROM reportes_filtrados rf
            LEFT JOIN estados_sistema es ON es.entidad = 'reporte' AND es.codigo = rf.estado_codigo
            GROUP BY rf.estado_codigo, es.nombre, es.es_inicial, es.es_final
            ORDER BY COALESCE(es.es_inicial, FALSE) DESC, COALESCE(es.es_final, FALSE) ASC, rf.estado_codigo ASC
            """,
            params,
        ).fetchall()

        por_categoria = cursor.execute(
            base_cte
            + """
            SELECT
                rf.categoria_id,
                COALESCE(c.nombre, 'Sin clasificar') AS nombre,
                COUNT(*)::int AS total,
                COUNT(*) FILTER (WHERE rf.estado_codigo NOT IN ('cerrado', 'descartado'))::int AS abiertos,
                COUNT(*) FILTER (WHERE rf.es_caso_vencido)::int AS vencidos
            FROM reportes_filtrados rf
            LEFT JOIN categorias c ON c.id = rf.categoria_id
            GROUP BY rf.categoria_id, c.nombre
            ORDER BY total DESC, nombre ASC
            """,
            params,
        ).fetchall()

        por_zona = cursor.execute(
            base_cte
            + """
            SELECT
                rf.zona_id,
                COALESCE(z.nombre, 'Sin zona') AS nombre,
                COUNT(*)::int AS total,
                COUNT(*) FILTER (WHERE rf.estado_codigo NOT IN ('cerrado', 'descartado'))::int AS abiertos,
                COUNT(*) FILTER (WHERE rf.es_caso_vencido)::int AS vencidos
            FROM reportes_filtrados rf
            LEFT JOIN zonas z ON z.id = rf.zona_id
            GROUP BY rf.zona_id, z.nombre
            ORDER BY total DESC, nombre ASC
            """,
            params,
        ).fetchall()

        tiempos_reporte = cursor.execute(
            base_cte
            + """
            , primer_inicio AS (
                SELECT o.reporte_id, MIN(a.inicio_en) AS primer_inicio_en
                FROM ordenes_trabajo o
                JOIN actividades_orden a ON a.orden_id = o.id
                WHERE a.inicio_en IS NOT NULL
                GROUP BY o.reporte_id
            ),
            eventos_cierre AS (
                SELECT
                    h.reporte_id,
                    MAX(h.fecha) FILTER (WHERE h.operacion = 'resolucion_confirmada') AS resuelto_en,
                    MAX(h.fecha) FILTER (WHERE h.operacion = 'reporte_cerrado') AS cerrado_en
                FROM reporte_historial h
                WHERE h.operacion IN ('resolucion_confirmada', 'reporte_cerrado')
                GROUP BY h.reporte_id
            ),
            metricas_reporte AS (
                SELECT
                    rf.id,
                    CASE
                        WHEN pi.primer_inicio_en IS NOT NULL AND pi.primer_inicio_en >= rf.creado_en
                        THEN EXTRACT(EPOCH FROM (pi.primer_inicio_en - rf.creado_en)) / 3600.0
                    END AS primera_atencion_h,
                    CASE
                        WHEN rf.estado_codigo IN ('resuelto', 'cerrado')
                             AND ec.resuelto_en IS NOT NULL AND ec.resuelto_en >= rf.creado_en
                        THEN EXTRACT(EPOCH FROM (ec.resuelto_en - rf.creado_en)) / 3600.0
                    END AS resolucion_h,
                    CASE
                        WHEN rf.estado_codigo = 'cerrado'
                             AND ec.cerrado_en IS NOT NULL AND ec.cerrado_en >= rf.creado_en
                        THEN EXTRACT(EPOCH FROM (ec.cerrado_en - rf.creado_en)) / 3600.0
                    END AS cierre_h
                FROM reportes_filtrados rf
                LEFT JOIN primer_inicio pi ON pi.reporte_id = rf.id
                LEFT JOIN eventos_cierre ec ON ec.reporte_id = rf.id
            )
            SELECT
                ROUND(AVG(primera_atencion_h)::numeric, 2)::float AS pa_prom,
                COUNT(primera_atencion_h)::int AS pa_inc,
                (COUNT(*) - COUNT(primera_atencion_h))::int AS pa_exc,
                ROUND(AVG(resolucion_h)::numeric, 2)::float AS res_prom,
                COUNT(resolucion_h)::int AS res_inc,
                (COUNT(*) - COUNT(resolucion_h))::int AS res_exc,
                ROUND(AVG(cierre_h)::numeric, 2)::float AS cie_prom,
                COUNT(cierre_h)::int AS cie_inc,
                (COUNT(*) - COUNT(cierre_h))::int AS cie_exc
            FROM metricas_reporte
            """,
            params,
        ).fetchone()

        tiempos_actividad = cursor.execute(
            base_cte
            + """
            , pausas_por_actividad AS (
                SELECT
                    p.actividad_id,
                    SUM(
                        GREATEST(
                            0.0,
                            EXTRACT(EPOCH FROM (COALESCE(p.reanudacion_en, a.cierre_en) - p.pausa_en))
                        )
                    ) AS pausa_segundos
                FROM pausas_actividad p
                JOIN actividades_orden a ON a.id = p.actividad_id
                WHERE a.cierre_en IS NOT NULL
                GROUP BY p.actividad_id
            ),
            actividades_filtradas AS (
                SELECT
                    a.id,
                    CASE
                        WHEN a.inicio_en IS NOT NULL AND a.cierre_en IS NOT NULL AND a.cierre_en >= a.inicio_en
                        THEN GREATEST(
                            0.0,
                            EXTRACT(EPOCH FROM (a.cierre_en - a.inicio_en)) - COALESCE(ppa.pausa_segundos, 0.0)
                        ) / 3600.0
                    END AS efectiva_h
                FROM actividades_orden a
                JOIN ordenes_trabajo o ON o.id = a.orden_id
                JOIN reportes_filtrados rf ON rf.id = o.reporte_id
                LEFT JOIN pausas_por_actividad ppa ON ppa.actividad_id = a.id
            )
            SELECT
                ROUND(AVG(efectiva_h)::numeric, 2)::float AS act_prom,
                COUNT(efectiva_h)::int AS act_inc,
                (COUNT(*) - COUNT(efectiva_h))::int AS act_exc
            FROM actividades_filtradas
            """,
            params,
        ).fetchone()

        casos_rows = cursor.execute(
            base_cte
            + """
            SELECT
                rf.id AS reporte_id,
                rf.codigo,
                rf.ubicacion_texto,
                rf.estado_codigo,
                c.nombre AS categoria_nombre,
                z.nombre AS zona_nombre,
                p.nombre AS prioridad_nombre,
                rf.ordenes_vencidas_count::int AS ordenes_vencidas_count,
                rf.fecha_objetivo_mas_antigua,
                ROUND(
                    GREATEST(
                        0.0,
                        EXTRACT(EPOCH FROM (clock_timestamp() - rf.fecha_objetivo_mas_antigua)) / 3600.0
                    )::numeric,
                    2
                )::float AS horas_vencido,
                o.id AS orden_id,
                o.codigo AS orden_codigo,
                o.estado_codigo AS orden_estado_codigo,
                o.fecha_objetivo AS orden_fecha_objetivo,
                cu.nombre AS cuadrilla_nombre
            FROM reportes_filtrados rf
            JOIN ordenes_trabajo o ON o.reporte_id = rf.id
            LEFT JOIN categorias c ON c.id = rf.categoria_id
            LEFT JOIN zonas z ON z.id = rf.zona_id
            LEFT JOIN prioridades p ON p.id = rf.prioridad_id
            LEFT JOIN cuadrillas cu ON cu.id = o.cuadrilla_id
            WHERE rf.es_caso_vencido
              AND o.estado_codigo NOT IN ('finalizada', 'cancelada')
              AND o.fecha_objetivo < clock_timestamp()
            ORDER BY rf.fecha_objetivo_mas_antigua ASC, rf.codigo ASC, o.fecha_objetivo ASC
            """,
            params,
        ).fetchall()

        casos_by_id: dict[UUID, dict] = {}
        for row in casos_rows:
            rid = row["reporte_id"]
            if rid not in casos_by_id:
                casos_by_id[rid] = {
                    "reporte_id": rid,
                    "codigo": row["codigo"],
                    "ubicacion_texto": row["ubicacion_texto"],
                    "estado_codigo": row["estado_codigo"],
                    "categoria_nombre": row["categoria_nombre"],
                    "zona_nombre": row["zona_nombre"],
                    "prioridad_nombre": row["prioridad_nombre"],
                    "ordenes_vencidas_count": row["ordenes_vencidas_count"],
                    "fecha_objetivo_mas_antigua": row["fecha_objetivo_mas_antigua"],
                    "horas_vencido": row["horas_vencido"],
                    "ordenes_vencidas": [],
                }
            casos_by_id[rid]["ordenes_vencidas"].append(
                {
                    "orden_id": row["orden_id"],
                    "codigo": row["orden_codigo"],
                    "estado_codigo": row["orden_estado_codigo"],
                    "fecha_objetivo": row["orden_fecha_objetivo"],
                    "cuadrilla_nombre": row["cuadrilla_nombre"],
                }
            )

        return {
            "totales": totales,
            "por_estado": por_estado,
            "por_categoria": por_categoria,
            "por_zona": por_zona,
            "tiempos_atencion": {
                "primera_atencion_horas": {
                    "promedio_horas": tiempos_reporte["pa_prom"],
                    "incluidos": tiempos_reporte["pa_inc"],
                    "excluidos": tiempos_reporte["pa_exc"],
                },
                "resolucion_horas": {
                    "promedio_horas": tiempos_reporte["res_prom"],
                    "incluidos": tiempos_reporte["res_inc"],
                    "excluidos": tiempos_reporte["res_exc"],
                },
                "cierre_horas": {
                    "promedio_horas": tiempos_reporte["cie_prom"],
                    "incluidos": tiempos_reporte["cie_inc"],
                    "excluidos": tiempos_reporte["cie_exc"],
                },
                "actividad_efectiva_horas": {
                    "promedio_horas": tiempos_actividad["act_prom"],
                    "incluidos": tiempos_actividad["act_inc"],
                    "excluidos": tiempos_actividad["act_exc"],
                },
            },
            "casos_vencidos": list(casos_by_id.values()),
        }

    def evaluate_overdue_alerts(self, cursor) -> dict:
        locked = cursor.execute(
            "SELECT pg_try_advisory_xact_lock(hashtext('sgip_evaluar_vencimientos')) AS ok"
        ).fetchone()["ok"]
        if not locked:
            return {
                "ordenes_vencidas_detectadas": 0,
                "notificaciones_nuevas": 0,
                "destinatarios_notificados": 0,
            }

        recipients = [
            row["id"]
            for row in cursor.execute(
                """
                SELECT id
                FROM ciudadanos
                WHERE rol = 'funcionario' AND estado = 'activo'
                ORDER BY id
                """
            ).fetchall()
        ]

        overdue_orders = cursor.execute(
            """
            SELECT o.id AS orden_id, o.codigo AS orden_codigo, o.fecha_objetivo,
                   r.codigo AS reporte_codigo
            FROM ordenes_trabajo o
            JOIN reportes r ON r.id = o.reporte_id
            WHERE o.estado_codigo NOT IN ('finalizada', 'cancelada')
              AND r.estado_codigo NOT IN ('cerrado', 'descartado')
              AND o.fecha_objetivo < clock_timestamp()
            ORDER BY o.fecha_objetivo ASC, o.id ASC
            """
        ).fetchall()

        if not overdue_orders or not recipients:
            return {
                "ordenes_vencidas_detectadas": len(overdue_orders),
                "notificaciones_nuevas": 0,
                "destinatarios_notificados": 0,
            }

        new_count = 0
        for item in overdue_orders:
            evento_clave = f"vencimiento-orden:{item['orden_id']}:{item['fecha_objetivo'].isoformat()}"
            existed = cursor.execute(
                "SELECT 1 FROM notificaciones WHERE evento_clave = %s",
                (evento_clave,),
            ).fetchone()
            if existed is not None:
                continue
            mensaje = (
                f"La orden {item['orden_codigo']} del reporte {item['reporte_codigo']} "
                "superó su fecha objetivo de atención."
            )
            cursor.execute(
                "SELECT crear_notificacion_interna(%s, 'VENCIMIENTO', %s, NULL, %s, %s::uuid[])",
                (evento_clave, mensaje, item["orden_id"], recipients),
            )
            new_count += 1

        return {
            "ordenes_vencidas_detectadas": len(overdue_orders),
            "notificaciones_nuevas": new_count,
            "destinatarios_notificados": len(recipients) if new_count > 0 else 0,
        }
