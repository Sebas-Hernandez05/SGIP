"""RF-050 acceptance for explicit resolution, closure and the owner's notice."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import psycopg

from test_operacion_cuadrillas import setup_assigned_order
from test_ordenes import ORD, future_iso, seed_operativo
from test_reportes import BASE as REPORTES, QA_BROWSER
from test_seguimiento_comunicaciones import INBOX, UP, create_report, seguimiento_db
from test_sessions import MOBILE, QA_MOBILE, WEB, bearer, client, login, migrate, seed_account

VERIFICADA = {"verificada": True}


def classify(staff, report_id, catalog, estado=None):
    return staff.patch(
        f"{REPORTES}/{report_id}/clasificacion",
        headers=QA_BROWSER,
        json={
            "categoria_id": str(catalog["cat_id"]),
            "prioridad_id": str(catalog["prio_id"]),
            **({"estado_codigo": estado} if estado else {}),
        },
    )


def test_resolution_and_closure_require_explicit_verified_staff_action(seguimiento_db):
    migrate(seguimiento_db, UP)
    catalog = seed_operativo(seguimiento_db)
    owner_id, owner_email = seed_account(seguimiento_db)
    _, other_email = seed_account(seguimiento_db)
    _, staff_email = seed_account(seguimiento_db, "funcionario")
    _, admin_email = seed_account(seguimiento_db, "administrador")
    report_id = create_report(owner_email)["id"]
    base = f"{REPORTES}/{report_id}/seguimiento"
    order = {"reporte_id": report_id, "fecha_objetivo": future_iso(), "recursos_requeridos": "Escalera"}

    with client() as staff, client() as owner, client() as other, client() as admin:
        assert login(staff, staff_email, QA_BROWSER).status_code == 201
        assert login(owner, owner_email, QA_BROWSER).status_code == 201
        assert login(other, other_email, QA_BROWSER).status_code == 201
        assert login(admin, admin_email, QA_BROWSER).status_code == 201

        assert staff.post(f"{base}/resolver", headers=QA_BROWSER, json=VERIFICADA).status_code == 409
        assert staff.post(f"{base}/cerrar", headers=QA_BROWSER, json=VERIFICADA).status_code == 409
        assert classify(staff, report_id, catalog, "resuelto").status_code == 422
        assert classify(staff, report_id, catalog, "cerrado").status_code == 422
        assert classify(staff, report_id, catalog).status_code == 200
        assert staff.get(base, headers=QA_BROWSER).json()["puede_confirmar_resolucion"]
        assert admin.post(f"{base}/resolver", headers=QA_BROWSER, json=VERIFICADA).status_code == 403
        assert owner.post(f"{base}/resolver", headers=QA_BROWSER, json=VERIFICADA).status_code == 403
        assert staff.post(f"{base}/resolver", headers=WEB, json=VERIFICADA).status_code == 403
        assert staff.post(f"{base}/cerrar", headers=QA_BROWSER, json=VERIFICADA).status_code == 409
        for body in ({}, {"verificada": False}, {"verificada": 1}):
            assert staff.post(f"{base}/resolver", headers=QA_BROWSER, json=body).status_code == 422

        for _ in range(2):
            resolved = staff.post(f"{base}/resolver", headers=QA_BROWSER, json=VERIFICADA)
            assert resolved.status_code == 200, resolved.text
            assert resolved.json() == {"estado_codigo": "resuelto"}
        assert staff.get(base, headers=QA_BROWSER).json()["puede_cerrar"]
        assert staff.post(ORD, headers=QA_BROWSER, json=order).status_code == 409
        assert classify(staff, report_id, catalog, "clasificado").status_code == 422
        assert not any(item["tipo"] == "CIERRE" for item in owner.get(INBOX, headers=QA_BROWSER).json()["items"])

        assert owner.post(f"{base}/cerrar", headers=QA_BROWSER, json=VERIFICADA).status_code == 403
        assert staff.post(f"{base}/cerrar", headers=QA_BROWSER, json={"verificada": False}).status_code == 422
        for _ in range(2):
            closed = staff.post(f"{base}/cerrar", headers=QA_BROWSER, json=VERIFICADA)
            assert closed.status_code == 200, closed.text
            assert closed.json() == {"estado_codigo": "cerrado"}
        assert staff.post(ORD, headers=QA_BROWSER, json=order).status_code == 409
        assert classify(staff, report_id, catalog, "clasificado").status_code == 422
        notices = owner.get(INBOX, headers=QA_BROWSER).json()["items"]
        assert [item["tipo"] for item in notices].count("CIERRE") == 1
        assert other.get(INBOX, headers=QA_BROWSER).json()["items"] == []

    with psycopg.connect(seguimiento_db) as conn:
        history = conn.execute(
            """
            SELECT operacion, estado_anterior, estado_nuevo
            FROM reporte_historial
            WHERE reporte_id = %s AND operacion IN ('resolucion_confirmada', 'reporte_cerrado')
            ORDER BY fecha, id
            """,
            (report_id,),
        ).fetchall()
        assert history == [
            ("resolucion_confirmada", "clasificado", "resuelto"),
            ("reporte_cerrado", "resuelto", "cerrado"),
        ]
        recipients = conn.execute(
            """
            SELECT d.usuario_id, d.estado, d.leida_en
            FROM notificaciones n JOIN notificacion_destinatarios d ON d.notificacion_id = n.id
            WHERE n.reporte_id = %s AND n.tipo = 'CIERRE'
            """,
            (report_id,),
        ).fetchall()
        assert recipients == [(owner_id, "ENVIADA", None)]


def test_finalizing_an_order_does_not_resolve_or_close_its_report(seguimiento_db):
    migrate(seguimiento_db, UP)
    catalog, report_id, order_id, activity_id = setup_assigned_order(seguimiento_db)
    staff_id, staff_email = seed_account(seguimiento_db, "funcionario")
    base = f"{REPORTES}/{report_id}/seguimiento"
    squad = {**MOBILE, "X-SGIP-QA-Canal": QA_MOBILE}

    with client() as staff, client() as mobile:
        assert login(staff, staff_email, QA_BROWSER).status_code == 201
        before = staff.get(base, headers=QA_BROWSER).json()
        assert before["ordenes_pendientes"] == 1
        assert not before["puede_confirmar_resolucion"]
        blocked = staff.post(f"{base}/resolver", headers=QA_BROWSER, json=VERIFICADA)
        assert blocked.status_code == 409
        assert "finalizadas o canceladas" in blocked.json()["detail"]
        assert staff.post(f"{base}/cerrar", headers=QA_BROWSER, json=VERIFICADA).status_code == 409

        # A terminal cancellation does not count as pending.
        with psycopg.connect(seguimiento_db) as conn:
            conn.execute(
                """
                INSERT INTO ordenes_trabajo
                    (codigo, reporte_id, prioridad_id, cuadrilla_id, estado_codigo,
                     creada_por_id, fecha_objetivo, recursos_requeridos)
                VALUES ('ORD-QA-CANCELADA', %s, %s, %s, 'cancelada', %s, clock_timestamp(), 'Escalera')
                """,
                (report_id, catalog["prio_id"], catalog["sq_ok"], staff_id),
            )

        session = login(mobile, catalog["leader_email"], squad)
        assert session.status_code == 201, session.text
        squad_token = bearer(session.json()["token"], squad)
        workflow = f"{ORD}/mias/{order_id}"
        activity = f"{workflow}/actividades/{activity_id}"
        assert mobile.post(f"{workflow}/aceptar", headers=squad_token).status_code == 200
        assert mobile.post(f"{activity}/iniciar", headers=squad_token).status_code == 200
        finished = mobile.post(f"{activity}/finalizar", headers=squad_token, json={"observacion": "Atención verificada"})
        assert finished.status_code == 200, finished.text
        assert finished.json()["estado_codigo"] == "finalizada"
        assert staff.get(f"{REPORTES}/{report_id}", headers=QA_BROWSER).json()["estado_codigo"] == "clasificado"
        after = staff.get(base, headers=QA_BROWSER).json()
        assert after["ordenes_pendientes"] == 0
        assert after["puede_confirmar_resolucion"] and not after["puede_cerrar"]
        assert staff.post(f"{base}/cerrar", headers=QA_BROWSER, json=VERIFICADA).status_code == 409
        assert staff.post(f"{base}/resolver", headers=QA_BROWSER, json=VERIFICADA).status_code == 200
        assert staff.post(f"{base}/cerrar", headers=QA_BROWSER, json=VERIFICADA).status_code == 200


def test_closure_rejects_a_legacy_resolved_report_with_a_pending_order(seguimiento_db):
    migrate(seguimiento_db, UP)
    _, report_id, _, _ = setup_assigned_order(seguimiento_db)
    _, staff_email = seed_account(seguimiento_db, "funcionario")
    base = f"{REPORTES}/{report_id}/seguimiento"
    with psycopg.connect(seguimiento_db) as conn:
        # Before the protected transition, a classifier could assign this state directly.
        conn.execute("UPDATE reportes SET estado_codigo = 'resuelto' WHERE id = %s", (report_id,))

    with client() as staff:
        assert login(staff, staff_email, QA_BROWSER).status_code == 201
        status = staff.get(base, headers=QA_BROWSER).json()
        assert status["ordenes_pendientes"] == 1 and not status["puede_cerrar"]
        closure = staff.post(f"{base}/cerrar", headers=QA_BROWSER, json=VERIFICADA)
        assert closure.status_code == 409
        assert "finalizadas o canceladas" in closure.json()["detail"]
        assert staff.get(f"{REPORTES}/{report_id}", headers=QA_BROWSER).json()["estado_codigo"] == "resuelto"


def test_order_creation_and_resolution_are_serialized(seguimiento_db):
    migrate(seguimiento_db, UP)
    catalog = seed_operativo(seguimiento_db)
    _, owner_email = seed_account(seguimiento_db)
    _, order_email = seed_account(seguimiento_db, "funcionario")
    _, resolve_email = seed_account(seguimiento_db, "funcionario")
    report_id = create_report(owner_email)["id"]
    resolve_url = f"{REPORTES}/{report_id}/seguimiento/resolver"
    barrier = Barrier(2)

    with client() as orders, client() as resolutions:
        assert login(orders, order_email, QA_BROWSER).status_code == 201
        assert login(resolutions, resolve_email, QA_BROWSER).status_code == 201
        assert classify(orders, report_id, catalog).status_code == 200

        def create_order():
            barrier.wait(timeout=8)
            return orders.post(ORD, headers=QA_BROWSER, json={
                "reporte_id": report_id,
                "fecha_objetivo": future_iso(),
                "recursos_requeridos": "Escalera",
            })

        def resolve_report():
            barrier.wait(timeout=8)
            return resolutions.post(resolve_url, headers=QA_BROWSER, json=VERIFICADA)

        with ThreadPoolExecutor(max_workers=2) as pool:
            create = pool.submit(create_order)
            resolve = pool.submit(resolve_report)
            create_result = create.result(timeout=20)
            resolve_result = resolve.result(timeout=20)

    statuses = create_result.status_code, resolve_result.status_code
    assert statuses in {(201, 409), (409, 200)}, (create_result.text, resolve_result.text)
    with psycopg.connect(seguimiento_db) as conn:
        state, pending = conn.execute(
            """
            SELECT r.estado_codigo, count(o.id)
            FROM reportes r LEFT JOIN ordenes_trabajo o ON o.reporte_id = r.id
              AND o.estado_codigo NOT IN ('finalizada', 'cancelada')
            WHERE r.id = %s
            GROUP BY r.id
            """,
            (report_id,),
        ).fetchone()
    assert (state, pending) == (("clasificado", 1) if statuses[0] == 201 else ("resuelto", 0))
