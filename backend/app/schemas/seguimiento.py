"""HTTP contracts for report communications and citizen feedback."""

from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SeguimientoInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class TextoSeguimiento(SeguimientoInput):
    texto: str = Field(min_length=1, max_length=1000, pattern=r"^[^\x00]*$")


class SolicitudInformacionInput(TextoSeguimiento):
    id: UUID = Field(strict=False)


class ConfirmacionSeguimiento(SeguimientoInput):
    verificada: Literal[True]

    @field_validator("verificada", mode="before")
    @classmethod
    def require_confirmation(cls, value: object) -> object:
        if value is not True:
            raise ValueError("La confirmación de la verificación es obligatoria.")
        return value


class ValidacionCiudadanaInput(SeguimientoInput):
    satisfactoria: bool
    comentario: str | None = Field(default=None, max_length=1000, pattern=r"^[^\x00]*$")

    @field_validator("comentario")
    @classmethod
    def normalize_optional_comment(cls, value: str | None) -> str | None:
        return value or None


class SolicitudInformacionPublic(BaseModel):
    id: UUID
    texto: str
    solicitada_en: datetime
    respuesta: str | None
    respondida_en: datetime | None

    @field_validator("solicitada_en", "respondida_en")
    @classmethod
    def utc(cls, value: datetime | None) -> datetime | None:
        return value.astimezone(timezone.utc) if value is not None else None


class ValidacionCiudadanaPublic(BaseModel):
    id: UUID
    satisfactoria: bool
    comentario: str | None
    creada_en: datetime

    @field_validator("creada_en")
    @classmethod
    def utc(cls, value: datetime) -> datetime:
        return value.astimezone(timezone.utc)


class SeguimientoPublic(BaseModel):
    solicitudes_informacion: list[SolicitudInformacionPublic]
    validacion: ValidacionCiudadanaPublic | None
    puede_solicitar_informacion: bool
    puede_confirmar_resolucion: bool
    puede_cerrar: bool
    puede_valorar: bool
    ordenes_pendientes: int


class EstadoSeguimientoPublic(BaseModel):
    estado_codigo: Literal["resuelto", "cerrado"]
