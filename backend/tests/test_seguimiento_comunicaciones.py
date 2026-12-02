"""Acceptance for the internal inbox and ratified reopening workflow."""

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
import pytest

from test_ordenes import seed_operativo
from test_reportes import BASE as REPORTES, QA_BROWSER
from test_sessions import MOBILE, ORIGIN, QA_MOBILE, QA_WEB, bearer, client, login, migrate, seed_account

INBOX = "/api/v1/notificaciones"
MIGRATIONS = Path(__file__).parents[1] / "migrations"
UP = "010_seguimiento_comunicaciones.up.sql"
DOWN = "010_seguimiento_comunicaciones.down.sql"


@pytest.fixture
def seguimiento_db(monkeypatch):
    base = os.getenv("TEST_DATABASE_URL")
    if not base:
        pytest.skip("Requiere TEST_DATABASE_URL en una base desechable de PostgreSQL")
    schema = f"seguimiento_{uuid4().hex}"
    db_url = make_conninfo(**(conninfo_to_dict(base) | {"options": f"-csearch_path={schema},public"}))
    with psycopg.connect(base, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    try:
        for file in sorted(MIGRATIONS.glob("00[1-9]_*.up.sql")):
            migrate(db_url, file.name)
        for name, value in {
            "DATABASE_URL": db_url, "APP_ENV": "qa", "CORS_ORIGINS": ORIGIN,
            "SGIP_QA_WEB_KEY": QA_WEB, "SGIP_QA_MOVIL_KEY": QA_MOBILE,
        }.items():
            monkeypatch.setenv(name, value)
        yield db_url
    finally:
        with psycopg.connect(base, autocommit=True) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def create_report(email):
    with client() as owner:
        assert login(owner, email, QA_BROWSER).status_code == 201
        result = owner.post(REPORTES, headers=QA_BROWSER,
                            data={"ubicacion_texto": "Parque ficticio", "descripcion": "Luminaria apagada."})
        assert result.status_code == 201, result.text
        return result.json()


def test_migration_reverts_empty_features_without_removing_prior_reports(seguimiento_db):
    _, email = seed_account(seguimiento_db)
    report = create_report(email)
    migrate(seguimiento_db, UP)
    migrate(seguimiento_db, DOWN)
    with psycopg.connect(seguimiento_db) as conn:
        assert conn.execute("SELECT codigo FROM reportes WHERE id = %s", (report["id"],)).fetchone()[0] == report["codigo"]
        assert conn.execute("SELECT to_regclass('notificaciones')").fetchone()[0] is None
    migrate(seguimiento_db, UP)


def test_transition_notifies_owner_once_and_inbox_has_recipient_isolation(seguimiento_db):
    migrate(seguimiento_db, UP)
    catalog = seed_operativo(seguimiento_db)
    owner_id, owner_email = seed_account(seguimiento_db)
    other_id, other_email = seed_account(seguimiento_db)
    _, outsider_email = seed_account(seguimiento_db)
    _, staff_email = seed_account(seguimiento_db, "funcionario")
    report = create_report(owner_email)
    with client() as staff:
        assert login(staff, staff_email, QA_BROWSER).status_code == 201
        for _ in range(2):
            assert staff.patch(f"{REPORTES}/{report['id']}/clasificacion", headers=QA_BROWSER,
                               json={"categoria_id": str(catalog["cat_id"])}).status_code == 200

    with psycopg.connect(seguimiento_db) as conn:
        args = ("prueba:multi", "CAMBIO_ESTADO", "Aviso común", report["id"], None, [owner_id, other_id, owner_id])
        aviso = conn.execute("SELECT crear_notificacion_interna(%s,%s,%s,%s,%s,%s)", args).fetchone()[0]
        same = conn.execute("SELECT crear_notificacion_interna(%s,%s,%s,%s,%s,%s)",
                            (*args[:2], "Texto repetido", *args[3:5], [owner_id])).fetchone()[0]
        assert same == aviso
        assert conn.execute("SELECT count(*) FROM notificacion_destinatarios WHERE notificacion_id=%s",
                            (aviso,)).fetchone()[0] == 2
        assert conn.execute("SELECT mensaje FROM notificaciones WHERE id=%s", (aviso,)).fetchone()[0] == "Aviso común"

    with client() as owner, client() as other, client() as outsider, client() as anonymous:
        assert login(owner, owner_email, QA_BROWSER).status_code == 201
        assert login(other, other_email, QA_BROWSER).status_code == 201
        assert login(outsider, outsider_email, QA_BROWSER).status_code == 201
        assert anonymous.get(INBOX, headers=QA_BROWSER).status_code == 401
        assert outsider.post(f"{INBOX}/{aviso}/leer", headers=QA_BROWSER).status_code == 404
        items = owner.get(INBOX, headers=QA_BROWSER).json()
        assert items["total_no_leidas"] == 2
        assert len([n for n in items["items"] if n["id"] != str(aviso) and n["tipo"] == "CAMBIO_ESTADO"]) == 1
        assert owner.get(INBOX, headers=QA_BROWSER, params={"limite": 1}).json()["hay_mas"]
        first = owner.post(f"{INBOX}/{aviso}/leer", headers=QA_BROWSER)
        second = owner.post(f"{INBOX}/{aviso}/leer", headers=QA_BROWSER)
        assert first.status_code == second.status_code == 200
        assert first.json()["leida_en"] == second.json()["leida_en"]
        assert other.get(INBOX, headers=QA_BROWSER).json()["items"][0]["leida_en"] is None
        filtered = owner.get(INBOX, headers=QA_BROWSER, params={"solo_no_leidas": True}).json()
        assert filtered["total_no_leidas"] == len(filtered["items"]) == 1

    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
        migrate(seguimiento_db, DOWN)


def test_reopening_permissions_concurrency_and_history(seguimiento_db):
    migrate(seguimiento_db, UP)
    _, owner_email = seed_account(seguimiento_db)
    _, outsider_email = seed_account(seguimiento_db)
    staff_id, staff_email = seed_account(seguimiento_db, "funcionario")
    _, admin_email = seed_account(seguimiento_db, "administrador")
    report = create_report(owner_email)
    base = f"{REPORTES}/{report['id']}/reaperturas"
    catalog = seed_operativo(seguimiento_db)
    order_id, activity_id, evidence_id = uuid4(), uuid4(), uuid4()
    with psycopg.connect(seguimiento_db) as conn:
        conn.execute(
            """INSERT INTO ordenes_trabajo
                   (id, codigo, reporte_id, prioridad_id, cuadrilla_id, estado_codigo,
                    creada_por_id, fecha_objetivo, recursos_requeridos)
               VALUES (%s, 'ORD-QA-01', %s, %s, %s, 'finalizada', %s, clock_timestamp(), 'Herramientas')""",
            (order_id, report["id"], catalog["prio_id"], catalog["sq_ok"], staff_id),
        )
        conn.execute(
            """INSERT INTO actividades_orden(id, orden_id, estado_codigo, titulo, inicio_en, cierre_en)
               VALUES (%s, %s, 'finalizada', 'Reparar luminaria', clock_timestamp(), clock_timestamp())""",
            (activity_id, order_id),
        )
        conn.execute(
            """INSERT INTO evidencias(id, actividad_id, momento, subido_por, bucket, object_path,
                                      nombre_archivo, mime_type, tamano_bytes)
               VALUES (%s, %s, 'despues', %s, 'sgip-fixture', 'qa/luz.jpg', 'luz.jpg', 'image/jpeg', 3)""",
            (evidence_id, activity_id, catalog["leader_id"]),
        )
    with client() as mobile:
        h_owner = bearer(login(mobile, owner_email).json()["token"])
        assert mobile.post(base, headers=h_owner, json={"motivo": "Sigue apagada"}).status_code == 409
        with psycopg.connect(seguimiento_db) as conn:
            conn.execute("UPDATE reportes SET estado_codigo='cerrado' WHERE id=%s", (report["id"],))

        ready = Barrier(2)

        def request(motivo):
            ready.wait(timeout=5)
            with client() as http:
                return http.post(base, headers=h_owner, json={"motivo": motivo})

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(request, text) for text in ("Sigue apagada", "La reparación no funcionó")]
            outcomes = [f.result(timeout=15) for f in futures]
        assert sorted(r.status_code for r in outcomes) == [200, 409]
        created = next(r.json() for r in outcomes if r.status_code == 200)
        assert mobile.post(base, headers=h_owner, json={"motivo": created["motivo"]}).json()["id"] == created["id"]
        item = f"{base}/{created['id']}"
        assert mobile.patch(item, headers=h_owner, json={"decision": "APROBADA", "motivo": "Comprobación"}).status_code == 403

    with client() as outsider, client() as staff, client() as admin:
        outsider_headers = bearer(login(outsider, outsider_email).json()["token"])
        assert outsider.get(base, headers=outsider_headers).status_code == 403
        assert login(admin, admin_email, QA_BROWSER).status_code == 201
        assert admin.patch(item, headers=QA_BROWSER, json={"decision": "APROBADA", "motivo": "Comprobación"}).status_code == 403
        assert login(staff, staff_email, QA_BROWSER).status_code == 201
        outcome = {"decision": "APROBADA", "motivo": "La avería persiste"}
        first = staff.patch(item, headers=QA_BROWSER, json=outcome)
        assert first.status_code == 200, first.text
        assert staff.patch(item, headers=QA_BROWSER, json=outcome).json() == first.json()
        assert staff.patch(item, headers=QA_BROWSER,
                           json={"decision": "RECHAZADA", "motivo": "Otro criterio"}).status_code == 409

    with psycopg.connect(seguimiento_db) as conn:
        assert conn.execute("SELECT estado_codigo FROM reportes WHERE id=%s", (report["id"],)).fetchone()[0] == "clasificado"
        assert conn.execute("SELECT operacion FROM reporte_historial WHERE reporte_id=%s ORDER BY fecha",
                            (report["id"],)).fetchall() == [
                                ("registro",), ("reapertura_solicitada",), ("reapertura_aprobada",)
                            ]
        assert conn.execute("SELECT count(*) FROM notificaciones WHERE reporte_id=%s", (report["id"],)).fetchone()[0] == 1
        assert conn.execute("SELECT estado_codigo FROM ordenes_trabajo WHERE id=%s", (order_id,)).fetchone() == ("finalizada",)
        assert conn.execute("SELECT estado_codigo FROM actividades_orden WHERE id=%s", (activity_id,)).fetchone() == ("finalizada",)
        assert conn.execute("SELECT actividad_id, momento, object_path FROM evidencias WHERE id=%s",
                            (evidence_id,)).fetchone() == (activity_id, "despues", "qa/luz.jpg")
