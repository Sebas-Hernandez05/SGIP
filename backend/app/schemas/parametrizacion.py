"""Schemas for SGIP parametrization catalogs and operational squads."""

from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

StateEntity = Literal["reporte", "orden", "actividad"]


def _clean_text(value: str, min_len: int, max_len: int, field_name: str) -> str:
    cleaned = value.strip()
    if len(cleaned) < min_len or len(cleaned) > max_len:
        raise ValueError(f"{field_name} debe tener entre {min_len} y {max_len} caracteres.")
    return cleaned


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _UtcTimestamps(BaseModel):
    creado_en: datetime
    actualizado_en: datetime

    @field_validator("creado_en", "actualizado_en", mode="after")
    @classmethod
    def _to_utc(cls, value: datetime) -> datetime:
        return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)


class StateToggle(_StrictModel):
    activo: bool


class ListResponse(_StrictModel):
    items: list[dict] | list[BaseModel]


# --- Categorías (RF-006..RF-009) ---
class CategoriaCreate(_StrictModel):
    nombre: str
    descripcion: str = ""

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str) -> str:
        return _clean_text(v, 2, 100, "nombre")

    @field_validator("descripcion")
    @classmethod
    def _v_desc(cls, v: str) -> str:
        return _clean_text(v, 0, 300, "descripcion")


class CategoriaEdit(_StrictModel):
    nombre: str | None = None
    descripcion: str | None = None

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str | None) -> str | None:
        return None if v is None else _clean_text(v, 2, 100, "nombre")

    @field_validator("descripcion")
    @classmethod
    def _v_desc(cls, v: str | None) -> str | None:
        return None if v is None else _clean_text(v, 0, 300, "descripcion")

    @model_validator(mode="after")
    def _at_least_one(self):
        if self.nombre is None and self.descripcion is None:
            raise ValueError("Envía al menos un campo para actualizar.")
        return self


class CategoriaPublic(_StrictModel, _UtcTimestamps):
    id: UUID
    nombre: str
    descripcion: str
    activo: bool


# --- Prioridades (RF-010) ---
class PrioridadCreate(_StrictModel):
    nombre: str
    nivel: Annotated[int, Field(ge=1, le=100)]
    descripcion: str = ""

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str) -> str:
        return _clean_text(v, 2, 80, "nombre")

    @field_validator("descripcion")
    @classmethod
    def _v_desc(cls, v: str) -> str:
        return _clean_text(v, 0, 300, "descripcion")


class PrioridadEdit(_StrictModel):
    nombre: str | None = None
    nivel: Annotated[int | None, Field(ge=1, le=100)] = None
    descripcion: str | None = None

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str | None) -> str | None:
        return None if v is None else _clean_text(v, 2, 80, "nombre")

    @field_validator("descripcion")
    @classmethod
    def _v_desc(cls, v: str | None) -> str | None:
        return None if v is None else _clean_text(v, 0, 300, "descripcion")

    @model_validator(mode="after")
    def _at_least_one(self):
        if self.nombre is None and self.nivel is None and self.descripcion is None:
            raise ValueError("Envía al menos un campo para actualizar.")
        return self


class PrioridadPublic(_StrictModel, _UtcTimestamps):
    id: UUID
    nombre: str
    nivel: int
    descripcion: str
    activo: bool


# --- Zonas (RF-011..RF-013) ---
class ZonaCreate(_StrictModel):
    nombre: str
    cobertura: str = ""

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str) -> str:
        return _clean_text(v, 2, 100, "nombre")

    @field_validator("cobertura")
    @classmethod
    def _v_cob(cls, v: str) -> str:
        return _clean_text(v, 0, 300, "cobertura")


class ZonaEdit(_StrictModel):
    nombre: str | None = None
    cobertura: str | None = None

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str | None) -> str | None:
        return None if v is None else _clean_text(v, 2, 100, "nombre")

    @field_validator("cobertura")
    @classmethod
    def _v_cob(cls, v: str | None) -> str | None:
        return None if v is None else _clean_text(v, 0, 300, "cobertura")

    @model_validator(mode="after")
    def _at_least_one(self):
        if self.nombre is None and self.cobertura is None:
            raise ValueError("Envía al menos un campo para actualizar.")
        return self


class ZonaPublic(_StrictModel, _UtcTimestamps):
    id: UUID
    nombre: str
    cobertura: str
    activo: bool


