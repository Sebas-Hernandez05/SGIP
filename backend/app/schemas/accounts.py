"""Request and response schemas for managed accounts."""

from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.schemas.citizens import AccountEmail, AccountName, CitizenRegistration

ManagedRole = Literal["ciudadano", "funcionario", "cuadrilla"]
AccountState = Literal["activo", "inactivo"]


class AccountCreation(CitizenRegistration):
    rol: Literal["funcionario", "cuadrilla"]


class AccountEdit(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)

    nombre: AccountName | None = None
    correo: AccountEmail | None = None

    @model_validator(mode="after")
    def require_values(self):
        fields = self.model_fields_set
        if not fields or any(getattr(self, field) is None for field in fields):
            raise ValueError("Indica al menos un campo con valor.")
        return self


class AccountStateChange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)

    estado: AccountState


class AccountPublic(BaseModel):
    id: UUID
    nombre: str
    correo: str
    rol: ManagedRole
    estado: AccountState
    fecha_registro: datetime

    @field_validator("fecha_registro")
    @classmethod
    def use_utc(cls, value: datetime) -> datetime:
        return value.astimezone(timezone.utc)


class AccountsPage(BaseModel):
    cuentas: list[AccountPublic]
    hay_mas: bool
