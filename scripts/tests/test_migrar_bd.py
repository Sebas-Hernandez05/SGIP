"""Tests for scripts/migrar_bd.py (001..013 discovery, TLS validation, idempotent run)."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from migrar_bd import apply_migrations, discover_migrations, validate_tls_dsn  # noqa: E402


class MigrarBdTests(unittest.TestCase):
    def test_discovers_migrations_001_to_013_in_order(self):
        found = discover_migrations()
        prefixes = [name.split("_", 1)[0] for name, _ in found]
        self.assertEqual(prefixes[0], "001")
        self.assertEqual(prefixes[-1], "013")
        self.assertEqual(len(found), 13)

    def test_production_tls_validation(self):
        with self.assertRaises(ValueError):
            validate_tls_dsn("postgresql://u:p@host:5432/db?sslmode=disable", require_tls=True)
        _, kwargs = validate_tls_dsn("postgresql://u:p@host:5432/db", require_tls=True)
        self.assertEqual(kwargs.get("sslmode"), "require")
        _, kwargs_vf = validate_tls_dsn("postgresql://u:p@host:5432/db?sslmode=verify-full", require_tls=True)
        self.assertEqual(kwargs_vf, {"sslmode": "verify-full"})
        os.environ["PGSSLROOTCERT"] = "/etc/ssl/supabase-ca.crt"
        try:
            _, kwargs_ca = validate_tls_dsn("postgresql://u:p@host:5432/db", require_tls=True)
            self.assertEqual(kwargs_ca["sslmode"], "verify-full")
            self.assertEqual(kwargs_ca["sslrootcert"], "/etc/ssl/supabase-ca.crt")
        finally:
            os.environ.pop("PGSSLROOTCERT", None)

    def test_tls_rejects_keyword_dsn_and_insecure_environment(self):
        with self.assertRaises(ValueError):
            validate_tls_dsn("host=remote dbname=sgip sslmode=disable", require_tls=True)
        with patch.dict(os.environ, {"PGSSLMODE": "disable"}):
            with self.assertRaises(ValueError):
                validate_tls_dsn("postgresql://remote/sgip", require_tls=True)

    @contextmanager
    def isolated_migrations(self, statements):
        db_url = os.getenv("TEST_DATABASE_URL")
        if not db_url:
            self.skipTest("TEST_DATABASE_URL not configured")
        namespace = "qa_migrar_" + uuid4().hex
        with psycopg.connect(db_url, autocommit=True) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(namespace)))
        try:
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory)
                for name, statement in statements.items():
                    (path / name).write_text(statement, encoding="utf-8")
                yield make_conninfo(db_url, options=f"-csearch_path={namespace}"), path
        finally:
            with psycopg.connect(db_url, autocommit=True) as conn:
                conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(namespace)))

    def test_schema_rolls_back_if_tracking_write_fails(self):
        # A crash/failure between DDL and version recording must leave neither committed.
        with self.isolated_migrations({"001_probe.up.sql": "BEGIN; CREATE TABLE probe (id int); COMMIT;"}) as (url, path):
            with psycopg.connect(url, autocommit=True) as conn:
                conn.execute("CREATE TABLE esquema_migraciones (version TEXT PRIMARY KEY CHECK (version <> '001_probe'), aplicada_en TIMESTAMPTZ DEFAULT now())")
            with self.assertRaises(psycopg.errors.CheckViolation):
                apply_migrations(url, path)
            with psycopg.connect(url) as conn:
                self.assertIsNone(conn.execute("SELECT to_regclass('probe')").fetchone()[0])
                self.assertEqual(conn.execute("SELECT count(*) FROM esquema_migraciones").fetchone()[0], 0)

    def test_failed_sql_keeps_only_completed_versions(self):
        statements = {
            "001_probe.up.sql": "BEGIN; CREATE TABLE probe (id int); COMMIT;",
            "002_failure.up.sql": "BEGIN; CREATE TABLE partial (id int); SELECT 1/0; COMMIT;",
        }
        with self.isolated_migrations(statements) as (url, path):
            with self.assertRaises(psycopg.errors.DivisionByZero):
                apply_migrations(url, path)
            with psycopg.connect(url) as conn:
                self.assertEqual(conn.execute("SELECT version FROM esquema_migraciones").fetchall(), [("001_probe",)])
                self.assertIsNone(conn.execute("SELECT to_regclass('partial')").fetchone()[0])
            (path / "002_failure.up.sql").write_text("BEGIN; CREATE TABLE partial (id int); COMMIT;", encoding="utf-8")
            self.assertEqual(apply_migrations(url, path), ["002_failure"])

    def test_concurrent_runners_apply_each_version_once(self):
        with self.isolated_migrations({"001_probe.up.sql": "BEGIN; CREATE TABLE probe (id int); COMMIT;"}) as (url, path):
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(lambda _: apply_migrations(url, path), range(2)))
            self.assertEqual(sorted(results, key=len), [[], ["001_probe"]])

    def test_upgrade_013_preserves_account_and_session_and_can_revert(self):
        migrations = dict((path.name, path.read_text(encoding="utf-8"))
                          for version, path in discover_migrations()
                          if int(version[:3]) <= 12)
        source = SCRIPTS_DIR.parent / "backend" / "migrations"
        with self.isolated_migrations(migrations) as (url, path):
            self.assertEqual(len(apply_migrations(url, path)), 12)
            citizen, session = uuid4(), uuid4()
            with psycopg.connect(url) as conn:
                conn.execute("INSERT INTO ciudadanos(id,nombre,correo,password_hash) VALUES (%s,'Persona Ficticia','upgrade@example.com','hash-ficticio')", (citizen,))
                conn.execute("INSERT INTO sesiones_usuario(id,ciudadano_id,token_hash,canal,creada_en,ultima_actividad_en,expira_en) VALUES (%s,%s,%s,'web',now(),now(),now()+interval '1 hour')", (session, citizen, b"x" * 32))
                account_before = conn.execute("SELECT to_jsonb(c) FROM ciudadanos c WHERE id=%s", (citizen,)).fetchone()[0]
                session_before = conn.execute("SELECT to_jsonb(s) FROM sesiones_usuario s WHERE id=%s", (session,)).fetchone()[0]
            (path / "013_atestacion_movil.up.sql").write_text((source / "013_atestacion_movil.up.sql").read_text(encoding="utf-8"), encoding="utf-8")
            self.assertEqual(apply_migrations(url, path), ["013_atestacion_movil"])
            with psycopg.connect(url) as conn:
                self.assertEqual(conn.execute("SELECT to_jsonb(c) FROM ciudadanos c WHERE id=%s", (citizen,)).fetchone()[0], account_before)
                self.assertEqual(conn.execute("SELECT to_jsonb(s) - 'dispositivo_atestado_id' FROM sesiones_usuario s WHERE id=%s", (session,)).fetchone()[0], session_before)
                self.assertIsNone(conn.execute("SELECT dispositivo_atestado_id FROM sesiones_usuario WHERE id=%s", (session,)).fetchone()[0])
            with psycopg.connect(url, autocommit=True) as conn:
                conn.execute((source / "013_atestacion_movil.down.sql").read_text(encoding="utf-8"))
                # The standalone reversal leaves version administration to the operator.
                conn.execute("DELETE FROM esquema_migraciones WHERE version='013_atestacion_movil'")
                self.assertEqual(conn.execute("SELECT to_jsonb(s) FROM sesiones_usuario s WHERE id=%s", (session,)).fetchone()[0], session_before)
                self.assertEqual(conn.execute("SELECT to_jsonb(c) FROM ciudadanos c WHERE id=%s", (citizen,)).fetchone()[0], account_before)
                for table in ("desafios_atestacion_movil", "dispositivos_moviles_atestados", "solicitudes_movil_no_repeticion"):
                    self.assertIsNone(conn.execute("SELECT to_regclass(%s)", (table,)).fetchone()[0])
            self.assertEqual(apply_migrations(url, path), ["013_atestacion_movil"])

    def test_apply_migrations_idempotently_when_test_db_configured(self):
        db_url = os.getenv("TEST_DATABASE_URL")
        if not db_url:
            self.skipTest("TEST_DATABASE_URL not configured")
        first = apply_migrations(db_url, require_tls=False)
        self.assertEqual(len(first), 13)
        second = apply_migrations(db_url, require_tls=False)
        self.assertEqual(second, [])
        with psycopg.connect(db_url) as conn:
            count = conn.execute("SELECT count(*) FROM esquema_migraciones").fetchone()[0]
            self.assertEqual(count, 13)


if __name__ == "__main__":
    unittest.main()
