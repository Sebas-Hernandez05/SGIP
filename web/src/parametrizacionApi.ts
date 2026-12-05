import { apiUrl } from './api'

export type ParamTab =
  | 'categorias'
  | 'prioridades'
  | 'zonas'
  | 'estados'
  | 'acuerdos'
  | 'tipos-evidencia'
  | 'areas-responsables'
  | 'capacidades'
  | 'cuadrillas'

export type BaseCatalogItem = {
  id: string
  nombre: string
  activo: boolean
  creado_en: string
  actualizado_en: string
  [key: string]: unknown
}

export type CuadrillaItem = BaseCatalogItem & {
  area_responsable_id: string
  area_responsable_nombre: string
  zona_id: string
  zona_nombre: string
  capacidades: { id: string; nombre: string }[]
  miembros: { usuario_id: string; nombre: string; correo: string; es_lider: boolean }[]
}

export type AvailableMember = { id: string; nombre: string; correo: string }

export class ParamRequestError extends Error {
  status: number
  constructor(status: number, message = 'request') {
    super(message)
    this.status = status
  }
}

const BASE = '/api/v1/administracion/parametrizacion'

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), 15000)
  try {
    const headers: Record<string, string> = { 'X-SGIP-Canal': 'web' }
    if (init.body) headers['Content-Type'] = 'application/json'
    const res = await fetch(apiUrl(`${BASE}${path}`), {
      ...init,
      credentials: 'include',
      headers: { ...headers, ...(init.headers as Record<string, string> | undefined) },
      signal: controller.signal,
    })
    if (!res.ok) throw new ParamRequestError(res.status)
    return (await res.json()) as T
  } finally {
    window.clearTimeout(timeout)
  }
}

export function listParam<T = BaseCatalogItem>(tab: ParamTab, onlyActive = false) {
  const qs = onlyActive ? '?solo_activos=true' : ''
  return request<{ items: T[] }>(`/${tab}${qs}`)
}

export function createParam<T = BaseCatalogItem>(tab: ParamTab, body: Record<string, unknown>) {
  return request<T>(`/${tab}`, { method: 'POST', body: JSON.stringify(body) })
}

export function editParam<T = BaseCatalogItem>(tab: ParamTab, id: string, body: Record<string, unknown>) {
  return request<T>(`/${tab}/${id}`, { method: 'PATCH', body: JSON.stringify(body) })
}

export function toggleParamState<T = BaseCatalogItem>(tab: ParamTab, id: string, activo: boolean) {
  return request<T>(`/${tab}/${id}/estado`, { method: 'PATCH', body: JSON.stringify({ activo }) })
}

export function listAvailableMembers() {
  return request<{ items: AvailableMember[] }>('/cuadrillas/miembros-disponibles')
}
