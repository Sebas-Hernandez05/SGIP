"""PostgreSQL connections owned exclusively by the central API."""

import os
from urllib.parse import parse_qs, urlparse

import psycopg


class DatabaseUnavailable(Exception):
    """Persistence cannot complete the requested operation."""


_VALID_PROD_SSL = {"require", "verify-ca", "verify-full"}
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def _validated_dsn(database_url: str) -> tuple[str, dict[str, str]]:
    kwargs: dict[str, str] = {}
    if os.getenv("APP_ENV") == "production":
        parsed = urlparse(database_url)
        if (parsed.hostname or "").lower() not in _LOOPBACK_HOSTS:
            ssl_vals = parse_qs(parsed.query).get("sslmode", [])
            if ssl_vals and ssl_vals[0] not in _VALID_PROD_SSL:
                raise DatabaseUnavailable("La base de datos de producción exige conexión TLS.")
            root_cert = os.getenv("PGSSLROOTCERT", "").strip()
            if root_cert:
                kwargs["sslrootcert"] = root_cert
            if not ssl_vals:
                default_mode = "verify-full" if root_cert else "require"
                kwargs["sslmode"] = os.getenv("PGSSLMODE", default_mode)
                if kwargs["sslmode"] not in _VALID_PROD_SSL:
                    raise DatabaseUnavailable("La base de datos de producción exige conexión TLS.")
    return database_url, kwargs


def connect():
    """Open a bounded connection without exposing configuration in errors."""
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise DatabaseUnavailable("La base de datos no está disponible.")
    try:
        dsn, kwargs = _validated_dsn(database_url)
        return psycopg.connect(dsn, connect_timeout=5, **kwargs)
    except DatabaseUnavailable:
        raise
    except psycopg.Error:
        raise DatabaseUnavailable("La base de datos no está disponible.") from None
