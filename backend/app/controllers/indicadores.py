"""HTTP endpoints for indicators, attention times, and overdue alerts (RF-054..RF-059)."""

from contextlib import contextmanager
from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response

from app.controllers.sessions import (
    CHANNEL_DENIED,
    NO_STORE,
    UNAUTHORIZED,
    UNAVAILABLE,
    SessionAccess,
    get_access,
    get_service,
    presented_token,
    security_problem,
)
from app.core.database import DatabaseUnavailable
from app.repositories.indicadores import IndicadoresRepository
from app.repositories.sessions import SessionRejected
from app.schemas.indicadores import EvaluacionVencimientosPublic, IndicadoresPanelPublic
from app.services.accounts import PermissionDenied
from app.services.indicadores import IndicadoresService, IndicadoresValidationError
from app.services.sessions import ChannelDenied, SessionService

router = APIRouter(prefix="/api/v1/indicadores", tags=["indicadores"])


def get_indicadores_service(
    request: Request,
    access: Annotated[SessionAccess, Depends(get_access)],
    sessions: Annotated[SessionService, Depends(get_service)],
) -> IndicadoresService:
    return IndicadoresService(
        IndicadoresRepository(),
        sessions,
        presented_token(request, access.channel),
        access.channel,
        access.verified,
    )


@contextmanager
def indicadores_response(response: Response):
    response.headers.update(NO_STORE)
    try:
        yield
    except SessionRejected:
        raise security_problem(401, UNAUTHORIZED) from None
    except ChannelDenied:
        raise security_problem(403, CHANNEL_DENIED) from None
    except PermissionDenied:
        raise security_problem(403, "No tienes permiso para consultar indicadores ni evaluar vencimientos.") from None
    except IndicadoresValidationError as error:
        raise security_problem(422, str(error)) from None
    except DatabaseUnavailable:
        raise security_problem(503, UNAVAILABLE) from None


@router.get("", response_model=IndicadoresPanelPublic)
def get_dashboard(
    response: Response,
    service: Annotated[IndicadoresService, Depends(get_indicadores_service)],
    categoria_id: UUID | None = None,
    zona_id: UUID | None = None,
    estado_codigo: str | None = None,
    prioridad_id: UUID | None = None,
    solo_vencidos: bool = False,
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
):
    with indicadores_response(response):
        return service.get_dashboard(
            categoria_id=categoria_id,
            zona_id=zona_id,
            estado_codigo=estado_codigo,
            prioridad_id=prioridad_id,
            solo_vencidos=solo_vencidos,
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
        )


@router.post("/vencimientos/evaluar", response_model=EvaluacionVencimientosPublic)
def evaluate_overdue(
    response: Response,
    service: Annotated[IndicadoresService, Depends(get_indicadores_service)],
):
    with indicadores_response(response):
        return service.evaluate_overdue()
