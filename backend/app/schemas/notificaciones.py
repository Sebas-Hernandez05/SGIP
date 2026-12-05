"""Public inbox responses and recipient-specific reading state."""

from datetime import datetime, timezone
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator


class NotificacionPublic(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    tipo: str
    mensaje: str
    reporte_id: UUID | None
    orden_id: UUID | None
    creada_en: datetime
    leida_en: datetime | None

    @field_validator("creada_en", "leida_en")
    @classmethod
    def utc(cls, value: datetime | None) -> datetime | None:
        return value.astimezone(timezone.utc) if value is not None else None


class NotificacionesPage(BaseModel):
    items: list[NotificacionPublic]
    total_no_leidas: int
    hay_mas: bool
