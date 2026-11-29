"""Service layer for SGIP parametrization and operational squads."""

from contextlib import contextmanager
from enum import StrEnum
from uuid import UUID

from app.repositories.parametrizacion import ParametrizacionRepository
from app.schemas.parametrizacion import (
    AcuerdoCreate, AcuerdoEdit, CuadrillaCreate, CuadrillaEdit,
)
from app.services.accounts import PermissionDenied
from app.services.sessions import SessionService


class ParamPermission(StrEnum):
    READ = "parametrizacion:consultar"
    WRITE = "parametrizacion:gestionar"


PARAM_PERMISSIONS = {
    "administrador": frozenset({ParamPermission.READ, ParamPermission.WRITE}),
}


class ParametrizacionService:
    def __init__(self, repository: ParametrizacionRepository, sessions: SessionService, token: str, verified: bool):
        self._repository = repository
        self._sessions = sessions
        self._token = token
        self._verified = verified

    @contextmanager
    def _authorized(self, permission: ParamPermission):
        with self._sessions.authorized_transaction(self._token, "web", self._verified) as (cursor, actor, _):
            if permission not in PARAM_PERMISSIONS.get(actor["rol"], ()):
                raise PermissionDenied
            yield cursor, actor["id"]

    # --- Simple catalogs ---
    def list_simple(self, key: str, only_active: bool = False) -> dict:
        with self._authorized(ParamPermission.READ) as (cursor, _):
            return {"items": self._repository.list_simple(cursor, key, only_active)}

    def create_simple(self, key: str, data: dict) -> dict:
        with self._authorized(ParamPermission.WRITE) as (cursor, actor):
            return self._repository.create_simple(cursor, key, actor, data)

    def edit_simple(self, key: str, record_id: UUID, changes: dict) -> dict:
        with self._authorized(ParamPermission.WRITE) as (cursor, actor):
            return self._repository.edit_simple(cursor, key, actor, record_id, changes)

    def toggle_simple(self, key: str, record_id: UUID, activo: bool) -> dict:
        with self._authorized(ParamPermission.WRITE) as (cursor, actor):
            return self._repository.toggle_simple(cursor, key, actor, record_id, activo)

    # --- Acuerdos de atención ---
    def list_acuerdos(self, only_active: bool = False) -> dict:
        with self._authorized(ParamPermission.READ) as (cursor, _):
            return {"items": self._repository.list_acuerdos(cursor, only_active)}

    def create_acuerdo(self, payload: AcuerdoCreate) -> dict:
        with self._authorized(ParamPermission.WRITE) as (cursor, actor):
            return self._repository.create_acuerdo(cursor, actor, payload.model_dump())

    def edit_acuerdo(self, record_id: UUID, payload: AcuerdoEdit) -> dict:
        with self._authorized(ParamPermission.WRITE) as (cursor, actor):
            return self._repository.edit_acuerdo(cursor, actor, record_id, payload.model_dump(exclude_unset=True))

    def toggle_acuerdo(self, record_id: UUID, activo: bool) -> dict:
        with self._authorized(ParamPermission.WRITE) as (cursor, actor):
            return self._repository.toggle_acuerdo(cursor, actor, record_id, activo)

    # --- Cuadrillas ---
    def list_available_members(self) -> dict:
        with self._authorized(ParamPermission.READ) as (cursor, _):
            return {"items": self._repository.list_available_members(cursor)}

    def list_cuadrillas(self, only_active: bool = False) -> dict:
        with self._authorized(ParamPermission.READ) as (cursor, _):
            return {"items": self._repository.list_cuadrillas(cursor, only_active)}

    def create_cuadrilla(self, payload: CuadrillaCreate) -> dict:
        with self._authorized(ParamPermission.WRITE) as (cursor, actor):
            return self._repository.create_cuadrilla(cursor, actor, payload.model_dump())

    def edit_cuadrilla(self, squad_id: UUID, payload: CuadrillaEdit) -> dict:
        with self._authorized(ParamPermission.WRITE) as (cursor, actor):
            return self._repository.edit_cuadrilla(cursor, actor, squad_id, payload.model_dump(exclude_unset=True))

    def toggle_cuadrilla(self, squad_id: UUID, activo: bool) -> dict:
        with self._authorized(ParamPermission.WRITE) as (cursor, actor):
            return self._repository.toggle_cuadrilla(cursor, actor, squad_id, activo)
