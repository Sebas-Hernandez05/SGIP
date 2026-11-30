import { apiUrl } from './api'

export type OrderCapacityRef = { id: string; nombre: string }

export type ActivityPause = {
  id: string
  actividad_id: string
  pausa_en: string
  reanudacion_en: string | null
  motivo: string
  pausada_por_nombre: string
  reanudada_por_nombre: string | null
}

export type ActivityEvidence = {
  id: string
  actividad_id: string
  momento: 'antes' | 'durante' | 'despues'
  nombre_archivo: string
  mime_type: string
  tamano_bytes: number
  creado_en: string
}

export type OrderActivity = {
  id: string
  orden_id: string
  estado_codigo: string
  titulo: string
  descripcion: string
  inicio_en: string | null
  cierre_en: string | null
  observacion: string | null
  creada_en: string
  pausas: ActivityPause[]
  evidencias: ActivityEvidence[]
}

export type OrderHistory = {
  id: string
  usuario_id: string
  usuario_nombre: string
  operacion: string
  estado_anterior: string | null
  estado_nuevo: string | null
  observacion: string | null
  detalle: Record<string, unknown>
  fecha: string
}

export type OrderSummary = {
  id: string
  codigo: string
  reporte_id: string
  reporte_codigo: string
  reporte_ubicacion: string
  prioridad_id: string
  prioridad_nombre: string
  prioridad_nivel: number
  area_responsable_id: string | null
  area_responsable_nombre: string | null
  cuadrilla_id: string | null
  cuadrilla_nombre: string | null
  responsable_id: string | null
  responsable_nombre: string | null
  estado_codigo: string
  fecha_objetivo: string
  recursos_requeridos: string
  creada_en: string
  actualizada_en: string
}

export type OrderDetail = OrderSummary & {
  aceptada_en: string | null
  aceptada_por_nombre: string | null
  reporte_descripcion: string
  reporte_categoria_nombre: string | null
  reporte_zona_nombre: string | null
  capacidades: OrderCapacityRef[]
  actividades: OrderActivity[]
  historial: OrderHistory[]
}

export type OrderCatalogs = {
  areas_responsables: { id: string; nombre: string; descripcion: string }[]
  capacidades: { id: string; nombre: string; especialidad: string }[]
  cuadrillas: {
    id: string
    nombre: string
    activo: boolean
    area_responsable_id: string
    area_responsable_nombre: string
    zona_id: string
    zona_nombre: string
    capacidades: OrderCapacityRef[]
    miembros_count: number
  }[]
}

export type SquadCompatibilityItem = {
  id: string
  nombre: string
  activo: boolean
  area_responsable_id: string
  area_responsable_nombre: string
  zona_id: string
  zona_nombre: string
  capacidades: OrderCapacityRef[]
  miembros_count: number
  compatible: boolean
  motivos_incompatibilidad: string[]
  zona_coincide: boolean | null
}

export type SquadCompatibilityPage = {
  orden_id: string
  area_responsable_id: string | null
  capacidades_requeridas: OrderCapacityRef[]
  items: SquadCompatibilityItem[]
}

export class OrderRequestError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function parseJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = 'Error en el servicio de órdenes de trabajo.'
    try {
      const data = await res.json() as { detail?: unknown }
      if (typeof data.detail === 'string') detail = data.detail
    } catch {
      // ignore non-JSON body
    }
    throw new OrderRequestError(res.status, detail)
  }
  return res.json() as Promise<T>
}

const WEB_HEADERS = { 'X-SGIP-Canal': 'web' }

export async function listOrderCatalogs(): Promise<OrderCatalogs> {
  const res = await fetch(apiUrl('/api/v1/ordenes/catalogos'), { credentials: 'include', headers: WEB_HEADERS })
  return parseJson(res)
}

export async function listOrders(reporteId?: string): Promise<{ items: OrderSummary[] }> {
  const query = reporteId ? `?reporte_id=${encodeURIComponent(reporteId)}` : ''
  const res = await fetch(apiUrl(`/api/v1/ordenes${query}`), { credentials: 'include', headers: WEB_HEADERS })
  return parseJson(res)
}

export async function getOrderDetail(ordenId: string): Promise<OrderDetail> {
  const res = await fetch(apiUrl(`/api/v1/ordenes/${ordenId}`), { credentials: 'include', headers: WEB_HEADERS })
  return parseJson(res)
}

export async function createOrder(body: {
  reporte_id: string
  fecha_objetivo: string
  recursos_requeridos: string
  area_responsable_id: string | null
  capacidad_ids: string[]
  observacion: string | null
  actividades: { titulo: string; descripcion: string }[]
}): Promise<OrderDetail> {
  const res = await fetch(apiUrl('/api/v1/ordenes'), {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...WEB_HEADERS },
    body: JSON.stringify(body),
  })
  return parseJson(res)
}

export async function getCompatibleSquads(
  ordenId: string,
  areaResponsableId?: string,
): Promise<SquadCompatibilityPage> {
  const query = areaResponsableId ? `?area_responsable_id=${encodeURIComponent(areaResponsableId)}` : ''
  const res = await fetch(apiUrl(`/api/v1/ordenes/${ordenId}/cuadrillas-compatibles${query}`), {
    credentials: 'include',
    headers: WEB_HEADERS,
  })
  return parseJson(res)
}

export function activityEvidenceUrl(ordenId: string, evidenciaId: string): string {
  return apiUrl(`/api/v1/ordenes/${ordenId}/evidencias/${evidenciaId}`)
}

export async function assignOrderSquad(
  ordenId: string,
  body: { cuadrilla_id: string; area_responsable_id: string | null; observacion: string | null },
): Promise<OrderDetail> {
  const res = await fetch(apiUrl(`/api/v1/ordenes/${ordenId}/asignacion`), {
    method: 'PATCH',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...WEB_HEADERS },
    body: JSON.stringify(body),
  })
  return parseJson(res)
}
