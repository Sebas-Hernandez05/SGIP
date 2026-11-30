"""HTTP contracts for Gemini-assisted report classification (UIW-07)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

ExecutionState = Literal["PENDIENTE", "EXITOSA", "FALLIDA"]
RecommendationState = Literal["PENDIENTE", "ACEPTADA", "MODIFICADA", "RECHAZADA"]
RecommendationDecision = Literal["ACEPTADA", "MODIFICADA", "RECHAZADA"]


class RecommendationDecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    decision: RecommendationDecision
    categoria_id: UUID | None = None
    prioridad_id: UUID | None = None
    zona_id: UUID | None = None
    resumen_confirmado: str | None = Field(default=None, max_length=1000, pattern=r"^[^\x00]*$")
    observacion_revision: str | None = Field(default=None, max_length=1000, pattern=r"^[^\x00]*$")


class ExecutionPublic(BaseModel):
    id: UUID
    reporte_id: UUID
    proveedor: str
    modelo: str
    estado: ExecutionState
    error_codigo: str | None
    error_detalle: str | None
    solicitado_en: datetime
    finalizado_en: datetime | None


class RecommendationPublic(BaseModel):
    id: UUID
    ejecucion_id: UUID
    reporte_id: UUID
    reporte_codigo: str
    reporte_ubicacion: str
    reporte_descripcion: str
    reporte_estado: str
    solo_fotografia: bool
    categoria_sugerida_id: UUID | None
    categoria_sugerida_nombre: str | None
    prioridad_sugerida_id: UUID | None
    prioridad_sugerida_nombre: str | None
    confianza: float | None
    resumen_sugerido: str | None
    justificacion: str
    decision: RecommendationState
    revisado_por_id: UUID | None
    revisado_por_nombre: str | None
    revisado_en: datetime | None
    categoria_confirmada_id: UUID | None
    categoria_confirmada_nombre: str | None
    prioridad_confirmada_id: UUID | None
    prioridad_confirmada_nombre: str | None
    resumen_confirmado: str | None
    observacion_revision: str | None
    creado_en: datetime


class ReportAIStatePublic(BaseModel):
    reporte_id: UUID
    ultima_ejecucion: ExecutionPublic | None
    recomendacion_actual: RecommendationPublic | None
    historial_ejecuciones: list[ExecutionPublic]


class RecommendationTrayPage(BaseModel):
    items: list[RecommendationPublic]
