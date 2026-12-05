"""Schemas for citizen reports, manual classification, comments, evidences, and history."""

from datetime import datetime, timezone
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _to_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)


class EvidencePublic(_StrictModel):
    id: UUID
    nombre_archivo: str
    mime_type: str
    tamano_bytes: int
    creado_en: datetime

    @field_validator("creado_en", mode="after")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        return _to_utc(v)  # type: ignore[return-value]


class CommentCreate(_StrictModel):
    contenido: str

    @field_validator("contenido")
    @classmethod
    def _clean(cls, v: str) -> str:
        text = v.strip()
        if len(text) < 1 or len(text) > 1000:
            raise ValueError("El comentario debe tener entre 1 y 1000 caracteres.")
        return text


class CommentPublic(_StrictModel):
    id: UUID
    autor_id: UUID
    autor_nombre: str
    autor_rol: str
    contenido: str
    creado_en: datetime

    @field_validator("creado_en", mode="after")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        return _to_utc(v)  # type: ignore[return-value]


class HistoryItemPublic(_StrictModel):
    id: UUID
    actor_id: UUID
    actor_nombre: str
    actor_rol: str
    operacion: str
    estado_anterior: str | None
    estado_nuevo: str | None
    detalle: dict
    fecha: datetime

    @field_validator("fecha", mode="after")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        return _to_utc(v)  # type: ignore[return-value]


class ClassificationInput(_StrictModel):
    categoria_id: UUID
    prioridad_id: UUID | None = None
    zona_id: UUID | None = None
    estado_codigo: str | None = None
    nota: str | None = None

    @field_validator("estado_codigo")
    @classmethod
    def _clean_state(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip().lower().replace(" ", "_")
        if len(cleaned) < 2 or len(cleaned) > 50:
            raise ValueError("El código de estado debe tener entre 2 y 50 caracteres.")
        return cleaned

    @field_validator("nota")
    @classmethod
    def _clean_note(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if len(cleaned) > 500:
            raise ValueError("La nota no puede superar 500 caracteres.")
        return cleaned or None


class ReportSummaryPublic(_StrictModel):
    id: UUID
    codigo: str
    ciudadano_id: UUID
    ciudadano_nombre: str
    ubicacion_texto: str
    latitud: float | None
    longitud: float | None
    descripcion: str
    categoria_id: UUID | None
    categoria_nombre: str | None
    prioridad_id: UUID | None
    prioridad_nombre: str | None
    zona_id: UUID | None
    zona_nombre: str | None
    estado_codigo: str
    clasificacion_pendiente: bool
    clasificado_en: datetime | None
    creado_en: datetime
    actualizado_en: datetime
    total_evidencias: int = 0

    @field_validator("clasificado_en", "creado_en", "actualizado_en", mode="after")
    @classmethod
    def _utc(cls, v: datetime | None) -> datetime | None:
        return _to_utc(v)


class ReportDetailPublic(ReportSummaryPublic):
    evidencias: list[EvidencePublic]
    comentarios: list[CommentPublic]
    historial: list[HistoryItemPublic]
