"""HTTP endpoints for Gemini-assisted classification and human review (UIW-07)."""

from contextlib import contextmanager
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status

from app.controllers.sessions import (
    CHANNEL_DENIED, NO_STORE, UNAUTHORIZED, UNAVAILABLE, SessionAccess,
    get_access, get_service, presented_token, security_problem,
)
from app.core.database import DatabaseUnavailable
from app.core.gemini import GeminiClassifierClient, GeminiError
from app.core.storage import StorageUnavailable, SupabaseStorageClient
from app.repositories.ia import (
    IARepository, RecommendationConflict, RecommendationNotFound, RecommendationRuleError,
)
from app.repositories.reportes import ReportNotFound, ReportRuleError, ReportesRepository
from app.repositories.sessions import SessionRejected
from app.schemas.ia import (
    RecommendationDecisionInput, RecommendationPublic, RecommendationTrayPage, ReportAIStatePublic,
)
from app.services.accounts import PermissionDenied
from app.services.ia import IAService
from app.services.sessions import ChannelDenied, SessionService

router = APIRouter(prefix="/api/v1", tags=["ia"])


def get_ia_service(
    request: Request,
    access: Annotated[SessionAccess, Depends(get_access)],
    sessions: Annotated[SessionService, Depends(get_service)],
) -> IAService:
    return IAService(
        IARepository(),
        ReportesRepository(),
        SupabaseStorageClient(),
        GeminiClassifierClient(),
        sessions,
        presented_token(request, access.channel),
        access.channel,
        access.verified,
    )


@contextmanager
def ia_response(response: Response):
    response.headers.update(NO_STORE)
    try:
        yield
    except SessionRejected:
        raise security_problem(401, UNAUTHORIZED) from None
    except ChannelDenied:
        raise security_problem(403, CHANNEL_DENIED) from None
    except PermissionDenied:
        raise security_problem(403, "No tienes permiso para gestionar recomendaciones de IA.") from None
    except (ReportNotFound, RecommendationNotFound):
        raise security_problem(404, "No se encontró el reporte o la recomendación solicitada.") from None
    except RecommendationConflict as error:
        raise security_problem(409, str(error)) from None
    except (RecommendationRuleError, ReportRuleError) as error:
        raise security_problem(422, str(error)) from None
    except GeminiError as error:
        raise security_problem(error.http_status, error.message) from None
    except (DatabaseUnavailable, StorageUnavailable):
        raise security_problem(503, UNAVAILABLE) from None


@router.get("/ia/recomendaciones", response_model=RecommendationTrayPage)
def list_ai_recommendations(
    response: Response,
    service: Annotated[IAService, Depends(get_ia_service)],
    decision: str | None = None,
):
    with ia_response(response):
        return service.list_recommendations(decision)


@router.get("/reportes/{report_id}/ia", response_model=ReportAIStatePublic)
def get_report_ai_state(
    report_id: UUID,
    response: Response,
    service: Annotated[IAService, Depends(get_ia_service)],
):
    with ia_response(response):
        return service.get_report_ai_state(report_id)


@router.post(
    "/reportes/{report_id}/ia/recomendar",
    status_code=status.HTTP_201_CREATED,
    response_model=RecommendationPublic,
)
def request_ai_recommendation(
    report_id: UUID,
    response: Response,
    service: Annotated[IAService, Depends(get_ia_service)],
):
    with ia_response(response):
        return service.recommend(report_id)


@router.patch("/ia/recomendaciones/{recommendation_id}/decision", response_model=RecommendationPublic)
def decide_ai_recommendation(
    recommendation_id: UUID,
    payload: RecommendationDecisionInput,
    response: Response,
    service: Annotated[IAService, Depends(get_ia_service)],
):
    with ia_response(response):
        return service.decide(recommendation_id, payload)
