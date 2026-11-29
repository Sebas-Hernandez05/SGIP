import { apiUrl } from './api'

export const roleLabels = {
  ciudadano: 'Ciudadano',
  funcionario: 'Funcionario',
  administrador: 'Administrador',
  cuadrilla: 'Cuadrilla',
} as const

export type Session = {
  usuario: { id: string; nombre: string; correo: string; rol: keyof typeof roleLabels }
  expira_en: string
  inactiva_en: string
}

export function sessionDeadline(session: Session) {
  return Math.min(Date.parse(session.expira_en), Date.parse(session.inactiva_en))
}

function parseSession(data: unknown): Session {
  const session = data as Partial<Session> | null
  const user = session?.usuario
  if (!user || typeof user.id !== 'string' || typeof user.nombre !== 'string' ||
    typeof user.correo !== 'string' || !Object.hasOwn(roleLabels, user.rol) ||
    typeof session?.expira_en !== 'string' || typeof session.inactiva_en !== 'string') {
    throw new Error('invalid_session')
  }

  const parsed = {
    usuario: { id: user.id, nombre: user.nombre, correo: user.correo, rol: user.rol },
    expira_en: session.expira_en,
    inactiva_en: session.inactiva_en,
  }
  if (!Number.isFinite(sessionDeadline(parsed))) throw new Error('invalid_session')
  return parsed
}

type SessionAction = { method: 'POST'; credentials: { correo: string; contrasena: string } } | { method: 'GET' | 'DELETE' }

export async function requestSession(action: SessionAction, controller = new AbortController()) {
  const headers = new Headers({ 'X-SGIP-Canal': 'web' })
  if (action.method === 'POST') headers.set('Content-Type', 'application/json')
  const timeout = window.setTimeout(() => controller.abort(), 15000)
  try {
    const response = await fetch(apiUrl(action.method === 'POST' ? '/api/v1/sesiones' : '/api/v1/sesiones/actual'), {
      method: action.method,
      headers,
      body: action.method === 'POST' ? JSON.stringify(action.credentials) : undefined,
      credentials: 'include',
      cache: 'no-store',
      signal: controller.signal,
    })
    const exposesSession = (action.method === 'POST' && response.status === 201) ||
      (action.method === 'GET' && response.status === 200)
    return { status: response.status, session: exposesSession ? parseSession(await response.json()) : null }
  } finally {
    window.clearTimeout(timeout)
  }
}
