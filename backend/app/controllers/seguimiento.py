"""HTTP endpoints for report follow-up and citizen validation."""

from contextlib import contextmanager
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response

from app.controllers.sessions import (
    CHANNEL_DENIED, NO_STORE, UNAUTHORIZED, UNAVAILABLE, SessionAccess,
    get_access, get_service, presented_token, security_problem,
)
from app.core.database import DatabaseUnavailable
from app.repositories.reportes import ReportForbidden, ReportNotFound, ReportesRepository
from app.repositories.seguimiento import SeguimientoConflict, SeguimientoRepository, SolicitudInformacionNotFound
from app.repositories.sessions import SessionRejected
from app.schemas.seguimiento import (
    ConfirmacionSeguimiento, EstadoSeguimientoPublic, SeguimientoPublic, SolicitudInformacionInput,
    SolicitudInformacionPublic, TextoSeguimiento, ValidacionCiudadanaInput, ValidacionCiudadanaPublic,
)
from app.services.accounts import PermissionDenied
from app.services.seguimiento import SeguimientoService
from app.services.sessions import ChannelDenied, SessionService

router = APIRouter(prefix="/api/v1/reportes/{reporte_id}/seguimiento", tags=["seguimiento"])


def get_seguimiento_service(
    request: Request,
    access: Annotated[SessionAccess, Depends(get_access)],
    sessions: Annotated[SessionService, Depends(get_service)],
) -> SeguimientoService:
    return SeguimientoService(
        SeguimientoRepository(), ReportesRepository(), sessions,
        presented_token(request, access.channel), access.channel, access.verified,
    )


@contextmanager
def seguimiento_response(response: Response):
    response.headers.update(NO_STORE)
    try:
        yield
    except SessionRejected:
        raise security_problem(401, UNAUTHORIZED) from None
    except ChannelDenied:
        raise security_problem(403, CHANNEL_DENIED) from None
    except (PermissionDenied, ReportForbidden):
        raise security_problem(403, "No tienes permiso para esta operación de seguimiento.") from None
    except (ReportNotFound, SolicitudInformacionNotFound):
        raise security_problem(404, "No se encontró el reporte o la solicitud de información.") from None
    except SeguimientoConflict as error:
        raise security_problem(409, str(error)) from None
    except DatabaseUnavailable:
        raise security_problem(503, UNAVAILABLE) from None


@router.get("", response_model=SeguimientoPublic)
def get_follow_up(
    reporte_id: UUID,
    response: Response,
    service: Annotated[SeguimientoService, Depends(get_seguimiento_service)],
):
    with seguimiento_response(response):
        return service.get_follow_up(reporte_id)


@router.post("/solicitudes-informacion", response_model=SolicitudInformacionPublic)
def request_information(
    reporte_id: UUID,
    payload: SolicitudInformacionInput,
    response: Response,
    service: Annotated[SeguimientoService, Depends(get_seguimiento_service)],
):
    with seguimiento_response(response):
        return service.request_information(reporte_id, payload)


@router.post("/solicitudes-informacion/{solicitud_id}/respuesta", response_model=SolicitudInformacionPublic)
def respond(
    reporte_id: UUID,
    solicitud_id: UUID,
    payload: TextoSeguimiento,
    response: Response,
    service: Annotated[SeguimientoService, Depends(get_seguimiento_service)],
):
    with seguimiento_response(response):
        return service.respond(reporte_id, solicitud_id, payload)


@router.post("/resolver", response_model=EstadoSeguimientoPublic)
def confirm_resolution(
    reporte_id: UUID,
    payload: ConfirmacionSeguimiento,
    response: Response,
    service: Annotated[SeguimientoService, Depends(get_seguimiento_service)],
):
    with seguimiento_response(response):
        return service.confirm_resolution(reporte_id)


@router.post("/cerrar", response_model=EstadoSeguimientoPublic)
def close_report(
    reporte_id: UUID,
    payload: ConfirmacionSeguimiento,
    response: Response,
    service: Annotated[SeguimientoService, Depends(get_seguimiento_service)],
):
    with seguimiento_response(response):
        return service.close(reporte_id)


@router.post("/validacion", response_model=ValidacionCiudadanaPublic)
def validate_attention(
    reporte_id: UUID,
    payload: ValidacionCiudadanaInput,
    response: Response,
    service: Annotated[SeguimientoService, Depends(get_seguimiento_service)],
):
    with seguimiento_response(response):
        return service.validate_attention(reporte_id, payload)
