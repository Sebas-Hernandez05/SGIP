import { apiUrl } from './api'

type DuplicateDecision = 'confirmada' | 'descartada'
export type DuplicateStatus = 'pendiente' | DuplicateDecision

type ReportLink = {
  id: string
  codigo: string
}

export type DuplicateReport = ReportLink & {
  ubicacion_texto: string
  latitud: number | null
  longitud: number | null
  categoria_nombre: string | null
  zona_nombre: string | null
  descripcion: string
  creado_en: string
  evidencias: { id: string; nombre_archivo: string; mime_type: string }[]
}

export type DuplicateSummary = {
  id: string
  estado_revision: DuplicateStatus
  vigente: boolean
  detectado_en: string
  diferencia_segundos: number
  reporte: ReportLink
  reporte_original: ReportLink
  revision: {
    funcionario_id: string
    funcionario_nombre: string
    fecha: string
    justificacion: string
  } | null
}

export type DuplicateDetail = DuplicateSummary & {
  reporte: DuplicateReport
  reporte_original: DuplicateReport
}

export type DuplicatePage = { items: DuplicateSummary[]; hay_mas: boolean }

export class DuplicateRequestError extends Error {
  readonly status: number

  constructor(status: number) {
    super('No fue posible completar la solicitud de duplicados.')
    this.status = status
  }
}

const base = '/api/v1/duplicados'
export const duplicatePageSize = 50

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('X-SGIP-Canal', 'web')
  if (init.body) headers.set('Content-Type', 'application/json')
  const timeout = AbortSignal.timeout(15000)
  const response = await fetch(apiUrl(base + path), {
    ...init,
    credentials: 'include',
    headers,
    signal: init.signal ? AbortSignal.any([init.signal, timeout]) : timeout,
  })
  if (!response.ok) throw new DuplicateRequestError(response.status)
  return response.json() as Promise<T>
}

export function listDuplicates(estado: DuplicateStatus, offset: number, signal: AbortSignal) {
  const query = new URLSearchParams({
    estado,
    limite: String(duplicatePageSize),
    desplazamiento: String(offset),
  })
  return request<DuplicatePage>('?' + query, { signal })
}

export function getDuplicate(id: string, signal: AbortSignal) {
  return request<DuplicateDetail>('/' + encodeURIComponent(id), { signal })
}

export function reviewDuplicate(id: string, decision: DuplicateDecision, justificacion: string) {
  return request<DuplicateDetail>('/' + encodeURIComponent(id) + '/revision', {
    method: 'PATCH',
    body: JSON.stringify({ decision, justificacion }),
  })
}
