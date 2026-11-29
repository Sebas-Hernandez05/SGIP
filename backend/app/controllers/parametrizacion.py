"""HTTP endpoints for administrative parametrization and operational squads."""

from contextlib import contextmanager
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status

from app.controllers.sessions import (
    CHANNEL_DENIED, NO_STORE, UNAUTHORIZED, UNAVAILABLE, SessionAccess,
    get_access, get_service, presented_token, security_problem,
)
from app.core.database import DatabaseUnavailable
from app.repositories.parametrizacion import (
    ParamConflict, ParamNotFound, ParamRuleError, ParametrizacionRepository,
)
from app.repositories.sessions import SessionRejected
from app.schemas.parametrizacion import (
    AcuerdoCreate, AcuerdoEdit, AreaCreate, AreaEdit, CapacidadCreate, CapacidadEdit,
    CategoriaCreate, CategoriaEdit, CuadrillaCreate, CuadrillaEdit,
    EstadoCreate, EstadoEdit, PrioridadCreate, PrioridadEdit,
    StateToggle, TipoEvidenciaCreate, TipoEvidenciaEdit, ZonaCreate, ZonaEdit,
)
from app.services.accounts import PermissionDenied
from app.services.parametrizacion import ParametrizacionService
from app.services.sessions import ChannelDenied, SessionService

router = APIRouter(prefix="/api/v1/administracion/parametrizacion", tags=["parametrización"])


def get_param_service(
    request: Request,
    access: Annotated[SessionAccess, Depends(get_access)],
    sessions: Annotated[SessionService, Depends(get_service)],
) -> ParametrizacionService:
    if access.channel != "web":
        raise security_problem(403, CHANNEL_DENIED)
    return ParametrizacionService(ParametrizacionRepository(), sessions, presented_token(request, "web"), access.verified)


@contextmanager
def param_response(response: Response):
    response.headers.update(NO_STORE)
    try:
        yield
    except SessionRejected:
        raise security_problem(401, UNAUTHORIZED) from None
    except ChannelDenied:
        raise security_problem(403, CHANNEL_DENIED) from None
    except PermissionDenied:
        raise security_problem(403, "Tu cuenta no tiene permiso para administrar la parametrización.") from None
    except ParamNotFound:
        raise security_problem(404, "No se encontró el registro o la referencia solicitada.") from None
    except ParamConflict:
        raise security_problem(409, "Ya existe un registro con ese identificador o nombre.") from None
    except ParamRuleError as error:
        raise security_problem(422, str(error)) from None
    except DatabaseUnavailable:
        raise security_problem(503, UNAVAILABLE) from None


def _register_simple_routes(path: str, key: str, create_model, edit_model):
    @router.get(f"/{path}")
    def _list(
        response: Response,
        service: Annotated[ParametrizacionService, Depends(get_param_service)],
        solo_activos: bool = False,
    ):
        with param_response(response):
            return service.list_simple(key, solo_activos)

    @router.post(f"/{path}", status_code=status.HTTP_201_CREATED)
    def _create(
        payload: create_model,  # type: ignore[valid-type]
        response: Response,
        service: Annotated[ParametrizacionService, Depends(get_param_service)],
    ):
        with param_response(response):
            return service.create_simple(key, payload.model_dump())

    @router.patch(f"/{path}/{{record_id}}")
    def _edit(
        record_id: UUID,
        payload: edit_model,  # type: ignore[valid-type]
        response: Response,
        service: Annotated[ParametrizacionService, Depends(get_param_service)],
    ):
        with param_response(response):
            return service.edit_simple(key, record_id, payload.model_dump(exclude_unset=True))

    @router.patch(f"/{path}/{{record_id}}/estado")
    def _toggle(
        record_id: UUID,
        payload: StateToggle,
        response: Response,
        service: Annotated[ParametrizacionService, Depends(get_param_service)],
    ):
        with param_response(response):
            return service.toggle_simple(key, record_id, payload.activo)


_register_simple_routes("categorias", "categorias", CategoriaCreate, CategoriaEdit)
_register_simple_routes("prioridades", "prioridades", PrioridadCreate, PrioridadEdit)
_register_simple_routes("zonas", "zonas", ZonaCreate, ZonaEdit)
_register_simple_routes("estados", "estados", EstadoCreate, EstadoEdit)
_register_simple_routes("tipos-evidencia", "tipos-evidencia", TipoEvidenciaCreate, TipoEvidenciaEdit)
_register_simple_routes("areas-responsables", "areas-responsables", AreaCreate, AreaEdit)
_register_simple_routes("capacidades", "capacidades", CapacidadCreate, CapacidadEdit)


# --- Acuerdos de atención ---
@router.get("/acuerdos")
def list_acuerdos(
    response: Response,
    service: Annotated[ParametrizacionService, Depends(get_param_service)],
    solo_activos: bool = False,
):
    with param_response(response):
        return service.list_acuerdos(solo_activos)


@router.post("/acuerdos", status_code=status.HTTP_201_CREATED)
def create_acuerdo(
    payload: AcuerdoCreate,
    response: Response,
    service: Annotated[ParametrizacionService, Depends(get_param_service)],
):
    with param_response(response):
        return service.create_acuerdo(payload)


@router.patch("/acuerdos/{record_id}")
def edit_acuerdo(
    record_id: UUID,
    payload: AcuerdoEdit,
    response: Response,
    service: Annotated[ParametrizacionService, Depends(get_param_service)],
):
    with param_response(response):
        return service.edit_acuerdo(record_id, payload)


@router.patch("/acuerdos/{record_id}/estado")
def toggle_acuerdo(
    record_id: UUID,
    payload: StateToggle,
    response: Response,
    service: Annotated[ParametrizacionService, Depends(get_param_service)],
):
    with param_response(response):
        return service.toggle_acuerdo(record_id, payload.activo)


# --- Cuadrillas operativas ---
@router.get("/cuadrillas/miembros-disponibles")
def list_available_members(
    response: Response,
    service: Annotated[ParametrizacionService, Depends(get_param_service)],
):
    with param_response(response):
        return service.list_available_members()


@router.get("/cuadrillas")
def list_cuadrillas(
    response: Response,
    service: Annotated[ParametrizacionService, Depends(get_param_service)],
    solo_activos: bool = False,
):
    with param_response(response):
        return service.list_cuadrillas(solo_activos)


@router.post("/cuadrillas", status_code=status.HTTP_201_CREATED)
def create_cuadrilla(
    payload: CuadrillaCreate,
    response: Response,
    service: Annotated[ParametrizacionService, Depends(get_param_service)],
):
    with param_response(response):
        return service.create_cuadrilla(payload)


@router.patch("/cuadrillas/{squad_id}")
def edit_cuadrilla(
    squad_id: UUID,
    payload: CuadrillaEdit,
    response: Response,
    service: Annotated[ParametrizacionService, Depends(get_param_service)],
):
    with param_response(response):
        return service.edit_cuadrilla(squad_id, payload)


@router.patch("/cuadrillas/{squad_id}/estado")
def toggle_cuadrilla(
    squad_id: UUID,
    payload: StateToggle,
    response: Response,
    service: Annotated[ParametrizacionService, Depends(get_param_service)],
):
    with param_response(response):
        return service.toggle_cuadrilla(squad_id, payload.activo)
