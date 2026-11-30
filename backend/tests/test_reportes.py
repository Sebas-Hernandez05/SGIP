"""Tests for RF-020..RF-027 and RF-053 citizen reports, evidences, and manual classification."""

import psycopg
import pytest

from app.core.storage import StorageUnavailable, SupabaseStorageClient
from test_sessions import (
    MOBILE,
    ORIGIN,
    QA_WEB,
    WEB,
    bearer,
    client,
    db,
    login,
    migrate,
    seed_account,
)

BASE = "/api/v1/reportes"
QA_BROWSER = {**WEB, "X-SGIP-QA-Canal": QA_WEB}


@pytest.fixture
def reports_db(db, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", db)
    monkeypatch.setenv("CORS_ORIGINS", ORIGIN)
    monkeypatch.setenv("SGIP_QA_CANAL_WEB", QA_WEB)
    migrate(db, "003_gestion_cuentas.up.sql")
    migrate(db, "004_parametrizacion.up.sql")
    migrate(db, "005_reportes.up.sql")

    stored: dict[tuple[str, str], bytes] = {}

    def fake_upload(self, object_path: str, content: bytes, mime_type: str) -> str:
        stored[("sgip-evidencias-test", object_path)] = content
        return "sgip-evidencias-test"

    def fake_download(self, bucket: str, object_path: str) -> bytes:
        key = (bucket, object_path)
        if key not in stored:
            raise StorageUnavailable("not found")
        return stored[key]

    def fake_delete(self, bucket: str, object_path: str) -> None:
        stored.pop((bucket, object_path), None)

    monkeypatch.setattr(SupabaseStorageClient, "upload_object", fake_upload)
    monkeypatch.setattr(SupabaseStorageClient, "download_object", fake_download)
    monkeypatch.setattr(SupabaseStorageClient, "delete_object", fake_delete)
    try:
        yield db, stored
    finally:
        migrate(db, "005_reportes.down.sql")
        migrate(db, "004_parametrizacion.down.sql")
        with psycopg.connect(db, autocommit=True) as conn:
            conn.execute("DROP TABLE IF EXISTS auditoria_cuentas")


@pytest.fixture
def reports_with_duplicates(reports_db):
    db_url, _ = reports_db
    migrate(db_url, "006_duplicados.up.sql")
    try:
        yield reports_db
    finally:
        with psycopg.connect(db_url) as conn:
            conn.execute("DELETE FROM reporte_historial WHERE operacion IN ('duplicidad_confirmada', 'duplicidad_descartada')")
            conn.execute("TRUNCATE detecciones_duplicado")
        migrate(db_url, "006_duplicados.down.sql")


def test_migration_005_down_and_up_preserves_prior_tables(reports_db):
    db_url, _ = reports_db
    uid, _ = seed_account(db_url, "ciudadano")
    migrate(db_url, "005_reportes.down.sql")
    migrate(db_url, "005_reportes.up.sql")
    with psycopg.connect(db_url, row_factory=psycopg.rows.dict_row) as conn:
        assert conn.execute("SELECT id FROM ciudadanos WHERE id = %s", (uid,)).fetchone()


def test_create_report_cross_channel_and_photo_only_rules(reports_db):
    db_url, stored = reports_db
    _, cit_email = seed_account(db_url, "ciudadano")
    _, other_email = seed_account(db_url, "ciudadano")

    # Mobile login -> create photo-only report (empty description allowed with valid photo)
    mob = client()
    m_login = login(mob, cit_email, MOBILE)
    assert m_login.status_code == 201
    token = m_login.json()["token"]

    bad_empty = mob.post(
        BASE,
        data={"ubicacion_texto": "Calle 14 # 8-20", "descripcion": "corta"},
        headers=bearer(token),
    )
    assert bad_empty.status_code == 422

    bad_mime = mob.post(
        BASE,
        data={"ubicacion_texto": "Calle 14 # 8-20", "descripcion": ""},
        files={"foto": ("doc.pdf", b"%PDF-1.4", "application/pdf")},
        headers=bearer(token),
    )
    assert bad_mime.status_code == 422

    bad_magic = mob.post(
        BASE,
        data={"ubicacion_texto": "Calle 14 # 8-20", "descripcion": ""},
        files={"foto": ("falsa.png", b"NOT_A_REAL_PNG", "image/png")},
        headers=bearer(token),
    )
    assert bad_magic.status_code == 422

    created = mob.post(
        BASE,
        data={"ubicacion_texto": "Av. 30 de Agosto # 42-10", "latitud": "4.8133", "longitud": "-75.6961", "descripcion": ""},
        files={"foto": ("hueco.jpg", b"\xff\xd8\xff\xe0fake-jpeg", "image/jpeg")},
        headers=bearer(token),
    )
    assert created.status_code == 201, created.text
    rep = created.json()
    assert rep["codigo"].startswith("REP-")
    assert rep["clasificacion_pendiente"] is True
    assert rep["estado_codigo"] == "recibido"
    assert len(rep["evidencias"]) == 1
    assert len(stored) == 1
    ev_id = rep["evidencias"][0]["id"]

    # Same citizen logs in via Web and sees the mobile-created report + downloads evidence
    web = client()
    assert login(web, cit_email, WEB).status_code == 201
    mine = web.get(f"{BASE}/mios", headers=WEB)
    assert mine.status_code == 200
    assert [r["id"] for r in mine.json()["items"]] == [rep["id"]]

    detail = web.get(f"{BASE}/{rep['id']}", headers=WEB)
    assert detail.status_code == 200
    assert len(detail.json()["historial"]) == 2  # registro + evidencia

    ev_dl = web.get(f"{BASE}/{rep['id']}/evidencias/{ev_id}", headers=WEB)
    assert ev_dl.status_code == 200
    assert ev_dl.content == b"\xff\xd8\xff\xe0fake-jpeg"
    assert ev_dl.headers["cache-control"] == "no-store"

    # Another citizen is denied (403) on detail, comment, and evidence
    other = client()
    assert login(other, other_email, WEB).status_code == 201
    assert other.get(f"{BASE}/{rep['id']}", headers=WEB).status_code == 403
    assert other.post(f"{BASE}/{rep['id']}/comentarios", json={"contenido": "intruso"}, headers=WEB).status_code == 403
    assert other.get(f"{BASE}/{rep['id']}/evidencias/{ev_id}", headers=WEB).status_code == 403


def test_staff_manual_classification_comments_and_history(reports_with_duplicates):
    db_url, _ = reports_with_duplicates
    _, adm_email = seed_account(db_url, "administrador")
    _, func_email = seed_account(db_url, "funcionario")
    _, cit_email = seed_account(db_url, "ciudadano")

    # Admin seeds category, priority, zone via parametrization API
    adm = client()
    assert login(adm, adm_email, QA_BROWSER).status_code == 201
    cat = adm.post("/api/v1/administracion/parametrizacion/categorias", json={"nombre": "Alumbrado", "descripcion": "Luminarias"}, headers=QA_BROWSER).json()
    prio = adm.post("/api/v1/administracion/parametrizacion/prioridades", json={"nombre": "Alta", "nivel": 1, "descripcion": ""}, headers=QA_BROWSER).json()
    zona = adm.post("/api/v1/administracion/parametrizacion/zonas", json={"nombre": "Centro", "cobertura": "Centro"}, headers=QA_BROWSER).json()

    # Citizen creates text-only report via web
    cit = client()
    assert login(cit, cit_email, WEB).status_code == 201
    rep = cit.post(
        BASE,
        data={"ubicacion_texto": "Parque El Lago", "descripcion": "Luminaria apagada en esquina norte"},
        headers=WEB,
    ).json()

    # Staff cannot use mobile channel
    func_mob = client()
    assert login(func_mob, func_email, MOBILE).status_code == 403

    # Staff web lists pending reports, classifies manually, and comments
    func = client()
    assert login(func, func_email, QA_BROWSER).status_code == 201
    assert len(func.get(f"{BASE}?solo_pendientes=true", headers=QA_BROWSER).json()["items"]) == 1
    assert len(func.get(f"{BASE}/catalogos", headers=QA_BROWSER).json()["categorias"]) == 1

    classified = func.patch(
        f"{BASE}/{rep['id']}/clasificacion",
        json={"categoria_id": cat["id"], "prioridad_id": prio["id"], "zona_id": zona["id"], "nota": "Validado manualmente"},
        headers=QA_BROWSER,
    )
    assert classified.status_code == 200, classified.text
    body = classified.json()
    assert body["clasificacion_pendiente"] is False
    assert body["categoria_nombre"] == "Alumbrado"
    assert body["estado_codigo"] == "clasificado"

    c_res = func.post(f"{BASE}/{rep['id']}/comentarios", json={"contenido": "Programado para revisión"}, headers=QA_BROWSER)
    assert c_res.status_code == 201

    # Citizen sees classification, comment, and full history
    cit_view = cit.get(f"{BASE}/{rep['id']}", headers=WEB).json()
    assert cit_view["categoria_nombre"] == "Alumbrado"
    assert len(cit_view["comentarios"]) == 1
    assert [h["operacion"] for h in cit_view["historial"]] == ["registro", "clasificacion", "comentario"]
