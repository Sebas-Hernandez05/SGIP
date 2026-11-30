"""Tests for Gemini-assisted classification (RF-030..RF-036, CU-06, RR-01, RR-02, RNF-015, RNF-016)."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from uuid import uuid4

import httpx
import psycopg
import pytest

from app.core.gemini import GeminiClassifierClient
from test_reportes import BASE as REPORTS, QA_BROWSER, reports_db, reports_with_duplicates
from test_sessions import MOBILE, QA_MOBILE, bearer, client, db, login, migrate, seed_account

IA = "/api/v1/ia"
DUP = "/api/v1/duplicados"
PNG = b"\x89PNG\r\n\x1a\nfotografia-ficticia-de-prueba"


@pytest.fixture
def ia_db(reports_with_duplicates, monkeypatch):
    db_url, stored = reports_with_duplicates
    migrate(db_url, "007_clasificacion_ia.up.sql")
    monkeypatch.setenv("GEMINI_API_KEY", "test-fake-gemini-key-not-real")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    try:
        yield db_url, stored
    finally:
        with psycopg.connect(db_url, autocommit=True) as conn:
            conn.execute("DROP TABLE IF EXISTS recomendaciones_ia, ejecuciones_ia")
            conn.execute(
                "DELETE FROM reporte_historial WHERE operacion IN ('ia_aceptada', 'ia_modificada', 'ia_rechazada')"
            )
            conn.execute(
                "ALTER TABLE reporte_historial DROP CONSTRAINT IF EXISTS reporte_historial_operacion_check, "
                "ADD CONSTRAINT reporte_historial_operacion_check CHECK (operacion IN ("
                "'registro', 'clasificacion', 'cambio_estado', 'comentario', 'evidencia', "
                "'duplicidad_confirmada', 'duplicidad_descartada'))"
            )


def seed_catalogs(db_url):
    cat1, cat2 = uuid4(), uuid4()
    prio1, prio2 = uuid4(), uuid4()
    zone1 = uuid4()
    with psycopg.connect(db_url) as conn:
        conn.execute(
            "INSERT INTO categorias (id, nombre, descripcion, activo) VALUES "
            "(%s, 'Alumbrado', 'Luminarias y postes', TRUE), "
            "(%s, 'Vías', 'Huecos y calzada', TRUE)",
            (cat1, cat2),
        )
        conn.execute(
            "INSERT INTO prioridades (id, nombre, nivel, descripcion, activo) VALUES "
            "(%s, 'Alta', 3, 'Riesgo prioritario', TRUE), "
            "(%s, 'Media', 2, 'Atención estándar', TRUE)",
            (prio1, prio2),
        )
        conn.execute(
            "INSERT INTO zonas (id, nombre, activo) VALUES (%s, 'Centro', TRUE)",
            (zone1,),
        )
    return {"cat1": cat1, "cat2": cat2, "prio1": prio1, "prio2": prio2, "zone1": zone1}


def mock_gemini_response(monkeypatch, payload_json: str, status_code: int = 200, calls_log: list | None = None):
    def fake_post(url, headers=None, json=None, timeout=None):
        if calls_log is not None:
            calls_log.append({"url": url, "headers": headers, "json": json})
        if status_code != 200:
            return httpx.Response(status_code=status_code, json={"error": {"code": status_code, "message": "err"}})
        return httpx.Response(
            status_code=200,
            json={"candidates": [{"content": {"parts": [{"text": payload_json}]}}]},
        )

    monkeypatch.setattr("app.core.gemini.httpx.post", fake_post)


def test_ai_recommendation_description_and_anonymization(ia_db, monkeypatch):
    db_url, _ = ia_db
    cats = seed_catalogs(db_url)
    _, citizen_email = seed_account(db_url, "ciudadano")
    _, staff_email = seed_account(db_url, "funcionario")

    captured = []
    mock_gemini_response(
        monkeypatch,
        '{"categoria_nombre":"Alumbrado","prioridad_nombre":"Alta","resumen":"Poste apagado en vía principal","justificacion":"La descripción indica falla de luminaria nocturna.","confianza":0.91}',
        calls_log=captured,
    )

    with client() as c_cit, client() as c_staff:
        assert login(c_cit, citizen_email, QA_BROWSER).status_code == 201
        created = c_cit.post(
            REPORTS,
            headers=QA_BROWSER,
            data={
                "ubicacion_texto": "Av. 30 de Agosto # 42-10",
                "latitud": "4.8133",
                "longitud": "-75.6961",
                "descripcion": "Luminaria pública apagada hace tres noches frente al parque.",
            },
        )
        assert created.status_code == 201
        report_id = created.json()["id"]

        assert login(c_staff, staff_email, QA_BROWSER).status_code == 201
        rec_res = c_staff.post(f"{REPORTS}/{report_id}/ia/recomendar", headers=QA_BROWSER)
        assert rec_res.status_code == 201, rec_res.text
        rec = rec_res.json()
        assert rec["decision"] == "PENDIENTE"
        assert rec["categoria_sugerida_id"] == str(cats["cat1"])
        assert rec["prioridad_sugerida_id"] == str(cats["prio1"])
        assert rec["resumen_sugerido"] == "Poste apagado en vía principal"
        assert "luminaria" in rec["justificacion"].lower()

        # Verify report itself is NOT classified autonomously (RR-01, RR-02)
        detail = c_staff.get(f"{REPORTS}/{report_id}", headers=QA_BROWSER).json()
        assert detail["clasificacion_pendiente"] is True
        assert detail["categoria_id"] is None

        # Verify no PII, citizen email, or exact coordinates were sent to Gemini (RNF-015)
        sent_text = str(captured[0]["json"])
        assert citizen_email not in sent_text
        assert "4.8133" not in sent_text
        assert "-75.6961" not in sent_text
        assert captured[0]["headers"]["x-goog-api-key"] == "test-fake-gemini-key-not-real"


def test_ai_recommendation_photo_only_report(ia_db, monkeypatch):
    db_url, _ = ia_db
    cats = seed_catalogs(db_url)
    _, citizen_email = seed_account(db_url, "ciudadano")
    _, staff_email = seed_account(db_url, "funcionario")

    captured = []
    mock_gemini_response(
        monkeypatch,
        '{"categoria_nombre":"Vías","prioridad_nombre":"Media","resumen":"Bache en calzada observado en fotografía","justificacion":"La imagen muestra deterioro en el pavimento.","confianza":0.84}',
        calls_log=captured,
    )

    with client() as c_cit, client() as c_staff:
        assert login(c_cit, citizen_email, QA_BROWSER).status_code == 201
        created = c_cit.post(
            REPORTS,
            headers=QA_BROWSER,
            data={"ubicacion_texto": "Calle 20 # 8-15", "descripcion": ""},
            files={"foto": ("hueco.png", PNG, "image/png")},
        )
        assert created.status_code == 201
        report_id = created.json()["id"]

        assert login(c_staff, staff_email, QA_BROWSER).status_code == 201
        rec_res = c_staff.post(f"{REPORTS}/{report_id}/ia/recomendar", headers=QA_BROWSER)
        assert rec_res.status_code == 201, rec_res.text
        rec = rec_res.json()
        assert rec["solo_fotografia"] is True
        assert rec["categoria_sugerida_id"] == str(cats["cat2"])
        parts = captured[0]["json"]["contents"][0]["parts"]
        assert any("inline_data" in p for p in parts)


def test_ai_rejects_unknown_catalog_and_preserves_manual_classification(ia_db, monkeypatch):
    db_url, _ = ia_db
    cats = seed_catalogs(db_url)
    _, citizen_email = seed_account(db_url, "ciudadano")
    _, staff_email = seed_account(db_url, "funcionario")

    mock_gemini_response(
        monkeypatch,
        '{"categoria_nombre":"CategoriaInexistente","prioridad_nombre":"Alta","resumen":null,"justificacion":"Propuesta fuera de catálogo.","confianza":0.7}',
    )

    with client() as c_cit, client() as c_staff:
        assert login(c_cit, citizen_email, QA_BROWSER).status_code == 201
        report_id = c_cit.post(
            REPORTS,
            headers=QA_BROWSER,
            data={"ubicacion_texto": "Carrera 7 # 14-20", "descripcion": "Problema en la vía pública."},
        ).json()["id"]

        assert login(c_staff, staff_email, QA_BROWSER).status_code == 201
        rec_res = c_staff.post(f"{REPORTS}/{report_id}/ia/recomendar", headers=QA_BROWSER)
        assert rec_res.status_code == 502

        state = c_staff.get(f"{REPORTS}/{report_id}/ia", headers=QA_BROWSER).json()
        assert state["ultima_ejecucion"]["estado"] == "FALLIDA"
        assert state["ultima_ejecucion"]["error_codigo"] == "CATALOGO_INVALIDO"
        assert state["recomendacion_actual"] is None

        # Manual classification still works normally
        manual = c_staff.patch(
            f"{REPORTS}/{report_id}/clasificacion",
            headers=QA_BROWSER,
            json={"categoria_id": str(cats["cat1"]), "prioridad_id": str(cats["prio1"])},
        )
        assert manual.status_code == 200


@pytest.mark.parametrize("provider_status,expected_http,expected_code,expected_calls", [
    (404, 503, "GEMINI_MODEL_NOT_FOUND", 1),
    (429, 429, "GEMINI_QUOTA_EXCEEDED", 1),
    (503, 503, "GEMINI_UNAVAILABLE", 2),  # bounded 1 retry
])
def test_ai_error_handling_and_bounded_retries(ia_db, monkeypatch, provider_status, expected_http, expected_code, expected_calls):
    db_url, _ = ia_db
    seed_catalogs(db_url)
    _, citizen_email = seed_account(db_url, "ciudadano")
    _, staff_email = seed_account(db_url, "funcionario")

    calls = []
    mock_gemini_response(monkeypatch, "", status_code=provider_status, calls_log=calls)

    with client() as c_cit, client() as c_staff:
        assert login(c_cit, citizen_email, QA_BROWSER).status_code == 201
        report_id = c_cit.post(
            REPORTS,
            headers=QA_BROWSER,
            data={"ubicacion_texto": "Parque El Lago", "descripcion": "Reporte para probar manejo de errores."},
        ).json()["id"]

        assert login(c_staff, staff_email, QA_BROWSER).status_code == 201
        res = c_staff.post(f"{REPORTS}/{report_id}/ia/recomendar", headers=QA_BROWSER)
        assert res.status_code == expected_http
        assert len(calls) == expected_calls

        state = c_staff.get(f"{REPORTS}/{report_id}/ia", headers=QA_BROWSER).json()
        assert state["ultima_ejecucion"]["estado"] == "FALLIDA"
        assert state["ultima_ejecucion"]["error_codigo"] == expected_code


def test_ai_permissions_and_channel_control(ia_db):
    db_url, _ = ia_db
    seed_catalogs(db_url)
    _, citizen_email = seed_account(db_url, "ciudadano")

    with client() as anon, client() as c_cit:
        assert anon.get(f"{IA}/recomendaciones", headers=QA_BROWSER).status_code == 401
        assert login(c_cit, citizen_email, QA_BROWSER).status_code == 201
        assert c_cit.get(f"{IA}/recomendaciones", headers=QA_BROWSER).status_code == 403


def test_ai_accept_triggers_duplicate_reconcile_and_reject_does_not(ia_db, monkeypatch):
    db_url, _ = ia_db
    cats = seed_catalogs(db_url)
    citizen_id, _ = seed_account(db_url, "ciudadano")
    _, staff_email = seed_account(db_url, "funcionario")

    t0 = datetime(2026, 11, 20, 10, 0, tzinfo=timezone.utc)
    r1 = uuid4()
    r2 = uuid4()
    with psycopg.connect(db_url) as conn:
        conn.execute(
            "INSERT INTO reportes (id, codigo, ciudadano_id, ubicacion_texto, descripcion, categoria_id, zona_id, estado_codigo, creado_en) "
            "VALUES (%s, 'SGIP-T1', %s, 'Av 30 de Agosto', 'Poste dañado 1', %s, %s, 'clasificado', %s)",
            (r1, citizen_id, cats["cat1"], cats["zone1"], t0),
        )
        conn.execute(
            "INSERT INTO reportes (id, codigo, ciudadano_id, ubicacion_texto, descripcion, creado_en) "
            "VALUES (%s, 'SGIP-T2', %s, 'Av 30 de Agosto', 'Poste dañado 2', %s)",
            (r2, citizen_id, t0 + timedelta(seconds=20)),
        )

    mock_gemini_response(
        monkeypatch,
        '{"categoria_nombre":"Alumbrado","prioridad_nombre":"Alta","resumen":"Poste dañado","justificacion":"Luminaria averiada.","confianza":0.95}',
    )

    with client() as c_staff:
        assert login(c_staff, staff_email, QA_BROWSER).status_code == 201
        rec = c_staff.post(f"{REPORTS}/{r2}/ia/recomendar", headers=QA_BROWSER).json()

        # Before human decision, no duplicate candidate exists
        dups_before = c_staff.get(DUP, headers=QA_BROWSER).json()["items"]
        assert dups_before == []

        # Accept recommendation with zone -> classifies r2 and triggers RN-01 duplicate detection
        dec = c_staff.patch(
            f"{IA}/recomendaciones/{rec['id']}/decision",
            headers=QA_BROWSER,
            json={"decision": "ACEPTADA", "zona_id": str(cats["zone1"]), "observacion_revision": "Confirmado"},
        )
        assert dec.status_code == 200, dec.text
        assert dec.json()["decision"] == "ACEPTADA"

        dups_after = c_staff.get(DUP, headers=QA_BROWSER).json()["items"]
        assert len(dups_after) == 1
        assert dups_after[0]["reporte"]["id"] == str(r2)
        assert dups_after[0]["reporte_original"]["id"] == str(r1)

        # Idempotent retry returns 200
        retry = c_staff.patch(
            f"{IA}/recomendaciones/{rec['id']}/decision",
            headers=QA_BROWSER,
            json={"decision": "ACEPTADA", "zona_id": str(cats["zone1"]), "observacion_revision": "Confirmado"},
        )
        assert retry.status_code == 200

        # Conflicting decision returns 409
        conflict = c_staff.patch(
            f"{IA}/recomendaciones/{rec['id']}/decision",
            headers=QA_BROWSER,
            json={"decision": "RECHAZADA", "observacion_revision": "Cambio de opinión"},
        )
        assert conflict.status_code == 409


def test_ai_modify_and_reject_and_concurrency(ia_db, monkeypatch):
    db_url, _ = ia_db
    cats = seed_catalogs(db_url)
    _, citizen_email = seed_account(db_url, "ciudadano")
    _, staff1_email = seed_account(db_url, "funcionario")
    _, staff2_email = seed_account(db_url, "funcionario")

    mock_gemini_response(
        monkeypatch,
        '{"categoria_nombre":"Alumbrado","prioridad_nombre":"Alta","resumen":"Resumen IA","justificacion":"Justificación IA.","confianza":0.8}',
    )

    with client() as c_cit, client() as c1, client() as c2:
        assert login(c_cit, citizen_email, QA_BROWSER).status_code == 201
        r_mod = c_cit.post(
            REPORTS, headers=QA_BROWSER,
            data={"ubicacion_texto": "Calle 14 # 5-10", "descripcion": "Hueco grande en la vía."},
        ).json()["id"]
        r_rej = c_cit.post(
            REPORTS, headers=QA_BROWSER,
            data={"ubicacion_texto": "Calle 15 # 5-10", "descripcion": "Otro incidente de prueba."},
        ).json()["id"]

        assert login(c1, staff1_email, QA_BROWSER).status_code == 201
        assert login(c2, staff2_email, QA_BROWSER).status_code == 201

        rec_mod = c1.post(f"{REPORTS}/{r_mod}/ia/recomendar", headers=QA_BROWSER).json()
        rec_rej = c1.post(f"{REPORTS}/{r_rej}/ia/recomendar", headers=QA_BROWSER).json()

        # Reject does NOT classify report
        rej_res = c1.patch(
            f"{IA}/recomendaciones/{rec_rej['id']}/decision",
            headers=QA_BROWSER,
            json={"decision": "RECHAZADA", "observacion_revision": "No corresponde."},
        )
        assert rej_res.status_code == 200
        assert c1.get(f"{REPORTS}/{r_rej}", headers=QA_BROWSER).json()["clasificacion_pendiente"] is True

        # Concurrent modification by two staff members: one 200, one 409
        barrier = Barrier(2)

        def call_decide(http_client, cat):
            barrier.wait()
            return http_client.patch(
                f"{IA}/recomendaciones/{rec_mod['id']}/decision",
                headers=QA_BROWSER,
                json={"decision": "MODIFICADA", "categoria_id": str(cat), "prioridad_id": str(cats["prio2"])},
            ).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(call_decide, c1, cats["cat2"])
            f2 = pool.submit(call_decide, c2, cats["cat1"])
            statuses = sorted([f1.result(), f2.result()])
        assert statuses == [200, 409]


def test_migration_007_rollback_and_protection(ia_db, monkeypatch):
    db_url, _ = ia_db
    # Clean rollback works when no reviewed recommendations or ia_* history exist
    migrate(db_url, "007_clasificacion_ia.down.sql")
    migrate(db_url, "007_clasificacion_ia.up.sql")

    cats = seed_catalogs(db_url)
    _, citizen_email = seed_account(db_url, "ciudadano")
    _, staff_email = seed_account(db_url, "funcionario")
    mock_gemini_response(
        monkeypatch,
        '{"categoria_nombre":"Alumbrado","prioridad_nombre":"Alta","resumen":null,"justificacion":"Luminaria.","confianza":0.9}',
    )

    with client() as c_cit, client() as c_staff:
        assert login(c_cit, citizen_email, QA_BROWSER).status_code == 201
        rid = c_cit.post(
            REPORTS, headers=QA_BROWSER,
            data={"ubicacion_texto": "Av 30 de Agosto", "descripcion": "Poste apagado en vía."},
        ).json()["id"]
        assert login(c_staff, staff_email, QA_BROWSER).status_code == 201
        rec = c_staff.post(f"{REPORTS}/{rid}/ia/recomendar", headers=QA_BROWSER).json()
        assert c_staff.patch(
            f"{IA}/recomendaciones/{rec['id']}/decision",
            headers=QA_BROWSER,
            json={"decision": "RECHAZADA", "observacion_revision": "No aplica"},
        ).status_code == 200

    with pytest.raises(psycopg.Error) as exc_info:
        migrate(db_url, "007_clasificacion_ia.down.sql")
    assert exc_info.value.sqlstate == "55000"
