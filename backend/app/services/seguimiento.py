"""Permission and consistency rules for report follow-up."""

from uuid import UUID

from app.repositories.reportes import ReportForbidden, ReportesRepository
from app.repositories.seguimiento import SeguimientoConflict, SeguimientoRepository, SolicitudInformacionNotFound
from app.schemas.seguimiento import SolicitudInformacionInput, TextoSeguimiento, ValidacionCiudadanaInput
from app.schemas.sessions import Channel
from app.services.accounts import PermissionDenied
from app.services.sessions import SessionService


class SeguimientoService:
    def __init__(
        self, repository: SeguimientoRepository, reports: ReportesRepository, sessions: SessionService,
        token: str, channel: Channel, verified: bool,
    ) -> None:
        self._repository = repository
        self._reports = reports
        self._sessions = sessions
        self._token = token
        self._channel = channel
        self._verified = verified

    def _is_staff(self, actor: dict) -> bool:
        return actor["rol"] == "funcionario" and self._channel == "web" and self._verified

    def _require_staff(self, actor: dict) -> None:
        if not self._is_staff(actor):
            raise PermissionDenied

    def _lock_owned_report(self, cursor, reporte_id: UUID, actor: dict) -> dict:
        if actor["rol"] != "ciudadano":
            raise PermissionDenied
        report = self._reports.lock_report(cursor, reporte_id, write=True)
        if actor["id"] != report["ciudadano_id"]:
            raise ReportForbidden
        return report

    def get_follow_up(self, reporte_id: UUID) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            staff = self._is_staff(actor)
            citizen = actor["rol"] == "ciudadano"
            if not citizen and not staff:
                raise PermissionDenied
            report = self._reports.lock_report(cursor, reporte_id, write=False)
            if citizen and actor["id"] != report["ciudadano_id"]:
                raise ReportForbidden

            validation = self._repository.get_validation(cursor, reporte_id, report["ciudadano_id"])
            unfinished_orders = self._repository.count_unfinished_orders(cursor, reporte_id)
            state = report["estado_codigo"]
            return {
                "solicitudes_informacion": self._repository.list_requests(cursor, reporte_id),
                "validacion": validation,
                "puede_solicitar_informacion": staff,
                "puede_confirmar_resolucion": staff and state == "clasificado" and unfinished_orders == 0,
                "puede_cerrar": staff and state == "resuelto" and unfinished_orders == 0,
                "puede_valorar": citizen and state == "cerrado" and validation is None,
                "ordenes_pendientes": unfinished_orders,
            }

    def request_information(self, reporte_id: UUID, payload: SolicitudInformacionInput) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_staff(actor)
            report = self._reports.lock_report(cursor, reporte_id, write=True)
            existing = self._repository.find_request(cursor, reporte_id, payload.id)
            if existing is not None:
                if existing["solicitada_por_id"] == actor["id"] and existing["texto"] == payload.texto:
                    return existing
                raise SeguimientoConflict("El identificador de la solicitud ya está en uso.")
            created = self._repository.create_request(cursor, reporte_id, payload.id, actor["id"], payload.texto)
            state = report["estado_codigo"]
            self._reports.add_history(
                cursor, reporte_id, actor["id"], "informacion_solicitada", state, state,
                {"solicitud_id": str(payload.id), "texto": payload.texto},
            )
            self._repository.publish_request(
                cursor, reporte_id, payload.id, report["ciudadano_id"],
                f"El funcionario solicitó información para tu reporte {report['codigo']}: {payload.texto}",
            )
            return created

    def respond(self, reporte_id: UUID, solicitud_id: UUID, payload: TextoSeguimiento) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            report = self._lock_owned_report(cursor, reporte_id, actor)
            existing = self._repository.find_request(cursor, reporte_id, solicitud_id)
            if existing is None:
                raise SolicitudInformacionNotFound
            if existing["respuesta"] is not None:
                if existing["respuesta"] == payload.texto:
                    return existing
                raise SeguimientoConflict("La solicitud ya tiene una respuesta.")
            result = self._repository.respond(cursor, reporte_id, solicitud_id, actor["id"], payload.texto)
            state = report["estado_codigo"]
            self._reports.add_history(
                cursor, reporte_id, actor["id"], "informacion_respondida", state, state,
                {"solicitud_id": str(solicitud_id), "texto": payload.texto},
            )
            return result

    def confirm_resolution(self, reporte_id: UUID) -> dict:
        return self._confirm_transition(reporte_id, "clasificado", "resuelto", "resolucion_confirmada")

    def close(self, reporte_id: UUID) -> dict:
        return self._confirm_transition(reporte_id, "resuelto", "cerrado", "reporte_cerrado")

    def _confirm_transition(self, reporte_id: UUID, origen: str, destino: str, operation: str) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            self._require_staff(actor)
            report = self._reports.lock_report(cursor, reporte_id, write=True)
            state = report["estado_codigo"]
            if state == destino:
                transition = self._repository.latest_transition(cursor, reporte_id)
                if transition is not None and transition["operacion"] == operation and transition["estado_nuevo"] == destino:
                    return {"estado_codigo": state}
            if state != origen:
                raise SeguimientoConflict("El estado actual del reporte impide esta operación.")
            if self._repository.count_unfinished_orders(cursor, reporte_id) != 0:
                raise SeguimientoConflict("Todas las órdenes del reporte deben estar finalizadas o canceladas.")
            self._repository.transition(cursor, reporte_id, origen, destino)
            self._reports.add_history(
                cursor, reporte_id, actor["id"], operation, origen, destino, {"verificada": True},
            )
            return {"estado_codigo": destino}

    def validate_attention(self, reporte_id: UUID, payload: ValidacionCiudadanaInput) -> dict:
        with self._sessions.authorized_transaction(self._token, self._channel, self._verified) as (cursor, actor, _):
            report = self._lock_owned_report(cursor, reporte_id, actor)
            existing = self._repository.get_validation(cursor, reporte_id, actor["id"])
            if existing is not None:
                if (existing["satisfactoria"], existing["comentario"]) == (payload.satisfactoria, payload.comentario):
                    return existing
                raise SeguimientoConflict("La valoración de este reporte ya fue registrada.")
            if report["estado_codigo"] != "cerrado":
                raise SeguimientoConflict("Solo se puede valorar la atención de un reporte cerrado.")
            result = self._repository.create_validation(
                cursor, reporte_id, actor["id"], payload.satisfactoria, payload.comentario,
            )
            self._reports.add_history(
                cursor, reporte_id, actor["id"], "validacion_ciudadana", "cerrado", "cerrado",
                {"validacion_id": str(result["id"]), "satisfactoria": payload.satisfactoria, "comentario": payload.comentario},
            )
            return result
