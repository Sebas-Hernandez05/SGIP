"""Tests for RF-006..RF-015 and RF-019 parametrization and operational squads."""

from uuid import uuid4

import psycopg
import pytest

from test_sessions import (
    MOBILE,
    ORIGIN,
    QA_WEB,
    WEB,
    client,
    db,
    login,
    migrate,
    seed_account,
)

BASE = "/api/v1/administracion/parametrizacion"
QA_BROWSER = {**WEB, "X-SGIP-QA-Canal": QA_WEB}


@pytest.fixture
def param_db(db, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", db)
    monkeypatch.setenv("CORS_ORIGINS", ORIGIN)
    monkeypatch.setenv("SGIP_QA_CANAL_WEB", QA_WEB)
    migrate(db, "003_gestion_cuentas.up.sql")
    migrate(db, "004_parametrizacion.up.sql")
    try:
        yield db
    finally:
        migrate(db, "004_parametrizacion.down.sql")
        with psycopg.connect(db, autocommit=True) as conn:
            conn.execute("DROP TABLE IF EXISTS auditoria_cuentas")


def _admin_http(param_db):
    _, email = seed_account(param_db, "administrador")
    http = client()
    res = login(http, email, QA_BROWSER)
    assert res.status_code == 201, res.text
    return http


def test_migration_004_down_and_up_preserves_prior_accounts(param_db):
    uid, _ = seed_account(param_db, "ciudadano")
    migrate(param_db, "004_parametrizacion.down.sql")
    migrate(param_db, "004_parametrizacion.up.sql")
    with psycopg.connect(param_db, row_factory=psycopg.rows.dict_row) as conn:
        row = conn.execute("SELECT id, rol FROM ciudadanos WHERE id = %s", (uid,)).fetchone()
        assert row and row["rol"] == "ciudadano"


def test_parametrization_requires_active_web_admin(param_db):
    http = client()
    assert http.get(f"{BASE}/categorias", headers=QA_BROWSER).status_code == 401

    _, func_email = seed_account(param_db, "funcionario")
    assert login(http, func_email, QA_BROWSER).status_code == 201
    r_func = http.get(f"{BASE}/categorias", headers=QA_BROWSER)
    assert r_func.status_code == 403
    assert r_func.headers["cache-control"] == "no-store"

    _, adm_email = seed_account(param_db, "administrador")
    assert login(http, adm_email, QA_BROWSER).status_code == 201
    assert http.get(f"{BASE}/categorias", headers=MOBILE).status_code == 403
    assert http.get(f"{BASE}/categorias", headers={**QA_BROWSER, "Origin": "https://evil.example"}).status_code == 403


def test_catalogs_crud_activation_conflicts_and_audit(param_db):
    http = _admin_http(param_db)

    # Categorias (RF-006..RF-009)
    cat = http.post(f"{BASE}/categorias", json={"nombre": "  Vialidad  ", "descripcion": "Huecos y calzada"}, headers=QA_BROWSER)
    assert cat.status_code == 201, cat.text
    cat_id = cat.json()["id"]
    assert cat.json()["nombre"] == "Vialidad"
    assert http.post(f"{BASE}/categorias", json={"nombre": "vialidad", "descripcion": ""}, headers=QA_BROWSER).status_code == 409
    assert http.patch(f"{BASE}/categorias/{cat_id}", json={"descripcion": "Vías urbanas"}, headers=QA_BROWSER).status_code == 200
    assert http.patch(f"{BASE}/categorias/{cat_id}/estado", json={"activo": False}, headers=QA_BROWSER).json()["activo"] is False
    assert http.get(f"{BASE}/categorias?solo_activos=true", headers=QA_BROWSER).json()["items"] == []
    assert http.patch(f"{BASE}/categorias/{cat_id}/estado", json={"activo": True}, headers=QA_BROWSER).json()["activo"] is True

    # Prioridades (RF-010)
    prio = http.post(f"{BASE}/prioridades", json={"nombre": "Alta", "nivel": 1, "descripcion": "Riesgo vial"}, headers=QA_BROWSER)
    assert prio.status_code == 201
    prio_id = prio.json()["id"]
    assert http.post(f"{BASE}/prioridades", json={"nombre": "Urgente", "nivel": 1}, headers=QA_BROWSER).status_code == 409

    # Zonas (RF-011..RF-013)
    zona = http.post(f"{BASE}/zonas", json={"nombre": "Centro", "cobertura": "Comuna Centro"}, headers=QA_BROWSER)
    assert zona.status_code == 201
    zona_id = zona.json()["id"]
    assert http.patch(f"{BASE}/zonas/{zona_id}", json={"cobertura": "Centro y Circunvalar"}, headers=QA_BROWSER).status_code == 200
    assert http.patch(f"{BASE}/zonas/{zona_id}/estado", json={"activo": False}, headers=QA_BROWSER).json()["activo"] is False
    assert http.patch(f"{BASE}/zonas/{zona_id}/estado", json={"activo": True}, headers=QA_BROWSER).json()["activo"] is True

    # Estados (RF-014)
    est = http.post(
        f"{BASE}/estados",
        json={"entidad": "reporte", "codigo": "en_revision", "nombre": "En revisión", "es_inicial": True, "es_final": False},
        headers=QA_BROWSER,
    )
    assert est.status_code == 201
    assert http.post(
        f"{BASE}/estados",
        json={"entidad": "orden", "codigo": "bad", "nombre": "Inválido", "es_inicial": True, "es_final": True},
        headers=QA_BROWSER,
    ).status_code == 422

    # Acuerdos de atención (SLA)
    sla_bad = http.post(
        f"{BASE}/acuerdos",
        json={"nombre": "SLA Bad", "prioridad_id": prio_id, "tiempo_respuesta_horas": 10, "tiempo_resolucion_horas": 5},
        headers=QA_BROWSER,
    )
    assert sla_bad.status_code == 422
    sla = http.post(
        f"{BASE}/acuerdos",
        json={"nombre": "SLA Alta General", "categoria_id": None, "prioridad_id": prio_id, "tiempo_respuesta_horas": 2, "tiempo_resolucion_horas": 24},
        headers=QA_BROWSER,
    )
    assert sla.status_code == 201
    assert http.post(
        f"{BASE}/acuerdos",
        json={"nombre": "SLA Duplicado", "categoria_id": None, "prioridad_id": prio_id, "tiempo_respuesta_horas": 4, "tiempo_resolucion_horas": 48},
        headers=QA_BROWSER,
    ).status_code == 409

    # Tipos de evidencia (RF-015)
    ev = http.post(
        f"{BASE}/tipos-evidencia",
        json={"nombre": "Fotografía", "mime_permitidos": "image/jpeg, image/png", "tamano_max_mb": 10},
        headers=QA_BROWSER,
    )
    assert ev.status_code == 201
    assert ev.json()["mime_permitidos"] == "image/jpeg,image/png"

    with psycopg.connect(param_db, row_factory=psycopg.rows.dict_row) as conn:
        count = conn.execute("SELECT count(*) AS total FROM auditoria_parametrizacion").fetchone()["total"]
        assert count >= 10


def test_cuadrillas_areas_capacidades_and_member_rules(param_db):
    http = _admin_http(param_db)

    area = http.post(f"{BASE}/areas-responsables", json={"nombre": "Infraestructura Vial", "descripcion": "Malla vial"}, headers=QA_BROWSER).json()
    zona = http.post(f"{BASE}/zonas", json={"nombre": "Cuba", "cobertura": "Comuna Cuba"}, headers=QA_BROWSER).json()
    cap = http.post(f"{BASE}/capacidades", json={"nombre": "Bacheo asfáltico", "especialidad": "Pavimentos"}, headers=QA_BROWSER).json()

    cuadrilla_user, _ = seed_account(param_db, "cuadrilla")
    citizen_user, _ = seed_account(param_db, "ciudadano")

    avail = http.get(f"{BASE}/cuadrillas/miembros-disponibles", headers=QA_BROWSER)
    assert avail.status_code == 200
    assert [u["id"] for u in avail.json()["items"]] == [str(cuadrilla_user)]

    bad_member = http.post(
        f"{BASE}/cuadrillas",
        json={
            "nombre": "Cuadrilla Norte",
            "area_responsable_id": area["id"],
            "zona_id": zona["id"],
            "capacidad_ids": [cap["id"]],
            "miembros": [{"usuario_id": str(citizen_user), "es_lider": True}],
        },
        headers=QA_BROWSER,
    )
    assert bad_member.status_code == 422

    ok = http.post(
        f"{BASE}/cuadrillas",
        json={
            "nombre": "Cuadrilla Cuba 01",
            "area_responsable_id": area["id"],
            "zona_id": zona["id"],
            "capacidad_ids": [cap["id"]],
            "miembros": [{"usuario_id": str(cuadrilla_user), "es_lider": True}],
        },
        headers=QA_BROWSER,
    )
    assert ok.status_code == 201, ok.text
    squad = ok.json()
    assert squad["area_responsable_nombre"] == "Infraestructura Vial"
    assert squad["zona_nombre"] == "Cuba"
    assert len(squad["capacidades"]) == 1
    assert squad["miembros"][0]["es_lider"] is True

    toggled = http.patch(f"{BASE}/cuadrillas/{squad['id']}/estado", json={"activo": False}, headers=QA_BROWSER)
    assert toggled.status_code == 200 and toggled.json()["activo"] is False
    with psycopg.connect(param_db, row_factory=psycopg.rows.dict_row) as conn:
        u = conn.execute("SELECT estado FROM ciudadanos WHERE id = %s", (cuadrilla_user,)).fetchone()
        assert u["estado"] == "activo"


def test_audit_failure_rolls_back_parametrization_mutation(param_db, monkeypatch):
    http = _admin_http(param_db)
    from app.repositories.parametrizacion import ParametrizacionRepository

    def broken_audit(*args, **kwargs):
        raise psycopg.errors.OperationalError("audit down")

    monkeypatch.setattr(ParametrizacionRepository, "_audit", broken_audit)
    res = http.post(f"{BASE}/categorias", json={"nombre": "Rollback Cat", "descripcion": ""}, headers=QA_BROWSER)
    assert res.status_code == 503
    with psycopg.connect(param_db, row_factory=psycopg.rows.dict_row) as conn:
        assert conn.execute("SELECT count(*) AS total FROM categorias").fetchone()["total"] == 0


def test_nonexistent_record_returns_404(param_db):
    http = _admin_http(param_db)
    assert http.patch(f"{BASE}/categorias/{uuid4()}", json={"nombre": "Inexistente"}, headers=QA_BROWSER).status_code == 404
