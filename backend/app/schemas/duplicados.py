"""HTTP contracts for duplicate candidate review."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

DuplicateState = Literal["pendiente", "confirmada", "descartada"]
DuplicateDecision = Literal["confirmada", "descartada"]


class DuplicateReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    decision: DuplicateDecision
    justificacion: str = Field(min_length=1, max_length=1000, pattern=r"^[^\x00]*$")


class DuplicateReviewPublic(BaseModel):
    funcionario_id: UUID
    funcionario_nombre: str
    fecha: datetime
    justificacion: str


class CandidateReportReference(BaseModel):
    id: UUID
    codigo: str


class CandidateEvidence(BaseModel):
    id: UUID
    nombre_archivo: str
    mime_type: str


class CandidateReport(CandidateReportReference):
    ubicacion_texto: str
    latitud: float | None
    longitud: float | None
    categoria_nombre: str | None
    zona_nombre: str | None
    descripcion: str
    creado_en: datetime
    evidencias: list[CandidateEvidence]


class DuplicateSummary(BaseModel):
    id: UUID
    estado_revision: DuplicateState
    vigente: bool
    detectado_en: datetime
    diferencia_segundos: float
    reporte: CandidateReportReference
    reporte_original: CandidateReportReference
    revision: DuplicateReviewPublic | None


class DuplicateDetail(DuplicateSummary):
    reporte: CandidateReport
    reporte_original: CandidateReport


class DuplicatePage(BaseModel):
    items: list[DuplicateSummary]
    hay_mas: bool
