"""HTTP contracts for a report reopening request and decision."""

from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

ReaperturaDecision = Literal["APROBADA", "RECHAZADA"]
ReaperturaState = Literal["PENDIENTE", "APROBADA", "RECHAZADA"]


class ReaperturaRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    motivo: str = Field(min_length=1, max_length=1000, pattern=r"^[^\x00]*$")


class ReaperturaResolution(ReaperturaRequest):
    decision: ReaperturaDecision


class ReaperturaPublic(BaseModel):
    id: UUID
    reporte_id: UUID
    estado: ReaperturaState
    motivo: str
    solicitada_en: datetime
    motivo_decision: str | None
    decidida_en: datetime | None

    @field_validator("solicitada_en", "decidida_en")
    @classmethod
    def utc(cls, value: datetime | None) -> datetime | None:
        return value.astimezone(timezone.utc) if value is not None else None


class ReaperturasPage(BaseModel):
    items: list[ReaperturaPublic]
    puede_solicitar: bool
    puede_decidir: bool
