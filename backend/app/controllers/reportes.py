"""HTTP endpoints for citizen reports, evidences, comments, and manual classification."""

from contextlib import contextmanager
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile, status

from app.controllers.sessions import (
    CHANNEL_DENIED, NO_STORE, UNAUTHORIZED, UNAVAILABLE, SessionAccess,
    get_access, get_service, presented_token, security_problem,
)
from app.core.database import DatabaseUnavailable
from app.core.storage import StorageUnavailable, SupabaseStorageClient
from app.repositories.reportes import (
    ReportForbidden, ReportNotFound, ReportRuleError, ReportesRepository,
)
from app.repositories.sessions import SessionRejected
from app.schemas.reportes import (
    ClassificationInput, CommentCreate, CommentPublic, ReportDetailPublic,
)
from app.services.accounts import PermissionDenied
from app.services.reportes import ReportesService
from app.services.sessions import ChannelDenied, SessionService

router = APIRouter(prefix="/api/v1/reportes", tags=["reportes"])


def get_reportes_service(
    request: Request,
    access: Annotated[SessionAccess, Depends(get_access)],
    sessions: Annotated[SessionService, Depends(get_service)],
) -> ReportesService:
    return ReportesService(
        ReportesRepository(),
        SupabaseStorageClient(),
        sessions,
        presented_token(request, access.channel),
        access.channel,
        access.verified,
    )


@contextmanager
def report_response(response: Response):
    response.headers.update(NO_STORE)
    try:
        yield
    except SessionRejected:
        raise security_problem(401, UNAUTHORIZED) from None
    except ChannelDenied:
        raise security_problem(403, CHANNEL_DENIED) from None
    except (PermissionDenied, ReportForbidden):
        raise security_problem(403, "No tienes permiso para acceder o modificar este reporte.") from None
    except ReportNotFound:
        raise security_problem(404, "No se encontró el reporte o la evidencia solicitada.") from None
    except ReportRuleError as error:
        raise security_problem(422, str(error)) from None
    except (DatabaseUnavailable, StorageUnavailable):
        raise security_problem(503, UNAVAILABLE) from None


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ReportDetailPublic)
async def create_report(
    response: Response,
    service: Annotated[ReportesService, Depends(get_reportes_service)],
    ubicacion_texto: Annotated[str, Form()],
    descripcion: Annotated[str, Form()] = "",
    latitud: Annotated[float | None, Form()] = None,
    longitud: Annotated[float | None, Form()] = None,
    foto: Annotated[UploadFile | None, File()] = None,
):
    photo_bytes: bytes | None = None
    photo_name: str | None = None
    photo_mime: str | None = None
    if foto is not None:
        photo_bytes = await foto.read()
        photo_name = foto.filename
        photo_mime = foto.content_type
    with report_response(response):
        return service.create_report(
            ubicacion_texto, latitud, longitud, descripcion, photo_bytes, photo_name, photo_mime
        )


@router.get("/mios")
def list_my_reports(
    response: Response,
    service: Annotated[ReportesService, Depends(get_reportes_service)],
):
    with report_response(response):
        return service.list_mine()


@router.get("/catalogos")
def list_report_catalogs(
    response: Response,
    service: Annotated[ReportesService, Depends(get_reportes_service)],
):
    with report_response(response):
        return service.list_catalogs()


@router.get("")
def list_all_reports(
    response: Response,
    service: Annotated[ReportesService, Depends(get_reportes_service)],
    estado: str | None = None,
    solo_pendientes: bool = False,
):
    with report_response(response):
        return service.list_all(estado, solo_pendientes)


@router.get("/{report_id}", response_model=ReportDetailPublic)
def get_report_detail(
    report_id: UUID,
    response: Response,
    service: Annotated[ReportesService, Depends(get_reportes_service)],
):
    with report_response(response):
        return service.get_detail(report_id)


@router.post("/{report_id}/comentarios", status_code=status.HTTP_201_CREATED, response_model=CommentPublic)
def add_comment(
    report_id: UUID,
    payload: CommentCreate,
    response: Response,
    service: Annotated[ReportesService, Depends(get_reportes_service)],
):
    with report_response(response):
        return service.add_comment(report_id, payload)


@router.patch("/{report_id}/clasificacion", response_model=ReportDetailPublic)
def classify_report(
    report_id: UUID,
    payload: ClassificationInput,
    response: Response,
    service: Annotated[ReportesService, Depends(get_reportes_service)],
):
    with report_response(response):
        return service.classify(report_id, payload)


@router.get("/{report_id}/evidencias/{evidence_id}")
def get_evidence_file(
    report_id: UUID,
    evidence_id: UUID,
    response: Response,
    service: Annotated[ReportesService, Depends(get_reportes_service)],
):
    with report_response(response):
        content, mime_type, filename = service.download_evidence(report_id, evidence_id)
        return Response(
            content=content,
            media_type=mime_type,
            headers={**NO_STORE, "Content-Disposition": f'inline; filename="{filename}"'},
        )
