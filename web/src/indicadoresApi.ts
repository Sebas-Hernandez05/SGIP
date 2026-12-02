import { apiUrl } from './api'

export type CatalogOption = {
  id: string | null
  codigo: string | null
  nombre: string
}

export type IndicadoresFiltros = {
  categoria_id?: string
  zona_id?: string
  estado_codigo?: string
  prioridad_id?: string
  solo_vencidos?: boolean
  fecha_desde?: string
  fecha_hasta?: string
}

export type MetricaTiempo = {
  promedio_horas: number | null
  incluidos: number
  excluidos: number
}

export type OrdenVencidaResumen = {
  orden_id: string
  codigo: string
  estado_codigo: string
  fecha_objetivo: string
  cuadrilla_nombre: string | null
}

export type CasoVencido = {
  reporte_id: string
  codigo: string
  ubicacion_texto: string
  estado_codigo: string
  categoria_nombre: string | null
  zona_nombre: string | null
  prioridad_nombre: string | null
  ordenes_vencidas_count: number
  fecha_objetivo_mas_antigua: string
  horas_vencido: number
  ordenes_vencidas: OrdenVencidaResumen[]
}

export type IndicadoresPanel = {
  evaluado_en: string
  intervalo_evaluacion_segundos: number
  filtros_disponibles: {
    categorias: CatalogOption[]
    zonas: CatalogOption[]
    prioridades: CatalogOption[]
    estados: CatalogOption[]
  }
  totales: {
    total_reportes: number
    reportes_abiertos: number
    reportes_resueltos: number
    reportes_cerrados: number
    reportes_sin_orden: number
    casos_vencidos: number
    ordenes_vencidas: number
  }
  por_estado: Array<{ codigo: string; nombre: string; cantidad: number }>
  por_categoria: Array<{ categoria_id: string | null; nombre: string; total: number; abiertos: number; vencidos: number }>
  por_zona: Array<{ zona_id: string | null; nombre: string; total: number; abiertos: number; vencidos: number }>
  tiempos_atencion: {
    primera_atencion_horas: MetricaTiempo
    resolucion_horas: MetricaTiempo
    cierre_horas: MetricaTiempo
    actividad_efectiva_horas: MetricaTiempo
  }
  casos_vencidos: CasoVencido[]
}

export type EvaluacionVencimientos = {
  evaluado_en: string
  ordenes_vencidas_detectadas: number
  notificaciones_nuevas: number
  destinatarios_notificados: number
}

export class IndicatorsRequestError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function requestJson<T>(path: string, init: RequestInit): Promise<T> {
  const res = await fetch(apiUrl(path), {
    ...init,
    credentials: 'include',
    headers: { 'X-SGIP-Canal': 'web', ...(init.headers ?? {}) },
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new IndicatorsRequestError(res.status, typeof data?.detail === 'string' ? data.detail : 'No fue posible consultar los indicadores.')
  }
  return data as T
}

export function fetchIndicators(filtros: IndicadoresFiltros, signal?: AbortSignal): Promise<IndicadoresPanel> {
  const params = new URLSearchParams()
  if (filtros.categoria_id) params.set('categoria_id', filtros.categoria_id)
  if (filtros.zona_id) params.set('zona_id', filtros.zona_id)
  if (filtros.estado_codigo) params.set('estado_codigo', filtros.estado_codigo)
  if (filtros.prioridad_id) params.set('prioridad_id', filtros.prioridad_id)
  if (filtros.solo_vencidos) params.set('solo_vencidos', 'true')
  if (filtros.fecha_desde) params.set('fecha_desde', filtros.fecha_desde)
  if (filtros.fecha_hasta) params.set('fecha_hasta', filtros.fecha_hasta)
  const qs = params.toString()
  return requestJson<IndicadoresPanel>(`/api/v1/indicadores${qs ? `?${qs}` : ''}`, { method: 'GET', signal })
}

export function evaluateOverdueAlerts(): Promise<EvaluacionVencimientos> {
  return requestJson<EvaluacionVencimientos>('/api/v1/indicadores/vencimientos/evaluar', { method: 'POST' })
}
