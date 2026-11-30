"""HTTP endpoints for the staff duplicate review queue."""

from contextlib import contextmanager
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response

from app.controllers.sessions import (
    CHANNEL_DENIED, NO_STORE, UNAUTHORIZED, UNAVAILABLE, SessionAccess,
    get_access, get_service, presented_token, security_problem,
)
from app.core.database import DatabaseUnavailable
from app.repositories.duplicados import DuplicateConflict, DuplicateNotFound, DuplicadosRepository
from app.repositories.reportes import ReportesRepository
from app.repositories.sessions import SessionRejected
from app.schemas.duplicados import DuplicateDetail, DuplicatePage, DuplicateReviewInput, DuplicateState
from app.services.accounts import PermissionDenied
from app.services.duplicados import DuplicadosService
from app.services.sessions import ChannelDenied, SessionService

router = APIRouter(prefix="/api/v1/duplicados", tags=["duplicados"])


def get_duplicates_service(
    request: Request,
    access: Annotated[SessionAccess, Depends(get_access)],
    sessions: Annotated[SessionService, Depends(get_service)],
) -> DuplicadosService:
    return DuplicadosService(
        DuplicadosRepository(), ReportesRepository(), sessions,
        presented_token(request, access.channel), access.channel, access.verified,
    )


@contextmanager
def duplicate_response(response: Response):
    response.headers.update(NO_STORE)
    try:
        yield
    except SessionRejected:
        raise security_problem(401, UNAUTHORIZED) from None
    except ChannelDenied:
        raise security_problem(403, CHANNEL_DENIED) from None
    except PermissionDenied:
        raise security_problem(403, "No tienes permiso para revisar posibles duplicados.") from None
    except DuplicateNotFound:
        raise security_problem(404, "No se encontró el posible duplicado.") from None
    except DuplicateConflict:
        raise security_problem(409, "El candidato cambió o ya se revisó.") from None
    except DatabaseUnavailable:
        raise security_problem(503, UNAVAILABLE) from None


@router.get("", response_model=DuplicatePage)
def list_candidates(
    response: Response,
    service: Annotated[DuplicadosService, Depends(get_duplicates_service)],
    estado: DuplicateState = "pendiente",
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desplazamiento: Annotated[int, Query(ge=0, le=2**63-1)] = 0,
):
    with duplicate_response(response):
        return service.list_candidates(estado, limite, desplazamiento)


@router.get("/{candidate_id}", response_model=DuplicateDetail)
def get_detail(
    candidate_id: UUID,
    response: Response,
    service: Annotated[DuplicadosService, Depends(get_duplicates_service)],
):
    with duplicate_response(response):
        return service.get_detail(candidate_id)


@router.patch("/{candidate_id}/revision", response_model=DuplicateDetail)
def review_candidate(
    candidate_id: UUID,
    payload: DuplicateReviewInput,
    response: Response,
    service: Annotated[DuplicadosService, Depends(get_duplicates_service)],
):
    with duplicate_response(response):
        return service.review(candidate_id, payload)
