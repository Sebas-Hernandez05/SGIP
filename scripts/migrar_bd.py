"""Reproducible PostgreSQL migration runner for SGIP (001..012) with TLS enforcement."""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import psycopg
from psycopg.conninfo import conninfo_to_dict

MIGRATION_RE = re.compile(r"^(\d{3})_([a-z0-9_]+)\.up\.sql$")
VALID_PROD_SSL = {"require", "verify-ca", "verify-full"}
DEFAULT_MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "backend" / "migrations"


def discover_migrations(migrations_dir: Path = DEFAULT_MIGRATIONS_DIR) -> list[tuple[str, Path]]:
    found: list[tuple[str, Path]] = []
    for path in sorted(migrations_dir.glob("*.up.sql")):
        match = MIGRATION_RE.match(path.name)
        if not match:
            raise ValueError(f"Nombre de migración inválido: {path.name}")
        found.append((f"{match.group(1)}_{match.group(2)}", path))
    if not found:
        raise ValueError("No se encontraron migraciones .up.sql.")
    return found


def validate_tls_dsn(database_url: str, require_tls: bool) -> tuple[str, dict[str, str]]:
    if not database_url:
        raise ValueError("DATABASE_URL es obligatorio.")
    kwargs: dict[str, str] = {}
    if require_tls:
        ssl_mode = conninfo_to_dict(database_url).get("sslmode") or os.getenv("PGSSLMODE")
        if ssl_mode and ssl_mode not in VALID_PROD_SSL:
            raise ValueError("En producción sslmode debe ser require, verify-ca o verify-full.")
        root_cert = os.getenv("PGSSLROOTCERT", "").strip()
        if root_cert:
            kwargs["sslrootcert"] = root_cert
        kwargs["sslmode"] = ssl_mode or ("verify-full" if root_cert else "require")
    return database_url, kwargs


def ensure_tracking_table(conn) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS esquema_migraciones (
            version TEXT PRIMARY KEY,
            aplicada_en TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )


def apply_migrations(
    database_url: str,
    migrations_dir: Path = DEFAULT_MIGRATIONS_DIR,
    *,
    require_tls: bool = False,
    dry_run: bool = False,
    baseline_until: str | None = None,
) -> list[str]:
    dsn, kwargs = validate_tls_dsn(database_url, require_tls)
    migrations = discover_migrations(migrations_dir)

    if dry_run:
        return [name for name, _ in migrations]

    applied_now: list[str] = []
    lock_id = 74839201
    with psycopg.connect(dsn, autocommit=True, connect_timeout=10, **kwargs) as conn:
        conn.execute("SELECT pg_advisory_lock(%s)", (lock_id,))
        try:
            ensure_tracking_table(conn)
            existing = {
                row[0] for row in conn.execute("SELECT version FROM esquema_migraciones").fetchall()
            }
            for version, path in migrations:
                if version in existing:
                    continue
                if baseline_until and version <= baseline_until:
                    conn.execute("INSERT INTO esquema_migraciones (version) VALUES (%s)", (version,))
                    applied_now.append(f"baseline:{version}")
                    continue
                sql = path.read_text(encoding="utf-8").strip()
                # Keep the SQL files usable independently. The runner owns the
                # transaction so the schema and version always commit together.
                body = re.fullmatch(r"BEGIN;\s*(.*?)\s*COMMIT;", sql, flags=re.DOTALL | re.IGNORECASE)
                if body is None:
                    raise ValueError(f"La migración {path.name} debe comenzar con BEGIN y terminar con COMMIT.")
                with conn.transaction():
                    conn.execute(body.group(1))
                    conn.execute("INSERT INTO esquema_migraciones (version) VALUES (%s)", (version,))
                applied_now.append(version)
        finally:
            conn.execute("SELECT pg_advisory_unlock(%s)", (lock_id,))
    return applied_now


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Aplica migraciones SQL 001..012 de SGIP en orden.")
    parser.add_argument("--dry-run", action="store_true", help="Lista migraciones sin conectar ni ejecutar.")
    parser.add_argument("--production", action="store_true", help="Exige TLS (sslmode=require/verify-ca/verify-full).")
    parser.add_argument("--baseline", default=None, help="Registra versiones <= baseline sin re-ejecutar SQL.")
    args = parser.parse_args(argv)

    require_tls = args.production or os.getenv("APP_ENV") == "production"
    db_url = os.getenv("DATABASE_URL", "")
    if args.dry_run:
        for version, path in discover_migrations():
            print(f"{version} -> {path.name}")
        return 0
    if not db_url:
        print("DATABASE_URL no está definido.", file=sys.stderr)
        return 1
    result = apply_migrations(db_url, require_tls=require_tls, baseline_until=args.baseline)
    print(f"Migraciones aplicadas ({len(result)}): {', '.join(result) if result else 'ninguna pendiente'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
