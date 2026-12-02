"""Tests for scripts/migrar_bd.py (001..012 discovery, TLS validation, idempotent run)."""

import os
from pathlib import Path
import sys
import unittest

import psycopg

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
        self.assertEqual(kwargs_vf, {})
        os.environ["PGSSLROOTCERT"] = "/etc/ssl/supabase-ca.crt"
        try:
            _, kwargs_ca = validate_tls_dsn("postgresql://u:p@host:5432/db", require_tls=True)
            self.assertEqual(kwargs_ca["sslmode"], "verify-full")
            self.assertEqual(kwargs_ca["sslrootcert"], "/etc/ssl/supabase-ca.crt")
        finally:
            os.environ.pop("PGSSLROOTCERT", None)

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
