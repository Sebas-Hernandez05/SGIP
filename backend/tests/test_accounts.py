"""Administrative account permissions and auditing in disposable PostgreSQL."""

from uuid import uuid4

import psycopg
import pytest

from test_sessions import (
    CURRENT_URL,
    MOBILE,
    PASSWORD,
    QA_MOBILE,
    QA_WEB,
    WEB,
    bearer,
    client,
    db,
    login,
    migrate,
    seed_account,
)

ACCOUNTS = "/api/v1/administracion/cuentas"
QA_BROWSER = {**WEB, "X-SGIP-QA-Canal": QA_WEB}
QA_DEVICE = {**MOBILE, "X-SGIP-QA-Canal": QA_MOBILE}


@pytest.fixture
def accounts_db(db):
    migrate(db, "003_gestion_cuentas.up.sql")
    try:
        yield db
    finally:
        # The down migration protects audit data. These rows belong to a
        # disposable test database, so clear the fixtures before teardown.
        with psycopg.connect(db, autocommit=True) as conn:
            conn.execute("TRUNCATE auditoria_cuentas, sesiones_usuario")
        migrate(db, "003_gestion_cuentas.down.sql")


def audit_for(db, account_id):
    with psycopg.connect(db) as conn:
        return conn.execute(
            """SELECT actor_id, operacion, fecha FROM auditoria_cuentas
               WHERE cuenta_id = %s ORDER BY fecha, id""",
            (account_id,),
        ).fetchall()


def create_payload(role="funcionario"):
    return {
        "nombre": "  Cuenta de prueba 🟢  ",
        "correo": f"{uuid4().hex}@example.com",
        "contrasena": PASSWORD,
        "rol": role,
    }


@pytest.mark.parametrize("role, channel", [("funcionario", QA_BROWSER), ("cuadrilla", QA_DEVICE)])
def test_admin_lifecycle_revokes_session_and_audits_actor(accounts_db, role, channel):
    admin_id, admin_email = seed_account(accounts_db, "administrador")
    payload = create_payload(role)

    with client() as admin, client() as account:
        assert login(admin, admin_email, QA_BROWSER).status_code == 201
        response = admin.post(ACCOUNTS, headers=QA_BROWSER, json=payload)
        assert response.status_code == 201, response.text
        assert response.headers["cache-control"] == "no-store"
        created = response.json()
        assert set(created) == {"id", "nombre", "correo", "rol", "estado", "fecha_registro"}
        assert (created["nombre"], created["rol"], created["estado"]) == ("Cuenta de prueba 🟢", role, "activo")
        path = f"{ACCOUNTS}/{created['id']}"

        listing = admin.get(ACCOUNTS, headers=QA_BROWSER).json()
        assert listing == {"cuentas": [created], "hay_mas": False}
        edited = admin.patch(path, headers=QA_BROWSER, json={"nombre": "Cuenta modificada"})
        assert edited.status_code == 200
        assert edited.json() == {**created, "nombre": "Cuenta modificada"}
        assert admin.patch(path, headers=QA_BROWSER, json={"nombre": "Cuenta modificada"}).status_code == 200

        signed_in = login(account, payload["correo"], channel)
        assert signed_in.status_code == 201
        presented = bearer(signed_in.json()["token"], channel) if role == "cuadrilla" else channel
        assert account.get(CURRENT_URL, headers=presented).status_code == 200
        deactivated = admin.patch(f"{path}/estado", headers=QA_BROWSER, json={"estado": "inactivo"})
        assert deactivated.status_code == 200
        assert deactivated.json()["estado"] == "inactivo"
        assert account.get(CURRENT_URL, headers=presented).status_code == 401
        assert login(account, payload["correo"], channel).status_code == 401
        assert admin.patch(f"{path}/estado", headers=QA_BROWSER, json={"estado": "inactivo"}).status_code == 200

        reactivated = admin.patch(f"{path}/estado", headers=QA_BROWSER, json={"estado": "activo"})
        assert reactivated.status_code == 200
        assert reactivated.json()["estado"] == "activo"
        assert account.get(CURRENT_URL, headers=presented).status_code == 401
        assert login(account, payload["correo"], channel).status_code == 201

    events = audit_for(accounts_db, created["id"])
    assert [(actor, action) for actor, action, _ in events] == [
        (admin_id, "alta"),
        (admin_id, "edicion"),
        (admin_id, "desactivacion"),
        (admin_id, "activacion"),
    ]
    assert all(timestamp.tzinfo is not None for _, _, timestamp in events)
    with psycopg.connect(accounts_db) as conn:
        assert conn.execute(
            "SELECT motivo_revocacion FROM sesiones_usuario WHERE ciudadano_id = %s AND revocada_en IS NOT NULL",
            (created["id"],),
        ).fetchall() == [("desactivada",)]


def assert_denied(http, headers, target, expected):
    payload = create_payload()
    actions = (
        ("GET", ACCOUNTS, None),
        ("POST", ACCOUNTS, payload),
        ("PATCH", f"{ACCOUNTS}/{target}", {"nombre": "No autorizado"}),
        ("PATCH", f"{ACCOUNTS}/{target}/estado", {"estado": "inactivo"}),
    )
    for method, path, body in actions:
        response = http.request(method, path, headers=headers, json=body)
        assert response.status_code == expected, (method, response.text)
        assert response.headers["cache-control"] == "no-store"


