"""Versioned permissions and orchestration for account administration."""

from contextlib import contextmanager
from enum import StrEnum
from uuid import UUID

from app.core.security import hash_password
from app.repositories.accounts import AccountsRepository
from app.schemas.accounts import AccountCreation, AccountEdit, AccountPublic, AccountState, AccountsPage
from app.services.sessions import SessionService


class AccountPermission(StrEnum):
    LIST = "cuentas:listar"
    CREATE = "cuentas:crear"
    EDIT = "cuentas:editar"
    CHANGE_STATE = "cuentas:cambiar_estado"


ACCOUNT_PERMISSIONS = {
    "administrador": frozenset({
        AccountPermission.LIST, AccountPermission.CREATE, AccountPermission.EDIT, AccountPermission.CHANGE_STATE,
    }),
}


class PermissionDenied(Exception):
    """The authenticated role lacks permission for this operation."""


class AccountService:
    def __init__(self, repository: AccountsRepository, sessions: SessionService, token: str, verified: bool):
        self._repository = repository
        self._sessions = sessions
        self._token = token
        self._verified = verified

    @contextmanager
    def _authorized(self, permission: AccountPermission):
        with self._sessions.authorized_transaction(self._token, "web", self._verified) as (cursor, actor, _):
            if permission not in ACCOUNT_PERMISSIONS.get(actor["rol"], ()):
                raise PermissionDenied
            yield cursor, actor["id"]

    def list(self, limit: int, offset: int) -> AccountsPage:
        with self._authorized(AccountPermission.LIST) as (cursor, _):
            rows = self._repository.list(cursor, limit, offset)
            return AccountsPage(cuentas=rows[:limit], hay_mas=len(rows) > limit)

    def create(self, payload: AccountCreation) -> AccountPublic:
        with self._authorized(AccountPermission.CREATE) as (cursor, actor):
            row = self._repository.create(
                cursor, actor, payload.nombre, str(payload.correo),
                hash_password(payload.contrasena), payload.rol,
            )
            return AccountPublic.model_validate(row)

    def edit(self, account_id: UUID, payload: AccountEdit) -> AccountPublic:
        with self._authorized(AccountPermission.EDIT) as (cursor, actor):
            row = self._repository.edit(cursor, actor, account_id, payload.model_dump(exclude_unset=True))
            return AccountPublic.model_validate(row)

    def change_state(self, account_id: UUID, state: AccountState) -> AccountPublic:
        with self._authorized(AccountPermission.CHANGE_STATE) as (cursor, actor):
            row = self._repository.change_state(cursor, actor, account_id, state)
            return AccountPublic.model_validate(row)
