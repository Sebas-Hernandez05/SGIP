import { apiUrl } from './api'

export type Notificacion = {
  id: string
  tipo: string
  mensaje: string
  reporte_id: string | null
  orden_id: string | null
  creada_en: string
  leida_en: string | null
}

export type PaginaNotificaciones = {
  items: Notificacion[]
  total_no_leidas: number
  hay_mas: boolean
}

export class NotificationRequestError extends Error {
  readonly status: number

  constructor(status: number) {
    super('notification_request')
    this.status = status
  }
}

async function request<T>(path: string, method: 'GET' | 'POST', signal?: AbortSignal): Promise<T> {
  const timeout = AbortSignal.timeout(15000)
  const res = await fetch(apiUrl(`/api/v1/notificaciones${path}`), {
    method,
    credentials: 'include',
    cache: 'no-store',
    headers: { 'X-SGIP-Canal': 'web' },
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
  })
  if (!res.ok) throw new NotificationRequestError(res.status)
  return await res.json() as T
}

export function listNotifications(onlyUnread: boolean, limit: number, offset: number, signal: AbortSignal) {
  const query = new URLSearchParams({
    solo_no_leidas: String(onlyUnread),
    limite: String(limit),
    offset: String(offset),
  })
  return request<PaginaNotificaciones>(`?${query}`, 'GET', signal)
}

export function readNotification(id: string) {
  return request<Notificacion>(`/${encodeURIComponent(id)}/leer`, 'POST')
}
