"""Tests for squad field operations and evidences (RF-042..RF-047, RR-08, RR-10)."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from uuid import uuid4

import psycopg
import pytest

from app.core.storage import StorageUnavailable, SupabaseStorageClient
from test_ordenes import seed_operativo
from test_reportes import BASE as REPORTS, QA_BROWSER, reports_db, reports_with_duplicates
from test_sessions import MOBILE, QA_MOBILE, bearer, client, db, login, migrate, seed_account

ORD = "/api/v1/ordenes"
PNG = b"\x89PNG\r\n\x1a\nfotografia-campo-ficticia"


@pytest.fixture
def op_db(reports_with_duplicates):
    db_url, stored = reports_with_duplicates
    migrate(db_url, "007_clasificacion_ia.up.sql")
    migrate(db_url, "008_ordenes_trabajo.up.sql")
    migrate(db_url, "009_operacion_cuadrillas.up.sql")
    try:
        yield db_url, stored
    finally:
        with psycopg.connect(db_url, autocommit=True) as conn:
            conn.execute("DROP TABLE IF EXISTS pausas_actividad")
            conn.execute("DELETE FROM evidencias WHERE actividad_id IS NOT NULL")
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


def setup_assigned_order(db_url):
    env = seed_operativo(db_url)
    _, cit_email = seed_account(db_url, "ciudadano")
    _, staff_email = seed_account(db_url, "funcionario")
    future = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()

    with client() as c_cit, client() as c_staff:
        assert login(c_cit, cit_email, QA_BROWSER).status_code == 201
        rep_id = c_cit.post(
            REPORTS, headers=QA_BROWSER,
            data={"ubicacion_texto": "Av 30 de Agosto # 50-10", "descripcion": "Luminaria averiada."},
        ).json()["id"]

        assert login(c_staff, staff_email, QA_BROWSER).status_code == 201
        assert c_staff.patch(
            f"{REPORTS}/{rep_id}/clasificacion", headers=QA_BROWSER,
            json={"categoria_id": str(env["cat_id"]), "prioridad_id": str(env["prio_id"]), "zona_id": str(env["zone_id"])},
        ).status_code == 200

        order = c_staff.post(
            ORD, headers=QA_BROWSER,
            json={
                "reporte_id": rep_id,
                "fecha_objetivo": future,
                "recursos_requeridos": "Escalera y luminaria",
                "area_responsable_id": str(env["area_alum"]),
                "cuadrilla_id": str(env["sq_ok"]),
                "actividades": [{"titulo": "Cambio de luminaria", "descripcion": "Verificar poste"}],
            },
        ).json()
    return env, rep_id, order["id"], order["actividades"][0]["id"]


def test_full_squad_lifecycle_pauses_evidences_and_web_visibility(op_db):
    db_url, stored = op_db
    env, rep_id, orden_id, act_id = setup_assigned_order(db_url)
    _, staff_email = seed_account(db_url, "funcionario")
    mob_qa = {**MOBILE, "X-SGIP-QA-Canal": QA_MOBILE}

    with client() as c_mob, client() as c_other, client() as c_staff:
        tok = login(c_mob, env["leader_email"], mob_qa).json()["token"]
        h_mob = {**mob_qa, **bearer(tok)}
        tok_other = login(c_other, env["other_crew_email"], mob_qa).json()["token"]
        h_other = {**mob_qa, **bearer(tok_other)}

        # Cannot start activity before accepting order
        assert c_mob.post(f"{ORD}/mias/{orden_id}/actividades/{act_id}/iniciar", headers=h_mob).status_code == 409

        # Other squad cannot accept or operate foreign order (403)
        assert c_other.post(f"{ORD}/mias/{orden_id}/aceptar", headers=h_other).status_code == 403

        # Accept order (and idempotent retry)
        acc = c_mob.post(f"{ORD}/mias/{orden_id}/aceptar", headers=h_mob)
        assert acc.status_code == 200
        assert acc.json()["estado_codigo"] == "aceptada"
        assert c_mob.post(f"{ORD}/mias/{orden_id}/aceptar", headers=h_mob).status_code == 200

        # Cannot pause or resume before starting
        assert c_mob.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/pausar", headers=h_mob, json={"motivo": "Lluvia"}
        ).status_code == 409
        assert c_mob.post(f"{ORD}/mias/{orden_id}/actividades/{act_id}/reanudar", headers=h_mob).status_code == 409

        # Upload 'antes' evidence
        ev1 = c_mob.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/evidencias",
            headers=h_mob,
            data={"momento": "antes"},
            files={"foto": ("antes.png", PNG, "image/png")},
        )
        assert ev1.status_code == 201, ev1.text
        assert ev1.json()["momento"] == "antes"

        # Start activity
        started = c_mob.post(f"{ORD}/mias/{orden_id}/actividades/{act_id}/iniciar", headers=h_mob)
        assert started.status_code == 200
        assert started.json()["estado_codigo"] == "en_proceso"
        assert started.json()["actividades"][0]["estado_codigo"] == "en_proceso"

        # Upload 'durante' evidence
        ev2 = c_mob.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/evidencias",
            headers=h_mob,
            data={"momento": "durante"},
            files={"foto": ("durante.png", PNG, "image/png")},
        )
        assert ev2.status_code == 201

        # Pause & resume
        paused = c_mob.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/pausar",
            headers=h_mob,
            json={"motivo": "Lluvia intensa en el sector"},
        )
        assert paused.status_code == 200
        assert paused.json()["estado_codigo"] == "pausada"
        assert paused.json()["actividades"][0]["pausas"][0]["motivo"] == "Lluvia intensa en el sector"

        # Cannot finish while paused
        assert c_mob.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/finalizar",
            headers=h_mob,
            json={"observacion": "Intento inválido"},
        ).status_code == 409

        resumed = c_mob.post(f"{ORD}/mias/{orden_id}/actividades/{act_id}/reanudar", headers=h_mob)
        assert resumed.status_code == 200
        assert resumed.json()["estado_codigo"] == "en_proceso"
        assert resumed.json()["actividades"][0]["pausas"][0]["reanudacion_en"] is not None

        # Upload 'despues' evidence & finish
        ev3 = c_mob.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/evidencias",
            headers=h_mob,
            data={"momento": "despues"},
            files={"foto": ("despues.png", PNG, "image/png")},
        )
        assert ev3.status_code == 201

        finished = c_mob.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/finalizar",
            headers=h_mob,
            json={"observacion": "Luminaria reemplazada y encendida."},
        )
        assert finished.status_code == 200
        assert finished.json()["estado_codigo"] == "finalizada"
        assert finished.json()["actividades"][0]["estado_codigo"] == "finalizada"

        # Cannot modify or upload evidence to finalized activity
        assert c_mob.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/pausar",
            headers=h_mob,
            json={"motivo": "Tardío"},
        ).status_code == 409
        assert c_mob.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/evidencias",
            headers=h_mob,
            data={"momento": "despues"},
            files={"foto": ("extra.png", PNG, "image/png")},
        ).status_code == 409

        # Web staff sees full progress, pauses, evidences, and downloads photo; report NOT closed
        assert login(c_staff, staff_email, QA_BROWSER).status_code == 201
        web_detail = c_staff.get(f"{ORD}/{orden_id}", headers=QA_BROWSER).json()
        assert len(web_detail["actividades"][0]["evidencias"]) == 3
        assert len(web_detail["actividades"][0]["pausas"]) == 1
        dl = c_staff.get(f"{ORD}/{orden_id}/evidencias/{ev1.json()['id']}", headers=QA_BROWSER)
        assert dl.status_code == 200
        assert dl.content == PNG
        assert dl.headers["cache-control"] == "no-store"

        rep_detail = c_staff.get(f"{REPORTS}/{rep_id}", headers=QA_BROWSER).json()
        assert rep_detail["estado_codigo"] == "clasificado"


def test_evidence_storage_failure_and_concurrent_acceptance(op_db, monkeypatch):
    db_url, stored = op_db
    env, _, orden_id, act_id = setup_assigned_order(db_url)
    mob_qa = {**MOBILE, "X-SGIP-QA-Canal": QA_MOBILE}

    # Add second member to same squad for concurrency test
    m2_id, m2_email = seed_account(db_url, "cuadrilla")
    with psycopg.connect(db_url) as conn:
        conn.execute("INSERT INTO cuadrilla_miembros (cuadrilla_id, usuario_id, es_lider) VALUES (%s, %s, FALSE)", (env["sq_ok"], m2_id))

    with client() as c1, client() as c2:
        t1 = login(c1, env["leader_email"], mob_qa).json()["token"]
        t2 = login(c2, m2_email, mob_qa).json()["token"]
        h1 = {**mob_qa, **bearer(t1)}
        h2 = {**mob_qa, **bearer(t2)}

        barrier = Barrier(2)

        def do_accept(cli, hdr):
            barrier.wait()
            return cli.post(f"{ORD}/mias/{orden_id}/aceptar", headers=hdr).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(do_accept, c1, h1)
            f2 = pool.submit(do_accept, c2, h2)
            assert sorted([f1.result(), f2.result()]) == [200, 409]

        # Storage failure returns 503 and leaves 0 orphan evidences
        def fail_upload(self, object_path, content, mime_type):
            raise StorageUnavailable("down")

        monkeypatch.setattr(SupabaseStorageClient, "upload_object", fail_upload)
        fail_res = c1.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/evidencias",
            headers=h1,
            data={"momento": "antes"},
            files={"foto": ("fail.png", PNG, "image/png")},
        )
        assert fail_res.status_code == 503
        assert len(stored) == 0


def test_migration_009_rollback_and_protection(op_db):
    db_url, _ = op_db
    migrate(db_url, "009_operacion_cuadrillas.down.sql")
    migrate(db_url, "009_operacion_cuadrillas.up.sql")

    env, _, orden_id, _ = setup_assigned_order(db_url)
    mob_qa = {**MOBILE, "X-SGIP-QA-Canal": QA_MOBILE}
    with client() as c_mob:
        tok = login(c_mob, env["leader_email"], mob_qa).json()["token"]
        assert c_mob.post(f"{ORD}/mias/{orden_id}/aceptar", headers={**mob_qa, **bearer(tok)}).status_code == 200

    with pytest.raises(psycopg.Error) as exc_info:
        migrate(db_url, "009_operacion_cuadrillas.down.sql")
    assert exc_info.value.sqlstate == "55000"
