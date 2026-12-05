"""Acceptance tests for indicators, attention times, overdue cases, and alerts (RF-054..RF-059)."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from uuid import uuid4

import psycopg
import pytest

from app.services.indicadores import run_scheduled_overdue_evaluation
from test_ordenes import seed_operativo
from test_reportes import BASE as REPORTS, QA_BROWSER, reports_db, reports_with_duplicates
from test_sessions import MOBILE, QA_MOBILE, bearer, client, db, login, migrate, seed_account

IND = "/api/v1/indicadores"
ORD = "/api/v1/ordenes"
NOTIF = "/api/v1/notificaciones"


@pytest.fixture
def ind_db(reports_with_duplicates):
    db_url, _ = reports_with_duplicates
    migrate(db_url, "007_clasificacion_ia.up.sql")
    migrate(db_url, "008_ordenes_trabajo.up.sql")
    migrate(db_url, "009_operacion_cuadrillas.up.sql")
    migrate(db_url, "010_seguimiento_comunicaciones.up.sql")
    migrate(db_url, "011_indicadores_vencimientos.up.sql")
    try:
        yield db_url
    finally:
        with psycopg.connect(db_url, autocommit=True) as conn:
            conn.execute("DROP TRIGGER IF EXISTS reporte_historial_notificar_transicion ON reporte_historial")
            conn.execute("DROP FUNCTION IF EXISTS notificar_transicion_reporte()")
            conn.execute("DROP FUNCTION IF EXISTS crear_notificacion_interna(TEXT, TEXT, TEXT, UUID, UUID, UUID[])")
            conn.execute("DROP TABLE IF EXISTS notificacion_destinatarios, notificaciones, validaciones_ciudadanas, solicitudes_informacion, solicitudes_reapertura")
            conn.execute("ALTER TABLE reportes DROP CONSTRAINT IF EXISTS reportes_id_ciudadano_key")
            conn.execute("DROP INDEX IF EXISTS idx_reporte_historial_operacion_fecha, idx_ordenes_vencimiento")
            conn.execute("DROP TABLE IF EXISTS pausas_actividad")
            conn.execute("DELETE FROM evidencias WHERE actividad_id IS NOT NULL")
            conn.execute("DROP INDEX IF EXISTS idx_evidencias_actividad")
            conn.execute(
                "ALTER TABLE evidencias DROP CONSTRAINT IF EXISTS chk_evidencias_padre, "
                "DROP COLUMN IF EXISTS momento, DROP COLUMN IF EXISTS actividad_id, "
                "ALTER COLUMN reporte_id SET NOT NULL"
            )
            conn.execute("DROP TABLE IF EXISTS historial_orden, actividades_orden, orden_capacidades, ordenes_trabajo")
            conn.execute("DROP SEQUENCE IF EXISTS seq_ordenes_codigo")
            conn.execute("DROP TABLE IF EXISTS recomendaciones_ia, ejecuciones_ia")
            conn.execute("DELETE FROM reporte_historial WHERE operacion <> 'registro'")


def test_indicators_aggregations_times_pauses_multiple_orders_and_filters(ind_db):
    env = seed_operativo(ind_db)
    _, cit_email = seed_account(ind_db, "ciudadano")
    staff_id, staff_email = seed_account(ind_db, "funcionario")
    admin_id, admin_email = seed_account(ind_db, "administrador")

    now = datetime.now(timezone.utc)
    r1_id, r2_id, r3_id, r4_id = uuid4(), uuid4(), uuid4(), uuid4()
    o1_id, o2_id, o3_id, o4_id = uuid4(), uuid4(), uuid4(), uuid4()
    a1_id, a3_id = uuid4(), uuid4()

    with psycopg.connect(ind_db, autocommit=True) as conn:
        cat2_id = uuid4()
        zone2_id = uuid4()
        conn.execute("INSERT INTO categorias (id, nombre) VALUES (%s, 'Alcantarillado QA')", (cat2_id,))
        conn.execute("INSERT INTO zonas (id, nombre) VALUES (%s, 'Zona Norte QA')", (zone2_id,))
        cit_row = conn.execute("SELECT id FROM ciudadanos WHERE correo = %s", (cit_email,)).fetchone()
        cit_id = cit_row[0]

        # R1: open clasificado, 2 overdue active orders (must count as 1 case, 2 overdue orders!)
        conn.execute(
            """
            INSERT INTO reportes (id, codigo, ciudadano_id, ubicacion_texto, descripcion,
                                  categoria_id, prioridad_id, zona_id, estado_codigo, creado_en, actualizado_en)
            VALUES (%s, 'REP-IND-01', %s, 'Dir 1', 'Desc 1', %s, %s, %s, 'clasificado', %s, %s)
            """,
            (r1_id, cit_id, env["cat_id"], env["prio_id"], env["zone_id"], now - timedelta(hours=10), now),
        )
        # R2: recibido without order
        conn.execute(
            """
            INSERT INTO reportes (id, codigo, ciudadano_id, ubicacion_texto, descripcion,
                                  categoria_id, prioridad_id, zona_id, estado_codigo, creado_en, actualizado_en)
            VALUES (%s, 'REP-IND-02', %s, 'Dir 2', 'Desc 2', %s, %s, %s, 'recibido', %s, %s)
            """,
            (r2_id, cit_id, cat2_id, env["prio_id"], zone2_id, now - timedelta(hours=6), now),
        )
        # R3: cerrado, 1 finished order (not overdue), 4h first attention (with 1h pause on 3h activity -> 2h effective),
        # 5h resolution, 6h closure
        r3_created = now - timedelta(hours=8)
        conn.execute(
            """
            INSERT INTO reportes (id, codigo, ciudadano_id, ubicacion_texto, descripcion,
                                  categoria_id, prioridad_id, zona_id, estado_codigo, creado_en, actualizado_en)
            VALUES (%s, 'REP-IND-03', %s, 'Dir 3', 'Desc 3', %s, %s, %s, 'cerrado', %s, %s)
            """,
            (r3_id, cit_id, env["cat_id"], env["prio_id"], env["zone_id"], r3_created, now),
        )
        # R4: reopened (clasificado again) -> had an old resolucion_confirmada & reporte_cerrado, should NOT count as resolved/closed!
        r4_created = now - timedelta(hours=12)
        conn.execute(
            """
            INSERT INTO reportes (id, codigo, ciudadano_id, ubicacion_texto, descripcion,
                                  categoria_id, prioridad_id, zona_id, estado_codigo, creado_en, actualizado_en)
            VALUES (%s, 'REP-IND-04', %s, 'Dir 4', 'Desc 4', %s, %s, %s, 'clasificado', %s, %s)
            """,
            (r4_id, cit_id, cat2_id, env["prio_id"], zone2_id, r4_created, now),
        )

        # Orders for R1: two overdue active orders + one cancelled (excluded from overdue)
        conn.execute(
            """
            INSERT INTO ordenes_trabajo (id, codigo, reporte_id, prioridad_id, area_responsable_id,
                                         cuadrilla_id, estado_codigo, creada_por_id, fecha_objetivo, recursos_requeridos)
            VALUES
              (%s, 'ORD-IND-01', %s, %s, %s, %s, 'asignada', %s, %s, 'Escalera'),
              (%s, 'ORD-IND-02', %s, %s, %s, %s, 'en_proceso', %s, %s, 'Vehículo'),
              (%s, 'ORD-IND-03', %s, %s, %s, %s, 'cancelada', %s, %s, 'Ninguno')
            """,
            (
                o1_id, r1_id, env["prio_id"], env["area_alum"], env["sq_ok"], staff_id, now - timedelta(hours=5),
                o2_id, r1_id, env["prio_id"], env["area_alum"], env["sq_ok"], staff_id, now - timedelta(hours=2),
                uuid4(), r1_id, env["prio_id"], env["area_alum"], env["sq_ok"], staff_id, now - timedelta(hours=9),
            ),
        )
        # Activity on O1 started 2h after R1 creation (not closed yet -> excluded from effective activity avg)
        conn.execute(
            """
            INSERT INTO actividades_orden (id, orden_id, estado_codigo, titulo, inicio_en)
            VALUES (%s, %s, 'en_proceso', 'Revisión', %s)
            """,
            (a1_id, o1_id, now - timedelta(hours=8)),
        )

        # Order for R3: finalizada even with past fecha_objetivo -> excluded from overdue
        conn.execute(
            """
            INSERT INTO ordenes_trabajo (id, codigo, reporte_id, prioridad_id, area_responsable_id,
                                         cuadrilla_id, estado_codigo, creada_por_id, fecha_objetivo, recursos_requeridos)
            VALUES (%s, 'ORD-IND-04', %s, %s, %s, %s, 'finalizada', %s, %s, 'Bombilla')
            """,
            (o3_id, r3_id, env["prio_id"], env["area_alum"], env["sq_ok"], staff_id, now - timedelta(hours=1)),
        )
        # Activity on O3: started at r3_created + 4h, closed at r3_created + 7h (3h span, 1h pause -> 2.0h effective)
        conn.execute(
            """
            INSERT INTO actividades_orden (id, orden_id, estado_codigo, titulo, inicio_en, cierre_en)
            VALUES (%s, %s, 'finalizada', 'Cambio', %s, %s)
            """,
            (a3_id, o3_id, r3_created + timedelta(hours=4), r3_created + timedelta(hours=7)),
        )
        conn.execute(
            """
            INSERT INTO pausas_actividad (actividad_id, pausa_en, reanudacion_en, motivo, pausada_por_id, reanudada_por_id)
            VALUES (%s, %s, %s, 'Lluvia QA', %s, %s)
            """,
            (a3_id, r3_created + timedelta(hours=5), r3_created + timedelta(hours=6), staff_id, staff_id),
        )
        conn.execute(
            """
            INSERT INTO reporte_historial (id, reporte_id, actor_id, operacion, estado_anterior, estado_nuevo, fecha)
            VALUES
              (%s, %s, %s, 'resolucion_confirmada', 'clasificado', 'resuelto', %s),
              (%s, %s, %s, 'reporte_cerrado', 'resuelto', 'cerrado', %s),
              (%s, %s, %s, 'resolucion_confirmada', 'clasificado', 'resuelto', %s),
              (%s, %s, %s, 'reporte_cerrado', 'resuelto', 'cerrado', %s),
              (%s, %s, %s, 'reapertura_aprobada', 'cerrado', 'clasificado', %s)
            """,
            (
                uuid4(), r3_id, staff_id, r3_created + timedelta(hours=5),
                uuid4(), r3_id, staff_id, r3_created + timedelta(hours=6),
                uuid4(), r4_id, staff_id, r4_created + timedelta(hours=2),
                uuid4(), r4_id, staff_id, r4_created + timedelta(hours=3),
                uuid4(), r4_id, staff_id, r4_created + timedelta(hours=4),
            ),
        )
        # Order on R4 with future fecha_objetivo -> not overdue
        conn.execute(
            """
            INSERT INTO ordenes_trabajo (id, codigo, reporte_id, prioridad_id, area_responsable_id,
                                         cuadrilla_id, estado_codigo, creada_por_id, fecha_objetivo, recursos_requeridos)
            VALUES (%s, 'ORD-IND-05', %s, %s, %s, %s, 'asignada', %s, %s, 'Grúa')
            """,
            (o4_id, r4_id, env["prio_id"], env["area_alum"], env["sq_ok"], staff_id, now + timedelta(days=1)),
        )

    with client() as c_staff, client() as c_admin, client() as c_cit, client() as c_mob:
        assert c_staff.get(IND, headers=QA_BROWSER).status_code == 401
        assert login(c_cit, cit_email, QA_BROWSER).status_code == 201
        assert c_cit.get(IND, headers=QA_BROWSER).status_code == 403
        tok_mob = login(c_mob, env["leader_email"], {**MOBILE, "X-SGIP-QA-Canal": QA_MOBILE}).json()["token"]
        assert c_mob.get(IND, headers={**MOBILE, "X-SGIP-QA-Canal": QA_MOBILE, **bearer(tok_mob)}).status_code == 403

        assert login(c_staff, staff_email, QA_BROWSER).status_code == 201
        res = c_staff.get(IND, headers=QA_BROWSER)
        assert res.status_code == 200, res.text
        data = res.json()

        tot = data["totales"]
        assert tot["total_reportes"] == 4
        assert tot["reportes_abiertos"] == 3
        assert tot["reportes_cerrados"] == 1
        assert tot["reportes_sin_orden"] == 1
        assert tot["casos_vencidos"] == 1
        assert tot["ordenes_vencidas"] == 2

        assert len(data["casos_vencidos"]) == 1
        assert data["casos_vencidos"][0]["codigo"] == "REP-IND-01"
        assert data["casos_vencidos"][0]["ordenes_vencidas_count"] == 2
        assert len(data["casos_vencidos"][0]["ordenes_vencidas"]) == 2

        tiempos = data["tiempos_atencion"]
        # R1 first attention = 2.0h, R3 first attention = 4.0h -> avg 3.0h (2 included, 2 excluded)
        assert tiempos["primera_atencion_horas"] == {"promedio_horas": 3.0, "incluidos": 2, "excluidos": 2}
        # Only R3 is currently resuelto/cerrado -> 5.0h (1 included, 3 excluded; reopened R4 excluded!)
        assert tiempos["resolucion_horas"] == {"promedio_horas": 5.0, "incluidos": 1, "excluidos": 3}
        assert tiempos["cierre_horas"] == {"promedio_horas": 6.0, "incluidos": 1, "excluidos": 3}
        # Only A3 is closed -> 3h - 1h pause = 2.0h (1 included, 1 excluded)
        assert tiempos["actividad_efectiva_horas"] == {"promedio_horas": 2.0, "incluidos": 1, "excluidos": 1}

        # Filter by category & solo_vencidos
        f_res = c_staff.get(f"{IND}?categoria_id={cat2_id}&solo_vencidos=true", headers=QA_BROWSER)
        assert f_res.status_code == 200
        assert f_res.json()["totales"]["total_reportes"] == 0

        # Date range filters (fecha_desde / fecha_hasta) & 422 on inverted range
        today_bogota = (now - timedelta(hours=5)).date().isoformat()
        old_day = (now - timedelta(days=5)).date().isoformat()
        d_res = c_staff.get(f"{IND}?fecha_desde={old_day}&fecha_hasta={today_bogota}", headers=QA_BROWSER)
        assert d_res.status_code == 200
        assert d_res.json()["totales"]["total_reportes"] == 4
        d_empty = c_staff.get(f"{IND}?fecha_desde={old_day}&fecha_hasta={old_day}", headers=QA_BROWSER)
        assert d_empty.status_code == 200
        assert d_empty.json()["totales"]["total_reportes"] == 0
        assert c_staff.get(f"{IND}?fecha_desde={today_bogota}&fecha_hasta={old_day}", headers=QA_BROWSER).status_code == 422

        # Permissions on manual evaluation endpoint (401 unauthenticated, 403 citizen/squad)
        with client() as c_anon:
            assert c_anon.post(f"{IND}/vencimientos/evaluar", headers=QA_BROWSER).status_code == 401
        assert c_cit.post(f"{IND}/vencimientos/evaluar", headers=QA_BROWSER).status_code == 403
        assert c_mob.post(
            f"{IND}/vencimientos/evaluar",
            headers={**MOBILE, "X-SGIP-QA-Canal": QA_MOBILE, **bearer(tok_mob)},
        ).status_code == 403

        # Admin has access to indicators panel (RF-054) and triggers evaluation,
        # but only active 'funcionario' users receive VENCIMIENTO alerts (RF-059)
        assert login(c_admin, admin_email, QA_BROWSER).status_code == 201
        assert c_admin.get(IND, headers=QA_BROWSER).status_code == 200
        ev = c_admin.post(f"{IND}/vencimientos/evaluar", headers=QA_BROWSER)
        assert ev.status_code == 200
        assert ev.json()["ordenes_vencidas_detectadas"] == 2
        assert ev.json()["notificaciones_nuevas"] == 2
        assert ev.json()["destinatarios_notificados"] == 1

        # Repeated evaluation is idempotent (0 new notifications for same episode)
        ev2 = c_staff.post(f"{IND}/vencimientos/evaluar", headers=QA_BROWSER)
        assert ev2.status_code == 200
        assert ev2.json()["notificaciones_nuevas"] == 0

        # Staff receives the 2 VENCIMIENTO alerts and can access the referenced order;
        # admin, citizen and squad do not receive VENCIMIENTO alerts and cannot access protected resources
        inbox_staff = c_staff.get(NOTIF, headers=QA_BROWSER).json()
        assert inbox_staff["total_no_leidas"] == 2
        assert all(item["tipo"] == "VENCIMIENTO" for item in inbox_staff["items"])
        notif_id = inbox_staff["items"][0]["id"]
        orden_ref = inbox_staff["items"][0]["orden_id"]
        assert c_staff.get(f"{ORD}/{orden_ref}", headers=QA_BROWSER).status_code == 200

        assert c_admin.get(NOTIF, headers=QA_BROWSER).json()["total_no_leidas"] == 0
        inbox_cit = c_cit.get(NOTIF, headers=QA_BROWSER).json()
        assert all(item["tipo"] != "VENCIMIENTO" for item in inbox_cit["items"])
        assert c_cit.get(f"{ORD}/{orden_ref}", headers=QA_BROWSER).status_code == 403
        assert c_cit.post(f"{NOTIF}/{notif_id}/leer", headers=QA_BROWSER).status_code == 404
        assert c_mob.get(
            f"{ORD}/{orden_ref}",
            headers={**MOBILE, "X-SGIP-QA-Canal": QA_MOBILE, **bearer(tok_mob)},
        ).status_code == 403


def test_overdue_evaluation_concurrency_and_scheduler_no_duplicates(ind_db, monkeypatch):
    env = seed_operativo(ind_db)
    _, cit_email = seed_account(ind_db, "ciudadano")
    staff_id, staff_email = seed_account(ind_db, "funcionario")
    _, admin_email = seed_account(ind_db, "administrador")
    now = datetime.now(timezone.utc)
    r_id = uuid4()
    with psycopg.connect(ind_db, autocommit=True) as conn:
        cit_id = conn.execute("SELECT id FROM ciudadanos WHERE correo = %s", (cit_email,)).fetchone()[0]
        conn.execute(
            """
            INSERT INTO reportes (id, codigo, ciudadano_id, ubicacion_texto, descripcion,
                                  categoria_id, prioridad_id, zona_id, estado_codigo)
            VALUES (%s, 'REP-CONC-01', %s, 'Dir C', 'Desc C', %s, %s, %s, 'clasificado')
            """,
            (r_id, cit_id, env["cat_id"], env["prio_id"], env["zone_id"]),
        )
        conn.execute(
            """
            INSERT INTO ordenes_trabajo (id, codigo, reporte_id, prioridad_id, area_responsable_id,
                                         cuadrilla_id, estado_codigo, creada_por_id, fecha_objetivo, recursos_requeridos)
            VALUES (%s, 'ORD-CONC-01', %s, %s, %s, %s, 'asignada', %s, %s, 'Escalera')
            """,
            (uuid4(), r_id, env["prio_id"], env["area_alum"], env["sq_ok"], staff_id, now - timedelta(minutes=10)),
        )

    monkeypatch.setenv("DATABASE_URL", ind_db)
    barrier = Barrier(2)

    def run_sched():
        barrier.wait()
        return run_scheduled_overdue_evaluation()

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(run_sched)
        f2 = pool.submit(run_sched)
        r1, r2 = f1.result(), f2.result()
    assert r1 is not None and r2 is not None
    assert r1["notificaciones_nuevas"] + r2["notificaciones_nuevas"] == 1

    with client() as c_staff, client() as c_admin:
        assert login(c_staff, staff_email, QA_BROWSER).status_code == 201
        assert login(c_admin, admin_email, QA_BROWSER).status_code == 201
        assert c_staff.get(NOTIF, headers=QA_BROWSER).json()["total_no_leidas"] == 1
        assert c_admin.get(NOTIF, headers=QA_BROWSER).json()["total_no_leidas"] == 0


def test_lifespan_scheduler_runs_without_opening_panel(ind_db, monkeypatch):
    import asyncio
    from app.main import _overdue_scheduler_loop

    env = seed_operativo(ind_db)
    _, cit_email = seed_account(ind_db, "ciudadano")
    staff_id, staff_email = seed_account(ind_db, "funcionario")
    now = datetime.now(timezone.utc)
    r_id = uuid4()
    with psycopg.connect(ind_db, autocommit=True) as conn:
        cit_id = conn.execute("SELECT id FROM ciudadanos WHERE correo = %s", (cit_email,)).fetchone()[0]
        conn.execute(
            """
            INSERT INTO reportes (id, codigo, ciudadano_id, ubicacion_texto, descripcion,
                                  categoria_id, prioridad_id, zona_id, estado_codigo)
            VALUES (%s, 'REP-AUTO-01', %s, 'Dir A', 'Desc A', %s, %s, %s, 'clasificado')
            """,
            (r_id, cit_id, env["cat_id"], env["prio_id"], env["zone_id"]),
        )
        conn.execute(
            """
            INSERT INTO ordenes_trabajo (id, codigo, reporte_id, prioridad_id, area_responsable_id,
                                         cuadrilla_id, estado_codigo, creada_por_id, fecha_objetivo, recursos_requeridos)
            VALUES (%s, 'ORD-AUTO-01', %s, %s, %s, %s, 'asignada', %s, %s, 'Escalera')
            """,
            (uuid4(), r_id, env["prio_id"], env["area_alum"], env["sq_ok"], staff_id, now - timedelta(minutes=5)),
        )

    monkeypatch.setenv("DATABASE_URL", ind_db)

    async def run_one_cycle():
        task = asyncio.create_task(_overdue_scheduler_loop(60))
        await asyncio.sleep(0.3)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(run_one_cycle())

    # Without ever calling GET /indicadores or POST /vencimientos/evaluar, staff has the alert
    with client() as c_staff:
        assert login(c_staff, staff_email, QA_BROWSER).status_code == 201
        inbox = c_staff.get(NOTIF, headers=QA_BROWSER).json()
        assert inbox["total_no_leidas"] == 1
        assert inbox["items"][0]["tipo"] == "VENCIMIENTO"


def test_migration_011_rollback_and_reapply(ind_db):
    migrate(ind_db, "011_indicadores_vencimientos.down.sql")
    migrate(ind_db, "011_indicadores_vencimientos.up.sql")


def test_cli_cron_job_evaluates_overdue(ind_db, monkeypatch, capsys):
    import json
    from app.jobs.evaluar_vencimientos import main as cron_main

    monkeypatch.setenv("DATABASE_URL", ind_db)
    assert cron_main() == 0
    payload = json.loads(capsys.readouterr().out.strip())
    assert payload["ok"] is True
    assert payload["ordenes_vencidas_detectadas"] == 0
