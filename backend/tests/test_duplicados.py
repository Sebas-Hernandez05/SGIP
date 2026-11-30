"""RF-028 y RF-029 con FastAPI, PostgreSQL real y Storage de prueba."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from uuid import uuid4

import psycopg
import pytest

from test_reportes import BASE as REPORTS, QA_BROWSER, reports_db, reports_with_duplicates
from test_sessions import MOBILE, QA_MOBILE, WEB, bearer, client, db, login, seed_account

DUP = "/api/v1/duplicados"
T = datetime(2026, 11, 1, 12, tzinfo=timezone.utc)
DECISION = {"decision": "confirmada", "justificacion": "Se verificó que se trata del mismo incidente."}
PNG = b"\x89PNG\r\n\x1a\nfotografia-ficticia-de-prueba"


def catalog(db_url):
    category, distinct_category, zone, distinct_zone = (uuid4() for _ in range(4))
    with psycopg.connect(db_url) as conn:
        conn.execute("INSERT INTO categorias (id,nombre) VALUES (%s,'Alumbrado'),(%s,'Vías')",
                     (category, distinct_category))
        conn.execute("INSERT INTO zonas (id,nombre) VALUES (%s,'Centro'),(%s,'Oriente')",
                     (zone, distinct_zone))
    return category, distinct_category, zone, distinct_zone


def report(db_url, owner, created_at, *, category=None, zone=None):
    rid = uuid4()
    with psycopg.connect(db_url) as conn:
        conn.execute(
            """INSERT INTO reportes (id,codigo,ciudadano_id,ubicacion_texto,descripcion,
                                     categoria_id,zona_id,creado_en)
               VALUES (%s,%s,%s,'Ubicación ficticia','Incidente de prueba',%s,%s,%s)""",
            (rid, "QA-" + rid.hex, owner, category, zone, created_at),
        )
    return rid


def staff(db_url, http):
    actor_id, email = seed_account(db_url, "funcionario")
    assert login(http, email, QA_BROWSER).status_code == 201
    return actor_id


def classify(http, rid, category, zone=None):
    response = http.patch(f"{REPORTS}/{rid}/clasificacion", headers=QA_BROWSER,
                          json={"categoria_id": str(category), "zona_id": str(zone) if zone else None})
    assert response.status_code == 200, response.text
    return response.json()


def candidates(http, state="pendiente", **params):
    response = http.get(DUP, headers=QA_BROWSER, params={"estado": state, **params})
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    return response.json()


def revision(http, rid, payload=DECISION):
    return http.patch(f"{DUP}/{rid}/revision", headers=QA_BROWSER, json=payload)


@pytest.mark.parametrize("delta, eligible", [
    (timedelta(0), True),
    (timedelta(seconds=59, microseconds=999999), True),
    (timedelta(seconds=60), False),
    (timedelta(seconds=60, microseconds=1), False),
])
def test_rn01_uses_strict_creation_interval(reports_with_duplicates, delta, eligible):
    db_url, _ = reports_with_duplicates
    category, _, zone, _ = catalog(db_url)
    citizen, _ = seed_account(db_url)
    older = report(db_url, citizen, T)
    newer = report(db_url, citizen, T + delta)
    with client() as reviewer:
        staff(db_url, reviewer)
        classify(reviewer, newer, category, zone)
        assert candidates(reviewer)["items"] == []
        classify(reviewer, older, category, zone)
        items = candidates(reviewer)["items"]
        if eligible:
            item, = items
            assert item["estado_revision"] == "pendiente" and item["revision"] is None
            assert item["diferencia_segundos"] == pytest.approx(delta.total_seconds(), abs=1e-7)
            assert {item["reporte"]["id"], item["reporte_original"]["id"]} == {str(older), str(newer)}
            if delta:
                assert item["reporte_original"]["id"] == str(older)
        else:
            assert not items


@pytest.mark.parametrize("difference", ["ciudadano", "categoria", "zona", "sin_zona", "sin_categoria"])
def test_candidates_require_same_non_null_classification_and_owner(reports_with_duplicates, difference):
    db_url, _ = reports_with_duplicates
    cat, other_cat, zone, other_zone = catalog(db_url)
    first, _ = seed_account(db_url)
    second, _ = seed_account(db_url) if difference == "ciudadano" else (first, "")
    a = report(db_url, first, T)
    b = report(db_url, second, T + timedelta(seconds=5))
    with client() as reviewer:
        staff(db_url, reviewer)
        classify(reviewer, a, cat, None if difference == "sin_zona" else zone)
        if difference != "sin_categoria":
            classify(reviewer, b, other_cat if difference == "categoria" else cat,
                     None if difference == "sin_zona" else other_zone if difference == "zona" else zone)
        else:
            with psycopg.connect(db_url) as conn:
                conn.execute("UPDATE reportes SET zona_id=%s WHERE id=%s", (zone, b))
        assert candidates(reviewer)["items"] == []


def test_reclassification_reuses_pending_and_preserves_resolutions(reports_with_duplicates):
    db_url, _ = reports_with_duplicates
    cat, different, zone, _ = catalog(db_url)
    citizen, _ = seed_account(db_url)
    a = report(db_url, citizen, T)
    b = report(db_url, citizen, T + timedelta(seconds=1))
    with client() as reviewer:
        actor = staff(db_url, reviewer)
        classify(reviewer, a, cat, zone)
        classify(reviewer, b, cat, zone)
        item, = candidates(reviewer)["items"]
        key = item["id"]
        classify(reviewer, a, different, zone)
        assert candidates(reviewer)["items"] == []
        obsolete = reviewer.get(f"{DUP}/{key}", headers=QA_BROWSER).json()
        assert obsolete["estado_revision"] == "pendiente" and obsolete["vigente"] is False
        assert revision(reviewer, key).status_code == 409

        classify(reviewer, a, cat, zone)
        assert [item["id"] for item in candidates(reviewer)["items"]] == [key]
        discard = {"decision": "descartada", "justificacion": "  Son incidentes distintos.  "}
        res = revision(reviewer, key, discard)
        assert res.status_code == 200, res.text
        result = res.json()
        assert result["revision"]["funcionario_id"] == str(actor)
        assert result["revision"]["justificacion"] == discard["justificacion"].strip()
        assert datetime.fromisoformat(result["revision"]["fecha"]).tzinfo
        assert revision(reviewer, key, discard).json() == result
        assert revision(reviewer, key).status_code == 409
        classify(reviewer, b, different, zone)
        assert candidates(reviewer)["items"] == []
        assert [x["id"] for x in candidates(reviewer, "descartada")["items"]] == [key]
    with psycopg.connect(db_url) as conn:
        events = conn.execute(
            "SELECT reporte_id,actor_id,detalle FROM reporte_historial WHERE operacion='duplicidad_descartada'"
        ).fetchall()
        assert {event[0] for event in events} == {a, b}
        assert all(event[1] == actor and event[2]["deteccion_id"] == key for event in events)


def test_photos_are_optional_and_use_existing_report_authorization(reports_with_duplicates):
    db_url, _ = reports_with_duplicates
    cat, _, zone, _ = catalog(db_url)
    _, email = seed_account(db_url)
    with client() as owner, client() as reviewer:
        assert login(owner, email, WEB).status_code == 201
        a = owner.post(REPORTS, headers=WEB, data={"ubicacion_texto": "Lugar de prueba"},
                       files={"foto": ("imagen.png", PNG, "image/png")})
        b = owner.post(REPORTS, headers=WEB, data={"ubicacion_texto": "Otra esquina",
                       "descripcion": "Reporte ficticio sin fotografía"})
        assert a.status_code == b.status_code == 201
        staff(db_url, reviewer)
        classify(reviewer, a.json()["id"], cat, zone)
        classify(reviewer, b.json()["id"], cat, zone)
        record, = candidates(reviewer)["items"]
        response = reviewer.get(f"{DUP}/{record['id']}", headers=QA_BROWSER)
        assert response.status_code == 200
        result = response.json()
        assert result["reporte_original"]["id"] == a.json()["id"]
        assert result["reporte"]["evidencias"] == []
        picture, = result["reporte_original"]["evidencias"]
        assert picture["nombre_archivo"] == "imagen.png"
        assert set(picture) == {"id", "nombre_archivo", "mime_type"}
        origin_path = f"{REPORTS}/{a.json()['id']}/evidencias/{picture['id']}"
        assert reviewer.get(origin_path, headers=QA_BROWSER).content == PNG
        assert reviewer.get(f"{REPORTS}/{b.json()['id']}/evidencias/{picture['id']}", headers=QA_BROWSER).status_code == 404


def test_duplicados_reject_unauthenticated_wrong_role_or_channel(reports_with_duplicates):
    db_url, _ = reports_with_duplicates
    missing = uuid4()
    with client() as anonymous:
        assert anonymous.get(DUP, headers=QA_BROWSER).status_code == 401
    for role, headers in (("ciudadano", WEB), ("administrador", QA_BROWSER)):
        _, email = seed_account(db_url, role)
        with client() as who:
            assert login(who, email, headers).status_code == 201
            assert who.get(DUP, headers=headers).status_code == 403
            assert who.get(f"{DUP}/{missing}", headers=headers).status_code == 403
            assert who.patch(f"{DUP}/{missing}/revision", json=DECISION, headers=headers).status_code == 403
    _, email = seed_account(db_url, "cuadrilla")
    mobile = {**MOBILE, "X-SGIP-QA-Canal": QA_MOBILE}
    with client() as who:
        granted = login(who, email, mobile)
        assert granted.status_code == 201
        assert who.get(DUP, headers=bearer(granted.json()["token"], mobile)).status_code == 403
    with client() as reviewer:
        staff(db_url, reviewer)
        assert reviewer.get(DUP, headers=WEB).status_code == 403
        assert reviewer.get(f"{DUP}/{missing}", headers=QA_BROWSER).status_code == 404
        assert revision(reviewer, missing).status_code == 404


def test_concurrent_classification_and_review_create_one_auditable_decision(reports_with_duplicates):
    db_url, _ = reports_with_duplicates
    cat, _, zone, _ = catalog(db_url)
    citizen, _ = seed_account(db_url)
    left = report(db_url, citizen, T)
    right = report(db_url, citizen, T + timedelta(seconds=1))
    with client() as first, client() as second, ThreadPoolExecutor(2) as pool:
        actor_a, actor_b = staff(db_url, first), staff(db_url, second)
        rendezvous = Barrier(2)

        def on_same_start(fn, *args):
            rendezvous.wait(timeout=10)
            return fn(*args)

        classified = [pool.submit(on_same_start, classify, first, left, cat, zone),
                      pool.submit(on_same_start, classify, second, right, cat, zone)]
        for result in classified:
            result.result(timeout=15)
        summary, = candidates(first, limite=1)["items"]
        assert not candidates(first, limite=1)["hay_mas"]
        key = summary["id"]
        invalid = revision(first, key, {"decision": "confirmada", "justificacion": "  "})
        assert invalid.status_code == 422
        decisions = [DECISION, {"decision": "descartada", "justificacion": "Incidentes diferentes."}]
        submitted = [pool.submit(on_same_start, revision, staff_http, key, payload)
                     for staff_http, payload in zip((first, second), decisions)]
        done = [job.result(timeout=15) for job in submitted]
        assert sorted(x.status_code for x in done) == [200, 409]
        winner_index = next(i for i, result in enumerate(done) if result.status_code == 200)
        result = done[winner_index].json()
        winner = (actor_a, actor_b)[winner_index]
        assert result["revision"]["funcionario_id"] == str(winner)
        assert result["estado_revision"] == decisions[winner_index]["decision"]
        assert revision((first, second)[winner_index], key, decisions[winner_index]).json() == result
        assert candidates(first)["items"] == []
    operation = "duplicidad_" + result["estado_revision"]
    with psycopg.connect(db_url) as conn:
        latest = conn.execute(
            "SELECT reporte_id,actor_id,operacion,detalle FROM reporte_historial WHERE operacion LIKE 'duplicidad_%'"
        ).fetchall()
        assert {(rid, actor, op) for rid, actor, op, _ in latest} == {(left, winner, operation), (right, winner, operation)}
        assert all(row[3]["justificacion"] == result["revision"]["justificacion"] for row in latest)
        assert conn.execute("SELECT estado_codigo FROM reportes WHERE id=ANY(%s)", ([left, right],)).fetchall() == [
            ("clasificado",), ("clasificado",),
        ]
