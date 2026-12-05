"""HTTP endpoints for work orders (UIW-09) and mobile squad read contract (UIM-05 prep)."""

from contextlib import contextmanager
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Header, Request, Response, UploadFile, status

from app.controllers.sessions import (
    CHANNEL_DENIED, NO_STORE, UNAUTHORIZED, UNAVAILABLE, SessionAccess,
    get_access, get_service, presented_token, security_problem,
)
from app.core.database import DatabaseUnavailable
from app.core.storage import StorageUnavailable, SupabaseStorageClient
from app.repositories.ordenes import (
    OrdenesRepository, OrderConflict, OrderForbidden, OrderNotFound, OrderRuleError,
)
from app.repositories.reportes import ReportNotFound
from app.repositories.sessions import SessionRejected
from app.schemas.ordenes import (
    ActivityEvidencePublic, ActivityFinishInput, ActivityPauseInput,
    OrderAssignInput, OrderCreateInput, OrderDetailPublic, OrderListPage, SquadCompatibilityPage,
)
from app.services.accounts import PermissionDenied
from app.services.ordenes import OrdenesService
from app.services.sessions import ChannelDenied, SessionService

router = APIRouter(prefix="/api/v1/ordenes", tags=["ordenes"])


def get_ordenes_service(
    request: Request,
    access: Annotated[SessionAccess, Depends(get_access)],
    sessions: Annotated[SessionService, Depends(get_service)],
) -> OrdenesService:
    return OrdenesService(
        OrdenesRepository(),
        sessions,
        presented_token(request, access.channel),
        access.channel,
        access.verified,
        SupabaseStorageClient(),
    )


@contextmanager
def order_response(response: Response):
    response.headers.update(NO_STORE)
    try:
        yield
    except SessionRejected:
        raise security_problem(401, UNAUTHORIZED) from None
    except ChannelDenied:
        raise security_problem(403, CHANNEL_DENIED) from None
    except (PermissionDenied, OrderForbidden):
        raise security_problem(403, "No tienes permiso para gestionar o consultar esta orden de trabajo.") from None
    except (ReportNotFound, OrderNotFound):
        raise security_problem(404, "No se encontró el reporte o la orden de trabajo solicitada.") from None
    except OrderConflict as error:
        raise security_problem(409, str(error)) from None
    except OrderRuleError as error:
        raise security_problem(422, str(error)) from None
    except (DatabaseUnavailable, StorageUnavailable):
        raise security_problem(503, UNAVAILABLE) from None


@router.get("/catalogos")
def list_order_catalogs(
    response: Response,
    service: Annotated[OrdenesService, Depends(get_ordenes_service)],
):
    with order_response(response):
        return service.list_catalogs()


@router.get("/mias", response_model=OrderListPage)
def list_my_squad_orders(
    response: Response,
    service: Annotated[OrdenesService, Depends(get_ordenes_service)],
):
    with order_response(response):
        return service.list_my_squad_orders()


@router.get("/mias/{orden_id}", response_model=OrderDetailPublic)
def get_my_squad_order_detail(
    orden_id: UUID,
    response: Response,
    service: Annotated[OrdenesService, Depends(get_ordenes_service)],
):
    with order_response(response):
        return service.get_my_squad_order_detail(orden_id)


@router.post("/mias/{orden_id}/aceptar", response_model=OrderDetailPublic)
def accept_my_order(
    orden_id: UUID,
    response: Response,
    service: Annotated[OrdenesService, Depends(get_ordenes_service)],
):
    with order_response(response):
        return service.accept_my_order(orden_id)


@router.post("/mias/{orden_id}/actividades/{actividad_id}/iniciar", response_model=OrderDetailPublic)
def start_activity(
    orden_id: UUID,
    actividad_id: UUID,
    response: Response,
    service: Annotated[OrdenesService, Depends(get_ordenes_service)],
):
    with order_response(response):
        return service.start_activity(orden_id, actividad_id)


