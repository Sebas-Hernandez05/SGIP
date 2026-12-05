"""Public contracts for issuing, checking and closing opaque sessions."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

Channel = Literal["web", "movil"]
Role = Literal["ciudadano", "funcionario", "cuadrilla", "administrador"]


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)

    correo: EmailStr = Field(max_length=254)
    contrasena: str = Field(min_length=1, max_length=128, repr=False)

    @field_validator("correo", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value


class SessionUser(BaseModel):
    id: UUID
    nombre: str
    correo: str
    rol: Role


class SessionPublic(BaseModel):
    usuario: SessionUser
    expira_en: datetime
    inactiva_en: datetime


class MobileSessionPublic(SessionPublic):
    token: str = Field(repr=False)


class MobileChallengePublic(BaseModel):
    desafio: str
    expira_en: datetime


class MobileAttestationInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    desafio: str = Field(min_length=16, max_length=128)
    cadena_certificados_b64: list[str] = Field(min_length=2, max_length=8)


class MobileDevicePublic(BaseModel):
    dispositivo_id: UUID
    nivel_seguridad: Literal["TEE", "STRONGBOX"]


class DeviceRevokeInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    motivo: str = Field(min_length=3, max_length=300)
