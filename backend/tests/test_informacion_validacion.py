"""Integration acceptance for RF-049 and RF-051."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import psycopg

from test_seguimiento_comunicaciones import INBOX, REPORTES, UP, create_report, seguimiento_db
from test_reportes import QA_BROWSER
from test_sessions import MOBILE, bearer, client, login, migrate, seed_account


def test_information_request_is_private_and_accepts_only_one_owner_reply(seguimiento_db):
    migrate(seguimiento_db, UP)
    owner_id, owner_email = seed_account(seguimiento_db)
    _, other_email = seed_account(seguimiento_db)
    staff_id, staff_email = seed_account(seguimiento_db, "funcionario")
    report = create_report(owner_email)
    other_report = create_report(other_email)
    base = f"{REPORTES}/{report['id']}/seguimiento"
    requests = f"{base}/solicitudes-informacion"
    payload = {"id": str(uuid4()), "texto": "  Indica la referencia del poste.  "}
    response_path = f"{requests}/{payload['id']}/respuesta"

    with client() as staff, client() as mobile, client() as outsider, client() as anonymous:
        assert login(staff, staff_email, QA_BROWSER).status_code == 201
        owner = bearer(login(mobile, owner_email).json()["token"])
        other = bearer(login(outsider, other_email).json()["token"])
        assert anonymous.get(base, headers=MOBILE).status_code == 401
        assert outsider.get(base, headers=other).status_code == 403
        assert mobile.post(requests, headers=owner, json=payload).status_code == 403
        assert staff.post(requests, headers=QA_BROWSER, json=payload | {"texto": " "}).status_code == 422
        saved = staff.post(requests, headers=QA_BROWSER, json=payload)
        assert saved.status_code == 200, saved.text
        assert saved.json()["texto"] == payload["texto"].strip()
        assert staff.post(requests, headers=QA_BROWSER, json=payload).json() == saved.json()
        assert staff.post(requests, headers=QA_BROWSER, json=payload | {"texto": "Otro texto"}).status_code == 409
        other_requests = f"{REPORTES}/{other_report['id']}/seguimiento/solicitudes-informacion"
        assert staff.post(other_requests, headers=QA_BROWSER, json=payload).status_code == 409
        assert outsider.post(f"{other_requests}/{payload['id']}/respuesta", headers=other,
                             json={"texto": "Otro reporte"}).status_code == 404
        assert staff.post(response_path, headers=QA_BROWSER, json={"texto": "Personal"}).status_code == 403
        assert outsider.post(response_path, headers=other, json={"texto": "Ajeno"}).status_code == 403
        assert mobile.post(response_path, headers=owner, json={"texto": " "}).status_code == 422
        assert mobile.get(base, headers=owner).json()["solicitudes_informacion"] == [saved.json()]

        ready = Barrier(2)

        def reply(text):
            ready.wait(timeout=5)
            with client() as http:
                return http.post(response_path, headers=owner, json={"texto": text})

        with ThreadPoolExecutor(max_workers=2) as pool:
            pending = [pool.submit(reply, text) for text in ("Poste A-32", "Poste B-27")]
            replies = [future.result(timeout=15) for future in pending]
        assert sorted(result.status_code for result in replies) == [200, 409]
        winner = next(result.json() for result in replies if result.status_code == 200)
        assert mobile.post(response_path, headers=owner, json={"texto": winner["respuesta"]}).json() == winner
        assert staff.get(base, headers=QA_BROWSER).json()["solicitudes_informacion"] == [winner]
        assert outsider.get(INBOX, headers=other).json()["items"] == []
        owner_inbox = mobile.get(INBOX, headers=owner).json()["items"]
        assert [(row["tipo"], row["reporte_id"]) for row in owner_inbox] == [("SOLICITUD_INFORMACION", report["id"])]

    with psycopg.connect(seguimiento_db) as conn:
        assert conn.execute("SELECT estado_codigo FROM reportes WHERE id=%s", (report["id"],)).fetchone() == ("recibido",)
        events = conn.execute(
            """SELECT operacion, actor_id, estado_anterior, estado_nuevo FROM reporte_historial
               WHERE reporte_id=%s AND operacion IN ('informacion_solicitada','informacion_respondida')
               ORDER BY fecha""", (report["id"],),
        ).fetchall()
        assert events == [("informacion_solicitada", staff_id, "recibido", "recibido"),
                          ("informacion_respondida", owner_id, "recibido", "recibido")]


def test_owner_validation_survives_reopening_and_does_not_change_state(seguimiento_db):
    migrate(seguimiento_db, UP)
    owner_id, owner_email = seed_account(seguimiento_db)
    _, other_email = seed_account(seguimiento_db)
    _, staff_email = seed_account(seguimiento_db, "funcionario")
    report = create_report(owner_email)
    base = f"{REPORTES}/{report['id']}/seguimiento"
    endpoint = f"{base}/validacion"
    reopening = f"{REPORTES}/{report['id']}/reaperturas"
    with client() as mobile, client() as outsider, client() as staff:
        owner = bearer(login(mobile, owner_email).json()["token"])
        other = bearer(login(outsider, other_email).json()["token"])
        assert login(staff, staff_email, QA_BROWSER).status_code == 201
        assert mobile.post(endpoint, headers=owner, json={"satisfactoria": False}).status_code == 409
        assert outsider.post(endpoint, headers=other, json={"satisfactoria": False}).status_code == 403
        assert staff.post(endpoint, headers=QA_BROWSER, json={"satisfactoria": False}).status_code == 403
        with psycopg.connect(seguimiento_db) as conn:
            conn.execute("UPDATE reportes SET estado_codigo='cerrado' WHERE id=%s", (report["id"],))
        assert mobile.get(base, headers=owner).json()["puede_valorar"] is True
        assert mobile.post(endpoint, headers=owner, json={"satisfactoria": "false"}).status_code == 422
        saved = mobile.post(endpoint, headers=owner, json={"satisfactoria": False, "comentario": "  Persiste la falla. "})
        assert saved.status_code == 200, saved.text
        assert saved.json()["comentario"] == "Persiste la falla."
        assert mobile.post(endpoint, headers=owner, json={"satisfactoria": False, "comentario": "Persiste la falla."}).json() == saved.json()
        assert mobile.post(endpoint, headers=owner, json={"satisfactoria": True}).status_code == 409
        assert mobile.get(base, headers=owner).json()["puede_valorar"] is False
        assert mobile.get(f"{REPORTES}/{report['id']}", headers=owner).json()["estado_codigo"] == "cerrado"
        assert mobile.get(INBOX, headers=owner).json()["items"] == []
        request = mobile.post(reopening, headers=owner, json={"motivo": "Persiste la falla."})
        assert request.status_code == 200, request.text
        assert staff.patch(f"{reopening}/{request.json()['id']}", headers=QA_BROWSER,
                           json={"decision": "APROBADA", "motivo": "Se reanudará la atención"}).status_code == 200
        assert staff.post(f"{base}/resolver", headers=QA_BROWSER, json={"verificada": True}).status_code == 200
        assert staff.post(f"{base}/cerrar", headers=QA_BROWSER, json={"verificada": True}).status_code == 200
        page = mobile.get(base, headers=owner).json()
        assert page["validacion"] == saved.json()
        assert page["puede_valorar"] is False

    with psycopg.connect(seguimiento_db) as conn:
        assert conn.execute(
            "SELECT ciudadano_id, satisfactoria, comentario FROM validaciones_ciudadanas WHERE reporte_id=%s", (report["id"],),
        ).fetchall() == [(owner_id, False, "Persiste la falla.")]
        assert conn.execute(
            """SELECT estado_anterior, estado_nuevo FROM reporte_historial
               WHERE reporte_id=%s AND operacion='validacion_ciudadana'""", (report["id"],),
        ).fetchall() == [("cerrado", "cerrado")]
