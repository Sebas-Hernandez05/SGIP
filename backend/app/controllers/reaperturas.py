"""Endpoints for requesting and deciding report reopenings."""

from contextlib import contextmanager
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response

from app.controllers.sessions import (
    CHANNEL_DENIED, NO_STORE, UNAUTHORIZED, UNAVAILABLE, SessionAccess,
    get_access, get_service, presented_token, security_problem,
)
from app.core.database import DatabaseUnavailable
from app.repositories.reaperturas import ReaperturaConflict, ReaperturaNotFound, ReaperturasRepository
from app.repositories.reportes import ReportForbidden, ReportNotFound, ReportesRepository
from app.repositories.sessions import SessionRejected
from app.schemas.reaperturas import ReaperturaPublic, ReaperturaRequest, ReaperturaResolution, ReaperturasPage
from app.services.accounts import PermissionDenied
from app.services.reaperturas import ReaperturasService
from app.services.sessions import ChannelDenied, SessionService

router = APIRouter(prefix="/api/v1/reportes/{reporte_id}/reaperturas", tags=["reaperturas"])


def get_reaperturas_service(
    request: Request,
    access: Annotated[SessionAccess, Depends(get_access)],
    sessions: Annotated[SessionService, Depends(get_service)],
) -> ReaperturasService:
    return ReaperturasService(
        ReaperturasRepository(), ReportesRepository(), sessions,
        presented_token(request, access.channel), access.channel, access.verified,
    )


@contextmanager
def reapertura_response(response: Response):
    response.headers.update(NO_STORE)
    try:
        yield
    except SessionRejected:
        raise security_problem(401, UNAUTHORIZED) from None
    except ChannelDenied:
        raise security_problem(403, CHANNEL_DENIED) from None
    except (PermissionDenied, ReportForbidden):
        raise security_problem(403, "No tienes permiso para acceder o modificar la reapertura de este reporte.") from None
    except (ReportNotFound, ReaperturaNotFound):
        raise security_problem(404, "No se encontró el reporte o la solicitud de reapertura.") from None
    except ReaperturaConflict:
        raise security_problem(409, "El estado del reporte o de la solicitud impide esta operación de reapertura.") from None
    except DatabaseUnavailable:
        raise security_problem(503, UNAVAILABLE) from None


@router.get("", response_model=ReaperturasPage)
def list_requests(
    reporte_id: UUID,
    response: Response,
    service: Annotated[ReaperturasService, Depends(get_reaperturas_service)],
):
    with reapertura_response(response):
        return service.list_requests(reporte_id)


@router.post("", response_model=ReaperturaPublic)
def request_reopening(
    reporte_id: UUID,
    payload: ReaperturaRequest,
    response: Response,
    service: Annotated[ReaperturasService, Depends(get_reaperturas_service)],
):
    with reapertura_response(response):
        return service.request_reopening(reporte_id, payload)


@router.patch("/{solicitud_id}", response_model=ReaperturaPublic)
def resolve_reopening(
    reporte_id: UUID,
    solicitud_id: UUID,
    payload: ReaperturaResolution,
    response: Response,
    service: Annotated[ReaperturasService, Depends(get_reaperturas_service)],
):
    with reapertura_response(response):
        return service.decide(reporte_id, solicitud_id, payload)
