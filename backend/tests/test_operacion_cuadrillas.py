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
    migrate(db_url, "012_evidencias_idempotencia.up.sql")
    try:
        yield db_url, stored
    finally:
        migrate(db_url, "012_evidencias_idempotencia.down.sql")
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


def test_activity_evidence_idempotency_and_failure_recovery(op_db, monkeypatch):
    db_url, stored = op_db
    env, _, orden_id, act_id = setup_assigned_order(db_url)
    mob_qa = {**MOBILE, "X-SGIP-QA-Canal": QA_MOBILE}
    png_alt = b"\x89PNG\r\n\x1a\notra-fotografia-ficticia"

    with client() as c1, client() as c_unauth:
        tok = login(c1, env["leader_email"], mob_qa).json()["token"]
        h1 = {**mob_qa, **bearer(tok)}
        assert c1.post(f"{ORD}/mias/{orden_id}/aceptar", headers=h1).status_code == 200

        _, other_email = seed_account(db_url, "ciudadano")
        other_tok = login(c_unauth, other_email, mob_qa).json()["token"]
        h_other = {**mob_qa, **bearer(other_tok)}

        key1 = str(uuid4())
        # 1. Primera carga satisfactoria con Idempotency-Key
        r1 = c1.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/evidencias",
            headers={**h1, "Idempotency-Key": key1},
            data={"momento": "antes"},
            files={"foto": ("antes.png", PNG, "image/png")},
        )
        assert r1.status_code == 201
        ev_id_1 = r1.json()["id"]
        assert len(stored) == 1

        # 2. Repetición con misma clave (simula pérdida de respuesta HTTP tras persistir)
        r_dup = c1.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/evidencias",
            headers={**h1, "Idempotency-Key": key1},
            data={"momento": "antes"},
            files={"foto": ("antes.png", PNG, "image/png")},
        )
        assert r_dup.status_code == 201
        assert r_dup.json()["id"] == ev_id_1
        assert len(stored) == 1

        # 3. Misma clave con contenido diferente o momento diferente -> 409 Conflict
        assert c1.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/evidencias",
            headers={**h1, "Idempotency-Key": key1},
            data={"momento": "antes"},
            files={"foto": ("antes.png", png_alt, "image/png")},
        ).status_code == 409
        assert c1.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/evidencias",
            headers={**h1, "Idempotency-Key": key1},
            data={"momento": "durante"},
            files={"foto": ("antes.png", PNG, "image/png")},
        ).status_code == 409
        assert len(stored) == 1

        # 4. Usuario no autorizado -> 403
        assert c_unauth.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/evidencias",
            headers={**h_other, "Idempotency-Key": key1},
            data={"momento": "antes"},
            files={"foto": ("antes.png", PNG, "image/png")},
        ).status_code == 403

        # 5. Nueva carga intencionada con clave diferente y mismo contenido -> nueva evidencia
        key2 = str(uuid4())
        r2 = c1.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/evidencias",
            headers={**h1, "Idempotency-Key": key2},
            data={"momento": "antes"},
            files={"foto": ("antes2.png", PNG, "image/png")},
        )
        assert r2.status_code == 201
        assert r2.json()["id"] != ev_id_1
        assert len(stored) == 2

        # 6. Fallo de almacenamiento -> 503 sin huérfanos; reintento con misma clave -> 201
        key3 = str(uuid4())
        orig_upload = SupabaseStorageClient.upload_object
        monkeypatch.setattr(SupabaseStorageClient, "upload_object", lambda *a, **kw: (_ for _ in ()).throw(StorageUnavailable("down")))
        assert c1.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/evidencias",
            headers={**h1, "Idempotency-Key": key3},
            data={"momento": "durante"},
            files={"foto": ("dur.png", PNG, "image/png")},
        ).status_code == 503
        assert len(stored) == 2

        monkeypatch.setattr(SupabaseStorageClient, "upload_object", orig_upload)
        # 7. Fallo de persistencia DB -> limpieza compensatoria en almacenamiento
        from app.repositories.ordenes import OrdenesRepository
        orig_add = OrdenesRepository.add_activity_evidence
        monkeypatch.setattr(OrdenesRepository, "add_activity_evidence", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("db_fail")))
        with pytest.raises(RuntimeError, match="db_fail"):
            c1.post(
                f"{ORD}/mias/{orden_id}/actividades/{act_id}/evidencias",
                headers={**h1, "Idempotency-Key": key3},
                data={"momento": "durante"},
                files={"foto": ("dur.png", PNG, "image/png")},
            )
        assert len(stored) == 2  # Objeto compensado/eliminado

        # Reintento válido con key3 tras recuperarse
        monkeypatch.setattr(OrdenesRepository, "add_activity_evidence", orig_add)
        r3 = c1.post(
            f"{ORD}/mias/{orden_id}/actividades/{act_id}/evidencias",
            headers={**h1, "Idempotency-Key": key3},
            data={"momento": "durante"},
            files={"foto": ("dur.png", PNG, "image/png")},
        )
        assert r3.status_code == 201
        assert len(stored) == 3

        # 8. Repetición concurrente con misma clave
        key4 = str(uuid4())
        barrier = Barrier(2)

        def send_concurrent():
            with client() as c_par:
                barrier.wait(timeout=5)
                return c_par.post(
                    f"{ORD}/mias/{orden_id}/actividades/{act_id}/evidencias",
                    headers={**h1, "Idempotency-Key": key4},
                    data={"momento": "despues"},
                    files={"foto": ("des.png", PNG, "image/png")},
                )

        with ThreadPoolExecutor(max_workers=2) as pool:
            res_a, res_b = [f.result() for f in (pool.submit(send_concurrent), pool.submit(send_concurrent))]
        assert res_a.status_code == 201 and res_b.status_code == 201
        assert res_a.json()["id"] == res_b.json()["id"]
        assert len(stored) == 4

    with psycopg.connect(db_url) as conn:
        ev_count = conn.execute("SELECT count(*) FROM evidencias WHERE actividad_id = %s", (act_id,)).fetchone()[0]
        hist_count = conn.execute(
            "SELECT count(*) FROM historial_orden WHERE orden_id = %s AND operacion = 'evidencia_campo'", (orden_id,)
        ).fetchone()[0]
        assert ev_count == 4
        assert hist_count == 4


