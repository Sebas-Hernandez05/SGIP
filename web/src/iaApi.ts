import { apiUrl } from './api'

export type AIExecution = {
  id: string
  reporte_id: string
  proveedor: string
  modelo: string
  estado: 'PENDIENTE' | 'EXITOSA' | 'FALLIDA'
  error_codigo: string | null
  error_detalle: string | null
  solicitado_en: string
  finalizado_en: string | null
}

export type AIRecommendation = {
  id: string
  ejecucion_id: string
  reporte_id: string
  reporte_codigo: string
  reporte_ubicacion: string
  reporte_descripcion: string
  reporte_estado: string
  solo_fotografia: boolean
  categoria_sugerida_id: string | null
  categoria_sugerida_nombre: string | null
  prioridad_sugerida_id: string | null
  prioridad_sugerida_nombre: string | null
  confianza: number | null
  resumen_sugerido: string | null
  justificacion: string
  decision: 'PENDIENTE' | 'ACEPTADA' | 'MODIFICADA' | 'RECHAZADA'
  revisado_por_id: string | null
  revisado_por_nombre: string | null
  revisado_en: string | null
  categoria_confirmada_id: string | null
  categoria_confirmada_nombre: string | null
  prioridad_confirmada_id: string | null
  prioridad_confirmada_nombre: string | null
  resumen_confirmado: string | null
  observacion_revision: string | null
  creado_en: string
}

export type ReportAIState = {
  reporte_id: string
  ultima_ejecucion: AIExecution | null
  recomendacion_actual: AIRecommendation | null
  historial_ejecuciones: AIExecution[]
}

export type DecisionInput = {
  decision: 'ACEPTADA' | 'MODIFICADA' | 'RECHAZADA'
  categoria_id?: string | null
  prioridad_id?: string | null
  zona_id?: string | null
  resumen_confirmado?: string | null
  observacion_revision?: string | null
}

export class AIRequestError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function parseJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = 'Error en el servicio de clasificación asistida.'
    try {
      const data = await res.json() as { detail?: unknown }
      if (typeof data.detail === 'string') detail = data.detail
    } catch {
      // ignore non-JSON body
    }
    throw new AIRequestError(res.status, detail)
  }
  return res.json() as Promise<T>
}

export async function listAIRecommendations(decision?: string): Promise<{ items: AIRecommendation[] }> {
  const query = decision ? `?decision=${encodeURIComponent(decision)}` : ''
  const res = await fetch(apiUrl(`/api/v1/ia/recomendaciones${query}`), {
    credentials: 'include',
    headers: { 'X-SGIP-Canal': 'web' },
  })
  return parseJson(res)
}

export async function getReportAIState(reportId: string): Promise<ReportAIState> {
  const res = await fetch(apiUrl(`/api/v1/reportes/${reportId}/ia`), {
    credentials: 'include',
    headers: { 'X-SGIP-Canal': 'web' },
  })
  return parseJson(res)
}

export async function requestAIRecommendation(reportId: string): Promise<AIRecommendation> {
  const res = await fetch(apiUrl(`/api/v1/reportes/${reportId}/ia/recomendar`), {
    method: 'POST',
    credentials: 'include',
    headers: { 'X-SGIP-Canal': 'web' },
  })
  return parseJson(res)
}

export async function decideAIRecommendation(
  recommendationId: string,
  body: DecisionInput,
): Promise<AIRecommendation> {
  const res = await fetch(apiUrl(`/api/v1/ia/recomendaciones/${recommendationId}/decision`), {
    method: 'PATCH',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', 'X-SGIP-Canal': 'web' },
    body: JSON.stringify(body),
  })
  return parseJson(res)
}
