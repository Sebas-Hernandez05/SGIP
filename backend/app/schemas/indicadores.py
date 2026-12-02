"""Schemas for the indicators, SLA times, and overdue alerts module."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class CatalogOptionPublic(BaseModel):
    id: UUID | None = None
    codigo: str | None = None
    nombre: str


class IndicadoresFiltrosDisponibles(BaseModel):
    categorias: list[CatalogOptionPublic]
    zonas: list[CatalogOptionPublic]
    prioridades: list[CatalogOptionPublic]
    estados: list[CatalogOptionPublic]


class IndicadoresTotalesPublic(BaseModel):
    total_reportes: int
    reportes_abiertos: int
    reportes_resueltos: int
    reportes_cerrados: int
    reportes_sin_orden: int
    casos_vencidos: int
    ordenes_vencidas: int


class EstadoDistribucionPublic(BaseModel):
    codigo: str
    nombre: str
    cantidad: int


class AgrupacionCategoriaPublic(BaseModel):
    categoria_id: UUID | None = None
    nombre: str
    total: int
    abiertos: int
    vencidos: int


class AgrupacionZonaPublic(BaseModel):
    zona_id: UUID | None = None
    nombre: str
    total: int
    abiertos: int
    vencidos: int


class MetricaTiempoPublic(BaseModel):
    promedio_horas: float | None = None
    incluidos: int
    excluidos: int


class TiemposAtencionPublic(BaseModel):
    primera_atencion_horas: MetricaTiempoPublic
    resolucion_horas: MetricaTiempoPublic
    cierre_horas: MetricaTiempoPublic
    actividad_efectiva_horas: MetricaTiempoPublic


class OrdenVencidaResumenPublic(BaseModel):
    orden_id: UUID
    codigo: str
    estado_codigo: str
    fecha_objetivo: datetime
    cuadrilla_nombre: str | None = None


class CasoVencidoPublic(BaseModel):
    reporte_id: UUID
    codigo: str
    ubicacion_texto: str
    estado_codigo: str
    categoria_nombre: str | None = None
    zona_nombre: str | None = None
    prioridad_nombre: str | None = None
    ordenes_vencidas_count: int
    fecha_objetivo_mas_antigua: datetime
    horas_vencido: float
    ordenes_vencidas: list[OrdenVencidaResumenPublic]


class IndicadoresPanelPublic(BaseModel):
    evaluado_en: datetime
    intervalo_evaluacion_segundos: int
    filtros_disponibles: IndicadoresFiltrosDisponibles
    totales: IndicadoresTotalesPublic
    por_estado: list[EstadoDistribucionPublic]
    por_categoria: list[AgrupacionCategoriaPublic]
    por_zona: list[AgrupacionZonaPublic]
    tiempos_atencion: TiemposAtencionPublic
    casos_vencidos: list[CasoVencidoPublic]


class EvaluacionVencimientosPublic(BaseModel):
    evaluado_en: datetime
    ordenes_vencidas_detectadas: int
    notificaciones_nuevas: int
    destinatarios_notificados: int
