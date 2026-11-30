"""HTTP contracts for work orders, compatible squad assignment, and mobile squad read contract."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

EvidenceMoment = Literal["antes", "durante", "despues"]


class ActivityCreateInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    titulo: str = Field(min_length=2, max_length=200, pattern=r"^[^\x00]*$")
    descripcion: str = Field(default="", max_length=1000, pattern=r"^[^\x00]*$")


class OrderCreateInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reporte_id: UUID
    fecha_objetivo: datetime
    recursos_requeridos: str = Field(min_length=3, max_length=2000, pattern=r"^[^\x00]*$")
    area_responsable_id: UUID | None = None
    capacidad_ids: list[UUID] = Field(default_factory=list, max_length=20)
    cuadrilla_id: UUID | None = None
    observacion: str | None = Field(default=None, max_length=500, pattern=r"^[^\x00]*$")
    actividades: list[ActivityCreateInput] = Field(default_factory=list, max_length=20)

    @field_validator("capacidad_ids")
    @classmethod
    def _unique_capacities(cls, value: list[UUID]) -> list[UUID]:
        seen: list[UUID] = []
        for item in value:
            if item not in seen:
                seen.append(item)
        return seen


class OrderAssignInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    cuadrilla_id: UUID
    area_responsable_id: UUID | None = None
    observacion: str | None = Field(default=None, max_length=500, pattern=r"^[^\x00]*$")


class ActivityPauseInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    motivo: str = Field(min_length=3, max_length=500, pattern=r"^[^\x00]*$")


class ActivityFinishInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    observacion: str | None = Field(default=None, max_length=1000, pattern=r"^[^\x00]*$")


class ActivityPausePublic(BaseModel):
    id: UUID
    actividad_id: UUID
    pausa_en: datetime
    reanudacion_en: datetime | None
    motivo: str
    pausada_por_nombre: str
    reanudada_por_nombre: str | None


class ActivityEvidencePublic(BaseModel):
    id: UUID
    actividad_id: UUID
    momento: EvidenceMoment
    nombre_archivo: str
    mime_type: str
    tamano_bytes: int
    creado_en: datetime


class ActivityPublic(BaseModel):
    id: UUID
    orden_id: UUID
    estado_codigo: str
    titulo: str
    descripcion: str
    inicio_en: datetime | None
    cierre_en: datetime | None
    observacion: str | None
    creada_en: datetime
    pausas: list[ActivityPausePublic] = Field(default_factory=list)
    evidencias: list[ActivityEvidencePublic] = Field(default_factory=list)


class OrderHistoryPublic(BaseModel):
    id: UUID
    usuario_id: UUID
    usuario_nombre: str
    operacion: str
    estado_anterior: str | None
    estado_nuevo: str | None
    observacion: str | None
    detalle: dict
    fecha: datetime


class OrderCapacityRef(BaseModel):
    id: UUID
    nombre: str


class OrderSummaryPublic(BaseModel):
    id: UUID
    codigo: str
    reporte_id: UUID
    reporte_codigo: str
    reporte_ubicacion: str
    prioridad_id: UUID
    prioridad_nombre: str
    prioridad_nivel: int
    area_responsable_id: UUID | None
    area_responsable_nombre: str | None
    cuadrilla_id: UUID | None
    cuadrilla_nombre: str | None
    responsable_id: UUID | None
    responsable_nombre: str | None
    estado_codigo: str
    fecha_objetivo: datetime
    recursos_requeridos: str
    creada_en: datetime
    actualizada_en: datetime


class OrderDetailPublic(OrderSummaryPublic):
    aceptada_en: datetime | None = None
    aceptada_por_nombre: str | None = None
    reporte_descripcion: str
    reporte_categoria_nombre: str | None
    reporte_zona_nombre: str | None
    capacidades: list[OrderCapacityRef]
    actividades: list[ActivityPublic]
    historial: list[OrderHistoryPublic]


class OrderListPage(BaseModel):
    items: list[OrderSummaryPublic]


class SquadCompatibilityItem(BaseModel):
    id: UUID
    nombre: str
    activo: bool
    area_responsable_id: UUID
    area_responsable_nombre: str
    zona_id: UUID
    zona_nombre: str
    capacidades: list[OrderCapacityRef]
    miembros_count: int
    compatible: bool
    motivos_incompatibilidad: list[str]
    zona_coincide: bool | None


class SquadCompatibilityPage(BaseModel):
    orden_id: UUID
    area_responsable_id: UUID | None
    capacidades_requeridas: list[OrderCapacityRef]
    items: list[SquadCompatibilityItem]