def test_all_operations_deny_missing_session_and_non_admin_roles(accounts_db):
    target, _ = seed_account(accounts_db)
    with client() as http:
        assert_denied(http, QA_BROWSER, target, 401)
    for role in ("ciudadano", "funcionario"):
        _, email = seed_account(accounts_db, role)
        with client() as http:
            assert login(http, email, QA_BROWSER).status_code == 201
            assert_denied(http, QA_BROWSER, target, 403)
    _, email = seed_account(accounts_db, "cuadrilla")
    with client() as http:
        signed_in = login(http, email, QA_DEVICE)
        assert signed_in.status_code == 201
        assert_denied(http, bearer(signed_in.json()["token"], QA_DEVICE), target, 403)
    assert audit_for(accounts_db, target) == []


def test_admin_route_rechecks_channel_origin_revocation_and_account_state(accounts_db, monkeypatch):
    admin_id, email = seed_account(accounts_db, "administrador")
    target, _ = seed_account(accounts_db, "ciudadano")
    with client() as prior, client() as current:
        assert login(prior, email, QA_BROWSER).status_code == 201
        assert prior.get(ACCOUNTS, headers=WEB).status_code == 403
        assert prior.post(ACCOUNTS, headers={**QA_BROWSER, "Origin": "https://otro.example.test"},
                          json=create_payload()).status_code == 403
        assert login(current, email, QA_BROWSER).status_code == 201
        assert_denied(prior, QA_BROWSER, target, 401)
        with monkeypatch.context() as deployed:
            deployed.setenv("APP_ENV", "development")
            assert_denied(current, QA_BROWSER, target, 403)
        with psycopg.connect(accounts_db) as conn:
            conn.execute("UPDATE ciudadanos SET estado = 'inactivo' WHERE id = %s", (admin_id,))
        assert_denied(current, QA_BROWSER, target, 401)
    assert audit_for(accounts_db, target) == []


def test_managed_domains_and_validation_preserve_rf001(accounts_db):
    admin_id, email = seed_account(accounts_db, "administrador")
    with client() as admin, client() as public:
        assert login(admin, email, QA_BROWSER).status_code == 201
        citizen = public.post(
            "/api/v1/ciudadanos",
            json={key: val for key, val in create_payload().items() if key != "rol"},
        )
        assert citizen.status_code == 201
        assert "set-cookie" not in citizen.headers
        preserved = citizen.json()
        employee_id, employee_email = seed_account(accounts_db, "funcionario")
        page = admin.get(ACCOUNTS, headers=QA_BROWSER, params={"limite": 1}).json()
        next_page = admin.get(ACCOUNTS, headers=QA_BROWSER, params={"limite": 1, "desplazamiento": 1}).json()
        assert page["hay_mas"] and not next_page["hay_mas"]
        assert {page["cuentas"][0]["id"], next_page["cuentas"][0]["id"]} == {str(employee_id), preserved["id"]}
        path = f"{ACCOUNTS}/{preserved['id']}"
        for invalid in ({}, {"nombre": None}, {"rol": "administrador"}, {"contrasena": "texto privado"}):
            rejected = admin.patch(path, headers=QA_BROWSER, json=invalid)
            assert rejected.status_code == 422
            assert "texto privado" not in rejected.text
        assert admin.post(ACCOUNTS, headers=QA_BROWSER, json=create_payload("ciudadano")).status_code == 422
        assert admin.post(ACCOUNTS, headers=QA_BROWSER, json=create_payload("administrador")).status_code == 422
        for account_id in (admin_id, uuid4()):
            assert admin.patch(f"{ACCOUNTS}/{account_id}", headers=QA_BROWSER,
                               json={"nombre": "Sin autorización"}).status_code == 404
            assert admin.patch(f"{ACCOUNTS}/{account_id}/estado", headers=QA_BROWSER,
                               json={"estado": "inactivo"}).status_code == 404
        assert admin.patch(path, headers=QA_BROWSER, json={"correo": employee_email.upper()}).status_code == 409
        assert admin.post(ACCOUNTS, headers=QA_BROWSER,
                          json={**create_payload(), "correo": employee_email.upper()}).status_code == 409
        changed = admin.patch(path, headers=QA_BROWSER, json={"nombre": "Ciudadanía actualizada"})
        assert changed.status_code == 200
        assert changed.json() == {**preserved, "nombre": "Ciudadanía actualizada"}
    events = audit_for(accounts_db, preserved["id"])
    assert [(actor, action) for actor, action, _ in events] == [(admin_id, "edicion")]
    with psycopg.connect(accounts_db) as conn:
        assert conn.execute(
            "SELECT operacion FROM auditoria_ciudadanos WHERE ciudadano_id = %s", (preserved["id"],),
        ).fetchall() == [("registro",)]


def test_audit_failure_rolls_back_deactivation_and_session_revocation(accounts_db):
    _, admin_email = seed_account(accounts_db, "administrador")
    target, email = seed_account(accounts_db)
    with client() as admin, client() as account:
        assert login(admin, admin_email, QA_BROWSER).status_code == 201
        signed_in = login(account, email)
        assert signed_in.status_code == 201
        with psycopg.connect(accounts_db) as conn:
            conn.execute(
                """ALTER TABLE auditoria_cuentas ADD CONSTRAINT qa_forzar_rollback
                   CHECK (operacion <> 'desactivacion')""",
            )
        response = admin.patch(f"{ACCOUNTS}/{target}/estado", headers=QA_BROWSER, json={"estado": "inactivo"})
        assert response.status_code == 503
        assert "qa_forzar_rollback" not in response.text
        assert account.get(CURRENT_URL, headers=bearer(signed_in.json()["token"])).status_code == 200
    with psycopg.connect(accounts_db) as conn:
        assert conn.execute(
            "SELECT estado FROM ciudadanos WHERE id = %s", (target,),
        ).fetchone() == ("activo",)
    assert audit_for(accounts_db, target) == []
