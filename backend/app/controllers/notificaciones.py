"""HTTP endpoints for the authenticated recipient's internal inbox."""

from contextlib import contextmanager
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response

from app.controllers.sessions import (
    CHANNEL_DENIED, NO_STORE, UNAUTHORIZED, UNAVAILABLE, SessionAccess,
    get_access, get_service, presented_token, security_problem,
)
from app.core.database import DatabaseUnavailable
from app.repositories.notificaciones import NotificacionNotFound, NotificacionesRepository
from app.repositories.sessions import SessionRejected
from app.schemas.notificaciones import NotificacionPublic, NotificacionesPage
from app.services.notificaciones import NotificacionesService
from app.services.sessions import ChannelDenied, SessionService

router = APIRouter(prefix="/api/v1/notificaciones", tags=["notificaciones"])


def get_notificaciones_service(
    request: Request,
    access: Annotated[SessionAccess, Depends(get_access)],
    sessions: Annotated[SessionService, Depends(get_service)],
) -> NotificacionesService:
    return NotificacionesService(
        NotificacionesRepository(), sessions, presented_token(request, access.channel),
        access.channel, access.verified,
    )


@contextmanager
def inbox_response(response: Response):
    response.headers.update(NO_STORE)
    try:
        yield
    except SessionRejected:
        raise security_problem(401, UNAUTHORIZED) from None
    except ChannelDenied:
        raise security_problem(403, CHANNEL_DENIED) from None
    except NotificacionNotFound:
        raise security_problem(404, "No se encontró la notificación.") from None
    except DatabaseUnavailable:
        raise security_problem(503, UNAVAILABLE) from None


@router.get("", response_model=NotificacionesPage)
def list_inbox(
    response: Response,
    service: Annotated[NotificacionesService, Depends(get_notificaciones_service)],
    solo_no_leidas: bool = False,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0,
):
    with inbox_response(response):
        return service.list_inbox(solo_no_leidas, limite, offset)


@router.post("/{notificacion_id}/leer", response_model=NotificacionPublic)
def mark_as_read(
    notificacion_id: UUID,
    response: Response,
    service: Annotated[NotificacionesService, Depends(get_notificaciones_service)],
):
    with inbox_response(response):
        return service.mark_as_read(notificacion_id)
