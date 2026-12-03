"""RF-002 acceptance tests against a dedicated, disposable PostgreSQL database."""

import hashlib
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.main import app

PASSWORD = "  clave ficticia de pruebas  "
ORIGIN = "https://web.example.test"
SESSION_URL = "/api/v1/sesiones"
CURRENT_URL = f"{SESSION_URL}/actual"
COOKIE = "__Host-sgip_session"
WEB = {"X-SGIP-Canal": "web", "Origin": ORIGIN}
MOBILE = {"X-SGIP-Canal": "movil"}
QA_WEB = "qa-web-ficticia-para-pruebas-locales-001"
QA_MOBILE = "qa-movil-ficticia-para-pruebas-locales-002"
MIGRATIONS = Path(__file__).parents[1] / "migrations"


def migrate(db, filename):
    with psycopg.connect(db, autocommit=True) as conn:
        conn.execute((MIGRATIONS / filename).read_text(encoding="utf-8"))


@pytest.fixture
def db(monkeypatch):
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("RF-002 requires TEST_DATABASE_URL in a disposable database")
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("APP_ENV", "qa")
    monkeypatch.setenv("CORS_ORIGINS", ORIGIN)
    monkeypatch.setenv("SGIP_QA_WEB_KEY", QA_WEB)
    monkeypatch.setenv("SGIP_QA_MOVIL_KEY", QA_MOBILE)
    migrate(database_url, "001_ciudadanos.up.sql")
    try:
        migrate(database_url, "002_sesiones_usuario.up.sql")
        yield database_url
    finally:
        with psycopg.connect(database_url, autocommit=True) as conn:
            conn.execute("DROP TABLE IF EXISTS sesiones_usuario")
        migrate(database_url, "001_ciudadanos.down.sql")


@lru_cache(maxsize=1)
def fixture_hash():
    return hash_password(PASSWORD)