# --- Estados del sistema (RF-014) ---
class EstadoCreate(_StrictModel):
    entidad: StateEntity
    codigo: str
    nombre: str
    descripcion: str = ""
    es_inicial: bool = False
    es_final: bool = False

    @field_validator("codigo")
    @classmethod
    def _v_cod(cls, v: str) -> str:
        return _clean_text(v, 2, 50, "codigo").lower().replace(" ", "_")

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str) -> str:
        return _clean_text(v, 2, 80, "nombre")

    @field_validator("descripcion")
    @classmethod
    def _v_desc(cls, v: str) -> str:
        return _clean_text(v, 0, 300, "descripcion")

    @model_validator(mode="after")
    def _check_flags(self):
        if self.es_inicial and self.es_final:
            raise ValueError("Un estado no puede ser inicial y final al mismo tiempo.")
        return self


class EstadoEdit(_StrictModel):
    nombre: str | None = None
    descripcion: str | None = None
    es_inicial: bool | None = None
    es_final: bool | None = None

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str | None) -> str | None:
        return None if v is None else _clean_text(v, 2, 80, "nombre")

    @field_validator("descripcion")
    @classmethod
    def _v_desc(cls, v: str | None) -> str | None:
        return None if v is None else _clean_text(v, 0, 300, "descripcion")

    @model_validator(mode="after")
    def _validate(self):
        if all(x is None for x in (self.nombre, self.descripcion, self.es_inicial, self.es_final)):
            raise ValueError("Envía al menos un campo para actualizar.")
        if self.es_inicial and self.es_final:
            raise ValueError("Un estado no puede ser inicial y final al mismo tiempo.")
        return self


class EstadoPublic(_StrictModel, _UtcTimestamps):
    id: UUID
    entidad: StateEntity
    codigo: str
    nombre: str
    descripcion: str
    es_inicial: bool
    es_final: bool
    activo: bool


# --- Acuerdos de atención (SLA) ---
class AcuerdoCreate(_StrictModel):
    nombre: str
    categoria_id: UUID | None = None
    prioridad_id: UUID
    tiempo_respuesta_horas: Annotated[int, Field(ge=1, le=8760)]
    tiempo_resolucion_horas: Annotated[int, Field(ge=1, le=8760)]

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str) -> str:
        return _clean_text(v, 2, 100, "nombre")

    @model_validator(mode="after")
    def _check_times(self):
        if self.tiempo_resolucion_horas < self.tiempo_respuesta_horas:
            raise ValueError("El tiempo de resolución debe ser mayor o igual al de respuesta.")
        return self


class AcuerdoEdit(_StrictModel):
    nombre: str | None = None
    categoria_id: UUID | None = None
    prioridad_id: UUID | None = None
    tiempo_respuesta_horas: Annotated[int | None, Field(ge=1, le=8760)] = None
    tiempo_resolucion_horas: Annotated[int | None, Field(ge=1, le=8760)] = None

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str | None) -> str | None:
        return None if v is None else _clean_text(v, 2, 100, "nombre")

    @model_validator(mode="after")
    def _validate(self):
        if not self.model_fields_set:
            raise ValueError("Envía al menos un campo para actualizar.")
        if (
            self.tiempo_respuesta_horas is not None
            and self.tiempo_resolucion_horas is not None
            and self.tiempo_resolucion_horas < self.tiempo_respuesta_horas
        ):
            raise ValueError("El tiempo de resolución debe ser mayor o igual al de respuesta.")
        return self


class AcuerdoPublic(_StrictModel, _UtcTimestamps):
    id: UUID
    nombre: str
    categoria_id: UUID | None
    categoria_nombre: str | None = None
    prioridad_id: UUID
    prioridad_nombre: str
    tiempo_respuesta_horas: int
    tiempo_resolucion_horas: int
    activo: bool


# --- Tipos de evidencia (RF-015) ---
class TipoEvidenciaCreate(_StrictModel):
    nombre: str
    descripcion: str = ""
    mime_permitidos: str = "image/jpeg,image/png"
    tamano_max_mb: Annotated[int, Field(ge=1, le=50)] = 10

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str) -> str:
        return _clean_text(v, 2, 80, "nombre")

    @field_validator("descripcion")
    @classmethod
    def _v_desc(cls, v: str) -> str:
        return _clean_text(v, 0, 300, "descripcion")

    @field_validator("mime_permitidos")
    @classmethod
    def _v_mime(cls, v: str) -> str:
        parts = [p.strip().lower() for p in v.split(",") if p.strip()]
        if not parts or any("/" not in p for p in parts):
            raise ValueError("mime_permitidos debe incluir al menos un tipo MIME válido.")
        return ",".join(dict.fromkeys(parts))


