import { apiUrl } from './api'

export type EvidenceItem = {
  id: string
  nombre_archivo: string
  mime_type: string
  tamano_bytes: number
  creado_en: string
}

export type CommentItem = {
  id: string
  autor_id: string
  autor_nombre: string
  autor_rol: string
  contenido: string
  creado_en: string
}

export type HistoryItem = {
  id: string
  actor_id: string
  actor_nombre: string
  actor_rol: string
  operacion: string
  estado_anterior: string | null
  estado_nuevo: string | null
  detalle: Record<string, unknown>
  fecha: string
}

export type ReportSummary = {
  id: string
  codigo: string
  ciudadano_id: string
  ciudadano_nombre: string
  ubicacion_texto: string
  latitud: number | null
  longitud: number | null
  descripcion: string
  categoria_id: string | null
  categoria_nombre: string | null
  prioridad_id: string | null
  prioridad_nombre: string | null
  zona_id: string | null
  zona_nombre: string | null
  estado_codigo: string
  clasificacion_pendiente: boolean
  clasificado_en: string | null
  creado_en: string
  actualizado_en: string
  total_evidencias: number
}

export type ReportDetail = ReportSummary & {
  evidencias: EvidenceItem[]
  comentarios: CommentItem[]
  historial: HistoryItem[]
}

export type ReportCatalogs = {
  categorias: { id: string; nombre: string }[]
  prioridades: { id: string; nombre: string; nivel: number }[]
  zonas: { id: string; nombre: string }[]
  estados: { id: string; codigo: string; nombre: string }[]
}

export type ReopeningDecision = 'APROBADA' | 'RECHAZADA'

export type ReopeningRequest = {
  id: string
  reporte_id: string
  estado: 'PENDIENTE' | ReopeningDecision
  motivo: string
  solicitada_en: string
  motivo_decision: string | null
  decidida_en: string | null
}

export type ReopeningList = {
  items: ReopeningRequest[]
  puede_solicitar: boolean
  puede_decidir: boolean
}

export type InformationRequest = {
  id: string
  texto: string
  solicitada_en: string
  respuesta: string | null
  respondida_en: string | null
}

export type CitizenValidation = {
  id: string
  satisfactoria: boolean
  comentario: string | null
  creada_en: string
}

export type ReportFollowup = {
  solicitudes_informacion: InformationRequest[]
  validacion: CitizenValidation | null
  puede_solicitar_informacion: boolean
  puede_confirmar_resolucion: boolean
  puede_cerrar: boolean
  puede_valorar: boolean
  ordenes_pendientes: number
}

export function isReportProtected(state: string) {
  return state === 'resuelto' || state === 'cerrado'
}

export class ReportRequestError extends Error {
  status: number
  constructor(status: number, message = 'request') {
    super(message)
    this.status = status
  }
}

const BASE = '/api/v1/reportes'

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), 15000)
  try {
    const headers: Record<string, string> = { 'X-SGIP-Canal': 'web' }
    if (init.body && !(init.body instanceof FormData)) headers['Content-Type'] = 'application/json'
    const res = await fetch(apiUrl(`${BASE}${path}`), {
      ...init,
      credentials: 'include',
      headers: { ...headers, ...(init.headers as Record<string, string> | undefined) },
      signal: init.signal ? AbortSignal.any([init.signal, controller.signal]) : controller.signal,
    })
    if (!res.ok) throw new ReportRequestError(res.status)
    return (await res.json()) as T
  } finally {
    window.clearTimeout(timeout)
  }
}

export function listMyReports() {
  return request<{ items: ReportSummary[] }>('/mios')
}

export function listAllReports(onlyPending = false) {
  return request<{ items: ReportSummary[] }>(onlyPending ? '?solo_pendientes=true' : '')
}

export function listReportCatalogs() {
  return request<ReportCatalogs>('/catalogos')
}

export function getReportDetail(id: string, signal?: AbortSignal) {
  return request<ReportDetail>(`/${encodeURIComponent(id)}`, { signal })
}

export function listReopenings(reportId: string, signal?: AbortSignal) {
  return request<ReopeningList>(`/${encodeURIComponent(reportId)}/reaperturas`, { signal })
}

export function requestReopening(reportId: string, motivo: string) {
  return request<ReopeningRequest>(`/${encodeURIComponent(reportId)}/reaperturas`, {
    method: 'POST', body: JSON.stringify({ motivo }),
  })
}

export function decideReopening(reportId: string, id: string, decision: ReopeningDecision, motivo: string) {
  return request<ReopeningRequest>(`/${encodeURIComponent(reportId)}/reaperturas/${encodeURIComponent(id)}`, {
    method: 'PATCH', body: JSON.stringify({ decision, motivo }),
  })
}

export function getReportFollowup(reportId: string, signal?: AbortSignal) {
  return request<ReportFollowup>(`/${encodeURIComponent(reportId)}/seguimiento`, { signal })
}

function postFollowup<T>(reportId: string, path: string, body: object) {
  return request<T>(`/${encodeURIComponent(reportId)}/seguimiento/${path}`, {
    method: 'POST', body: JSON.stringify(body),
  })
}

export function sendInformationRequest(reportId: string, id: string, texto: string) {
  return postFollowup<InformationRequest>(reportId, 'solicitudes-informacion', { id, texto })
}

export function answerInformationRequest(reportId: string, id: string, texto: string) {
  return postFollowup<InformationRequest>(reportId, `solicitudes-informacion/${encodeURIComponent(id)}/respuesta`, { texto })
}

export function confirmReportAttention(reportId: string, action: 'resolver' | 'cerrar') {
  return postFollowup<{ estado_codigo: string }>(reportId, action, { verificada: true })
}

export function validateReportAttention(reportId: string, satisfactoria: boolean, comentario: string | null) {
  return postFollowup<CitizenValidation>(reportId, 'validacion', { satisfactoria, comentario })
}

export function createReport(form: FormData) {
  return request<ReportDetail>('', { method: 'POST', body: form })
}

export function addReportComment(id: string, contenido: string) {
  return request<CommentItem>(`/${id}/comentarios`, { method: 'POST', body: JSON.stringify({ contenido }) })
}

export function classifyReport(id: string, body: {
  categoria_id: string
  prioridad_id: string | null
  zona_id: string | null
  estado_codigo: string | null
  nota: string | null
}) {
  return request<ReportDetail>(`/${id}/clasificacion`, { method: 'PATCH', body: JSON.stringify(body) })
}

export async function fetchEvidenceBlobUrl(reportId: string, evidenceId: string, signal?: AbortSignal): Promise<string> {
  const timeout = AbortSignal.timeout(15000)
  const res = await fetch(apiUrl(`${BASE}/${reportId}/evidencias/${evidenceId}`), {
    credentials: 'include',
    headers: { 'X-SGIP-Canal': 'web' },
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
  })
  if (!res.ok) throw new ReportRequestError(res.status)
  return URL.createObjectURL(await res.blob())
}
