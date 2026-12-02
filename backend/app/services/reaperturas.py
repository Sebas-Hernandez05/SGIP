"""Report reopening rules and their transactional audit history."""

from uuid import UUID

from app.repositories.reaperturas import ReaperturaConflict, ReaperturasRepository
from app.repositories.reportes import ReportForbidden, ReportesRepository
from app.schemas.reaperturas import ReaperturaRequest, ReaperturaResolution
from app.schemas.sessions import Channel
from app.services.accounts import PermissionDenied
from app.services.sessions import SessionService


class ReaperturasService:
    def __init__(
        self, repository: ReaperturasRepository, reports: ReportesRepository, sessions: SessionService,
        token: str, channel: Channel, verified: bool,
    ) -> None:
        self._repository = repository
        self._reports = reports
        self._sessions = sessions
        self._token = token
        self._channel = channel
        self._verified = verified

    def _is_staff_web(self, actor: dict) -> bool:
        return actor["rol"] == "funcionario" and self._channel == "web" and self._verified

    @staticmethod
    def _require_owner(actor: dict, report: dict) -> None:
        if actor["id"] != report["ciudadano_id"]:
            raise ReportForbidden

    @staticmethod
    def _require_closed(report: dict) -> None:
        if report["estado_codigo"] != "cerrado":
            raise ReaperturaConflict

    def list_requests(self, reporte_id: UUID) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            is_citizen = actor["rol"] == "ciudadano"
            is_staff = self._is_staff_web(actor)
            if not is_citizen and not is_staff:
                raise PermissionDenied
            report = self._reports.lock_report(cursor, reporte_id, write=False)
            if is_citizen:
                self._require_owner(actor, report)
            requests = self._repository.list_requests(cursor, reporte_id)
            closed = report["estado_codigo"] == "cerrado"
            pending = any(request["estado"] == "PENDIENTE" for request in requests)
            return {
                "items": requests,
                "puede_solicitar": is_citizen and closed and not pending,
                "puede_decidir": is_staff and closed and pending,
            }

    def request_reopening(self, reporte_id: UUID, payload: ReaperturaRequest) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            if actor["rol"] != "ciudadano":
                raise PermissionDenied
            report = self._reports.lock_report(cursor, reporte_id, write=True)
            self._require_owner(actor, report)
            self._require_closed(report)
            pending = self._repository.get_pending(cursor, reporte_id)
            if pending is not None:
                if pending["motivo"] == payload.motivo:
                    return pending
                raise ReaperturaConflict
            request = self._repository.create_request(cursor, reporte_id, actor["id"], payload.motivo)
            self._reports.add_history(
                cursor, reporte_id, actor["id"], "reapertura_solicitada", "cerrado", "cerrado",
                {"solicitud_id": str(request["id"]), "motivo": payload.motivo},
            )
            return request

    def decide(self, reporte_id: UUID, solicitud_id: UUID, payload: ReaperturaResolution) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            if not self._is_staff_web(actor):
                raise PermissionDenied
            report = self._reports.lock_report(cursor, reporte_id, write=True)
            current = self._repository.lock_request(cursor, reporte_id, solicitud_id)
            if current["estado"] != "PENDIENTE":
                if (
                    current["estado"] == payload.decision
                    and current["motivo_decision"] == payload.motivo
                    and current["decidida_por_id"] == actor["id"]
                ):
                    return current
                raise ReaperturaConflict
            self._require_closed(report)
            request = self._repository.resolve_request(
                cursor, solicitud_id, actor["id"], payload.decision, payload.motivo,
            )
            if payload.decision == "APROBADA":
                self._repository.reopen_report(cursor, reporte_id)
                operation, state = "reapertura_aprobada", "clasificado"
            else:
                operation, state = "reapertura_rechazada", "cerrado"
            self._reports.add_history(
                cursor, reporte_id, actor["id"], operation, "cerrado", state,
                {"solicitud_id": str(solicitud_id), "motivo": payload.motivo},
            )
            return request