@router.post("/mias/{orden_id}/actividades/{actividad_id}/pausar", response_model=OrderDetailPublic)
def pause_activity(
    orden_id: UUID,
    actividad_id: UUID,
    payload: ActivityPauseInput,
    response: Response,
    service: Annotated[OrdenesService, Depends(get_ordenes_service)],
):
    with order_response(response):
        return service.pause_activity(orden_id, actividad_id, payload)


@router.post("/mias/{orden_id}/actividades/{actividad_id}/reanudar", response_model=OrderDetailPublic)
def resume_activity(
    orden_id: UUID,
    actividad_id: UUID,
    response: Response,
    service: Annotated[OrdenesService, Depends(get_ordenes_service)],
):
    with order_response(response):
        return service.resume_activity(orden_id, actividad_id)


@router.post("/mias/{orden_id}/actividades/{actividad_id}/finalizar", response_model=OrderDetailPublic)
def finish_activity(
    orden_id: UUID,
    actividad_id: UUID,
    payload: ActivityFinishInput,
    response: Response,
    service: Annotated[OrdenesService, Depends(get_ordenes_service)],
):
    with order_response(response):
        return service.finish_activity(orden_id, actividad_id, payload)


@router.post(
    "/mias/{orden_id}/actividades/{actividad_id}/evidencias",
    status_code=status.HTTP_201_CREATED,
    response_model=ActivityEvidencePublic,
)
async def upload_activity_evidence(
    orden_id: UUID,
    actividad_id: UUID,
    response: Response,
    service: Annotated[OrdenesService, Depends(get_ordenes_service)],
    momento: Annotated[str, Form()],
    foto: Annotated[UploadFile, File()],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    photo_bytes = await foto.read()
    with order_response(response):
        return service.upload_activity_evidence(
            orden_id, actividad_id, momento, photo_bytes, foto.filename, foto.content_type, idempotency_key
        )


@router.get("/{orden_id}/evidencias/{evidencia_id}")
def download_activity_evidence(
    orden_id: UUID,
    evidencia_id: UUID,
    response: Response,
    service: Annotated[OrdenesService, Depends(get_ordenes_service)],
):
    with order_response(response):
        data, mime, filename = service.download_activity_evidence(orden_id, evidencia_id)
        return Response(
            content=data,
            media_type=mime,
            headers={**NO_STORE, "Content-Disposition": f'inline; filename="{filename}"'},
        )


@router.get("", response_model=OrderListPage)
def list_orders(
    response: Response,
    service: Annotated[OrdenesService, Depends(get_ordenes_service)],
    reporte_id: UUID | None = None,
    estado: str | None = None,
):
    with order_response(response):
        return service.list_orders(reporte_id, estado)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=OrderDetailPublic)
def create_order(
    payload: OrderCreateInput,
    response: Response,
    service: Annotated[OrdenesService, Depends(get_ordenes_service)],
):
    with order_response(response):
        return service.create_order(payload)


@router.get("/{orden_id}", response_model=OrderDetailPublic)
def get_order_detail(
    orden_id: UUID,
    response: Response,
    service: Annotated[OrdenesService, Depends(get_ordenes_service)],
):
    with order_response(response):
        return service.get_order_detail(orden_id)


@router.get("/{orden_id}/cuadrillas-compatibles", response_model=SquadCompatibilityPage)
def get_compatible_squads(
    orden_id: UUID,
    response: Response,
    service: Annotated[OrdenesService, Depends(get_ordenes_service)],
    area_responsable_id: UUID | None = None,
):
    with order_response(response):
        return service.compatible_squads(orden_id, area_responsable_id)


@router.patch("/{orden_id}/asignacion", response_model=OrderDetailPublic)
def assign_squad(
    orden_id: UUID,
    payload: OrderAssignInput,
    response: Response,
    service: Annotated[OrdenesService, Depends(get_ordenes_service)],
):
    with order_response(response):
        return service.assign_squad(orden_id, payload)