def test_migration_012_rollback_and_reapply(op_db):
    db_url, _ = op_db
    migrate(db_url, "012_evidencias_idempotencia.down.sql")
    with psycopg.connect(db_url) as conn:
        cols = conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'evidencias' AND column_name LIKE 'idempotencia%'"
        ).fetchall()
        assert cols == []
    migrate(db_url, "012_evidencias_idempotencia.up.sql")
    with psycopg.connect(db_url) as conn:
        cols = conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'evidencias' AND column_name LIKE 'idempotencia%' ORDER BY column_name"
        ).fetchall()
        assert [c[0] for c in cols] == ["idempotencia_clave", "idempotencia_hash"]


def test_cors_preflight_allows_idempotency_key(monkeypatch):
    import importlib
    from fastapi.testclient import TestClient
    import app.main as main_mod

    monkeypatch.setenv("APP_ENV", "qa")
    monkeypatch.setenv("CORS_ORIGINS", "https://web.example.test")
    importlib.reload(main_mod)
    try:
        with TestClient(main_mod.app) as c:
            res = c.options(
                f"{ORD}/mias/{uuid4()}/actividades/{uuid4()}/evidencias",
                headers={
                    "Origin": "https://web.example.test",
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "Idempotency-Key, Content-Type",
                },
            )
            assert res.status_code == 200
            allowed = res.headers.get("access-control-allow-headers", "").lower()
            assert "idempotency-key" in allowed
    finally:
        monkeypatch.delenv("CORS_ORIGINS", raising=False)
        importlib.reload(main_mod)