def seed_account(db, role="ciudadano", state="activo"):
    account_id = uuid4()
    email = f"{account_id.hex}@example.com"
    with psycopg.connect(db) as conn:
        conn.execute(
            """
            INSERT INTO ciudadanos (id, nombre, correo, password_hash, rol, estado)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (account_id, "Persona ficticia", email, fixture_hash(), role, state),
        )
    return account_id, email


def client():
    return TestClient(app, base_url="https://api.example.test")


def login(http, email, headers=MOBILE, password=PASSWORD):
    return http.post(SESSION_URL, json={"correo": email, "contrasena": password}, headers=headers)


def bearer(token, headers=MOBILE):
    return {**headers, "Authorization": f"Bearer {token}"}


def open_sessions(db, account_id):
    with psycopg.connect(db) as conn:
        return conn.execute(
            "SELECT count(*) FROM sesiones_usuario WHERE ciudadano_id = %s AND revocada_en IS NULL",
            (account_id,),
        ).fetchone()[0]


def test_web_cookie_identity_and_logout(db):
    account_id, email = seed_account(db)
    with client() as http:
        response = login(http, email.upper(), WEB)
        assert response.status_code == 201
        assert response.headers["cache-control"] == "no-store"
        cookie = response.headers["set-cookie"].lower()
        for attribute in ("__host-sgip_session=", "secure", "httponly", "samesite=lax", "path=/", "max-age=28800"):
            assert attribute in cookie
        assert "domain=" not in cookie
        result = response.json()
        assert "token" not in result
        assert result["usuario"] == {
            "id": str(account_id), "nombre": "Persona ficticia", "correo": email, "rol": "ciudadano"
        }
        assert http.get(CURRENT_URL, headers=WEB).status_code == 200
        assert http.delete(CURRENT_URL, headers=WEB).status_code == 204
        assert COOKIE not in http.cookies
        assert http.get(CURRENT_URL, headers=WEB).status_code == 401
    assert open_sessions(db, account_id) == 0


def test_mobile_opaque_token_is_only_stored_as_hash(db):
    account_id, email = seed_account(db)
    with client() as http:
        response = login(http, email)
        assert response.status_code == 201
        assert "set-cookie" not in response.headers
        login_data = response.json()
        token = login_data["token"]
        assert len(token) >= 43 and "." not in token and PASSWORD not in response.text
        assert http.get(CURRENT_URL, headers=bearer(token)).status_code == 200
        assert http.get(CURRENT_URL, headers=bearer(token + "x")).status_code == 401
        assert http.get(CURRENT_URL, headers=MOBILE).status_code == 401
        with psycopg.connect(db) as conn:
            stored = conn.execute(
                "SELECT token_hash, creada_en, expira_en, ultima_actividad_en FROM sesiones_usuario WHERE ciudadano_id = %s",
                (account_id,),
            ).fetchone()
        assert stored[0] == hashlib.sha256(token.encode()).digest()
        assert stored[2] - stored[1] == timedelta(hours=8)
        assert datetime.fromisoformat(login_data["inactiva_en"]) - stored[1] == timedelta(minutes=30)
        assert stored[3] >= stored[1]
        assert http.delete(CURRENT_URL, headers=bearer(token)).status_code == 204
        assert http.get(CURRENT_URL, headers=bearer(token)).status_code == 401


def test_bad_credentials_inactive_and_unknown_share_response(db):
    active_id, active_email = seed_account(db)
    inactive_id, inactive_email = seed_account(db, state="inactivo")
    with client() as http:
        responses = [
            login(http, active_email, password=PASSWORD.strip()),
            login(http, inactive_email),
            login(http, "nadie@example.com"),
        ]
        assert all(result.status_code == 401 for result in responses)
        assert all(result.json() == responses[0].json() for result in responses)
        for result in responses:
            assert "set-cookie" not in result.headers and PASSWORD not in result.text
        invalid = http.post(
            SESSION_URL, json={"correo": active_email, "contrasena": PASSWORD, "rol": "administrador"}, headers=MOBILE
        )
        assert invalid.status_code == 422 and PASSWORD not in invalid.text
    assert open_sessions(db, active_id) == open_sessions(db, inactive_id) == 0


@pytest.mark.parametrize("reason", ["absolute", "idle", "deactivated"])
def test_access_rechecks_expiration_and_active_account(db, reason):
    account_id, email = seed_account(db)
    with client() as http:
        response = login(http, email)
        assert response.status_code == 201
        session = bearer(response.json()["token"])
        with psycopg.connect(db) as conn:
            if reason == "absolute":
                conn.execute(
                    """
                    UPDATE sesiones_usuario SET creada_en = now() - interval '9 hours',
                        expira_en = now() - interval '1 hour', ultima_actividad_en = now() - interval '2 hours'
                    WHERE ciudadano_id = %s
                    """,
                    (account_id,),
                )
            elif reason == "idle":
                conn.execute(
                    """
                    UPDATE sesiones_usuario SET creada_en = now() - interval '40 minutes',
                        ultima_actividad_en = now() - interval '31 minutes'
                    WHERE ciudadano_id = %s
                    """,
                    (account_id,),
                )
            else:
                conn.execute("UPDATE ciudadanos SET estado = 'inactivo' WHERE id = %s", (account_id,))
        assert http.get(CURRENT_URL, headers=session).status_code == 401
        assert http.delete(CURRENT_URL, headers=session).status_code == 401


@pytest.mark.parametrize("role,allowed", [("administrador", WEB), ("funcionario", WEB), ("cuadrilla", MOBILE)])
def test_restricted_roles_require_matching_qa_channel(db, role, allowed, monkeypatch):
    account_id, email = seed_account(db, role)
    qa_key = QA_WEB if allowed is WEB else QA_MOBILE
    wrong_key = QA_MOBILE if allowed is WEB else QA_WEB
    trusted = {**allowed, "X-SGIP-QA-Canal": qa_key}
    other_channel = MOBILE if allowed is WEB else WEB
    with client() as http:
        assert login(http, email, allowed).status_code == 403
        assert login(http, email, {**allowed, "X-SGIP-QA-Canal": wrong_key}).status_code == 403
        assert login(http, email, {**other_channel, "X-SGIP-QA-Canal": wrong_key}).status_code == 403
        assert open_sessions(db, account_id) == 0
        permitted = login(http, email, trusted)
        assert permitted.status_code == 201
        assert permitted.json()["usuario"]["rol"] == role
        current = bearer(permitted.json()["token"], trusted) if allowed is MOBILE else trusted
        assert http.get(CURRENT_URL, headers=current).status_code == 200
        assert http.get(CURRENT_URL, headers={
            name: value for name, value in current.items() if name != "X-SGIP-QA-Canal"
        }).status_code == 403
        with client() as other_device:
            assert login(other_device, email, other_channel).status_code == 403
        assert http.get(CURRENT_URL, headers=current).status_code == 200
        monkeypatch.setenv("APP_ENV", "production")
        assert http.get(CURRENT_URL, headers=current).status_code == 403
        assert login(http, email, trusted).status_code == 403
    assert open_sessions(db, account_id) == 1


def test_browser_origin_and_cookies_are_not_mobile_credentials(db):
    _, email = seed_account(db)
    with client() as http:
        assert login(http, email, {**WEB, "Origin": "https://other.example.test"}).status_code == 403
        assert login(http, email, {"X-SGIP-Canal": "web"}).status_code == 403
        assert login(http, email, {**MOBILE, "Origin": ORIGIN}).status_code == 403
        assert login(http, email, WEB).status_code == 201
        assert http.delete(CURRENT_URL, headers={**WEB, "Origin": "https://other.example.test"}).status_code == 403
        assert http.get(CURRENT_URL, headers=MOBILE).status_code == 401
        assert http.get(CURRENT_URL, headers=WEB).status_code == 200


def test_replacement_and_late_logout_do_not_close_new_session(db):
    _, email = seed_account(db)
    with client() as first, client() as second:
        first_token = login(first, email).json()["token"]
        second_token = login(second, email).json()["token"]
        assert first_token != second_token
        assert first.get(CURRENT_URL, headers=bearer(first_token)).status_code == 401
        assert first.delete(CURRENT_URL, headers=bearer(first_token)).status_code == 401
        assert second.get(CURRENT_URL, headers=bearer(second_token)).status_code == 200


def test_concurrent_admissions_leave_only_the_last_session(db):
    account_id, email = seed_account(db)

    def sign_in(_):
        with client() as http:
            result = login(http, email)
            assert result.status_code == 201
            return result.json()["token"]

    with ThreadPoolExecutor(max_workers=2) as executor:
        tokens = list(executor.map(sign_in, range(2)))
    with client() as http:
        statuses = [http.get(CURRENT_URL, headers=bearer(token)).status_code for token in tokens]
    assert sorted(statuses) == [200, 401]
    assert open_sessions(db, account_id) == 1


def test_failed_replacement_rolls_back_previous_revocation(db):
    account_id, email = seed_account(db)
    with client() as http:
        token = login(http, email).json()["token"]
        with psycopg.connect(db) as conn:
            conn.execute(
                """
                CREATE FUNCTION qa_fail_session() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN RAISE EXCEPTION 'QA fixture'; END;
                $$;
                CREATE TRIGGER qa_fail_session BEFORE INSERT ON sesiones_usuario
                    FOR EACH ROW EXECUTE FUNCTION qa_fail_session();
                """
            )
        try:
            failure = login(http, email)
            assert failure.status_code == 503 and "QA fixture" not in failure.text
            assert http.get(CURRENT_URL, headers=bearer(token)).status_code == 200
            assert open_sessions(db, account_id) == 1
        finally:
            with psycopg.connect(db) as conn:
                conn.execute("DROP TRIGGER qa_fail_session ON sesiones_usuario; DROP FUNCTION qa_fail_session()")


def test_registration_credentials_work_after_migration_without_automatic_session(db):
    with client() as http:
        registered = http.post(
            "/api/v1/ciudadanos",
            json={"nombre": "Alta Ficticia", "correo": "alta@example.com", "contrasena": PASSWORD},
        )
        assert registered.status_code == 201
        assert "set-cookie" not in registered.headers and registered.json()["rol"] == "ciudadano"
        assert http.get(CURRENT_URL, headers=MOBILE).status_code == 401
        assert open_sessions(db, registered.json()["id"]) == 0
        session = login(http, "alta@example.com")
        assert session.status_code == 201
        assert session.json()["usuario"]["id"] == registered.json()["id"]


def test_upgrade_preserves_registration_rows_and_audit(db):
    migrate(db, "002_sesiones_usuario.down.sql")
    with client() as http:
        assert http.post(
            "/api/v1/ciudadanos",
            json={"nombre": "Alta previa ficticia", "correo": "previa@example.com", "contrasena": PASSWORD},
        ).status_code == 201
    with psycopg.connect(db) as conn:
        before = conn.execute(
            "SELECT c.id, c.nombre, c.correo, c.password_hash, c.rol, c.estado, c.fecha_registro, a.id, a.fecha "
            "FROM ciudadanos c JOIN auditoria_ciudadanos a ON a.ciudadano_id = c.id"
        ).fetchone()
    migrate(db, "002_sesiones_usuario.up.sql")
    with psycopg.connect(db) as conn:
        after = conn.execute(
            "SELECT c.id, c.nombre, c.correo, c.password_hash, c.rol, c.estado, c.fecha_registro, a.id, a.fecha "
            "FROM ciudadanos c JOIN auditoria_ciudadanos a ON a.ciudadano_id = c.id"
        ).fetchone()
    assert before == after and before[3].startswith("scrypt$")
    with client() as http:
        assert login(http, "previa@example.com").status_code == 201


def test_reversal_refuses_to_discard_existing_restricted_accounts(db):
    account_id, _ = seed_account(db, "cuadrilla")
    with pytest.raises(psycopg.errors.CheckViolation):
        migrate(db, "002_sesiones_usuario.down.sql")
    with psycopg.connect(db) as conn:
        assert conn.execute("SELECT rol FROM ciudadanos WHERE id = %s", (account_id,)).fetchone() == ("cuadrilla",)
        assert conn.execute("SELECT to_regclass('sesiones_usuario') IS NOT NULL").fetchone() == (True,)


def test_d15_production_web_bff_hmac_and_mobile_attestation_gate(db, monkeypatch):
    import hashlib
    import hmac
    import time

    _, staff_email = seed_account(db, "funcionario")
    _, crew_email = seed_account(db, "cuadrilla")
    secret = "prod-bff-canal-secret-ficticio-32bytes-minimo"
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SGIP_WEB_CANAL_SECRET", secret)

    with client() as http:
        # Forged client header without BFF HMAC is rejected (403)
        assert http.post(
            SESSION_URL,
            headers=WEB,
            json={"correo": staff_email, "contrasena": PASSWORD},
        ).status_code == 403

        # Replayed/expired timestamp (> 60s) is rejected (403)
        old_ts = str(int(time.time()) - 120)
        old_sig = hmac.new(
            secret.encode("utf-8"), f"web:{old_ts}:{ORIGIN}:POST:{SESSION_URL}".encode("utf-8"), hashlib.sha256
        ).hexdigest()
        assert http.post(
            SESSION_URL,
            headers={**WEB, "X-SGIP-Canal-Ts": old_ts, "X-SGIP-Canal-Firma": old_sig},
            json={"correo": staff_email, "contrasena": PASSWORD},
        ).status_code == 403

        # Valid BFF HMAC attestation on web succeeds (201), but cannot be reused on another endpoint (403)
        now_ts = str(int(time.time()))
        now_sig = hmac.new(
            secret.encode("utf-8"), f"web:{now_ts}:{ORIGIN}:POST:{SESSION_URL}".encode("utf-8"), hashlib.sha256
        ).hexdigest()

        ok = http.post(
            SESSION_URL,
            headers={**WEB, "X-SGIP-Canal-Ts": now_ts, "X-SGIP-Canal-Firma": now_sig},
            json={"correo": staff_email, "contrasena": PASSWORD},
        )
        assert ok.status_code == 201

        assert http.get(
            CURRENT_URL,
            headers={**WEB, "X-SGIP-Canal-Ts": now_ts, "X-SGIP-Canal-Firma": now_sig},
        ).status_code == 403

        # Mobile in production remains blocked (403) until Play Integrity / App Attest on native build
        with client() as http_mob:
            assert http_mob.post(
                SESSION_URL,
                headers=MOBILE,
                json={"correo": crew_email, "contrasena": PASSWORD},
            ).status_code == 403


def test_health_endpoint_and_production_db_tls_enforcement(monkeypatch):
    from app.core.database import DatabaseUnavailable, _validated_dsn

    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(DatabaseUnavailable):
        _validated_dsn("postgresql://u:p@db.example:5432/postgres?sslmode=disable")
    _, kwargs = _validated_dsn("postgresql://u:p@db.example:5432/postgres")
    assert kwargs["sslmode"] == "require"

    with client() as http:
        res = http.get("/api/v1/salud")
        assert res.status_code == 200
        assert res.json() == {"ok": True}


@pytest.fixture
def attestation_db(db):
    migrate(db, "013_atestacion_movil.up.sql")
    try:
        yield db
    finally:
        migrate(db, "013_atestacion_movil.down.sql")


def test_mobile_hardware_attestation_pop_replay_and_revocation(attestation_db, monkeypatch):
    import base64
    import hashlib
    import hmac
    import time
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from app.core.android_attestation import VerifiedAttestation
    import app.controllers.sessions as sess_ctrl

    db = attestation_db
    _, cit_email = seed_account(db, "ciudadano")
    _, crew_email = seed_account(db, "cuadrilla")
    _, staff_email = seed_account(db, "funcionario")
    _, admin_email = seed_account(db, "administrador")

    pkg = "com.sgip.pereira.movil"
    signer = "a" * 64
    web_secret = "prod-bff-canal-secret-ficticio-32bytes-minimo"
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SGIP_ANDROID_PACKAGE", pkg)
    monkeypatch.setenv("SGIP_ANDROID_SIGNER_SHA256", signer)
    monkeypatch.setenv("SGIP_WEB_CANAL_SECRET", web_secret)

    # Real ECDSA P-256 key pair representing the hardware TEE key
    hw_priv = ec.generate_private_key(ec.SECP256R1())
    hw_pub = hw_priv.public_key()
    spki_der = hw_pub.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    pub_pem = hw_pub.public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode("utf-8")

    def fake_verify(chain_b64, expected_challenge, auth_pkg, auth_signer, **kwargs):
        assert auth_pkg == pkg
        assert auth_signer == signer
        if chain_b64 == ["bad", "cert"]:
            from app.core.android_attestation import AttestationError
            raise AttestationError("invalid")
        return VerifiedAttestation(
            spki_sha256=hashlib.sha256(spki_der).hexdigest(),
            public_key_pem=pub_pem,
            security_level=1,
            package_name=pkg,
            signer_sha256=signer,
            verified_boot_state="VERIFIED",
            device_locked=True,
            root_sha256="b" * 64,
        )

    monkeypatch.setattr(sess_ctrl, "verify_android_attestation", fake_verify)

    def sign_pop(device_id: str, method: str, path: str, nonce: str | None = None, ts_val: int | None = None):
        ts = str(ts_val if ts_val is not None else int(time.time()))
        n = nonce or f"nonce-{uuid4().hex}"
        msg = f"movil:{ts}:{n}:{method}:{path}".encode("utf-8")
        sig = base64.b64encode(hw_priv.sign(msg, ec.ECDSA(hashes.SHA256()))).decode("ascii")
        return {
            **MOBILE,
            "X-SGIP-Dispositivo-Id": device_id,
            "X-SGIP-Movil-Ts": ts,
            "X-SGIP-Movil-Nonce": n,
            "X-SGIP-Movil-Firma": sig,
        }

    with client() as http_mob, client() as http_web:
        # 1. Issue single-use challenge
        ch = http_mob.post(f"{SESSION_URL}/movil/desafio", headers=MOBILE)
        assert ch.status_code == 201
        desafio = ch.json()["desafio"]

        # Invalid attestation rejected (403) and consumes challenge
        assert http_mob.post(
            f"{SESSION_URL}/movil/registrar-dispositivo",
            headers=MOBILE,
            json={"desafio": desafio, "cadena_certificados_b64": ["bad", "cert"]},
        ).status_code == 403

        # Reusing consumed challenge rejected (403)
        assert http_mob.post(
            f"{SESSION_URL}/movil/registrar-dispositivo",
            headers=MOBILE,
            json={"desafio": desafio, "cadena_certificados_b64": ["ok", "ok"]},
        ).status_code == 403

        # 2. Valid challenge + attestation -> device registered
        ch2 = http_mob.post(f"{SESSION_URL}/movil/desafio", headers=MOBILE).json()["desafio"]
        reg = http_mob.post(
            f"{SESSION_URL}/movil/registrar-dispositivo",
            headers=MOBILE,
            json={"desafio": ch2, "cadena_certificados_b64": ["leaf", "root"]},
        )
        assert reg.status_code == 201
        device_id = reg.json()["dispositivo_id"]
        assert reg.json()["nivel_seguridad"] == "TEE"

        # 3. Unattested citizen/crew rejected in production (403)
        assert http_mob.post(
            SESSION_URL, headers=MOBILE, json={"correo": cit_email, "contrasena": PASSWORD}
        ).status_code == 403

        # 4. Citizen login & session check with PoP succeeds
        cit_login = http_mob.post(
            SESSION_URL,
            headers=sign_pop(device_id, "POST", SESSION_URL),
            json={"correo": cit_email, "contrasena": PASSWORD},
        )
        assert cit_login.status_code == 201
        cit_tok = cit_login.json()["token"]
        assert http_mob.get(
            CURRENT_URL, headers={**sign_pop(device_id, "GET", CURRENT_URL), "Authorization": f"Bearer {cit_tok}"}
        ).status_code == 200

        # 5. Replay of exact same nonce rejected (403)
        replayed_headers = sign_pop(device_id, "GET", CURRENT_URL, nonce="fixed-replay-nonce-123456")
        assert http_mob.get(
            CURRENT_URL, headers={**replayed_headers, "Authorization": f"Bearer {cit_tok}"}
        ).status_code == 200
        assert http_mob.get(
            CURRENT_URL, headers={**replayed_headers, "Authorization": f"Bearer {cit_tok}"}
        ).status_code == 403

        # 6. Crew login succeeds; Official from mobile rejected (403); Crew from web BFF rejected (403)
        crew_login = http_mob.post(
            SESSION_URL,
            headers=sign_pop(device_id, "POST", SESSION_URL),
            json={"correo": crew_email, "contrasena": PASSWORD},
        )
        assert crew_login.status_code == 201
        crew_tok = crew_login.json()["token"]

        assert http_mob.post(
            SESSION_URL,
            headers=sign_pop(device_id, "POST", SESSION_URL),
            json={"correo": staff_email, "contrasena": PASSWORD},
        ).status_code == 403

        ts_w = str(int(time.time()))
        sig_w = hmac.new(
            web_secret.encode("utf-8"), f"web:{ts_w}:{ORIGIN}:POST:{SESSION_URL}".encode("utf-8"), hashlib.sha256
        ).hexdigest()
        assert http_web.post(
            SESSION_URL,
            headers={**WEB, "X-SGIP-Canal-Ts": ts_w, "X-SGIP-Canal-Firma": sig_w},
            json={"correo": crew_email, "contrasena": PASSWORD},
        ).status_code == 403

        # 7. Admin revokes device via web BFF -> mobile PoP rejected (403) and session revoked
        assert http_web.post(
            SESSION_URL,
            headers={**WEB, "X-SGIP-Canal-Ts": ts_w, "X-SGIP-Canal-Firma": sig_w},
            json={"correo": admin_email, "contrasena": PASSWORD},
        ).status_code == 201
        rev_path = f"{SESSION_URL}/movil/dispositivos/{device_id}/revocar"
        sig_rev = hmac.new(
            web_secret.encode("utf-8"), f"web:{ts_w}:{ORIGIN}:POST:{rev_path}".encode("utf-8"), hashlib.sha256
        ).hexdigest()
        assert http_web.post(
            rev_path,
            headers={**WEB, "X-SGIP-Canal-Ts": ts_w, "X-SGIP-Canal-Firma": sig_rev},
            json={"motivo": "Dispositivo extraviado"},
        ).status_code == 204

        assert http_mob.get(
            CURRENT_URL, headers={**sign_pop(device_id, "GET", CURRENT_URL), "Authorization": f"Bearer {crew_tok}"}
        ).status_code == 403

    # 8. Migration 013 rollback & reapply
    migrate(db, "013_atestacion_movil.down.sql")
    migrate(db, "013_atestacion_movil.up.sql")
