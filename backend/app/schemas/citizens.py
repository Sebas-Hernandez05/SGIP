"""Public registration contract shared by web and mobile clients."""
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID
from pydantic import BaseModel, BeforeValidator, ConfigDict, EmailStr, Field


def normalize_name(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


def normalize_email(value: object) -> object:
    return value.strip().lower() if isinstance(value, str) else value


AccountName = Annotated[str, Field(min_length=2, max_length=120, pattern=r"^[^\x00]*$"), BeforeValidator(normalize_name)]
AccountEmail = Annotated[EmailStr, Field(max_length=254), BeforeValidator(normalize_email)]


class CitizenRegistration(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)
    nombre: AccountName
    correo: AccountEmail
    contrasena: str = Field(min_length=12, max_length=128, repr=False)


class CitizenPublic(BaseModel):
    id: UUID
    nombre: str
    correo: str
    rol: Literal["ciudadano"]
    estado: Literal["activo"]
    fecha_registro: datetime
