"""Business logic for indicators, SLA times, and automatic overdue alerts (RF-054..RF-059, CU-19, CU-26)."""

from __future__ import annotations

import os
from datetime import date, datetime, timezone
from uuid import UUID

from psycopg.rows import dict_row

from app.core.database import DatabaseUnavailable, connect
from app.repositories.indicadores import IndicadoresRepository
from app.services.accounts import PermissionDenied
from app.services.sessions import SessionService


def evaluation_interval_seconds() -> int:
    raw = os.getenv("SGIP_VENCIMIENTOS_INTERVALO_SEGUNDOS", "300").strip()
    try:
        value = int(raw)
    except ValueError:
        return 300
    return max(0, value)


def run_scheduled_overdue_evaluation() -> dict | None:
    """Execute overdue alert evaluation outside HTTP request context (background scheduler)."""
    if not os.environ.get("DATABASE_URL"):
        return None
    repo = IndicadoresRepository()
    try:
        with connect() as conn:
            conn.row_factory = dict_row
            with conn.transaction():
                with conn.cursor() as cursor:
                    result = repo.evaluate_overdue_alerts(cursor)
                    return {
                        "evaluado_en": datetime.now(timezone.utc),
                        **result,
                    }
    except DatabaseUnavailable:
        return None


class IndicadoresValidationError(Exception):
    """Invalid filter range for indicators query."""


class IndicadoresService:
    def __init__(
        self,
        repository: IndicadoresRepository,
        sessions: SessionService,
        token: str | None,
        channel: str,
        verified: bool,
    ) -> None:
        self._repository = repository
        self._sessions = sessions
        self._token = token
        self._channel = channel
        self._verified = verified

    def _require_staff_web(self, actor: dict) -> None:
        if actor["rol"] not in {"funcionario", "administrador"} or self._channel != "web":
            raise PermissionDenied

    def get_dashboard(
        self,
        categoria_id: UUID | None = None,
        zona_id: UUID | None = None,
        estado_codigo: str | None = None,
        prioridad_id: UUID | None = None,
        solo_vencidos: bool = False,
        fecha_desde: date | None = None,
        fecha_hasta: date | None = None,
    ) -> dict:
        if fecha_desde is not None and fecha_hasta is not None and fecha_desde > fecha_hasta:
            raise IndicadoresValidationError("La fecha inicial no puede ser posterior a la fecha final.")
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (
            cursor,
            actor,
            _,
        ):
            self._require_staff_web(actor)
            catalogs = self._repository.fetch_filter_catalogs(cursor)
            summary = self._repository.fetch_summary_and_breakdowns(
                cursor,
                categoria_id=categoria_id,
                zona_id=zona_id,
                estado_codigo=estado_codigo,
                prioridad_id=prioridad_id,
                solo_vencidos=solo_vencidos,
                fecha_desde=fecha_desde,
                fecha_hasta=fecha_hasta,
            )
            return {
                "evaluado_en": datetime.now(timezone.utc),
                "intervalo_evaluacion_segundos": evaluation_interval_seconds(),
                "filtros_disponibles": catalogs,
                **summary,
            }

    def evaluate_overdue(self) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (
            cursor,
            actor,
            _,
        ):
            self._require_staff_web(actor)
            result = self._repository.evaluate_overdue_alerts(cursor)
            return {
                "evaluado_en": datetime.now(timezone.utc),
                **result,
            }