class TipoEvidenciaEdit(_StrictModel):
    nombre: str | None = None
    descripcion: str | None = None
    mime_permitidos: str | None = None
    tamano_max_mb: Annotated[int | None, Field(ge=1, le=50)] = None

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str | None) -> str | None:
        return None if v is None else _clean_text(v, 2, 80, "nombre")

    @field_validator("descripcion")
    @classmethod
    def _v_desc(cls, v: str | None) -> str | None:
        return None if v is None else _clean_text(v, 0, 300, "descripcion")

    @field_validator("mime_permitidos")
    @classmethod
    def _v_mime(cls, v: str | None) -> str | None:
        if v is None:
            return None
        parts = [p.strip().lower() for p in v.split(",") if p.strip()]
        if not parts or any("/" not in p for p in parts):
            raise ValueError("mime_permitidos debe incluir al menos un tipo MIME válido.")
        return ",".join(dict.fromkeys(parts))

    @model_validator(mode="after")
    def _at_least_one(self):
        if not self.model_fields_set:
            raise ValueError("Envía al menos un campo para actualizar.")
        return self


class TipoEvidenciaPublic(_StrictModel, _UtcTimestamps):
    id: UUID
    nombre: str
    descripcion: str
    mime_permitidos: str
    tamano_max_mb: int
    activo: bool


# --- Áreas responsables, capacidades y cuadrillas (RF-019 / CU-08) ---
class AreaCreate(_StrictModel):
    nombre: str
    descripcion: str = ""

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str) -> str:
        return _clean_text(v, 2, 100, "nombre")

    @field_validator("descripcion")
    @classmethod
    def _v_desc(cls, v: str) -> str:
        return _clean_text(v, 0, 300, "descripcion")


class AreaEdit(_StrictModel):
    nombre: str | None = None
    descripcion: str | None = None

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str | None) -> str | None:
        return None if v is None else _clean_text(v, 2, 100, "nombre")

    @field_validator("descripcion")
    @classmethod
    def _v_desc(cls, v: str | None) -> str | None:
        return None if v is None else _clean_text(v, 0, 300, "descripcion")

    @model_validator(mode="after")
    def _at_least_one(self):
        if self.nombre is None and self.descripcion is None:
            raise ValueError("Envía al menos un campo para actualizar.")
        return self


class AreaPublic(_StrictModel, _UtcTimestamps):
    id: UUID
    nombre: str
    descripcion: str
    activo: bool


class CapacidadCreate(_StrictModel):
    nombre: str
    especialidad: str = ""

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str) -> str:
        return _clean_text(v, 2, 100, "nombre")

    @field_validator("especialidad")
    @classmethod
    def _v_esp(cls, v: str) -> str:
        return _clean_text(v, 0, 200, "especialidad")


class CapacidadEdit(_StrictModel):
    nombre: str | None = None
    especialidad: str | None = None

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str | None) -> str | None:
        return None if v is None else _clean_text(v, 2, 100, "nombre")

    @field_validator("especialidad")
    @classmethod
    def _v_esp(cls, v: str | None) -> str | None:
        return None if v is None else _clean_text(v, 0, 200, "especialidad")

    @model_validator(mode="after")
    def _at_least_one(self):
        if self.nombre is None and self.especialidad is None:
            raise ValueError("Envía al menos un campo para actualizar.")
        return self


class CapacidadPublic(_StrictModel, _UtcTimestamps):
    id: UUID
    nombre: str
    especialidad: str
    activo: bool


class CuadrillaMemberInput(_StrictModel):
    usuario_id: UUID
    es_lider: bool = False


class CuadrillaCreate(_StrictModel):
    nombre: str
    area_responsable_id: UUID
    zona_id: UUID
    capacidad_ids: list[UUID] = Field(default_factory=list)
    miembros: list[CuadrillaMemberInput] = Field(default_factory=list)

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str) -> str:
        return _clean_text(v, 2, 100, "nombre")


class CuadrillaEdit(_StrictModel):
    nombre: str | None = None
    area_responsable_id: UUID | None = None
    zona_id: UUID | None = None
    capacidad_ids: list[UUID] | None = None
    miembros: list[CuadrillaMemberInput] | None = None

    @field_validator("nombre")
    @classmethod
    def _v_nombre(cls, v: str | None) -> str | None:
        return None if v is None else _clean_text(v, 2, 100, "nombre")

    @model_validator(mode="after")
    def _at_least_one(self):
        if not self.model_fields_set:
            raise ValueError("Envía al menos un campo para actualizar.")
        return self


class CuadrillaRef(_StrictModel):
    id: UUID
    nombre: str


class CuadrillaMemberPublic(_StrictModel):
    usuario_id: UUID
    nombre: str
    correo: str
    es_lider: bool


class CuadrillaPublic(_StrictModel, _UtcTimestamps):
    id: UUID
    nombre: str
    area_responsable_id: UUID
    area_responsable_nombre: str
    zona_id: UUID
    zona_nombre: str
    activo: bool
    capacidades: list[CuadrillaRef]
    miembros: list[CuadrillaMemberPublic]


class AvailableMemberPublic(_StrictModel):
    id: UUID
    nombre: str
    correo: str
