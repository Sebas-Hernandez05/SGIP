"""HTTP endpoints for administrative account operations."""

from contextlib import contextmanager
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.controllers.sessions import (
    CHANNEL_DENIED, NO_STORE, UNAUTHORIZED, UNAVAILABLE, SessionAccess,
    get_access, get_service, presented_token, security_problem,
)
from app.core.database import DatabaseUnavailable
from app.repositories.accounts import AccountNotFound, AccountsRepository
from app.repositories.citizens import DuplicateEmail
from app.repositories.sessions import SessionRejected
from app.schemas.accounts import AccountCreation, AccountEdit, AccountPublic, AccountStateChange, AccountsPage
from app.services.accounts import AccountService, PermissionDenied
from app.services.sessions import ChannelDenied, SessionService

router = APIRouter(prefix="/api/v1/administracion/cuentas", tags=["administración de cuentas"])


def get_account_service(
    request: Request,
    access: Annotated[SessionAccess, Depends(get_access)],
    sessions: Annotated[SessionService, Depends(get_service)],
) -> AccountService:
    if access.channel != "web":
        raise security_problem(403, CHANNEL_DENIED)
    return AccountService(AccountsRepository(), sessions, presented_token(request, "web"), access.verified)


@contextmanager
def account_response(response: Response):
    response.headers.update(NO_STORE)
    try:
        yield
    except SessionRejected:
        raise security_problem(401, UNAUTHORIZED) from None
    except ChannelDenied:
        raise security_problem(403, CHANNEL_DENIED) from None
    except PermissionDenied:
        raise security_problem(403, "Tu cuenta no tiene permiso para administrar cuentas.") from None
    except AccountNotFound:
        raise security_problem(404, "No se encontró la cuenta.") from None
    except DuplicateEmail:
        raise security_problem(409, "El correo ya está registrado.") from None
    except DatabaseUnavailable:
        raise security_problem(503, UNAVAILABLE) from None


@router.get("", response_model=AccountsPage)
def list_accounts(
    response: Response,
    service: Annotated[AccountService, Depends(get_account_service)],
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desplazamiento: Annotated[int, Query(ge=0, le=9_223_372_036_854_775_807)] = 0,
):
    with account_response(response):
        return service.list(limite, desplazamiento)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=AccountPublic)
def create_account(
    payload: AccountCreation, response: Response,
    service: Annotated[AccountService, Depends(get_account_service)],
):
    with account_response(response):
        return service.create(payload)


@router.patch("/{account_id}", response_model=AccountPublic)
def edit_account(
    account_id: UUID, payload: AccountEdit, response: Response,
    service: Annotated[AccountService, Depends(get_account_service)],
):
    with account_response(response):
        return service.edit(account_id, payload)


@router.patch("/{account_id}/estado", response_model=AccountPublic)
def change_account_state(
    account_id: UUID, payload: AccountStateChange, response: Response,
    service: Annotated[AccountService, Depends(get_account_service)],
):
    with account_response(response):
        return service.change_state(account_id, payload.estado)
