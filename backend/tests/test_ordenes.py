"""Tests for work orders and compatible squad assignment (RF-037..RF-041, RF-046, RR-06, RR-07)."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from uuid import uuid4

import psycopg
import pytest

from test_reportes import BASE as REPORTS, QA_BROWSER, reports_db, reports_with_duplicates
from test_sessions import MOBILE, QA_MOBILE, bearer, client, db, login, migrate, seed_account

ORD = "/api/v1/ordenes"


@pytest.fixture
def ordenes_db(reports_with_duplicates):
    db_url, stored = reports_with_duplicates
    migrate(db_url, "007_clasificacion_ia.up.sql")
    migrate(db_url, "008_ordenes_trabajo.up.sql")
    migrate(db_url, "009_operacion_cuadrillas.up.sql")
    try:
        yield db_url, stored
    finally:
        with psycopg.connect(db_url, autocommit=True) as conn:
            conn.execute("DROP TABLE IF EXISTS pausas_actividad")
            conn.execute(
                "DO $$ BEGIN IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='evidencias' AND column_name='actividad_id') "
                "THEN DELETE FROM evidencias WHERE actividad_id IS NOT NULL; END IF; END $$;"
            )
            conn.execute("DROP INDEX IF EXISTS idx_evidencias_actividad")
            conn.execute("ALTER TABLE evidencias DROP CONSTRAINT IF EXISTS chk_evidencias_padre, DROP COLUMN IF EXISTS momento, DROP COLUMN IF EXISTS actividad_id, ALTER COLUMN reporte_id SET NOT NULL")
            conn.execute("DROP TABLE IF EXISTS historial_orden, actividades_orden, orden_capacidades, ordenes_trabajo")
            conn.execute("DROP SEQUENCE IF EXISTS seq_ordenes_codigo")
            conn.execute("DROP TABLE IF EXISTS recomendaciones_ia, ejecuciones_ia")
            conn.execute(
                "DELETE FROM reporte_historial WHERE operacion IN ('ia_aceptada', 'ia_modificada', 'ia_rechazada', 'orden_creada', 'orden_asignada')"
            )
            conn.execute(
                "ALTER TABLE reporte_historial DROP CONSTRAINT IF EXISTS reporte_historial_operacion_check, "
                "ADD CONSTRAINT reporte_historial_operacion_check CHECK (operacion IN ("
                "'registro', 'clasificacion', 'cambio_estado', 'comentario', 'evidencia', "
                "'duplicidad_confirmada', 'duplicidad_descartada'))"
            )


def seed_operativo(db_url):
    cat_id, prio_id, zone_id = uuid4(), uuid4(), uuid4()
    area_alum, area_vias = uuid4(), uuid4()
    cap_elec, cap_alt = uuid4(), uuid4()
    sq_ok, sq_ok2, sq_bad_area, sq_no_cap, sq_inactiva = (uuid4() for _ in range(5))
    leader_id, leader_email = seed_account(db_url, "cuadrilla")
    other_crew_id, other_crew_email = seed_account(db_url, "cuadrilla")

    with psycopg.connect(db_url) as conn:
        conn.execute("INSERT INTO categorias (id, nombre, activo) VALUES (%s, 'Alumbrado', TRUE)", (cat_id,))
        conn.execute("INSERT INTO prioridades (id, nombre, nivel, activo) VALUES (%s, 'Alta', 3, TRUE)", (prio_id,))
        conn.execute("INSERT INTO zonas (id, nombre, activo) VALUES (%s, 'Centro', TRUE)", (zone_id,))
        conn.execute(
            "INSERT INTO areas_responsables (id, nombre, activo) VALUES (%s, 'Alumbrado Público', TRUE), (%s, 'Malla Vial', TRUE)",
            (area_alum, area_vias),
        )
        conn.execute(
            "INSERT INTO capacidades (id, nombre, activo) VALUES (%s, 'Electricidad MT', TRUE), (%s, 'Trabajo en alturas', TRUE)",
            (cap_elec, cap_alt),
        )
        conn.execute(
            "INSERT INTO cuadrillas (id, nombre, area_responsable_id, zona_id, activo) VALUES "
            "(%s, 'Cuadrilla Luz 1', %s, %s, TRUE), "
            "(%s, 'Cuadrilla Luz 2', %s, %s, TRUE), "
            "(%s, 'Cuadrilla Vías', %s, %s, TRUE), "
            "(%s, 'Cuadrilla Sin Alturas', %s, %s, TRUE), "
            "(%s, 'Cuadrilla Inactiva', %s, %s, FALSE)",
            (sq_ok, area_alum, zone_id, sq_ok2, area_alum, zone_id, sq_bad_area, area_vias, zone_id, sq_no_cap, area_alum, zone_id, sq_inactiva, area_alum, zone_id),
        )
        for sq in (sq_ok, sq_ok2, sq_bad_area, sq_inactiva):
            conn.execute("INSERT INTO cuadrilla_capacidades (cuadrilla_id, capacidad_id) VALUES (%s, %s), (%s, %s)", (sq, cap_elec, sq, cap_alt))
        conn.execute("INSERT INTO cuadrilla_capacidades (cuadrilla_id, capacidad_id) VALUES (%s, %s)", (sq_no_cap, cap_elec))
        conn.execute("INSERT INTO cuadrilla_miembros (cuadrilla_id, usuario_id, es_lider) VALUES (%s, %s, TRUE)", (sq_ok, leader_id))
        conn.execute("INSERT INTO cuadrilla_miembros (cuadrilla_id, usuario_id, es_lider) VALUES (%s, %s, TRUE)", (sq_ok2, other_crew_id))

    return {
        "cat_id": cat_id, "prio_id": prio_id, "zone_id": zone_id,
        "area_alum": area_alum, "area_vias": area_vias,
        "cap_elec": cap_elec, "cap_alt": cap_alt,
        "sq_ok": sq_ok, "sq_ok2": sq_ok2, "sq_bad_area": sq_bad_area,
        "sq_no_cap": sq_no_cap, "sq_inactiva": sq_inactiva,
        "leader_id": leader_id, "leader_email": leader_email,
        "other_crew_id": other_crew_id, "other_crew_email": other_crew_email,
    }


def future_iso(days: int = 2) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


def test_create_order_derives_priority_and_assigns_compatible_squad(ordenes_db):
    db_url, _ = ordenes_db
    env = seed_operativo(db_url)
    _, cit_email = seed_account(db_url, "ciudadano")
    _, staff_email = seed_account(db_url, "funcionario")

    with client() as c_cit, client() as c_staff:
        assert login(c_cit, cit_email, QA_BROWSER).status_code == 201
        rep_id = c_cit.post(
            REPORTS, headers=QA_BROWSER,
            data={"ubicacion_texto": "Av 30 de Agosto # 40-10", "descripcion": "Luminaria caída en separador."},
        ).json()["id"]

        assert login(c_staff, staff_email, QA_BROWSER).status_code == 201

        # Cannot create order before report has priority
        no_prio = c_staff.post(
            ORD, headers=QA_BROWSER,
            json={"reporte_id": rep_id, "fecha_objetivo": future_iso(), "recursos_requeridos": "Canasta elevadora"},
        )
        assert no_prio.status_code == 422

        # Classify report with priority Alta
        assert c_staff.patch(
            f"{REPORTS}/{rep_id}/clasificacion", headers=QA_BROWSER,
            json={"categoria_id": str(env["cat_id"]), "prioridad_id": str(env["prio_id"]), "zona_id": str(env["zone_id"])},
        ).status_code == 200

        # Create order
        created = c_staff.post(
            ORD, headers=QA_BROWSER,
            json={
                "reporte_id": rep_id,
                "fecha_objetivo": future_iso(),
                "recursos_requeridos": "Escalera dieléctrica y luminaria 100W",
                "area_responsable_id": str(env["area_alum"]),
                "capacidad_ids": [str(env["cap_elec"]), str(env["cap_alt"])],
                "actividades": [{"titulo": "Reemplazo de luminaria", "descripcion": "Verificar acometida"}],
                "observacion": "Orden inicial",
            },
        )
        assert created.status_code == 201, created.text
        order = created.json()
        assert order["codigo"].startswith("ORD-")
        assert order["prioridad_id"] == str(env["prio_id"])
        assert order["prioridad_nombre"] == "Alta"
        assert order["estado_codigo"] == "creada"
        assert len(order["actividades"]) == 1
        assert [h["operacion"] for h in order["historial"]] == ["creacion"]

        # Compatibility endpoint identifies compatible and incompatible squads
        comp = c_staff.get(f"{ORD}/{order['id']}/cuadrillas-compatibles", headers=QA_BROWSER).json()
        by_id = {item["id"]: item for item in comp["items"]}
        assert by_id[str(env["sq_ok"])]["compatible"] is True
        assert by_id[str(env["sq_bad_area"])]["compatible"] is False
        assert by_id[str(env["sq_no_cap"])]["compatible"] is False
        assert by_id[str(env["sq_inactiva"])]["compatible"] is False

        # Assign compatible squad
        assigned = c_staff.patch(
            f"{ORD}/{order['id']}/asignacion", headers=QA_BROWSER,
            json={"cuadrilla_id": str(env["sq_ok"]), "observacion": "Asignada a turno mañana"},
        )
        assert assigned.status_code == 200, assigned.text
        body = assigned.json()
        assert body["cuadrilla_id"] == str(env["sq_ok"])
        assert body["responsable_id"] == str(env["leader_id"])
        assert body["estado_codigo"] == "asignada"
        assert [h["operacion"] for h in body["historial"]] == ["creacion", "asignacion"]

        # Report is NOT closed by creating/assigning order
        rep_detail = c_staff.get(f"{REPORTS}/{rep_id}", headers=QA_BROWSER).json()
        assert rep_detail["estado_codigo"] == "clasificado"
        assert "orden_creada" in [h["operacion"] for h in rep_detail["historial"]]
        assert "orden_asignada" in [h["operacion"] for h in rep_detail["historial"]]


def test_reject_order_without_report_invalid_date_and_incompatible_squads(ordenes_db):
    db_url, _ = ordenes_db
    env = seed_operativo(db_url)
    _, cit_email = seed_account(db_url, "ciudadano")
    _, staff_email = seed_account(db_url, "funcionario")

    with client() as c_cit, client() as c_staff:
        assert login(c_cit, cit_email, QA_BROWSER).status_code == 201
        rep_id = c_cit.post(
            REPORTS, headers=QA_BROWSER,
            data={"ubicacion_texto": "Calle 19 # 7-10", "descripcion": "Poste inclinado en esquina."},
        ).json()["id"]

        assert login(c_staff, staff_email, QA_BROWSER).status_code == 201
        assert c_staff.patch(
            f"{REPORTS}/{rep_id}/clasificacion", headers=QA_BROWSER,
            json={"categoria_id": str(env["cat_id"]), "prioridad_id": str(env["prio_id"])},
        ).status_code == 200

        # Non-existent report -> 404 (RR-06)
        assert c_staff.post(
            ORD, headers=QA_BROWSER,
            json={"reporte_id": str(uuid4()), "fecha_objetivo": future_iso(), "recursos_requeridos": "Grúa"},
        ).status_code == 404

        # Past target date -> 422
        assert c_staff.post(
            ORD, headers=QA_BROWSER,
            json={"reporte_id": rep_id, "fecha_objetivo": future_iso(-2), "recursos_requeridos": "Grúa"},
        ).status_code == 422

        # Short/empty resources -> 422
        assert c_staff.post(
            ORD, headers=QA_BROWSER,
            json={"reporte_id": rep_id, "fecha_objetivo": future_iso(), "recursos_requeridos": "ab"},
        ).status_code == 422

        order_id = c_staff.post(
            ORD, headers=QA_BROWSER,
            json={
                "reporte_id": rep_id,
                "fecha_objetivo": future_iso(),
                "recursos_requeridos": "Escalera y herramientas",
                "area_responsable_id": str(env["area_alum"]),
                "capacidad_ids": [str(env["cap_elec"]), str(env["cap_alt"])],
            },
        ).json()["id"]

        # Incompatible area, missing capacity, inactive squad -> 422 (RR-07)
        for bad_sq in (env["sq_bad_area"], env["sq_no_cap"], env["sq_inactiva"]):
            res = c_staff.patch(
                f"{ORD}/{order_id}/asignacion", headers=QA_BROWSER,
                json={"cuadrilla_id": str(bad_sq)},
            )
            assert res.status_code == 422


def test_mobile_squad_contract_and_permissions(ordenes_db):
    db_url, _ = ordenes_db
    env = seed_operativo(db_url)
    _, cit_email = seed_account(db_url, "ciudadano")
    _, staff_email = seed_account(db_url, "funcionario")

    with client() as anon, client() as c_cit, client() as c_staff, client() as c_mob1, client() as c_mob2:
        assert anon.get(ORD, headers=QA_BROWSER).status_code == 401
        assert login(c_cit, cit_email, QA_BROWSER).status_code == 201
        assert c_cit.get(ORD, headers=QA_BROWSER).status_code == 403

        rep_id = c_cit.post(
            REPORTS, headers=QA_BROWSER,
            data={"ubicacion_texto": "Carrera 8 # 21-15", "descripcion": "Falla en luminaria del parque."},
        ).json()["id"]

        assert login(c_staff, staff_email, QA_BROWSER).status_code == 201
        assert c_staff.get(f"{ORD}/mias", headers=QA_BROWSER).status_code == 403
        assert c_staff.patch(
            f"{REPORTS}/{rep_id}/clasificacion", headers=QA_BROWSER,
            json={"categoria_id": str(env["cat_id"]), "prioridad_id": str(env["prio_id"])},
        ).status_code == 200

        order_id = c_staff.post(
            ORD, headers=QA_BROWSER,
            json={
                "reporte_id": rep_id,
                "fecha_objetivo": future_iso(),
                "recursos_requeridos": "Kit eléctrico",
                "area_responsable_id": str(env["area_alum"]),
                "cuadrilla_id": str(env["sq_ok"]),
            },
        ).json()["id"]

        # Squad 1 member on mobile sees ONLY their assigned order
        mob_qa = {**MOBILE, "X-SGIP-QA-Canal": QA_MOBILE}
        mob1_tok = login(c_mob1, env["leader_email"], mob_qa).json()["token"]
        mine = c_mob1.get(f"{ORD}/mias", headers={**mob_qa, **bearer(mob1_tok)})
        assert mine.status_code == 200
        assert [o["id"] for o in mine.json()["items"]] == [order_id]
        assert c_mob1.get(f"{ORD}/mias/{order_id}", headers={**mob_qa, **bearer(mob1_tok)}).status_code == 200

        # Squad 2 member on mobile cannot see Squad 1's order (403)
        mob2_tok = login(c_mob2, env["other_crew_email"], mob_qa).json()["token"]
        assert c_mob2.get(f"{ORD}/mias", headers={**mob_qa, **bearer(mob2_tok)}).json()["items"] == []
        assert c_mob2.get(f"{ORD}/mias/{order_id}", headers={**mob_qa, **bearer(mob2_tok)}).status_code == 403


def test_concurrency_and_migration_008_rollback(ordenes_db):
    db_url, _ = ordenes_db
    # Clean rollback on empty 009 -> 008
    migrate(db_url, "009_operacion_cuadrillas.down.sql")
    migrate(db_url, "008_ordenes_trabajo.down.sql")
    migrate(db_url, "008_ordenes_trabajo.up.sql")
    migrate(db_url, "009_operacion_cuadrillas.up.sql")

    env = seed_operativo(db_url)
    _, cit_email = seed_account(db_url, "ciudadano")
    _, staff1_email = seed_account(db_url, "funcionario")
    _, staff2_email = seed_account(db_url, "funcionario")

    with client() as c_cit, client() as c1, client() as c2:
        assert login(c_cit, cit_email, QA_BROWSER).status_code == 201
        rep_id = c_cit.post(
            REPORTS, headers=QA_BROWSER,
            data={"ubicacion_texto": "Av Circunvalar # 12-30", "descripcion": "Poste sin energía."},
        ).json()["id"]

        assert login(c1, staff1_email, QA_BROWSER).status_code == 201
        assert login(c2, staff2_email, QA_BROWSER).status_code == 201
        assert c1.patch(
            f"{REPORTS}/{rep_id}/clasificacion", headers=QA_BROWSER,
            json={"categoria_id": str(env["cat_id"]), "prioridad_id": str(env["prio_id"])},
        ).status_code == 200

        order_id = c1.post(
            ORD, headers=QA_BROWSER,
            json={
                "reporte_id": rep_id,
                "fecha_objetivo": future_iso(),
                "recursos_requeridos": "Luminaria LED",
                "area_responsable_id": str(env["area_alum"]),
            },
        ).json()["id"]

        barrier = Barrier(2)

        def do_assign(http_client, sq_id):
            barrier.wait()
            return http_client.patch(
                f"{ORD}/{order_id}/asignacion", headers=QA_BROWSER,
                json={"cuadrilla_id": str(sq_id)},
            ).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(do_assign, c1, env["sq_ok"])
            f2 = pool.submit(do_assign, c2, env["sq_ok2"])
            assert sorted([f1.result(), f2.result()]) == [200, 200]

        detail = c1.get(f"{ORD}/{order_id}", headers=QA_BROWSER).json()
        assert [h["operacion"] for h in detail["historial"]] == ["creacion", "asignacion", "reasignacion"]

    with pytest.raises(psycopg.Error) as exc_info:
        migrate(db_url, "009_operacion_cuadrillas.down.sql")
        migrate(db_url, "008_ordenes_trabajo.down.sql")
    assert exc_info.value.sqlstate == "55000"
